import json

from django.http import HttpResponse
from django.core.serializers.json import DjangoJSONEncoder
from django.utils import timezone
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from learning.models import (
    AIUsage,
    Exercise,
    ExerciseAttempt,
    LessonExerciseProgress,
    LessonPracticeState,
    LessonQuizAttempt,
    LessonTutorMessage,
    StudentProgress,
)


class StudentDataExportView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user

        # Export only records owned by the signed-in student.
        exercises = Exercise.objects.filter(student=user)
        attempts = ExerciseAttempt.objects.filter(student=user)
        progress = StudentProgress.objects.filter(student=user)

        data = {
            "exported_at": timezone.now().isoformat(),
            "account": {
                "id": user.pk,
                "first_name": user.first_name,
                "last_name": user.last_name,
                "email": user.email,
                "date_joined": user.date_joined,
                "last_login": user.last_login,
            },
            "learning_progress": list(progress.values(
                "xp", "current_streak", "longest_streak",
                "last_active_date", "timezone"
            )),
            "saved_exercises": list(exercises.values(
                "id", "lesson_id", "topic", "difficulty", "title",
                "instructions", "starter_code", "saved_code",
                "hint_level", "hints", "completed_at", "created_at"
            )),
            "exercise_attempts": list(attempts.values(
                "id", "exercise_id", "submitted_code", "passed",
                "feedback", "xp_awarded", "created_at"
            )),
            "lesson_practice": list(
                LessonPracticeState.objects.filter(student=user).values(
                    "lesson_id", "current_round"
                )
            ),
            "lesson_exercise_progress": list(
                LessonExerciseProgress.objects.filter(student=user).values(
                    "lesson_id", "slot", "active_variant", "round_number",
                    "hint_level", "completed_at", "xp_awarded"
                )
            ),
            "quiz_attempts": list(
                LessonQuizAttempt.objects.filter(student=user).values(
                    "lesson_id", "questions", "answers", "score",
                    "completed_at", "created_at"
                )
            ),
            "ai_usage": list(
                AIUsage.objects.filter(student=user).values(
                    "status", "created_at"
                )
            ),
            "tutor_messages": list(
                LessonTutorMessage.objects.filter(student=user).values(
                    "lesson_id", "role", "content", "created_at"
                )
            ),
        }

        content = json.dumps(data, cls=DjangoJSONEncoder, indent=2)
        response = HttpResponse(content, content_type="application/json")
        response["Content-Disposition"] = (
            f'attachment; filename="pylearn-data-{user.pk}.json"'
        )
        response["Cache-Control"] = "no-store"
        response["X-Content-Type-Options"] = "nosniff"
        return response
