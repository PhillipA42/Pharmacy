from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


def migrate_legacy_payments(apps, schema_editor):
    Payment = apps.get_model("payments", "Payment")
    db = schema_editor.connection.alias
    for payment in Payment.objects.using(db).select_related("order").iterator():
        payment.pharmacy_id = payment.order.pharmacy_id
        payment.customer_id = payment.order.customer_id
        payment.recorded_by_id = payment.order.served_by_id
        payment.save(
            using=db,
            update_fields=["pharmacy", "customer", "recorded_by"],
        )


class Migration(migrations.Migration):
    dependencies = [
        ("orders", "0002_workspace_sales"),
        ("payments", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.RemoveIndex(model_name="payment", name="payments_pa_custome_25a299_idx"),
        migrations.RenameField(model_name="payment", old_name="customer", new_name="legacy_customer"),
        migrations.AddField(
            model_name="payment",
            name="pharmacy",
            field=models.ForeignKey(null=True, on_delete=django.db.models.deletion.CASCADE, related_name="payments", to="pharmacies.pharmacy"),
        ),
        migrations.AddField(
            model_name="payment",
            name="recorded_by",
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="recorded_payments", to=settings.AUTH_USER_MODEL),
        ),
        migrations.AddField(
            model_name="payment",
            name="customer",
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="payments", to="orders.customer"),
        ),
        migrations.AlterField(model_name="payment", name="method", field=models.CharField(choices=[("CASH", "Cash"), ("MPESA", "M-Pesa"), ("CARD", "Card"), ("CASH_ON_DELIVERY", "Cash on Delivery")], default="CASH", max_length=24)),
        migrations.RunPython(migrate_legacy_payments, migrations.RunPython.noop),
        migrations.RemoveField(model_name="payment", name="legacy_customer"),
        migrations.AlterField(
            model_name="payment",
            name="pharmacy",
            field=models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="payments", to="pharmacies.pharmacy"),
        ),
        migrations.AddIndex(model_name="payment", index=models.Index(fields=["pharmacy", "status", "created_at"], name="payments_pa_pharmac_775f22_idx")),
        migrations.AddIndex(model_name="payment", index=models.Index(fields=["customer", "status"], name="payments_pa_custome_25a299_idx")),
    ]
