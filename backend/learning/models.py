from django.conf import settings
from django.db import models


class Chapter(models.Model):
    title = models.CharField(max_length=160)
    description = models.TextField(blank=True)
    position = models.PositiveIntegerField(default=1)
    published = models.BooleanField(default=False)

    class Meta:
        ordering = ["position", "id"]

    def __str__(self):
        return self.title


class Lesson(models.Model):
    chapter = models.ForeignKey(
        Chapter, on_delete=models.CASCADE, related_name="lessons"
    )
    title = models.CharField(max_length=160)
    slug = models.SlugField(unique=True)
    introduction = models.TextField()
    objectives = models.JSONField(default=list)
    explanation = models.TextField()
    example_code = models.TextField()
    example_explanation = models.TextField(blank=True)
    starter_code = models.TextField(blank=True)
    tip_title = models.CharField(max_length=160, blank=True)
    tip = models.TextField(blank=True)
    tip_example = models.TextField(blank=True)
    position = models.PositiveIntegerField(default=1)
    published = models.BooleanField(default=False)

    class Meta:
        ordering = ["position", "id"]

    def __str__(self):
        return self.title


class Exercise(models.Model):
    DIFFICULTIES = [
        ("beginner", "Beginner"),
        ("intermediate", "Intermediate"),
        ("advanced", "Advanced"),
    ]

    student = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE
    )
    lesson = models.ForeignKey(
        Lesson, null=True, blank=True, on_delete=models.SET_NULL
    )
    topic = models.CharField(max_length=100)
    difficulty = models.CharField(
        max_length=20, choices=DIFFICULTIES
    )
    title = models.CharField(max_length=200)
    instructions = models.TextField()
    starter_code = models.TextField(blank=True)
    test_cases = models.JSONField(default=list)
    reference_solution = models.TextField(blank=True)
    hint_level = models.PositiveSmallIntegerField(default=0)
    hints = models.JSONField(default=list)

    # Lesson assessments use six slots, each with three question variants.
    # Independent Coding Practice exercises leave these fields empty.
    lesson_slot = models.PositiveSmallIntegerField(null=True, blank=True)
    round_number = models.PositiveIntegerField(default=1)
    variant_number = models.PositiveSmallIntegerField(null=True, blank=True)

    # Keep unfinished work available when the student returns to the lesson.
    saved_code = models.TextField(blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            # A student gets one stored question per variant in each lesson slot.
            # Practice exercises have no slot, so they are not restricted here.
            models.UniqueConstraint(
                fields=["student", "lesson", "lesson_slot", "variant_number", "round_number"],
                condition=models.Q(
                    lesson__isnull=False,
                    lesson_slot__isnull=False,
                    variant_number__isnull=False,
                ),
                name="unique_lesson_exercise_variant",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(lesson_slot__isnull=True)
                    | models.Q(lesson_slot__gte=1, lesson_slot__lte=6)
                ),
                name="valid_lesson_exercise_slot",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(variant_number__isnull=True)
                    | models.Q(variant_number__gte=1, variant_number__lte=3)
                ),
                name="valid_lesson_exercise_variant",
            ),
        ]

    def __str__(self):
        return self.title


class LessonPracticeState(models.Model):
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    lesson = models.ForeignKey(Lesson, on_delete=models.CASCADE)
    current_round = models.PositiveIntegerField(default=1)

    class Meta:
        constraints = [models.UniqueConstraint(
            fields=["student", "lesson"], name="unique_student_lesson_practice_state"
        )]


