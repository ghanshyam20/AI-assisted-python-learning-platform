"""Submit and assess lesson-based Python exercises."""

from django.db import transaction
from django.db.models import F
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .assessment_grader import AssessmentConfigurationError, grade_lesson_code
from .judge0_client import Judge0Error
from .lesson_feedback import submission_feedback
from .models import (
    Exercise,
    ExerciseAttempt,
    Lesson,
    LessonExerciseProgress,
    StudentProgress,
    LessonPracticeState,
)


class LessonSubmissionSerializer(serializers.Serializer):
    code = serializers.CharField(
        allow_blank=False,
        trim_whitespace=False,
        max_length=20000,
    )


class LessonExerciseCheckView(APIView):
    """Check the active exercise without recording an attempt or awarding XP."""

    permission_classes = [IsAuthenticated]

    def post(self, request, slug, slot):
        serializer = LessonSubmissionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        if not 1 <= slot <= 6:
            return Response(
                {"detail": "Invalid exercise slot."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        lesson = get_object_or_404(
            Lesson,
            slug=slug,
            published=True,
            chapter__published=True,
        )

        progress = get_object_or_404(
            LessonExerciseProgress,
            student=request.user,
            lesson=lesson,
            slot=slot,
        )

        if progress.completed_at is not None:
            return Response(
                {"detail": "This exercise is already completed."},
                status=status.HTTP_409_CONFLICT,
            )

        exercise = get_object_or_404(
            Exercise,
            student=request.user,
            lesson=lesson,
            lesson_slot=slot,
            variant_number=progress.active_variant,
            round_number=progress.round_number,
        )

        try:
            passed = grade_lesson_code(
                serializer.validated_data["code"],
                exercise.test_cases,
            )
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

        # The exercise may change while external code execution is running.
        progress.refresh_from_db()

        if (
            progress.completed_at is not None
            or progress.active_variant != exercise.variant_number
            or progress.round_number != exercise.round_number
        ):
            return Response(
                {"detail": "The active exercise changed. Check again."},
                status=status.HTTP_409_CONFLICT,
            )

        return Response({
            "passed": passed,
            "message": (
                "Your answer passed the exercise checks. You can submit it."
                if passed else
                "Your code did not pass the exercise checks. Review the instructions and try again."
            ),
        })


class LessonExerciseSubmitView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, slug, slot):
        serializer = LessonSubmissionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        if not 1 <= slot <= 6:
            return Response(
                {"detail": "Invalid exercise slot."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        lesson = get_object_or_404(
            Lesson,
            slug=slug,
            published=True,
            chapter__published=True,
        )
        code = serializer.validated_data["code"]

        # Read the active question before running untrusted code.
        progress = get_object_or_404(
            LessonExerciseProgress,
            student=request.user,
            lesson=lesson,
            slot=slot,
        )

        if progress.completed_at is not None:
            return Response(
                {"detail": "This exercise is already completed."},
                status=status.HTTP_409_CONFLICT,
            )

        exercise = get_object_or_404(
            Exercise,
            student=request.user,
            lesson=lesson,
            lesson_slot=slot,
            variant_number=progress.active_variant,
            round_number=progress.round_number,
        )

        # Assess every configured case outside the database transaction.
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

        # AI coaching is advisory and runs outside the database transaction.
        coaching_feedback = submission_feedback(
            title=exercise.title, instructions=exercise.instructions,
            code=code, passed=passed,
        )

        # Recheck mutable state under a short transaction.
        with transaction.atomic():
            progress = get_object_or_404(
                LessonExerciseProgress.objects.select_for_update(),
                student=request.user,
                lesson=lesson,
                slot=slot,
            )

            if progress.completed_at is not None:
                return Response(
                    {"detail": "This exercise is already completed."},
                    status=status.HTTP_409_CONFLICT,
                )

            if progress.active_variant != exercise.variant_number:
                return Response(
                    {"detail": "The active question changed. Submit again."},
                    status=status.HTTP_409_CONFLICT,
                )

            # Hint usage is read again so newly revealed hints reduce XP.
            # Repeated rounds are for practice, not unlimited XP farming.
            points = max(0, 3 - progress.hint_level) if passed and progress.round_number == 1 else 0

            feedback = coaching_feedback
            ExerciseAttempt.objects.create(
                exercise=exercise,
                student=request.user,
                submitted_code=code,
                passed=passed,
                feedback=feedback,
                xp_awarded=points,
            )

            exercise.saved_code = code
            exercise.save(update_fields=["saved_code"])

            if passed:
                now = timezone.now()
                progress.completed_at = now
                progress.xp_awarded = points
                progress.save(update_fields=["completed_at", "xp_awarded"])

                exercise.completed_at = now
                exercise.save(update_fields=["completed_at"])

                student_progress, _ = StudentProgress.objects.get_or_create(
                    student=request.user,
                )
                StudentProgress.objects.filter(
                    pk=student_progress.pk,
                ).update(xp=F("xp") + points)

        return Response({
            "passed": passed,
            "feedback": feedback,
            "xp_awarded": points,
            "completed": passed,
            "next_slot_unlocked": passed and slot < 6,
        })


class LessonExerciseHistoryView(APIView):
    """Return saved lesson progress and the student's submission history."""

    permission_classes = [IsAuthenticated]

    def get(self, request, slug):
        lesson = get_object_or_404(
            Lesson,
            slug=slug,
            published=True,
            chapter__published=True,
        )

        # A slot is completed only after the server accepts an answer.
        progress = list(
            LessonExerciseProgress.objects.filter(
                student=request.user,
                lesson=lesson,
            ).order_by("slot")
        )

        completed_slots = {
            item.slot
            for item in progress
            if item.completed_at is not None
        }

        # Students cannot skip exercise slots by switching variants.
        current_slot = next(
            (
                slot for slot in range(1, 7)
                if slot not in completed_slots
            ),
            6,
        )

        all_completed = len(completed_slots) == 6

        # Return only this student's submissions for this lesson.
        attempts = (
            ExerciseAttempt.objects.filter(
                student=request.user,
                exercise__lesson=lesson,
            )
            .select_related("exercise")
            .order_by("-created_at", "-id")
        )

        student_progress = StudentProgress.objects.filter(
            student=request.user
        ).first()

        return Response({
            "current_slot": current_slot,
            "current_round": (LessonPracticeState.objects.filter(
                student=request.user, lesson=lesson
            ).values_list("current_round", flat=True).first() or 1),
            "all_completed": all_completed,
            "total_xp": (
                student_progress.xp if student_progress else 0
            ),
            "slots": [
                {
                    "slot": item.slot,
                    "active_variant": item.active_variant,
                    "hint_level": item.hint_level,
                    "completed": item.completed_at is not None,
                    "xp_awarded": item.xp_awarded,
                }
                for item in progress
            ],
            "attempts": [
                {
                    "id": attempt.id,
                    "slot": attempt.exercise.lesson_slot,
                    "round": attempt.exercise.round_number,
                    "variant_number": attempt.exercise.variant_number,
                    "question_title": attempt.exercise.title,
                    "instructions": attempt.exercise.instructions,
                    "submitted_code": attempt.submitted_code,
                    "passed": attempt.passed,
                    "feedback": attempt.feedback,
                    "xp_awarded": attempt.xp_awarded,
                    "submitted_at": attempt.created_at.isoformat(),
                }
                for attempt in attempts
            ],
        })
