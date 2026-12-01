from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


def migrate_legacy_prescriptions(apps, schema_editor):
    Prescription = apps.get_model("prescriptions", "Prescription")
    PrescriptionItem = apps.get_model("prescriptions", "PrescriptionItem")
    Customer = apps.get_model("orders", "Customer")
    Pharmacy = apps.get_model("pharmacies", "Pharmacy")
    db = schema_editor.connection.alias

    for prescription in Prescription.objects.using(db).select_related("legacy_patient").iterator():
        pharmacy_ids = set(
            PrescriptionItem.objects.using(db)
            .filter(prescription_id=prescription.pk)
            .values_list("medication__pharmacy_id", flat=True)
        )
        if len(pharmacy_ids) > 1:
            raise RuntimeError(
                f"Prescription {prescription.pk} contains medications from multiple "
                "pharmacies; resolve it before applying the prescription migration."
            )
        if pharmacy_ids:
            pharmacy_id = pharmacy_ids.pop()
        else:
            pharmacy_ids = list(Pharmacy.objects.using(db).values_list("pk", flat=True)[:2])
            if len(pharmacy_ids) != 1:
                raise RuntimeError(
                    f"Prescription {prescription.pk} has no medication items and its "
                    "pharmacy cannot be inferred. Assign it to a pharmacy before migrating."
                )
            pharmacy_id = pharmacy_ids[0]

        legacy_patient = prescription.legacy_patient
        customer = Customer.objects.using(db).filter(
            pharmacy_id=pharmacy_id,
            email=legacy_patient.email,
        ).first()
        if customer is None:
            customer = Customer.objects.using(db).create(
                pharmacy_id=pharmacy_id,
                full_name=legacy_patient.get_full_name().strip() or legacy_patient.email,
                phone_number=legacy_patient.phone_number,
                email=legacy_patient.email,
                is_active=True,
            )

        prescription.pharmacy_id = pharmacy_id
        prescription.patient_id = customer.pk
        prescription.submitted_by_id = legacy_patient.pk
        prescription.save(
            using=db,
            update_fields=["pharmacy", "patient", "submitted_by"],
        )


class Migration(migrations.Migration):
    dependencies = [
        ("orders", "0002_workspace_sales"),
        ("pharmacies", "0002_delivery_driver_role"),
        ("prescriptions", "0001_initial"),
    ]

    operations = [
        migrations.RemoveIndex(model_name="prescription", name="prescriptio_patient_283c70_idx"),
        migrations.RenameField(model_name="prescription", old_name="patient", new_name="legacy_patient"),
        migrations.AddField(
            model_name="prescription",
            name="pharmacy",
            field=models.ForeignKey(null=True, on_delete=django.db.models.deletion.CASCADE, related_name="prescriptions", to="pharmacies.pharmacy"),
        ),
        migrations.AddField(
            model_name="prescription",
            name="submitted_by",
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="submitted_prescriptions", to=settings.AUTH_USER_MODEL),
        ),
        migrations.AddField(
            model_name="prescription",
            name="patient",
            field=models.ForeignKey(null=True, on_delete=django.db.models.deletion.PROTECT, related_name="prescriptions", to="orders.customer"),
        ),
        migrations.RunPython(migrate_legacy_prescriptions, migrations.RunPython.noop),
        migrations.RemoveField(model_name="prescription", name="legacy_patient"),
        migrations.AlterField(
            model_name="prescription",
            name="pharmacy",
            field=models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="prescriptions", to="pharmacies.pharmacy"),
        ),
        migrations.AlterField(
            model_name="prescription",
            name="patient",
            field=models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="prescriptions", to="orders.customer"),
        ),
        migrations.AddIndex(model_name="prescription", index=models.Index(fields=["pharmacy", "status", "created_at"], name="prescriptio_pharmac_fbdbfc_idx")),
        migrations.AddIndex(model_name="prescription", index=models.Index(fields=["patient", "status"], name="prescriptio_patient_283c70_idx")),
    ]
