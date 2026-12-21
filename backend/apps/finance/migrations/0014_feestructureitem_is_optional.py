from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("finance", "0013_lunchenrollment"),
    ]

    operations = [
        migrations.AddField(
            model_name="feestructureitem",
            name="is_optional",
            field=models.BooleanField(
                default=False,
                help_text="If true, this line is optional on this structure (parent can opt in).",
            ),
        ),
        migrations.AlterField(
            model_name="feestructure",
            name="available_optional_items",
            field=models.ManyToManyField(
                blank=True,
                help_text="Optional items that can be added to this structure during enrollment",
                related_name="available_in_structures",
                to="finance.feeitem",
            ),
        ),
    ]
