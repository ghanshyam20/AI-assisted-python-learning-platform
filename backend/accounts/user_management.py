from django.contrib.auth import get_user_model
from rest_framework import generics, serializers
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import BasePermission


class IsActiveStaff(BasePermission):
    """Authorize this sensitive endpoint on the server, not from the UI."""

    message = "Administrator access is required."

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user.is_authenticated and user.is_active and user.is_staff
        )


class ManagedUserSerializer(serializers.ModelSerializer):
    """Return only account details required by the read-only admin table."""

    class Meta:
        model = get_user_model()
        fields = (
            "id", "email", "first_name", "last_name", "is_active",
            "is_staff", "date_joined",
        )
        read_only_fields = fields


class ManagedUsersView(generics.ListAPIView):
    """List registered accounts for authenticated active staff members."""

    serializer_class = ManagedUserSerializer
    permission_classes = [IsActiveStaff]
    # The frontend expects a JSON array, not DRF's paginated envelope.
    pagination_class = None
    http_method_names = ["get", "head", "options"]

    def get_queryset(self):
        # A stable ordering keeps the table consistent after refresh.
        return get_user_model().objects.order_by("-date_joined", "-id")


class ManagedUserActivityView(generics.RetrieveAPIView):
    """Read-only learning activity for an individual user, visible to active staff."""

    serializer_class = ManagedUserSerializer
    permission_classes = [IsActiveStaff]
    http_method_names = ["get", "head", "options"]
    queryset = get_user_model().objects.all()

    def retrieve(self, request, *args, **kwargs):
        from django.db.models import Count, Q
        from rest_framework.response import Response
        from learning.models import (
            AIUsage,
            Exercise,
            ExerciseAttempt,
            LessonExerciseProgress,
            LessonQuizAttempt,
            LessonTutorMessage,
            StudentProgress,
        )

        user = self.get_object()
        progress = StudentProgress.objects.filter(student=user).first()

        exercises = Exercise.objects.filter(student=user)
        attempts = ExerciseAttempt.objects.filter(student=user)
        slots = LessonExerciseProgress.objects.filter(student=user)
        quizzes = LessonQuizAttempt.objects.filter(student=user)
        tutor_messages = LessonTutorMessage.objects.filter(student=user, role="user")

        recent_attempts = attempts.select_related("exercise", "exercise__lesson").order_by("-created_at")[:10]
        recent_quizzes = quizzes.select_related("lesson").order_by("-created_at")[:10]

        lesson_ids = set(
            exercises.exclude(lesson_id__isnull=True).values_list("lesson_id", flat=True)
        )
        lesson_ids.update(slots.values_list("lesson_id", flat=True))
        lesson_ids.update(quizzes.values_list("lesson_id", flat=True))
        lesson_ids.update(tutor_messages.values_list("lesson_id", flat=True))

        return Response({
            "user": self.get_serializer(user).data,
            "summary": {
                "xp": progress.xp if progress else 0,
                "current_streak": progress.current_streak if progress else 0,
                "longest_streak": progress.longest_streak if progress else 0,
                "last_active_date": progress.last_active_date if progress else None,
                "lessons_with_activity": len(lesson_ids),
                "generated_exercises": exercises.count(),
                "coding_attempts": attempts.count(),
                "passed_attempts": attempts.filter(passed=True).count(),
                "completed_lesson_slots": slots.filter(completed_at__isnull=False).count(),
                "quiz_attempts": quizzes.count(),
                "completed_quizzes": quizzes.filter(completed_at__isnull=False).count(),
                "ai_tutor_questions": tutor_messages.count(),
                "ai_generation_requests": AIUsage.objects.filter(student=user).count(),
            },
            "recent_attempts": [
                {
                    "exercise_title": attempt.exercise.title,
                    "lesson_title": (
                        attempt.exercise.lesson.title
                        if attempt.exercise.lesson_id else None
                    ),
                    "passed": attempt.passed,
                    "xp_awarded": attempt.xp_awarded,
                    "created_at": attempt.created_at,
                }
                for attempt in recent_attempts
            ],
            "recent_quizzes": [
                {
                    "lesson_title": quiz.lesson.title,
                    "score": quiz.score,
                    "completed": quiz.completed_at is not None,
                    "created_at": quiz.created_at,
                }
                for quiz in recent_quizzes
            ],
        })



class ManagedUserDeleteView(generics.DestroyAPIView):
    """Allow active staff to permanently delete non-staff accounts."""

    permission_classes = [IsActiveStaff]
    queryset = get_user_model().objects.all()
    http_method_names = ["delete", "options"]

    def perform_destroy(self, instance):
        if instance.pk == self.request.user.pk:
            raise PermissionDenied("You cannot delete your own account.")

        if instance.is_staff or instance.is_superuser:
            raise PermissionDenied("Staff accounts cannot be deleted here.")

        instance.delete()
