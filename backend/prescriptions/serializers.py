from django.db import transaction
from django.urls import reverse
from django.utils import timezone
from rest_framework import serializers

from notifications.models import Notification
from notifications.services import notify_user
from orders.models import Customer

from .models import Prescription, PrescriptionItem

MAX_PRESCRIPTION_FILE_BYTES = 10 * 1024 * 1024


class PrescriptionItemSerializer(serializers.ModelSerializer):
    """Serializer for medications linked to a prescription."""

    medication_name = serializers.CharField(source="medication.name", read_only=True)
    medication_sku = serializers.CharField(source="medication.sku", read_only=True)

    class Meta:
        model = PrescriptionItem
        fields = (
            "id",
            "medication",
            "medication_name",
            "medication_sku",
            "prescribed_quantity",
            "dosage_instructions",
        )
        read_only_fields = ("id", "medication_name", "medication_sku")


class PrescriptionSerializer(serializers.ModelSerializer):
    """Serializer for uploading and viewing prescriptions."""

    patient_email = serializers.EmailField(source="patient.email", read_only=True)
    patient_name = serializers.CharField(source="patient.full_name", read_only=True)
    document = serializers.FileField(write_only=True, required=False)
    document_url = serializers.SerializerMethodField()
    reviewed_by_email = serializers.EmailField(
        source="reviewed_by.email", read_only=True, allow_null=True
    )
    items = PrescriptionItemSerializer(many=True, read_only=True)

    class Meta:
        model = Prescription
        fields = (
            "id",
            "pharmacy",
            "patient",
            "patient_name",
            "patient_email",
            "submitted_by",
            "document",
            "document_url",
            "doctor_name",
            "clinic_name",
            "notes",
            "status",
            "reviewed_by",
            "reviewed_by_email",
            "reviewed_at",
            "review_notes",
            "valid_until",
            "items",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "pharmacy",
            "patient_name",
            "patient_email",
            "submitted_by",
            "status",
            "reviewed_by",
            "reviewed_by_email",
            "reviewed_at",
            "review_notes",
            "valid_until",
            "items",
            "created_at",
            "updated_at",
        )

    patient = serializers.PrimaryKeyRelatedField(queryset=Customer.objects.all())

    def validate_patient(self, value):
        request = self.context.get("request")
        if request and value.pharmacy_id != request.pharmacy.id:
            raise serializers.ValidationError(
                "Customer does not belong to the active pharmacy workspace."
            )
        return value

    def validate(self, attrs):
        if self.instance is None and not attrs.get("document"):
            raise serializers.ValidationError({"document": "A prescription file is required."})
        return attrs

    def get_document_url(self, obj):
        if not obj.document:
            return None
        path = reverse("prescriptions:prescription-document", kwargs={"pk": obj.pk})
        request = self.context.get("request")
        return request.build_absolute_uri(path) if request else path

    def validate_document(self, value):
        from pathlib import Path

        if value.size > MAX_PRESCRIPTION_FILE_BYTES:
            raise serializers.ValidationError(
                "Prescription file size must not exceed 10 MB."
            )
        if Path(value.name).suffix.lower().lstrip(".") not in {"jpg", "jpeg", "png", "webp", "pdf"}:
            raise serializers.ValidationError("Upload a JPG, PNG, WEBP, or PDF file.")
        return value


class PrescriptionReviewSerializer(serializers.Serializer):
    """Serializer for pharmacist approval or rejection of a prescription."""

    status = serializers.ChoiceField(
        choices=[
            (Prescription.Status.APPROVED, "Approved"),
            (Prescription.Status.REJECTED, "Rejected"),
        ]
    )
    review_notes = serializers.CharField(required=False, allow_blank=True, default="")
    valid_until = serializers.DateField(required=False, allow_null=True)
    items = PrescriptionItemSerializer(many=True, required=False)

    def validate(self, attrs):
        review_status = attrs["status"]
        review_notes = attrs.get("review_notes", "").strip()
        valid_until = attrs.get("valid_until")
        items = attrs.get("items")

        if review_status == Prescription.Status.REJECTED and not review_notes:
            raise serializers.ValidationError(
                {"review_notes": "A rejection reason is required when rejecting."}
            )

        if valid_until and valid_until < timezone.localdate():
            raise serializers.ValidationError(
                {"valid_until": "valid_until cannot be in the past."}
            )

        if items is not None:
            med_ids = [item["medication"].id for item in items]
            if len(med_ids) != len(set(med_ids)):
                raise serializers.ValidationError(
                    {"items": "Duplicate medications are not allowed in items."}
                )
            request = self.context.get("request")
            pharmacy = getattr(request, "pharmacy", None)
            if pharmacy and any(item["medication"].pharmacy_id != pharmacy.id for item in items):
                raise serializers.ValidationError(
                    {"items": "Every prescribed medication must belong to this pharmacy."}
                )

        return attrs

    @transaction.atomic
    def apply_review(self, prescription: Prescription, reviewer) -> Prescription:
        prescription.status = self.validated_data["status"]
        prescription.review_notes = self.validated_data.get("review_notes", "")
        prescription.valid_until = self.validated_data.get("valid_until")
        prescription.reviewed_by = reviewer
        prescription.reviewed_at = timezone.now()
        prescription.save(
            update_fields=[
                "status",
                "review_notes",
                "valid_until",
                "reviewed_by",
                "reviewed_at",
                "updated_at",
            ]
        )

        items_data = self.validated_data.get("items")
        if items_data is not None:
            prescription.items.all().delete()
            PrescriptionItem.objects.bulk_create(
                [
                    PrescriptionItem(
                        prescription=prescription,
                        medication=item["medication"],
                        prescribed_quantity=item["prescribed_quantity"],
                        dosage_instructions=item.get("dosage_instructions", ""),
                    )
                    for item in items_data
                ]
            )

        if prescription.pharmacy.owner:
            notify_user(
                recipient=prescription.pharmacy.owner,
                notification_type=Notification.Type.PRESCRIPTION,
                title=f"Prescription {prescription.status.title()}",
                message=f"Prescription #{prescription.pk} for {prescription.patient.full_name} was {prescription.status.lower()}.",
                metadata={"prescription_id": prescription.pk, "status": prescription.status},
            )

        return prescription
