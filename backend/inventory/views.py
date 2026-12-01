from datetime import timedelta

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import F, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from catalog.models import Medication
from config.utils import parse_bool_param
from pharmacies.mixins import TenantScopedViewSetMixin
from pharmacies.permissions import IsWorkspaceInventoryAccess, IsWorkspaceMember
from pharmacies.tenant import resolve_workspace_membership

from .models import PurchaseOrder, StockBatch, StockMovement, Supplier
from .serializers import (
    MedicationAvailabilitySerializer,
    PurchaseOrderCreateSerializer,
    PurchaseOrderReceiveSerializer,
    PurchaseOrderSerializer,
    StockAdjustmentSerializer,
    StockBatchSerializer,
    StockMovementSerializer,
    SupplierSerializer,
)
from .services import (
    adjust_batch_stock,
    cancel_purchase_order,
    create_purchase_order,
    get_available_stock,
    receive_purchase_order,
)


class StockBatchViewSet(TenantScopedViewSetMixin, viewsets.ModelViewSet):
    """Manage medication stock batches within the active pharmacy workspace."""

    queryset = StockBatch.objects.all()
    serializer_class = StockBatchSerializer
    permission_classes = [IsWorkspaceInventoryAccess]

    def get_queryset(self):
        queryset = super().get_queryset().select_related("medication")
        if getattr(self, "swagger_fake_view", False):
            return queryset

        today = timezone.localdate()

        medication = self.request.query_params.get("medication")
        if medication and medication.isdigit():
            queryset = queryset.filter(medication_id=int(medication))

        low_stock = parse_bool_param(self.request.query_params.get("low_stock"))
        if low_stock is True:
            queryset = queryset.filter(quantity__lte=F("reorder_level"))

        expired = parse_bool_param(self.request.query_params.get("expired"))
        if expired is True:
            queryset = queryset.filter(expiry_date__lt=today)
        elif expired is False:
            queryset = queryset.filter(expiry_date__gte=today)

        expiring_days = self.request.query_params.get("expiring_within_days")
        if expiring_days and expiring_days.isdigit():
            cutoff = today + timedelta(days=int(expiring_days))
            queryset = queryset.filter(expiry_date__gte=today, expiry_date__lte=cutoff)

        search = self.request.query_params.get("q")
        if search:
            queryset = queryset.filter(
                Q(batch_number__icontains=search)
                | Q(medication__name__icontains=search)
                | Q(medication__sku__icontains=search)
            )

        return queryset

    @action(detail=True, methods=["post"], serializer_class=StockAdjustmentSerializer)
    def adjust(self, request, pk=None):
        """Atomically adjust batch quantity and log a StockMovement."""
        batch = self.get_object()
        serializer = StockAdjustmentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            updated_batch = adjust_batch_stock(
                batch_id=batch.pk,
                movement_type=serializer.validated_data["movement_type"],
                quantity_change=serializer.validated_data["quantity_change"],
                performed_by=request.user,
                reason=serializer.validated_data["reason"],
                pharmacy_id=self.get_current_pharmacy().id,
            )
        except DjangoValidationError as exc:
            return Response(
                {"detail": exc.messages},
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response(StockBatchSerializer(updated_batch).data, status=status.HTTP_200_OK)


class StockMovementViewSet(TenantScopedViewSetMixin, viewsets.ReadOnlyModelViewSet):
    """Read-only audit log of stock movements within the active pharmacy workspace."""

    queryset = StockMovement.objects.all()
    serializer_class = StockMovementSerializer
    permission_classes = [IsWorkspaceInventoryAccess]

    def get_queryset(self):
        queryset = super().get_queryset().select_related(
            "batch", "batch__medication", "performed_by"
        )
        if getattr(self, "swagger_fake_view", False):
            return queryset

        batch = self.request.query_params.get("batch")
        if batch and batch.isdigit():
            queryset = queryset.filter(batch_id=int(batch))

        medication = self.request.query_params.get("medication")
        if medication and medication.isdigit():
            queryset = queryset.filter(batch__medication_id=int(medication))

        movement_type = self.request.query_params.get("movement_type")
        if movement_type:
            queryset = queryset.filter(movement_type=movement_type.upper())

        return queryset


class SupplierViewSet(TenantScopedViewSetMixin, viewsets.ModelViewSet):
    """Manage medicine suppliers within the active pharmacy workspace."""

    queryset = Supplier.objects.all()
    serializer_class = SupplierSerializer
    permission_classes = [IsWorkspaceInventoryAccess]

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
                Q(name__icontains=search)
                | Q(contact_person__icontains=search)
                | Q(email__icontains=search)
                | Q(phone_number__icontains=search)
            )
        return queryset


