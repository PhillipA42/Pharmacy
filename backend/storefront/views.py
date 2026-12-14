from urllib.parse import urlparse

from django.conf import settings
from django.core.exceptions import ObjectDoesNotExist, ValidationError as DjangoValidationError
from django.db import transaction
from django.db.models import Count, IntegerField, OuterRef, Q, Subquery, Sum, Value
from django.db.models.functions import Coalesce
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics, permissions, status
from rest_framework.exceptions import NotFound
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from catalog.models import Category, Medication
from orders.models import Customer, Order, OrderItem
from orders.services import cancel_order, create_order
from payments.models import MpesaAccount, Payment
from payments.mpesa import (
    MpesaRequestRejected,
    MpesaTransportError,
    initiate_stk_push,
    mpesa_checkout_enabled,
)
from payments.services import fail_payment
from pharmacies.models import Pharmacy
from accounts.models import User
from prescriptions.models import Prescription
from prescriptions.serializers import PrescriptionSerializer

from .serializers import (
    OrderTrackingSerializer,
    PublicOrderSerializer,
    PublicPrescriptionUploadSerializer,
    PublicStoreDirectorySerializer,
    PublicStoreSerializer,
    PublicStorefrontSummarySerializer,
    StoreOrderCreateSerializer,
    StoreCategorySerializer,
    StoreProductSerializer,
)


def get_public_pharmacy(slug, *, require_storefront=True):
    filters = {"slug": slug, "status": Pharmacy.Status.ACTIVE}
    if require_storefront:
        filters["storefront_enabled"] = True
    pharmacy = Pharmacy.objects.filter(**filters).first()
    if pharmacy is None:
        raise NotFound("This pharmacy storefront is unavailable.")
    return pharmacy


def get_public_pharmacy_by_domain(host):
    host = host.split(":", 1)[0].strip().lower().rstrip(".")
    pharmacy = Pharmacy.objects.filter(
        custom_domain=host,
        status=Pharmacy.Status.ACTIVE,
        storefront_enabled=True,
    ).first()
    base_domain = getattr(settings, "PHARMACY_BASE_DOMAIN", "").strip().lower().rstrip(".")
    if pharmacy is None and base_domain and host.endswith(f".{base_domain}"):
        subdomain = host[: -(len(base_domain) + 1)]
        if "." in subdomain:
            raise NotFound("No published pharmacy storefront is mapped to this domain.")
        pharmacy = Pharmacy.objects.filter(
            slug=subdomain,
            custom_domain__isnull=True,
            status=Pharmacy.Status.ACTIVE,
            storefront_enabled=True,
        ).first()
    if pharmacy is None:
        raise NotFound("No published pharmacy storefront is mapped to this domain.")
    return pharmacy


