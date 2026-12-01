from datetime import timedelta

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import F, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsPharmacistOrAdmin
from catalog.models import Medication
from config.utils import parse_bool_param

from .models import StockBatch, StockMovement
from .serializers import (
    MedicationAvailabilitySerializer,
    StockAdjustmentSerializer,
    StockBatchSerializer,
    StockMovementSerializer,
)
from .services import adjust_batch_stock, get_available_stock


class StockBatchViewSet(viewsets.ModelViewSet):
    """Manage medication stock batches (pharmacists and admins only)."""

    serializer_class = StockBatchSerializer
    permission_classes = [IsPharmacistOrAdmin]

    def get_queryset(self):
        queryset = StockBatch.objects.select_related("medication")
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
            )
        except DjangoValidationError as exc:
            return Response(
                {"detail": exc.messages},
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response(StockBatchSerializer(updated_batch).data, status=status.HTTP_200_OK)


class StockMovementViewSet(viewsets.ReadOnlyModelViewSet):
    """Read-only audit log of stock movements (pharmacists and admins only)."""

    serializer_class = StockMovementSerializer
    permission_classes = [IsPharmacistOrAdmin]

    def get_queryset(self):
        queryset = StockMovement.objects.select_related("batch", "batch__medication", "performed_by")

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


class MedicationAvailabilityView(APIView):
    """Public endpoint returning non-expired available stock count for a medication."""

    permission_classes = [permissions.AllowAny]

    @extend_schema(responses=MedicationAvailabilitySerializer)
    def get(self, request, medication_id: int):
        medication = get_object_or_404(Medication, pk=medication_id, is_active=True)
        available = get_available_stock(medication.id)
        data = {
            "medication_id": medication.id,
            "medication_name": medication.name,
            "available_quantity": available,
            "in_stock": available > 0,
        }
        return Response(MedicationAvailabilitySerializer(data).data)
