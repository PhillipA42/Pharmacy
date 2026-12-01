from django.core.exceptions import (
    ObjectDoesNotExist,
    ValidationError as DjangoValidationError,
)
from django.db.models import Q
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from pharmacies.mixins import TenantScopedViewSetMixin
from pharmacies.models import PharmacyStaff
from pharmacies.permissions import IsWorkspaceDeliveryAccess, IsWorkspacePharmacistOrOwner

from .models import Delivery
from .serializers import (
    DeliveryAssignSerializer,
    DeliveryCreateSerializer,
    DeliverySerializer,
    DeliveryStatusUpdateSerializer,
)
from .services import assign_delivery_driver, create_delivery, update_delivery_status


class DeliveryViewSet(
    TenantScopedViewSetMixin,
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    """Schedule, assign, and track order deliveries."""

    serializer_class = DeliverySerializer
    queryset = Delivery.objects.all()
    permission_classes = [IsWorkspaceDeliveryAccess]

    def get_permissions(self):
        if self.action == "create":
            return [IsWorkspacePharmacistOrOwner()]
        return super().get_permissions()

    def get_queryset(self):
        queryset = super().get_queryset().select_related(
            "order", "order__customer", "driver", "pharmacy"
        )
        if getattr(self, "swagger_fake_view", False):
            return queryset

        membership = self.request.pharmacy_membership
        if membership.role == PharmacyStaff.Role.DELIVERY_DRIVER:
            queryset = queryset.filter(driver=self.request.user)

        status_filter = self.request.query_params.get("status")
        if status_filter:
            queryset = queryset.filter(status=status_filter.upper())

        driver_id = self.request.query_params.get("driver")
        if driver_id and driver_id.isdigit():
            queryset = queryset.filter(driver_id=int(driver_id))

        search = self.request.query_params.get("q")
        if search:
            queryset = queryset.filter(
                Q(tracking_code__icontains=search)
                | Q(order__order_number__icontains=search)
                | Q(driver__email__icontains=search)
            )
        return queryset

    @extend_schema(request=DeliveryCreateSerializer, responses=DeliverySerializer)
    def create(self, request, *args, **kwargs):
        serializer = DeliveryCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        driver = serializer.validated_data["driver"]

        try:
            delivery = create_delivery(
                pharmacy=self.get_current_pharmacy(),
                order_id=serializer.validated_data["order"].id,
                driver_id=driver.id if driver else None,
                delivery_address=serializer.validated_data["delivery_address"],
                recipient_phone=serializer.validated_data["recipient_phone"],
                delivery_notes=serializer.validated_data["delivery_notes"],
            )
        except ObjectDoesNotExist:
            return Response(
                {"detail": "Order or driver not found in this pharmacy workspace."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except DjangoValidationError as exc:
            return Response({"detail": exc.messages}, status=status.HTTP_400_BAD_REQUEST)

        return Response(
            DeliverySerializer(delivery, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )

    @extend_schema(request=DeliveryAssignSerializer, responses=DeliverySerializer)
    @action(
        detail=True,
        methods=["post"],
        permission_classes=[IsWorkspacePharmacistOrOwner],
        serializer_class=DeliveryAssignSerializer,
    )
    def assign(self, request, pk=None):
        """Assign or reassign a delivery driver (pharmacists and admins only)."""
        delivery = self.get_object()
        serializer = DeliveryAssignSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            updated = assign_delivery_driver(
                delivery.id,
                pharmacy=self.get_current_pharmacy(),
                driver_id=serializer.validated_data["driver"].id,
            )
        except ObjectDoesNotExist:
            return Response(
                {"detail": "Driver not found."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except DjangoValidationError as exc:
            return Response({"detail": exc.messages}, status=status.HTTP_400_BAD_REQUEST)

        return Response(
            DeliverySerializer(updated, context={"request": request}).data,
            status=status.HTTP_200_OK,
        )

    @extend_schema(request=DeliveryStatusUpdateSerializer, responses=DeliverySerializer)
    @action(
        detail=True,
        methods=["post"],
        url_path="update-status",
        permission_classes=[IsWorkspaceDeliveryAccess],
        serializer_class=DeliveryStatusUpdateSerializer,
    )
    def update_status(self, request, pk=None):
        """Update delivery progress (assigned driver, pharmacist, or admin)."""
        delivery = self.get_object()
        serializer = DeliveryStatusUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            updated = update_delivery_status(
                delivery.id,
                pharmacy=self.get_current_pharmacy(),
                new_status=serializer.validated_data["status"],
                actor=request.user,
                delivery_notes=serializer.validated_data["delivery_notes"],
            )
        except DjangoValidationError as exc:
            return Response({"detail": exc.messages}, status=status.HTTP_400_BAD_REQUEST)

        return Response(
            DeliverySerializer(updated, context={"request": request}).data,
            status=status.HTTP_200_OK,
        )
