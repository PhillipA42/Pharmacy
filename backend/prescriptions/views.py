import mimetypes

from django.db.models import Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from pharmacies.mixins import TenantScopedViewSetMixin
from pharmacies.models import PharmacyStaff
from pharmacies.permissions import IsWorkspacePrescriptionAccess

from .models import Prescription
from .serializers import PrescriptionReviewSerializer, PrescriptionSerializer


class PrescriptionViewSet(TenantScopedViewSetMixin, viewsets.ModelViewSet):
    """Manage and review prescriptions within the active pharmacy workspace."""

    queryset = Prescription.objects.all()
    serializer_class = PrescriptionSerializer
    permission_classes = [IsWorkspacePrescriptionAccess]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get_queryset(self):
        queryset = super().get_queryset().select_related(
            "patient", "reviewed_by"
        ).prefetch_related("items__medication")
        if getattr(self, "swagger_fake_view", False):
            return queryset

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
        serializer.save(
            pharmacy=self.get_current_pharmacy(),
            submitted_by=self.request.user,
        )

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
        permission_classes=[IsWorkspacePrescriptionAccess],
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

        serializer = PrescriptionReviewSerializer(
            data=request.data,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)
        updated = serializer.apply_review(prescription, reviewer=request.user)
        return Response(
            PrescriptionSerializer(updated, context={"request": request}).data,
            status=status.HTTP_200_OK,
        )


class PrescriptionDocumentView(APIView):
    """Serve prescription files only to the owning customer or pharmacy clinicians."""

    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        prescription = get_object_or_404(Prescription.objects.select_related("patient"), pk=pk)
        is_customer = prescription.patient.account_id == request.user.id
        is_pharmacy_clinician = PharmacyStaff.objects.filter(
            pharmacy_id=prescription.pharmacy_id,
            user=request.user,
            is_active=True,
            pharmacy__status="ACTIVE",
            role__in={PharmacyStaff.Role.OWNER, PharmacyStaff.Role.PHARMACIST},
        ).exists()
        if not (is_customer or is_pharmacy_clinician):
            raise Http404

        try:
            file_handle = prescription.document.open("rb")
        except (FileNotFoundError, ValueError):
            raise Http404
        content_type = mimetypes.guess_type(prescription.document.name)[0] or "application/octet-stream"
        response = FileResponse(file_handle, content_type=content_type)
        response["Content-Disposition"] = "attachment"
        response["X-Content-Type-Options"] = "nosniff"
        response["Cache-Control"] = "private, no-store"
        return response