def public_store_payload(pharmacy):
    settings = pharmacy.settings if isinstance(pharmacy.settings, dict) else {}
    currency = settings.get("currency", "KES")
    theme = settings.get("storefront_theme")
    if theme not in Pharmacy.StorefrontTheme.values:
        theme = Pharmacy.StorefrontTheme.PROFESSIONAL
    sections = settings.get("storefront_sections")
    if not isinstance(sections, dict):
        sections = {}
    details = settings.get("storefront_details")
    if not isinstance(details, dict):
        details = {}

    def safe_url(value):
        if not isinstance(value, str):
            return ""
        value = value.strip()
        parsed = urlparse(value)
        return value if parsed.scheme in {"http", "https"} and parsed.netloc else ""

    def safe_text(value, max_length):
        return value[:max_length] if isinstance(value, str) else ""

    clinical_services = details.get("clinical_services", [])
    if isinstance(clinical_services, str):
        clinical_services = clinical_services.splitlines()
    if not isinstance(clinical_services, list):
        clinical_services = []
    clinical_services = [
        service.strip()[:80]
        for service in clinical_services
        if isinstance(service, str) and service.strip()
    ][:8]

    return {
        "id": pharmacy.id,
        "name": pharmacy.name,
        "slug": pharmacy.slug,
        "currency": currency,
        "logo": pharmacy.logo,
        "banner": pharmacy.storefront_banner,
        "tagline": pharmacy.storefront_tagline,
        "description": pharmacy.storefront_description,
        "primary_color": pharmacy.storefront_primary_color,
        "accent_color": pharmacy.storefront_accent_color,
        "theme": theme,
        "sections": {
            "categories": sections.get("categories") is not False,
            "services": sections.get("services") is not False,
            "featured": sections.get("featured") is not False,
            "promotion": sections.get("promotion") is not False,
            "bestsellers": sections.get("bestsellers") is not False,
            "benefits": sections.get("benefits") is not False,
            "brands": sections.get("brands") is not False,
            "editorial": sections.get("editorial") is not False,
        },
        "details": {
            "promotion_title": safe_text(details.get("promotion_title", ""), 140),
            "promotion_description": safe_text(
                details.get("promotion_description", ""), 500
            ),
            "editorial_title": safe_text(details.get("editorial_title", ""), 140),
            "editorial_description": safe_text(
                details.get("editorial_description", ""), 500
            ),
            "editorial_url": safe_url(details.get("editorial_url")),
            "opening_hours": (
                details.get("opening_hours", "")[:500]
                if isinstance(details.get("opening_hours", ""), str)
                else ""
            ),
            "privacy_policy_url": safe_url(details.get("privacy_policy_url")),
            "returns_policy_url": safe_url(details.get("returns_policy_url")),
            "instagram_url": safe_url(details.get("instagram_url")),
            "facebook_url": safe_url(details.get("facebook_url")),
            "clinical_services": clinical_services,
        },
        "license_number": (
            pharmacy.license_number
            if theme in {
                Pharmacy.StorefrontTheme.CLINICAL_CARE,
                Pharmacy.StorefrontTheme.DIGITAL_PHARMACY,
            }
            else ""
        ),
        "email": pharmacy.email,
        "phone_number": pharmacy.phone_number,
        "address": pharmacy.address,
        "city": pharmacy.city,
        "county": pharmacy.county,
        "accepts_delivery": pharmacy.storefront_delivery_enabled,
        "accepts_pickup": pharmacy.storefront_pickup_enabled,
        "accepts_prescriptions": True,
        "mpesa_enabled": mpesa_checkout_enabled(
            getattr(pharmacy, "mpesa_account", None),
            currency,
        ),
    }


def start_storefront_mpesa_payment(payment, pharmacy):
    account = MpesaAccount.objects.filter(pharmacy=pharmacy).first()
    if not mpesa_checkout_enabled(account):
        fail_payment(
            payment.id,
            pharmacy=pharmacy,
            provider_payload={"initiation_error": "M-Pesa is not configured."},
        )
        return "M-Pesa is not configured for this pharmacy. Use the tracking link to retry after setup."
    payment.provider_payload = {"initiation_status": "REQUESTING"}
    payment.save(update_fields=["provider_payload", "updated_at"])
    try:
        result = initiate_stk_push(payment=payment, account=account)
    except MpesaRequestRejected as exc:
        fail_payment(
            payment.id,
            pharmacy=pharmacy,
            provider_payload={"initiation_error": str(exc)},
        )
        return f"M-Pesa could not start: {exc} Retry from the order tracking page."
    except MpesaTransportError as exc:
        payment.provider_payload = {"initiation_status": "UNKNOWN"}
        payment.save(update_fields=["provider_payload", "updated_at"])
        return str(exc)
    payment.refresh_from_db()
    payment.provider_payload = {**payment.provider_payload, **result}
    payment.phone_number = result["phone_number"]
    payment.save(update_fields=["provider_payload", "phone_number", "updated_at"])
    return result.get("customer_message") or (
        "Approve the M-Pesa payment request on your phone."
    )


