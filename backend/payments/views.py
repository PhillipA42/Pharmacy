from decimal import Decimal

from django.core.exceptions import ObjectDoesNotExist, ValidationError as DjangoValidationError
from django.db.models import Q
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from pharmacies.mixins import TenantScopedViewSetMixin
from pharmacies.permissions import (
    IsWorkspaceCashierOrAbove,
    IsWorkspaceOwner,
    IsWorkspacePharmacistOrOwner,
)
from pharmacies.tenant import resolve_workspace_membership

from .models import MpesaAccount, Payment
from .mpesa import (
    mpesa_callback_configured,
    mpesa_checkout_enabled,
    verify_mpesa_callback_signature,
)
from .serializers import (
    PaymentConfirmSerializer,
    PaymentInitiateSerializer,
    PaymentPayloadSerializer,
    PaymentSerializer,
    MpesaAccountSetupSerializer,
)
from .services import (
    confirm_payment,
    fail_payment,
    initiate_payment,
    refund_payment,
)


class PaymentViewSet(
    TenantScopedViewSetMixin,
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    """Record and track payments strictly within the active pharmacy workspace."""

    queryset = Payment.objects.all()
    serializer_class = PaymentSerializer
    permission_classes = [IsWorkspaceCashierOrAbove]

    def get_queryset(self):
        queryset = super().get_queryset().select_related(
            "order", "customer", "recorded_by"
        )
        if getattr(self, "swagger_fake_view", False):
            return queryset

        status_filter = self.request.query_params.get("status")
        if status_filter:
            queryset = queryset.filter(status=status_filter.upper())

        method_filter = self.request.query_params.get("method")
        if method_filter:
            queryset = queryset.filter(method=method_filter.upper())

        order_id = self.request.query_params.get("order")
        if order_id and order_id.isdigit():
            queryset = queryset.filter(order_id=int(order_id))

        search = self.request.query_params.get("q")
        if search:
            queryset = queryset.filter(
                Q(transaction_reference__icontains=search)
                | Q(order__order_number__icontains=search)
                | Q(customer__full_name__icontains=search)
            )

        return queryset

    @extend_schema(request=PaymentInitiateSerializer, responses=PaymentSerializer)
    def create(self, request, *args, **kwargs):
        serializer = PaymentInitiateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        pharmacy = self.get_current_pharmacy()

        try:
            payment = initiate_payment(
                pharmacy=pharmacy,
                order_id=serializer.validated_data["order"].id,
                actor=request.user,
                method=serializer.validated_data["method"],
                phone_number=serializer.validated_data["phone_number"],
            )
        except ObjectDoesNotExist:
            return Response(
                {"detail": "Order not found in this pharmacy workspace."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except DjangoValidationError as exc:
            return Response({"detail": exc.messages}, status=status.HTTP_400_BAD_REQUEST)

        return Response(
            PaymentSerializer(payment, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )

    def _run_payment_action(self, request, serializer_class, service_fn):
        payment = self.get_object()
        serializer = serializer_class(data=request.data)
        serializer.is_valid(raise_exception=True)
        pharmacy = self.get_current_pharmacy()

        try:
            updated = service_fn(
                payment.id,
                pharmacy=pharmacy,
                **serializer.validated_data,
            )
        except DjangoValidationError as exc:
            return Response({"detail": exc.messages}, status=status.HTTP_400_BAD_REQUEST)

        return Response(
            PaymentSerializer(updated, context={"request": request}).data,
            status=status.HTTP_200_OK,
        )

    @extend_schema(request=PaymentConfirmSerializer, responses=PaymentSerializer)
    @action(
        detail=True,
        methods=["post"],
        permission_classes=[IsWorkspaceCashierOrAbove],
        serializer_class=PaymentConfirmSerializer,
    )
    def confirm(self, request, pk=None):
        """Mark a pending payment completed and confirm/complete the associated order."""
        return self._run_payment_action(request, PaymentConfirmSerializer, confirm_payment)

    @extend_schema(request=PaymentPayloadSerializer, responses=PaymentSerializer)
    @action(
        detail=True,
        methods=["post"],
        permission_classes=[IsWorkspaceCashierOrAbove],
        serializer_class=PaymentPayloadSerializer,
    )
    def fail(self, request, pk=None):
        """Mark a pending payment as failed."""
        return self._run_payment_action(request, PaymentPayloadSerializer, fail_payment)

    @extend_schema(request=PaymentPayloadSerializer, responses=PaymentSerializer)
    @action(
        detail=True,
        methods=["post"],
        permission_classes=[IsWorkspacePharmacistOrOwner],
        serializer_class=PaymentPayloadSerializer,
    )
    def refund(self, request, pk=None):
        """Mark a completed payment as refunded (pharmacist or owner only)."""
        return self._run_payment_action(request, PaymentPayloadSerializer, refund_payment)


class MpesaAccountView(APIView):
    permission_classes = [IsWorkspaceOwner]

    def _response(self, account):
        return {
            "configured": bool(account and account.is_configured),
            "checkout_enabled": mpesa_checkout_enabled(account),
            "callback_ready": mpesa_callback_configured(),
            "environment": account.environment if account else MpesaAccount.Environment.SANDBOX,
            "shortcode": account.shortcode if account else "",
            "transaction_type": (
                account.transaction_type
                if account
                else MpesaAccount.TransactionType.PAYBILL
            ),
        }

    def get(self, request):
        pharmacy = resolve_workspace_membership(request).pharmacy
        account = MpesaAccount.objects.filter(pharmacy=pharmacy).first()
        return Response(self._response(account))

    def put(self, request):
        pharmacy = resolve_workspace_membership(request).pharmacy
        account = MpesaAccount.objects.filter(pharmacy=pharmacy).first()
        serializer = MpesaAccountSetupSerializer(
            data=request.data,
            context={"account": account},
        )
        serializer.is_valid(raise_exception=True)
        values = serializer.validated_data
        if account is None:
            account = MpesaAccount(pharmacy=pharmacy)
        for field in ("environment", "shortcode", "transaction_type"):
            setattr(account, field, values[field])
        for field in ("consumer_key", "consumer_secret", "passkey"):
            if values.get(field):
                setattr(account, field, values[field])
        account.save()
        return Response(self._response(account))


class MpesaCallbackView(APIView):
    permission_classes = [permissions.AllowAny]
    authentication_classes = []

    def post(self, request):
        try:
            pharmacy_id = int(request.query_params["pharmacy_id"])
            payment_id = int(request.query_params["payment_id"])
            signature = request.query_params["signature"]
        except (KeyError, TypeError, ValueError):
            return Response(
                {"detail": "Invalid payment callback reference."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if not verify_mpesa_callback_signature(
            pharmacy_id=pharmacy_id,
            payment_id=payment_id,
            signature=signature,
        ):
            return Response(
                {"detail": "Invalid payment callback signature."},
                status=status.HTTP_403_FORBIDDEN,
            )

        payment = (
            Payment.objects.select_related("pharmacy", "order")
            .filter(pk=payment_id, pharmacy_id=pharmacy_id, method=Payment.Method.MPESA)
            .first()
        )
        if payment is None:
            return Response(
                {"detail": "Payment not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        body = request.data.get("Body") if isinstance(request.data, dict) else None
        callback = body.get("stkCallback", {}) if isinstance(body, dict) else {}
        checkout_request_id = callback.get("CheckoutRequestID")
        expected_checkout_request_id = payment.provider_payload.get(
            "checkout_request_id"
        )
        if not checkout_request_id or (
            expected_checkout_request_id
            and checkout_request_id != expected_checkout_request_id
        ) or (
            not expected_checkout_request_id
            and payment.provider_payload.get("initiation_status")
            not in {"REQUESTING", "UNKNOWN"}
        ):
            return Response(
                {"detail": "Payment callback does not match the pending request."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if payment.status != Payment.Status.PENDING:
            return Response({"ResultCode": 0, "ResultDesc": "Callback already processed."})

        try:
            result_code = int(callback.get("ResultCode"))
        except (TypeError, ValueError):
            return Response(
                {"detail": "Invalid M-Pesa callback result."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        provider_payload = {
            "checkout_request_id": checkout_request_id,
            "stk_callback": callback,
        }
        if result_code != 0:
            fail_payment(
                payment.id,
                pharmacy=payment.pharmacy,
                provider_payload=provider_payload,
            )
            return Response({"ResultCode": 0, "ResultDesc": "Callback accepted."})

        metadata = callback.get("CallbackMetadata", {}).get("Item", [])
        values = {
            item.get("Name"): item.get("Value")
            for item in metadata
            if isinstance(item, dict) and item.get("Name")
        }
        try:
            paid_amount = Decimal(str(values["Amount"]))
            receipt = str(values["MpesaReceiptNumber"])
            paid_phone = str(values["PhoneNumber"])
        except (KeyError, ArithmeticError, ValueError):
            return Response(
                {"detail": "M-Pesa callback is missing payment confirmation details."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if paid_amount != payment.amount:
            return Response(
                {"detail": "M-Pesa callback amount does not match the order total."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if paid_phone != payment.phone_number:
            return Response(
                {"detail": "M-Pesa callback phone number does not match the checkout."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            confirm_payment(
                payment.id,
                pharmacy=payment.pharmacy,
                transaction_reference=receipt,
                provider_payload=provider_payload,
            )
        except DjangoValidationError as exc:
            return Response(
                {"detail": exc.messages},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response({"ResultCode": 0, "ResultDesc": "Payment confirmed."})
