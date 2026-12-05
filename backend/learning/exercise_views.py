from django.db.models import F
from django.shortcuts import get_object_or_404
from django.utils import timezone
from .assessment_grader import AssessmentConfigurationError, grade_lesson_code
from .judge0_client import Judge0Error
from .lesson_feedback import submission_feedback
from .models import ExerciseAttempt, StudentProgress

from django.db import transaction
from rest_framework import serializers, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .ai_quota import (
    AIQuotaExceeded,
    finish_ai_request,
    reserve_ai_request,
)
from .exercise_generator import (
    ExerciseGenerationError,
    generate_exercise,
)
from .models import Exercise, Lesson


class GenerateExerciseSerializer(serializers.Serializer):
    topic = serializers.ChoiceField(
        choices=[
            "introduction",
            "variables",
            "operators",
            "conditions",
            "loops",
            "data_structures",
            "functions",
            "errors_and_files",
        ]
    )
    difficulty = serializers.ChoiceField(
        choices=["beginner", "intermediate", "advanced"]
    )
    lesson_slug = serializers.SlugField(required=False)


class GenerateExerciseView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = GenerateExerciseSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        topic = serializer.validated_data["topic"]
        difficulty = serializer.validated_data["difficulty"]
        lesson_slug = serializer.validated_data.get("lesson_slug")

        lesson = None

        if lesson_slug:
            lesson = Lesson.objects.filter(
                slug=lesson_slug,
                published=True,
                chapter__published=True,
            ).first()

            if lesson is None:
                return Response(
                    {"detail": "Lesson not found."},
                    status=status.HTTP_404_NOT_FOUND,
                )

            topic = lesson.title

        try:
            usage = reserve_ai_request(request.user)
        except AIQuotaExceeded as error:
            return Response(
                {"detail": str(error)},
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )

        try:
            content = generate_exercise(topic, difficulty)

            with transaction.atomic():
                exercise = Exercise.objects.create(
                    student=request.user,
                    lesson=lesson,
                    topic=topic,
                    difficulty=difficulty,
                    title=content["title"][:200],
                    instructions=content["instructions"],
                    starter_code=content["starter_code"],
                    reference_solution=content["reference_solution"],
                    test_cases=content["test_cases"],
                    hints=content["hints"],
                )
                finish_ai_request(usage, succeeded=True)

        except ExerciseGenerationError:
            finish_ai_request(usage, succeeded=False)
            return Response(
                {"detail": "Could not generate an exercise. Try again."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        except Exception:
            finish_ai_request(usage, succeeded=False)
            raise

        return Response(
            {
                "id": exercise.id,
                "title": exercise.title,
                "instructions": exercise.instructions,
                "starter_code": exercise.starter_code,
                "topic": exercise.topic,
                "difficulty": exercise.difficulty,
            },
            status=status.HTTP_201_CREATED,
        )


class ExerciseHintView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, exercise_id):
        exercise = Exercise.objects.filter(
            id=exercise_id,
            student=request.user,
        ).first()

        if exercise is None:
            return Response(
                {"detail": "Exercise not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        with transaction.atomic():
            exercise = Exercise.objects.select_for_update().get(
                id=exercise.id,
                student=request.user,
            )

            if exercise.hint_level >= 3:
                return Response(
                    {
                        "hint_level": exercise.hint_level,
                        "hint": "All hints have been revealed.",
                    }
                )

            next_level = exercise.hint_level + 1

            if next_level > len(exercise.hints):
                return Response(
                    {"detail": "No more hints available."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            exercise.hint_level = next_level
            exercise.save(update_fields=["hint_level"])

        return Response(
            {
                "hint_level": next_level,
                "hint": (
                    exercise.reference_solution
                    if next_level == 3
                    else exercise.hints[next_level - 1]
                ),
            }
        )


class FreePracticeSubmissionSerializer(serializers.Serializer):
    code = serializers.CharField(
        allow_blank=False,
        trim_whitespace=False,
        max_length=20000,
    )


class FreePracticeSubmitView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, exercise_id):
        serializer = FreePracticeSubmissionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        code = serializer.validated_data["code"]

        exercise = get_object_or_404(
            Exercise,
            id=exercise_id,
            student=request.user,
            lesson__isnull=True,
        )

        if exercise.completed_at is not None:
            return Response(
                {"detail": "This exercise is already completed."},
                status=status.HTTP_409_CONFLICT,
            )

        try:
            passed = grade_lesson_code(code, exercise.test_cases)
        except AssessmentConfigurationError:
            return Response(
                {"detail": "Exercise tests are unavailable."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        except Judge0Error:
            return Response(
                {"detail": "Code execution is temporarily unavailable."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        feedback = submission_feedback(
            title=exercise.title,
            instructions=exercise.instructions,
            code=code,
            passed=passed,
        )

        with transaction.atomic():
            exercise = get_object_or_404(
                Exercise.objects.select_for_update(),
                id=exercise_id,
                student=request.user,
                lesson__isnull=True,
            )

            if exercise.completed_at is not None:
                return Response(
                    {"detail": "This exercise is already completed."},
                    status=status.HTTP_409_CONFLICT,
                )

            points = max(0, 3 - exercise.hint_level) if passed else 0

            ExerciseAttempt.objects.create(
                exercise=exercise,
                student=request.user,
                submitted_code=code,
                passed=passed,
                feedback=feedback,
                xp_awarded=points,
            )

            exercise.saved_code = code
            if passed:
                exercise.completed_at = timezone.now()
                exercise.save(update_fields=["saved_code", "completed_at"])

                progress, _ = StudentProgress.objects.get_or_create(
                    student=request.user,
                )
                StudentProgress.objects.filter(
                    pk=progress.pk,
                ).update(xp=F("xp") + points)
            else:
                exercise.save(update_fields=["saved_code"])

        return Response({
            "passed": passed,
            "completed": passed,
            "feedback": feedback,
            "xp_awarded": points,
        })


class FreePracticeHistoryView(APIView):
    """Show saved independent coding exercises and submissions."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        exercises = (
            Exercise.objects.filter(
                student=request.user,
                lesson__isnull=True,
                lesson_slot__isnull=True,
            )
            .prefetch_related("attempts")
            .order_by("-created_at", "-id")
        )

        records = []

        for exercise in exercises:
            attempts = sorted(
                exercise.attempts.all(),
                key=lambda item: (item.created_at, item.id),
                reverse=True,
            )

            records.append({
                "id": exercise.id,
                "title": exercise.title,
                "instructions": exercise.instructions,
                "topic": exercise.topic,
                "difficulty": exercise.difficulty,
                "hint_level": exercise.hint_level,
                "completed": exercise.completed_at is not None,
                "created_at": exercise.created_at.isoformat(),
                "xp_awarded": sum(
                    attempt.xp_awarded for attempt in attempts
                ),
                "attempts": [
                    {
                        "id": attempt.id,
                        "submitted_code": attempt.submitted_code,
                        "passed": attempt.passed,
                        "feedback": attempt.feedback,
                        "xp_awarded": attempt.xp_awarded,
                        "submitted_at": attempt.created_at.isoformat(),
                    }
                    for attempt in attempts
                ],
            })

        return Response({
            "total_exercises": len(records),
            "completed_exercises": sum(
                1 for record in records if record["completed"]
            ),
            "total_attempts": sum(
                len(record["attempts"]) for record in records
            ),
            "practice_xp": sum(
                record["xp_awarded"] for record in records
            ),
            "exercises": records,
        })