class StorefrontDomainResolverView(APIView):
    """Resolve the incoming Host name to a currently published pharmacy slug."""

    permission_classes = [permissions.AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "storefront_browse"

    def get(self, request):
        pharmacy = get_public_pharmacy_by_domain(request.get_host())
        return Response({"slug": pharmacy.slug})


def product_queryset(pharmacy):
    today = timezone.localdate()
    completed_order_count = (
        OrderItem.objects.filter(
            medication_id=OuterRef("pk"),
            order__pharmacy=pharmacy,
            order__status__in=(Order.Status.DELIVERED, Order.Status.COMPLETED),
        )
        .values("medication_id")
        .annotate(total=Count("id"))
        .values("total")[:1]
    )
    return (
        Medication.objects.filter(
            pharmacy=pharmacy,
            is_active=True,
            category__is_active=True,
        )
        .annotate(
            available_stock=Coalesce(
                Sum(
                    "stock_batches__quantity",
                    filter=Q(
                        stock_batches__is_active=True,
                        stock_batches__expiry_date__gte=today,
                        stock_batches__quantity__gt=0,
                    ),
                ),
                0,
            ),
            orders_count=Coalesce(
                Subquery(completed_order_count, output_field=IntegerField()),
                Value(0),
                output_field=IntegerField(),
            ),
        )
        .select_related("category")
    )


class StorefrontDirectoryView(generics.ListAPIView):
    """Public directory of active, published pharmacy storefronts."""

    permission_classes = [permissions.AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "storefront_browse"
    serializer_class = PublicStoreDirectorySerializer

    def get_queryset(self):
        return Pharmacy.objects.filter(
            status=Pharmacy.Status.ACTIVE,
            storefront_enabled=True,
        ).order_by("name")


class StorefrontSummaryView(APIView):
    """Public, accurate adoption metrics for the Pharmora landing page."""

    permission_classes = [permissions.AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "storefront_browse"

    def get(self, request):
        pharmacies = Pharmacy.objects.filter(
            status=Pharmacy.Status.ACTIVE,
            storefront_enabled=True,
        )
        data = {
            "published_store_count": pharmacies.count(),
            "listed_product_count": Medication.objects.filter(
                pharmacy__in=pharmacies,
                is_active=True,
                category__is_active=True,
            ).count(),
            "cities_served": pharmacies.values("city").distinct().count(),
        }
        return Response(PublicStorefrontSummarySerializer(data).data)


class StorefrontView(APIView):
    permission_classes = [permissions.AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "storefront_browse"

    def get(self, request, slug):
        pharmacy = get_public_pharmacy(slug)
        return Response(
            PublicStoreSerializer(
                public_store_payload(pharmacy), context={"request": request}
            ).data
        )


class StoreProductListView(generics.ListAPIView):
    permission_classes = [permissions.AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "storefront_browse"
    serializer_class = StoreProductSerializer

    def get_queryset(self):
        pharmacy = get_public_pharmacy(self.kwargs["slug"])
        queryset = product_queryset(pharmacy)
        query = self.request.query_params.get("q", "").strip()
        if query:
            queryset = queryset.filter(
                Q(name__icontains=query)
                | Q(brand_name__icontains=query)
                | Q(generic_name__icontains=query)
                | Q(manufacturer__icontains=query)
            )
        category = self.request.query_params.get("category")
        if category:
            queryset = queryset.filter(category__slug=category)
        rx_only = self.request.query_params.get("requires_prescription")
        if rx_only in {"true", "false"}:
            queryset = queryset.filter(requires_prescription=(rx_only == "true"))
        if self.request.query_params.get("in_stock", "true").lower() != "false":
            queryset = queryset.filter(available_stock__gt=0)
        return queryset.order_by("name")


class StoreProductDetailView(APIView):
    permission_classes = [permissions.AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "storefront_browse"

    def get(self, request, slug, product_slug):
        pharmacy = get_public_pharmacy(slug)
        product = get_object_or_404(product_queryset(pharmacy), slug=product_slug)
        return Response(StoreProductSerializer(product, context={"request": request}).data)


class StoreCategoryListView(generics.ListAPIView):
    permission_classes = [permissions.AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "storefront_browse"
    serializer_class = StoreCategorySerializer

    def get_queryset(self):
        pharmacy = get_public_pharmacy(self.kwargs["slug"])
        return Category.objects.filter(pharmacy=pharmacy, is_active=True).order_by("name")


class StoreOrderCreateView(APIView):
    permission_classes = [permissions.AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "storefront_checkout"

    def post(self, request, slug):
        pharmacy = get_public_pharmacy(slug)
        if pharmacy.storefront_delivery_enabled is False and not pharmacy.storefront_pickup_enabled:
            return Response(
                {"detail": "This pharmacy is not accepting storefront orders."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        serializer = StoreOrderCreateSerializer(
            data=request.data,
            context={"request": request, "pharmacy": pharmacy},
        )
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        items = []
        for item in data["items"]:
            product = Medication.objects.filter(
                pk=item["medication"], pharmacy=pharmacy, is_active=True,
                category__is_active=True,
            ).first()
            if product is None:
                return Response(
                    {"detail": "One or more products are not available in this pharmacy."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            items.append({"medication": product, "quantity": item["quantity"]})

        if data["payment_method"] == Payment.Method.MPESA:
            order_total = sum(
                item["medication"].unit_price * item["quantity"]
                for item in items
            )
            if order_total != order_total.to_integral_value():
                return Response(
                    {"detail": "M-Pesa checkout requires whole KSh amounts."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        with transaction.atomic():
            if request.user.is_authenticated:
                customer, _ = Customer.objects.get_or_create(
                    pharmacy=pharmacy,
                    account=request.user,
                    defaults={
                        "full_name": data["full_name"],
                        "email": data["email"] or request.user.email,
                        "phone_number": data["phone_number"],
                        "address": data["delivery_address"],
                    },
                )
                changed = []
                for field, value in (
                    ("full_name", data["full_name"]),
                    ("email", data["email"] or request.user.email),
                    ("phone_number", data["phone_number"]),
                    ("address", data["delivery_address"]),
                ):
                    if getattr(customer, field) != value:
                        setattr(customer, field, value)
                        changed.append(field)
                if changed:
                    customer.save(update_fields=changed + ["updated_at"])
            else:
                customer = Customer.objects.create(
                    pharmacy=pharmacy,
                    full_name=data["full_name"],
                    email=data["email"],
                    phone_number=data["phone_number"],
                    address=data["delivery_address"],
                )

            try:
                order = create_order(
                    pharmacy=pharmacy,
                    served_by=None,
                    items_data=items,
                    customer=customer,
                    sale_type=(
                        Order.SaleType.DELIVERY
                        if data["fulfillment"] == "DELIVERY"
                        else Order.SaleType.COUNTER
                    ),
                    delivery_address=data["delivery_address"],
                    delivery_phone=data["phone_number"],
                    notes=data["notes"],
                    prescription=data.get("prescription"),
                )
            except (ObjectDoesNotExist, DjangoValidationError) as exc:
                transaction.set_rollback(True)
                detail = exc.message_dict if hasattr(exc, "message_dict") else getattr(exc, "messages", [str(exc)])
                return Response({"detail": detail}, status=status.HTTP_400_BAD_REQUEST)

            payment = None
            if order.total_amount > 0:
                payment = Payment.objects.create(
                    pharmacy=pharmacy,
                    order=order,
                    customer=customer,
                    amount=order.total_amount,
                    method=data["payment_method"],
                    status=Payment.Status.PENDING,
                    phone_number=data["phone_number"],
                )

        payment_message = ""
        if payment and payment.method == Payment.Method.MPESA:
            payment_message = start_storefront_mpesa_payment(payment, pharmacy)
            payment.refresh_from_db()

        return Response(
            PublicOrderSerializer(
                {
                    "order_number": order.order_number,
                    "status": order.status,
                    "fulfillment": "DELIVERY" if order.sale_type == Order.SaleType.DELIVERY else "PICKUP",
                    "total_amount": order.total_amount,
                    "payment_status": payment.status if payment else "NOT_REQUIRED",
                    "tracking_token": order.customer_access_token,
                    "created_at": order.created_at,
                    "payment_method": payment.method if payment else "",
                    "payment_message": payment_message,
                }
            ).data,
            status=status.HTTP_201_CREATED,
        )


class StoreOrderTrackView(APIView):
    permission_classes = [permissions.AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "storefront_browse"

    def _order(self, slug, token):
        pharmacy = Pharmacy.objects.filter(slug=slug).first()
        if pharmacy is None:
            raise NotFound("Order not found.")
        return get_object_or_404(
            Order.objects.select_related("pharmacy").prefetch_related(
                "payments", "items__medication"
            ),
            pharmacy=pharmacy,
            customer_access_token=token,
        )

    def get(self, request, slug, token):
        order = self._order(slug, token)
        payment = order.payments.order_by("-created_at").first()
        pharmacy_settings = (
            order.pharmacy.settings
            if isinstance(order.pharmacy.settings, dict)
            else {}
        )
        payment_payload = payment.provider_payload if payment else {}
        payload = {
            "pharmacy_name": order.pharmacy.name,
            "order_number": order.order_number,
            "status": order.status,
            "fulfillment": "DELIVERY" if order.sale_type == Order.SaleType.DELIVERY else "PICKUP",
            "currency": pharmacy_settings.get("currency", "KES"),
            "total_amount": order.total_amount,
            "payment_status": payment.status if payment else "",
            "payment_method": payment.method if payment else "",
            "payment_message": (
                payment_payload.get("initiation_error")
                or payment_payload.get("customer_message", "")
            ),
            "items": [
                {
                    "name": item.medication.name,
                    "quantity": item.quantity,
                    "unit_price": item.unit_price,
                    "line_total": item.line_total,
                }
                for item in order.items.all()
            ],
            "created_at": order.created_at,
            "updated_at": order.updated_at,
        }
        return Response(OrderTrackingSerializer(payload).data)

    def post(self, request, slug, token):
        order = self._order(slug, token)
        if order.status != Order.Status.PENDING:
            return Response(
                {"detail": "Customer cancellation is only available before the pharmacy accepts the order."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        pending_mpesa = order.payments.filter(
            method=Payment.Method.MPESA,
            status=Payment.Status.PENDING,
        ).exists()
        if pending_mpesa:
            return Response(
                {"detail": "Wait for the M-Pesa payment result before cancelling this order."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            cancel_order(
                order.id,
                pharmacy=order.pharmacy,
                actor=None,
                customer_cancel=True,
            )
        except DjangoValidationError as exc:
            return Response({"detail": exc.messages}, status=status.HTTP_400_BAD_REQUEST)
        order.refresh_from_db()
        return self.get(request, slug, token)


class StoreOrderMpesaRetryView(APIView):
    permission_classes = [permissions.AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "storefront_checkout"

    def post(self, request, slug, token):
        pharmacy = get_public_pharmacy(slug)
        order = get_object_or_404(
            Order.objects.select_related("customer").filter(pharmacy=pharmacy),
            customer_access_token=token,
        )
        if order.status == Order.Status.CANCELLED:
            return Response(
                {"detail": "A cancelled order cannot be paid."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        payment = order.payments.order_by("-created_at").first()
        if payment is not None and payment.method != Payment.Method.MPESA:
            return Response(
                {"detail": "This order was not created with M-Pesa checkout."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if payment is not None and payment.status == Payment.Status.COMPLETED:
            return Response(
                {"detail": "This order has already been paid."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if payment is not None and payment.status == Payment.Status.PENDING:
            return Response({
                "payment_status": payment.status,
                "payment_message": (
                    "The M-Pesa request is still pending. Check your phone before trying again."
                ),
            })

        account = MpesaAccount.objects.filter(pharmacy=pharmacy).first()
        currency = (
            pharmacy.settings.get("currency", "KES")
            if isinstance(pharmacy.settings, dict)
            else "KES"
        )
        if not mpesa_checkout_enabled(account, currency):
            return Response(
                {"detail": "M-Pesa is not configured for this pharmacy."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        payment = Payment.objects.create(
            pharmacy=pharmacy,
            order=order,
            customer=order.customer,
            amount=order.total_amount,
            method=Payment.Method.MPESA,
            status=Payment.Status.PENDING,
            phone_number=order.delivery_phone or (
                order.customer.phone_number if order.customer else ""
            ),
        )
        payment_message = start_storefront_mpesa_payment(payment, pharmacy)
        payment.refresh_from_db()
        return Response({
            "payment_status": payment.status,
            "payment_message": payment_message,
        })


class StoreMyOrdersView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, slug):
        if request.user.role != User.Role.CUSTOMER:
            return Response({"detail": "Only customer accounts can view customer orders."}, status=status.HTTP_403_FORBIDDEN)
        pharmacy = Pharmacy.objects.filter(slug=slug).first()
        if pharmacy is None:
            raise NotFound("This pharmacy was not found.")
        orders = (
            Order.objects.filter(pharmacy=pharmacy, customer__account=request.user)
            .select_related("pharmacy")
            .prefetch_related("payments", "items__medication")
        )
        payload = []
        for order in orders:
            payment = order.payments.order_by("-created_at").first()
            pharmacy_settings = (
                pharmacy.settings if isinstance(pharmacy.settings, dict) else {}
            )
            payment_payload = payment.provider_payload if payment else {}
            payload.append({
                "pharmacy_name": pharmacy.name,
                "order_number": order.order_number,
                "status": order.status,
                "fulfillment": "DELIVERY" if order.sale_type == Order.SaleType.DELIVERY else "PICKUP",
                "currency": pharmacy_settings.get("currency", "KES"),
                "total_amount": order.total_amount,
                "payment_status": payment.status if payment else "",
                "payment_method": payment.method if payment else "",
                "payment_message": (
                    payment_payload.get("initiation_error")
                    or payment_payload.get("customer_message", "")
                ),
                "items": [
                    {
                        "name": item.medication.name,
                        "quantity": item.quantity,
                        "unit_price": item.unit_price,
                        "line_total": item.line_total,
                    }
                    for item in order.items.all()
                ],
                "created_at": order.created_at,
                "updated_at": order.updated_at,
            })
        return Response(OrderTrackingSerializer(payload, many=True).data)


class StoreMyOrderCancelView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, slug, order_id):
        if request.user.role != User.Role.CUSTOMER:
            return Response({"detail": "Only customer accounts can cancel customer orders."}, status=status.HTTP_403_FORBIDDEN)
        pharmacy = Pharmacy.objects.filter(slug=slug).first()
        if pharmacy is None:
            raise NotFound("Order not found.")
        order = get_object_or_404(
            Order.objects.filter(customer__account=request.user, pharmacy=pharmacy),
            pk=order_id,
        )
        if order.status != Order.Status.PENDING:
            return Response(
                {"detail": "Customer cancellation is only available before the pharmacy accepts the order."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            cancel_order(
                order.id,
                pharmacy=pharmacy,
                actor=request.user,
                customer_cancel=True,
            )
        except DjangoValidationError as exc:
            return Response({"detail": exc.messages}, status=status.HTTP_400_BAD_REQUEST)
        return Response({"order_number": order.order_number, "status": Order.Status.CANCELLED})


class StorePrescriptionView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    def get(self, request, slug):
        pharmacy = get_public_pharmacy(slug)
        prescriptions = Prescription.objects.filter(
            pharmacy=pharmacy, patient__account=request.user
        ).select_related("patient").prefetch_related("items__medication")
        return Response(
            PrescriptionSerializer(
                prescriptions,
                many=True,
                context={"request": request},
            ).data
        )

    def post(self, request, slug):
        pharmacy = get_public_pharmacy(slug)
        serializer = PublicPrescriptionUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        customer, _ = Customer.objects.get_or_create(
            pharmacy=pharmacy,
            account=request.user,
            defaults={
                "full_name": request.user.get_full_name() or request.user.email,
                "email": request.user.email,
                "phone_number": request.user.phone_number,
            },
        )
        prescription = Prescription.objects.create(
            pharmacy=pharmacy,
            patient=customer,
            submitted_by=request.user,
            **serializer.validated_data,
        )
        return Response(
            PrescriptionSerializer(prescription, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )
