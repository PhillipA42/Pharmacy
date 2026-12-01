from django.db import migrations, models
import django.db.models.deletion


def assign_delivery_pharmacy(apps, schema_editor):
    Delivery = apps.get_model("deliveries", "Delivery")
    db = schema_editor.connection.alias
    for delivery in Delivery.objects.using(db).select_related("order").iterator():
        delivery.pharmacy_id = delivery.order.pharmacy_id
        delivery.save(using=db, update_fields=["pharmacy"])


class Migration(migrations.Migration):
    dependencies = [
        ("deliveries", "0001_initial"),
        ("orders", "0002_workspace_sales"),
        ("pharmacies", "0002_delivery_driver_role"),
    ]

    operations = [
        migrations.AddField(
            model_name="delivery",
            name="pharmacy",
            field=models.ForeignKey(null=True, on_delete=django.db.models.deletion.CASCADE, related_name="deliveries", to="pharmacies.pharmacy"),
        ),
        migrations.RunPython(assign_delivery_pharmacy, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="delivery",
            name="pharmacy",
            field=models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="deliveries", to="pharmacies.pharmacy"),
        ),
        migrations.AddIndex(model_name="delivery", index=models.Index(fields=["pharmacy", "status", "created_at"], name="deliveries__pharmac_c58fe4_idx")),
    ]