class PurchaseOrderViewSet(
    TenantScopedViewSetMixin,
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    """Create, view, receive, and cancel purchase orders within the active workspace."""

    queryset = PurchaseOrder.objects.all()
    serializer_class = PurchaseOrderSerializer
    permission_classes = [IsWorkspaceInventoryAccess]

    def get_queryset(self):
        queryset = (
            super()
            .get_queryset()
            .select_related("supplier", "created_by", "received_by")
            .prefetch_related("items__medication")
        )
        if getattr(self, "swagger_fake_view", False):
            return queryset

        status_filter = self.request.query_params.get("status")
        if status_filter:
            queryset = queryset.filter(status=status_filter.upper())

        supplier_id = self.request.query_params.get("supplier")
        if supplier_id and supplier_id.isdigit():
            queryset = queryset.filter(supplier_id=int(supplier_id))

        search = self.request.query_params.get("q")
        if search:
            queryset = queryset.filter(
                Q(po_number__icontains=search) | Q(supplier__name__icontains=search)
            )
        return queryset

    @extend_schema(request=PurchaseOrderCreateSerializer, responses=PurchaseOrderSerializer)
    def create(self, request, *args, **kwargs):
        serializer = PurchaseOrderCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        pharmacy = self.get_current_pharmacy()

        try:
            po = create_purchase_order(
                pharmacy=pharmacy,
                supplier=serializer.validated_data["supplier"],
                items_data=serializer.validated_data["items"],
                created_by=request.user,
                status=serializer.validated_data["status"],
                expected_date=serializer.validated_data["expected_date"],
                notes=serializer.validated_data["notes"],
            )
        except DjangoValidationError as exc:
            detail = exc.message_dict if hasattr(exc, "message_dict") else exc.messages
            return Response({"detail": detail}, status=status.HTTP_400_BAD_REQUEST)

        return Response(
            PurchaseOrderSerializer(po, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )

    @extend_schema(request=PurchaseOrderReceiveSerializer, responses=PurchaseOrderSerializer)
    @action(
        detail=True,
        methods=["post"],
        serializer_class=PurchaseOrderReceiveSerializer,
    )
    def receive(self, request, pk=None):
        """Receive purchase order items into StockBatch and log StockMovement entries."""
        po = self.get_object()
        serializer = PurchaseOrderReceiveSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        pharmacy = self.get_current_pharmacy()

        try:
            updated = receive_purchase_order(
                po.id,
                pharmacy=pharmacy,
                received_by=request.user,
                item_batches=serializer.validated_data.get("item_batches"),
            )
        except DjangoValidationError as exc:
            return Response({"detail": exc.messages}, status=status.HTTP_400_BAD_REQUEST)

        return Response(
            PurchaseOrderSerializer(updated, context={"request": request}).data,
            status=status.HTTP_200_OK,
        )

    @extend_schema(request=None, responses=PurchaseOrderSerializer)
    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        """Cancel a DRAFT or ORDERED purchase order."""
        po = self.get_object()
        pharmacy = self.get_current_pharmacy()
        try:
            cancelled = cancel_purchase_order(po.id, pharmacy=pharmacy)
        except DjangoValidationError as exc:
            return Response({"detail": exc.messages}, status=status.HTTP_400_BAD_REQUEST)
        return Response(
            PurchaseOrderSerializer(cancelled, context={"request": request}).data,
            status=status.HTTP_200_OK,
        )


class MedicationAvailabilityView(APIView):
    """Workspace-scoped endpoint returning non-expired available stock for a medication."""

    permission_classes = [IsWorkspaceMember]

    @extend_schema(responses=MedicationAvailabilitySerializer)
    def get(self, request, medication_id: int):
        pharmacy = resolve_workspace_membership(request).pharmacy
        medication = get_object_or_404(
            Medication, pk=medication_id, pharmacy=pharmacy, is_active=True
        )
        available = get_available_stock(medication.id, pharmacy_id=pharmacy.id)
        data = {
            "medication_id": medication.id,
            "medication_name": medication.name,
            "available_quantity": available,
            "in_stock": available > 0,
        }
        return Response(MedicationAvailabilitySerializer(data).data)
