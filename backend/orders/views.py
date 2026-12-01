from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Q
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from config.utils import parse_bool_param
from pharmacies.mixins import TenantScopedViewSetMixin
from pharmacies.permissions import IsWorkspaceCashierOrAbove, IsWorkspaceSalesAccess

from .models import Customer, Order
from .serializers import (
    CustomerSerializer,
    OrderCreateSerializer,
    OrderSerializer,
    OrderStatusUpdateSerializer,
)
from .services import cancel_order, create_order, transition_order_status


class CustomerViewSet(TenantScopedViewSetMixin, viewsets.ModelViewSet):
    """Manage pharmacy customers strictly within the active workspace."""

    queryset = Customer.objects.all()
    serializer_class = CustomerSerializer
    permission_classes = [IsWorkspaceSalesAccess]

    def get_queryset(self):
        queryset = super().get_queryset()
        if getattr(self, "swagger_fake_view", False):
            return queryset

        is_active = parse_bool_param(self.request.query_params.get("is_active"))
        if is_active is not None:
            queryset = queryset.filter(is_active=is_active)

        search = self.request.query_params.get("q")
        if search:
            queryset = queryset.filter(
                Q(full_name__icontains=search)
                | Q(phone_number__icontains=search)
                | Q(email__icontains=search)
            )
        return queryset


class OrderViewSet(
    TenantScopedViewSetMixin,
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    """Process and track pharmacy sales and orders within the active workspace."""

    queryset = Order.objects.all()
    serializer_class = OrderSerializer
    permission_classes = [IsWorkspaceSalesAccess]

    def get_queryset(self):
        queryset = (
            super()
            .get_queryset()
            .select_related("customer", "served_by", "prescription")
            .prefetch_related("items__medication")
        )
        if getattr(self, "swagger_fake_view", False):
            return queryset

        status_filter = self.request.query_params.get("status")
        if status_filter:
            queryset = queryset.filter(status=status_filter.upper())

        sale_type = self.request.query_params.get("sale_type")
        if sale_type:
            queryset = queryset.filter(sale_type=sale_type.upper())

        customer_id = self.request.query_params.get("customer")
        if customer_id and customer_id.isdigit():
            queryset = queryset.filter(customer_id=int(customer_id))

        search = self.request.query_params.get("q")
        if search:
            queryset = queryset.filter(
                Q(order_number__icontains=search)
                | Q(customer__full_name__icontains=search)
                | Q(delivery_phone__icontains=search)
            )

        return queryset

    @extend_schema(request=OrderCreateSerializer, responses=OrderSerializer)
    def create(self, request, *args, **kwargs):
        serializer = OrderCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        pharmacy = self.get_current_pharmacy()

        try:
            order = create_order(
                pharmacy=pharmacy,
                served_by=request.user,
                items_data=serializer.validated_data["items"],
                customer=serializer.validated_data["customer"],
                sale_type=serializer.validated_data["sale_type"],
                delivery_address=serializer.validated_data["delivery_address"],
                delivery_phone=serializer.validated_data["delivery_phone"],
                notes=serializer.validated_data["notes"],
                prescription=serializer.validated_data["prescription"],
            )
        except DjangoValidationError as exc:
            detail = exc.message_dict if hasattr(exc, "message_dict") else exc.messages
            return Response({"detail": detail}, status=status.HTTP_400_BAD_REQUEST)

        return Response(
            OrderSerializer(order, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )

    @extend_schema(request=None, responses=OrderSerializer)
    @action(
        detail=True,
        methods=["post"],
        permission_classes=[IsWorkspaceCashierOrAbove],
    )
    def cancel(self, request, pk=None):
        """Cancel an order and restore its deducted stock."""
        order = self.get_object()
        pharmacy = self.get_current_pharmacy()
        try:
            cancelled = cancel_order(order.id, pharmacy=pharmacy, actor=request.user)
        except DjangoValidationError as exc:
            return Response({"detail": exc.messages}, status=status.HTTP_400_BAD_REQUEST)

        return Response(
            OrderSerializer(cancelled, context={"request": request}).data,
            status=status.HTTP_200_OK,
        )

    @action(
        detail=True,
        methods=["post"],
        url_path="update-status",
        permission_classes=[IsWorkspaceCashierOrAbove],
        serializer_class=OrderStatusUpdateSerializer,
    )
    def update_status(self, request, pk=None):
        """Transition an order's fulfillment status within the workspace."""
        order = self.get_object()
        serializer = OrderStatusUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        pharmacy = self.get_current_pharmacy()

        try:
            updated = transition_order_status(
                order.id,
                pharmacy=pharmacy,
                new_status=serializer.validated_data["status"],
                actor=request.user,
            )
        except DjangoValidationError as exc:
            return Response({"detail": exc.messages}, status=status.HTTP_400_BAD_REQUEST)

        return Response(
            OrderSerializer(updated, context={"request": request}).data,
            status=status.HTTP_200_OK,
        )
