# Generated migration for model updates

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("fund_api", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="memberfund",
            name="is_shared",
            field=models.BooleanField(
                default=False,
                help_text="Shared family fund that receives membership payments.",
            ),
        ),
        migrations.AlterField(
            model_name="membershippayment",
            name="month",
            field=models.DateField(help_text="First day of the membership month."),
        ),
        migrations.AddConstraint(
            model_name="membershippayment",
            constraint=models.UniqueConstraint(
                fields=("user", "month"),
                name="unique_membership_per_user_month",
            ),
        ),
        migrations.AddConstraint(
            model_name="memberfund",
            constraint=models.UniqueConstraint(
                condition=models.Q(("is_shared", True)),
                fields=("is_shared",),
                name="unique_shared_fund",
            ),
        ),
    ]
