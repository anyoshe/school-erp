from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("students", "0003_filefield_max_length"),
    ]

    operations = [
        migrations.AddConstraint(
            model_name="student",
            constraint=models.UniqueConstraint(
                condition=~models.Q(learner_id=""),
                fields=("school", "learner_id"),
                name="uniq_student_school_learner_id_nonempty",
            ),
        ),
        migrations.AddConstraint(
            model_name="student",
            constraint=models.UniqueConstraint(
                condition=~models.Q(birth_certificate_number=""),
                fields=("school", "birth_certificate_number"),
                name="uniq_student_school_birth_cert_nonempty",
            ),
        ),
    ]
