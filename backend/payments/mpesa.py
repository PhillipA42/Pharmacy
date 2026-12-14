import base64
import json
import re
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit, urlunsplit
from urllib.request import Request, urlopen

from django.conf import settings
from django.core.exceptions import ValidationError
from django.utils import timezone
from django.utils.crypto import constant_time_compare, salted_hmac

from .models import MpesaAccount, Payment

class MpesaError(Exception):
    pass


class MpesaRequestRejected(MpesaError):
    pass


class MpesaTransportError(MpesaError):
    pass


def mpesa_callback_configured():
    callback = urlsplit(settings.MPESA_CALLBACK_URL.strip())
    return (
        callback.scheme == "https"
        and bool(callback.netloc)
        and not callback.query
        and not callback.fragment
    )


def mpesa_checkout_enabled(account, currency="KES"):
    return bool(
        account
        and account.is_configured
        and currency.upper() == "KES"
        and mpesa_callback_configured()
    )


def mpesa_callback_url(payment):
    if not mpesa_callback_configured():
        raise MpesaRequestRejected(
            "The public HTTPS M-Pesa callback URL is not configured."
        )
    signature = salted_hmac(
        "payments.mpesa.callback",
        f"{payment.pharmacy_id}:{payment.pk}",
    ).hexdigest()
    parts = urlsplit(settings.MPESA_CALLBACK_URL.strip())
    query = urlencode({
        "pharmacy_id": payment.pharmacy_id,
        "payment_id": payment.pk,
        "signature": signature,
    })
    return urlunsplit((parts.scheme, parts.netloc, parts.path, query, ""))


def verify_mpesa_callback_signature(*, pharmacy_id, payment_id, signature):
    expected = salted_hmac(
        "payments.mpesa.callback",
        f"{pharmacy_id}:{payment_id}",
    ).hexdigest()
    return constant_time_compare(expected, signature or "")


def normalize_mpesa_phone(value):
    digits = re.sub(r"\D", "", value)
    if digits.startswith("0") and len(digits) == 10:
        digits = f"254{digits[1:]}"
    elif digits.startswith("7") or digits.startswith("1"):
        digits = f"254{digits}"
    if not re.fullmatch(r"254[17]\d{8}", digits):
        raise ValidationError(
            {"phone_number": "Enter a valid Kenyan mobile number for M-Pesa."}
        )
    return digits


def _request_json(request):
    try:
        with urlopen(request, timeout=20) as response:
            return json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        try:
            payload = json.loads(exc.read().decode("utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError):
            payload = {}
        detail = payload.get("errorMessage") or payload.get("errorCode")
        raise MpesaRequestRejected(
            detail or f"M-Pesa rejected the request (HTTP {exc.code})."
        ) from exc
    except (URLError, TimeoutError, json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise MpesaTransportError(
            "Could not confirm the M-Pesa request response. Check the order status before retrying."
        ) from exc


def initiate_stk_push(*, payment, account):
    if payment.pharmacy_id != account.pharmacy_id:
        raise ValidationError("M-Pesa account does not belong to this pharmacy.")
    if not mpesa_checkout_enabled(account):
        raise MpesaRequestRejected(
            "M-Pesa is not ready. Check the pharmacy credentials and public HTTPS callback configuration."
        )
    if payment.amount != payment.amount.to_integral_value():
        raise ValidationError("M-Pesa checkout requires whole KSh amounts.")
    phone = normalize_mpesa_phone(payment.phone_number)

    host = (
        "https://api.safaricom.co.ke"
        if account.environment == MpesaAccount.Environment.PRODUCTION
        else "https://sandbox.safaricom.co.ke"
    )
    credentials = base64.b64encode(
        f"{account.consumer_key}:{account.consumer_secret}".encode("utf-8")
    ).decode("ascii")
    token_request = Request(
        f"{host}/oauth/v1/generate?grant_type=client_credentials",
        headers={"Authorization": f"Basic {credentials}"},
    )
    token_response = _request_json(token_request)
    access_token = token_response.get("access_token")
    if not access_token:
        raise MpesaRequestRejected("M-Pesa did not provide an access token.")

    timestamp = timezone.localtime().strftime("%Y%m%d%H%M%S")
    password = base64.b64encode(
        f"{account.shortcode}{account.passkey}{timestamp}".encode("utf-8")
    ).decode("ascii")
    payload = {
        "BusinessShortCode": account.shortcode,
        "Password": password,
        "Timestamp": timestamp,
        "TransactionType": account.transaction_type,
        "Amount": int(payment.amount),
        "PartyA": phone,
        "PartyB": account.shortcode,
        "PhoneNumber": phone,
        "CallBackURL": mpesa_callback_url(payment),
        "AccountReference": payment.order.order_number[:12],
        "TransactionDesc": f"Pharmacy order {payment.order.order_number}"[:40],
    }
    request = Request(
        f"{host}/mpesa/stkpush/v1/processrequest",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    response = _request_json(request)
    if response.get("ResponseCode") != "0":
        raise MpesaRequestRejected(
            response.get("ResponseDescription") or "M-Pesa could not start the payment."
        )
    checkout_request_id = response.get("CheckoutRequestID")
    if not checkout_request_id:
        raise MpesaRequestRejected(
            "M-Pesa accepted the request without a checkout reference."
        )
    return {
        "checkout_request_id": checkout_request_id,
        "merchant_request_id": response.get("MerchantRequestID", ""),
        "customer_message": response.get("CustomerMessage", ""),
        "phone_number": phone,
        "amount": str(payment.amount),
    }
