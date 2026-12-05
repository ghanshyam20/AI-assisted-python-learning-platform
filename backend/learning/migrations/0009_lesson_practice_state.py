from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion

class Migration(migrations.Migration):
    dependencies = [
        ("learning", "0008_exercise_rounds"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]
    operations = [
        migrations.CreateModel(
            name="LessonPracticeState",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("current_round", models.PositiveIntegerField(default=1)),
                ("lesson", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to="learning.lesson")),
                ("student", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to=settings.AUTH_USER_MODEL)),
            ],
            options={"constraints": [models.UniqueConstraint(fields=("student", "lesson"), name="unique_student_lesson_practice_state")]},
        ),
    ]
