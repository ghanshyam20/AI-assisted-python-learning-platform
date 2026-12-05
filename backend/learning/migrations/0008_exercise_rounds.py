from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("learning", "0007_lessontutormessage")]
    operations = [
        migrations.AddField(model_name="exercise", name="round_number", field=models.PositiveIntegerField(default=1)),
        migrations.AddField(model_name="lessonexerciseprogress", name="round_number", field=models.PositiveIntegerField(default=1)),
        migrations.RemoveConstraint(model_name="exercise", name="unique_lesson_exercise_variant"),
        migrations.AddConstraint(model_name="exercise", constraint=models.UniqueConstraint(
            fields=("student", "lesson", "lesson_slot", "variant_number", "round_number"),
            condition=models.Q(lesson__isnull=False, lesson_slot__isnull=False, variant_number__isnull=False),
            name="unique_lesson_exercise_variant",
        )),
    ]
