from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


def migrate_legacy_orders(apps, schema_editor):
    Order = apps.get_model("orders", "Order")
    Customer = apps.get_model("orders", "Customer")
    Pharmacy = apps.get_model("pharmacies", "Pharmacy")
    OrderItem = apps.get_model("orders", "OrderItem")
    db = schema_editor.connection.alias
    customer_map = {}

    for order in Order.objects.using(db).select_related("legacy_customer").iterator():
        pharmacy_ids = set(
            OrderItem.objects.using(db)
            .filter(order_id=order.pk)
            .values_list("medication__pharmacy_id", flat=True)
        )
        if len(pharmacy_ids) > 1:
            raise RuntimeError(
                f"Order {order.pk} contains medications from multiple pharmacies; "
                "resolve it before applying the sales migration."
            )
        if pharmacy_ids:
            pharmacy_id = pharmacy_ids.pop()
        else:
            pharmacy_ids = list(Pharmacy.objects.using(db).values_list("pk", flat=True)[:2])
            if len(pharmacy_ids) != 1:
                raise RuntimeError(
                    f"Order {order.pk} has no medication lines and its pharmacy cannot "
                    "be inferred. Assign it to a pharmacy before migrating."
                )
            pharmacy_id = pharmacy_ids[0]

        legacy_user = order.legacy_customer
        key = (pharmacy_id, legacy_user.pk)
        customer_id = customer_map.get(key)
        if customer_id is None:
            customer = Customer.objects.using(db).create(
                pharmacy_id=pharmacy_id,
                full_name=legacy_user.get_full_name().strip() or legacy_user.email,
                phone_number=legacy_user.phone_number or order.delivery_phone,
                email=legacy_user.email,
                address=order.delivery_address,
                is_active=True,
            )
            customer_id = customer.pk
            customer_map[key] = customer_id

        order.pharmacy_id = pharmacy_id
        order.customer_id = customer_id
        order.served_by_id = None
        order.save(using=db, update_fields=["pharmacy", "customer", "served_by"])


class Migration(migrations.Migration):
    dependencies = [
        ("catalog", "0002_remove_medication_catalog_med_require_c8696c_idx_and_more"),
        ("orders", "0001_initial"),
        ("pharmacies", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.RemoveIndex(model_name="order", name="orders_orde_custome_c9b64a_idx"),
        migrations.CreateModel(
            name="Customer",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("full_name", models.CharField(max_length=180)),
                ("phone_number", models.CharField(blank=True, max_length=20)),
                ("email", models.EmailField(blank=True, max_length=254)),
                ("address", models.CharField(blank=True, max_length=255)),
                ("date_of_birth", models.DateField(blank=True, null=True)),
                ("allergies", models.TextField(blank=True)),
                ("notes", models.TextField(blank=True)),
                ("is_active", models.BooleanField(default=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("pharmacy", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="customers", to="pharmacies.pharmacy")),
            ],
            options={"ordering": ["full_name"]},
        ),
        migrations.RenameField(model_name="order", old_name="customer", new_name="legacy_customer"),
        migrations.AddField(
            model_name="order",
            name="pharmacy",
            field=models.ForeignKey(null=True, on_delete=django.db.models.deletion.CASCADE, related_name="orders", to="pharmacies.pharmacy"),
        ),
        migrations.AddField(
            model_name="order",
            name="served_by",
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="served_orders", to=settings.AUTH_USER_MODEL),
        ),
        migrations.AddField(model_name="order", name="sale_type", field=models.CharField(choices=[("COUNTER", "Counter / Walk-in"), ("DELIVERY", "Delivery")], default="COUNTER", max_length=20)),
        migrations.AddField(
            model_name="order",
            name="customer",
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="orders", to="orders.customer"),
        ),
        migrations.AlterField(model_name="order", name="order_number", field=models.CharField(blank=True, max_length=32)),
        migrations.AlterField(model_name="order", name="delivery_address", field=models.CharField(blank=True, default="", max_length=255)),
        migrations.AlterField(model_name="order", name="status", field=models.CharField(choices=[("PENDING", "Pending"), ("CONFIRMED", "Confirmed"), ("PREPARING", "Preparing / Dispensing"), ("OUT_FOR_DELIVERY", "Out for Delivery"), ("DELIVERED", "Delivered"), ("COMPLETED", "Completed"), ("CANCELLED", "Cancelled")], default="PENDING", max_length=24)),
        migrations.RunPython(migrate_legacy_orders, migrations.RunPython.noop),
        migrations.RemoveField(model_name="order", name="legacy_customer"),
        migrations.AlterField(
            model_name="order",
            name="pharmacy",
            field=models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="orders", to="pharmacies.pharmacy"),
        ),
        migrations.AddIndex(model_name="order", index=models.Index(fields=["pharmacy", "status", "created_at"], name="orders_orde_pharmac_6eaccb_idx")),
        migrations.AddIndex(model_name="order", index=models.Index(fields=["customer", "status"], name="orders_orde_custome_c9b64a_idx")),
        migrations.AddIndex(model_name="customer", index=models.Index(fields=["pharmacy", "is_active"], name="orders_cust_pharmac_5d72db_idx")),
        migrations.AddIndex(model_name="customer", index=models.Index(fields=["pharmacy", "phone_number"], name="orders_cust_pharmac_dafde1_idx")),
        migrations.AddConstraint(model_name="order", constraint=models.UniqueConstraint(fields=("pharmacy", "order_number"), name="unique_order_number_per_pharmacy")),
    ]
