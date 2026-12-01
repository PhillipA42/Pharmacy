from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("pharmacies", "0001_initial")]

    operations = [
        migrations.AlterField(
            model_name="pharmacystaff",
            name="role",
            field=models.CharField(
                choices=[
                    ("OWNER", "Pharmacy Owner"),
                    ("PHARMACIST", "Pharmacist"),
                    ("CASHIER", "Cashier"),
                    ("INVENTORY_MANAGER", "Inventory Manager"),
                    ("ASSISTANT", "Pharmacy Assistant"),
                    ("DELIVERY_DRIVER", "Delivery Driver"),
                ],
                default="ASSISTANT",
                max_length=24,
            ),
        )
    ]
