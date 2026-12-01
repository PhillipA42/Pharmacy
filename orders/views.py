from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Q
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from accounts.permissions import IsPharmacistOrAdmin, is_pharmacist_or_admin

from .models import Order
from .serializers import (
    OrderCreateSerializer,
    OrderSerializer,
    OrderStatusUpdateSerializer,
)
from .services import cancel_order, create_order, transition_order_status


class OrderViewSet(
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    """Place and manage pharmacy orders."""

    serializer_class = OrderSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Order.objects.none()

        queryset = Order.objects.select_related(
            "customer", "prescription"
        ).prefetch_related("items__medication")

        if not is_pharmacist_or_admin(self.request.user):
            return queryset.filter(customer=self.request.user)

        status_filter = self.request.query_params.get("status")
        if status_filter:
            queryset = queryset.filter(status=status_filter.upper())

        customer_id = self.request.query_params.get("customer")
        if customer_id and customer_id.isdigit():
            queryset = queryset.filter(customer_id=int(customer_id))

        search = self.request.query_params.get("q")
        if search:
            queryset = queryset.filter(
                Q(order_number__icontains=search)
                | Q(customer__email__icontains=search)
                | Q(delivery_phone__icontains=search)
            )

        return queryset

    @extend_schema(request=OrderCreateSerializer, responses=OrderSerializer)
    def create(self, request, *args, **kwargs):
        serializer = OrderCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            order = create_order(
                customer=request.user,
                items_data=serializer.validated_data["items"],
                delivery_address=serializer.validated_data["delivery_address"],
                delivery_phone=serializer.validated_data["delivery_phone"],
                notes=serializer.validated_data["notes"],
                prescription=serializer.validated_data["prescription"],
            )
        except DjangoValidationError as exc:
            return Response({"detail": exc.messages}, status=status.HTTP_400_BAD_REQUEST)

        return Response(
            OrderSerializer(order, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )

    @extend_schema(request=None, responses=OrderSerializer)
    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        """Cancel an order and restore its deducted stock."""
        order = self.get_object()
        if not is_pharmacist_or_admin(request.user) and order.status != Order.Status.PENDING:
            return Response(
                {"detail": "Customers can only cancel orders while status is PENDING."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            cancelled = cancel_order(order.id, actor=request.user)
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
        permission_classes=[IsPharmacistOrAdmin],
        serializer_class=OrderStatusUpdateSerializer,
    )
    def update_status(self, request, pk=None):
        """Transition an order's fulfillment status (pharmacists and admins only)."""
        order = self.get_object()
        serializer = OrderStatusUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            updated = transition_order_status(
                order.id,
                new_status=serializer.validated_data["status"],
                actor=request.user,
            )
        except DjangoValidationError as exc:
            return Response({"detail": exc.messages}, status=status.HTTP_400_BAD_REQUEST)

        return Response(
            OrderSerializer(updated, context={"request": request}).data,
            status=status.HTTP_200_OK,
        )
