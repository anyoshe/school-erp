from django.db import migrations, models


def ensure_legacy_columns(apps, schema_editor):
    School = apps.get_model("school", "School")
    field_definitions = (
        (
            "assign_admission_number_on",
            models.CharField(
                max_length=10,
                choices=[
                    ("ENROLL", "On enroll (recommended)"),
                    ("ACCEPT", "When offer is accepted"),
                    ("SUBMIT", "When application is submitted"),
                ],
                default="ENROLL",
            ),
        ),
        (
            "receipt_prefix",
            models.CharField(max_length=20, blank=True, default=""),
        ),
    )
    with schema_editor.connection.cursor() as cursor:
        existing_columns = {
            column.name
            for column in schema_editor.connection.introspection.get_table_description(
                cursor, School._meta.db_table
            )
        }

    for name, field in field_definitions:
        if name not in existing_columns:
            field.set_attributes_from_name(name)
            field.model = School
            schema_editor.add_field(School, field)


class Migration(migrations.Migration):

    dependencies = [
        ("school", "0006_logo_max_length"),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.AddField(
                    model_name="school",
                    name="assign_admission_number_on",
                    field=models.CharField(
                        choices=[
                            ("ENROLL", "On enroll (recommended)"),
                            ("ACCEPT", "When offer is accepted"),
                            ("SUBMIT", "When application is submitted"),
                        ],
                        default="ENROLL",
                        max_length=10,
                    ),
                ),
                migrations.AddField(
                    model_name="school",
                    name="receipt_prefix",
                    field=models.CharField(
                        blank=True,
                        default="",
                        help_text="Prefix for payment receipts, e.g. RCP-SCH",
                        max_length=20,
                    ),
                ),
            ],
            database_operations=[
                migrations.RunPython(ensure_legacy_columns, migrations.RunPython.noop),
            ],
        ),
    ]
