from django.db.models import Q
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response

from accounts.permissions import IsPharmacistOrAdmin, is_pharmacist_or_admin

from .models import Prescription
from .serializers import PrescriptionReviewSerializer, PrescriptionSerializer


class PrescriptionViewSet(viewsets.ModelViewSet):
    """Upload and manage customer prescriptions; pharmacists review and approve."""

    serializer_class = PrescriptionSerializer
    permission_classes = [permissions.IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Prescription.objects.none()

        queryset = Prescription.objects.select_related(
            "patient", "reviewed_by"
        ).prefetch_related("items__medication")

        if not is_pharmacist_or_admin(self.request.user):
            return queryset.filter(patient=self.request.user)

        status_filter = self.request.query_params.get("status")
        if status_filter:
            queryset = queryset.filter(status=status_filter.upper())

        patient_id = self.request.query_params.get("patient")
        if patient_id and patient_id.isdigit():
            queryset = queryset.filter(patient_id=int(patient_id))

        search = self.request.query_params.get("q")
        if search:
            queryset = queryset.filter(
                Q(patient__email__icontains=search)
                | Q(doctor_name__icontains=search)
                | Q(clinic_name__icontains=search)
            )

        return queryset

    def perform_create(self, serializer):
        serializer.save(patient=self.request.user)

    def _ensure_pending_for_edit(self, prescription: Prescription):
        if prescription.status != Prescription.Status.PENDING:
            raise ValidationError(
                "Only pending prescriptions can be modified or deleted."
            )

    def perform_update(self, serializer):
        self._ensure_pending_for_edit(serializer.instance)
        serializer.save()

    def perform_destroy(self, instance):
        self._ensure_pending_for_edit(instance)
        instance.delete()

    @action(
        detail=True,
        methods=["post"],
        permission_classes=[IsPharmacistOrAdmin],
        serializer_class=PrescriptionReviewSerializer,
    )
    def review(self, request, pk=None):
        """Approve or reject a pending prescription (pharmacists and admins only)."""
        prescription = self.get_object()
        if prescription.status != Prescription.Status.PENDING:
            return Response(
                {"detail": f"Prescription is already {prescription.status}."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        serializer = PrescriptionReviewSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        updated = serializer.apply_review(prescription, reviewer=request.user)
        return Response(
            PrescriptionSerializer(updated, context={"request": request}).data,
            status=status.HTTP_200_OK,
        )
