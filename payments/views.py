from django.core.exceptions import ObjectDoesNotExist, ValidationError as DjangoValidationError
from django.db.models import Q
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from pharmacies.mixins import TenantScopedViewSetMixin
from pharmacies.permissions import IsWorkspaceCashierOrAbove, IsWorkspacePharmacistOrOwner

from .models import Payment
from .serializers import (
    PaymentConfirmSerializer,
    PaymentInitiateSerializer,
    PaymentPayloadSerializer,
    PaymentSerializer,
)
from .services import confirm_payment, fail_payment, initiate_payment, refund_payment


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
