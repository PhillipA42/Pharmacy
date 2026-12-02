from django.core.validators import RegexValidator
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("pharmacies", "0003_pharmacy_storefront_accent_color_and_more"),
    ]

    operations = [
        migrations.AddField(
            model_name="pharmacy",
            name="custom_domain",
            field=models.CharField(
                blank=True,
                max_length=253,
                null=True,
                unique=True,
                validators=[
                    RegexValidator(
                        r"^(?=.{1,253}$)(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)(?:\.(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?))*$",
                        "Enter a valid domain name without a scheme or path.",
                    )
                ],
            ),
        ),
    ]