class LessonExerciseProgress(models.Model):
    """Tracks one student's progress through a lesson exercise slot."""

    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
    )
    lesson = models.ForeignKey(
        Lesson,
        on_delete=models.CASCADE,
    )
    slot = models.PositiveSmallIntegerField()
    active_variant = models.PositiveSmallIntegerField(default=1)
    round_number = models.PositiveIntegerField(default=1)
    hint_level = models.PositiveSmallIntegerField(default=0)
    completed_at = models.DateTimeField(null=True, blank=True)
    xp_awarded = models.PositiveSmallIntegerField(default=0)

    class Meta:
        constraints = [
            # Completion and hint penalties belong to the slot, not a variant.
            models.UniqueConstraint(
                fields=["student", "lesson", "slot"],
                name="unique_student_lesson_slot_progress",
            ),
            models.CheckConstraint(
                condition=models.Q(slot__gte=1, slot__lte=6),
                name="valid_progress_slot",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    active_variant__gte=1,
                    active_variant__lte=3,
                ),
                name="valid_progress_active_variant",
            ),
            models.CheckConstraint(
                condition=models.Q(hint_level__lte=3),
                name="valid_progress_hint_level",
            ),
            models.CheckConstraint(
                condition=models.Q(xp_awarded__lte=3),
                name="valid_progress_xp",
            ),
        ]

    def __str__(self):
        return f"{self.student} - {self.lesson} - slot {self.slot}"


class ExerciseAttempt(models.Model):
    exercise = models.ForeignKey(
        Exercise, on_delete=models.CASCADE, related_name="attempts"
    )
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE
    )
    submitted_code = models.TextField()
    passed = models.BooleanField(default=False)
    feedback = models.TextField(blank=True)
    xp_awarded = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)


class StudentProgress(models.Model):
    student = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="learning_progress",
    )
    xp = models.PositiveIntegerField(default=0)
    current_streak = models.PositiveIntegerField(default=0)
    longest_streak = models.PositiveIntegerField(default=0)
    last_active_date = models.DateField(null=True, blank=True)
    timezone = models.CharField(
        max_length=64, default="Europe/Helsinki"
    )

    def __str__(self):
        return f"{self.student} - {self.xp} XP"


class AIUsage(models.Model):
    STATUSES = [
        ("reserved", "Reserved"),
        ("completed", "Completed"),
        ("failed", "Failed"),
    ]

    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="ai_usage",
    )
    status = models.CharField(
        max_length=12,
        choices=STATUSES,
        default="reserved",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class LessonPage(models.Model):
    lesson = models.ForeignKey(
        Lesson,
        on_delete=models.CASCADE,
        related_name="pages",
    )
    title = models.CharField(max_length=160)
    position = models.PositiveIntegerField(default=1)
    published = models.BooleanField(default=False)

    class Meta:
        ordering = ["position", "id"]

    def __str__(self):
        return f"{self.lesson.title} - {self.title}"


class PageBlock(models.Model):
    BLOCK_TYPES = [
        ("heading", "Heading"),
        ("paragraph", "Paragraph"),
        ("bullets", "Bullet list"),
        ("numbered", "Numbered list"),
        ("code", "Python code"),
        ("output", "Example output"),
        ("tip", "Learning tip"),
        ("note", "Important note"),
    ]

    page = models.ForeignKey(
        LessonPage,
        on_delete=models.CASCADE,
        related_name="blocks",
    )
    block_type = models.CharField(
        max_length=20,
        choices=BLOCK_TYPES,
    )
    content = models.TextField()
    position = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ["position", "id"]

    def __str__(self):
        return f"{self.get_block_type_display()} - {self.page.title}"


class LessonTutorMessage(models.Model):
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    lesson = models.ForeignKey(Lesson, on_delete=models.CASCADE)
    role = models.CharField(max_length=10, choices=[("user", "Student"), ("assistant", "Tutor")])
    content = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]
        indexes = [models.Index(fields=["student", "lesson", "id"], name="tutor_student_lesson_idx")]


class LessonQuizAttempt(models.Model):
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
    )
    lesson = models.ForeignKey(
        Lesson,
        on_delete=models.CASCADE,
        related_name="quiz_attempts",
    )
    questions = models.JSONField(default=list)
    answers = models.JSONField(default=dict)
    score = models.PositiveSmallIntegerField(default=0)
    completed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(
                fields=["student", "lesson", "-created_at"],
                name="quiz_student_lesson_idx",
            ),
        ]

    def __str__(self):
        return f"{self.student_id} - {self.lesson.title} - {self.score}/10"
