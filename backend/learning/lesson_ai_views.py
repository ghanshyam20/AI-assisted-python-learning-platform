from rest_framework import serializers, status
from django.core.cache import cache
from django.utils import timezone
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .ai_quota import AIQuotaExceeded, finish_ai_request, reserve_ai_request
from .lesson_ai import ACTIONS, LessonAIError, generate_lesson_assistance
from .models import Exercise, Lesson, LessonPage, LessonTutorMessage


class LessonAIRequestSerializer(serializers.Serializer):
    action = serializers.ChoiceField(choices=list(ACTIONS))
    page_id = serializers.IntegerField(min_value=1, required=False)
    exercise_id = serializers.IntegerField(min_value=1, required=False)
    question = serializers.CharField(max_length=2000, required=False, allow_blank=True)
    code = serializers.CharField(max_length=6000, required=False, allow_blank=True)
    refresh = serializers.BooleanField(required=False, default=False)

    def validate(self, data):
        if data["action"] == "tutor" and not data.get("question", "").strip():
            raise serializers.ValidationError({"question": "Enter a question."})
        if data["action"] in ("explain_code", "debug") and not data.get("code", "").strip():
            raise serializers.ValidationError({"code": "Enter Python code."})
        return data


class LessonAIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, slug):
        lesson = Lesson.objects.filter(slug=slug, published=True, chapter__published=True).first()
        if lesson is None:
            return Response({"detail": "Lesson not found."}, status=status.HTTP_404_NOT_FOUND)
        messages = LessonTutorMessage.objects.filter(student=request.user, lesson=lesson).order_by("-id")[:60]
        return Response({"messages": [
            {"id": item.id, "role": item.role, "content": item.content}
            for item in reversed(list(messages))
        ]})

    def post(self, request, slug):
        serializer = LessonAIRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        lesson = Lesson.objects.filter(slug=slug, published=True, chapter__published=True).first()
        if lesson is None:
            return Response({"detail": "Lesson not found."}, status=status.HTTP_404_NOT_FOUND)
        page = None
        if "page_id" in data:
            page = LessonPage.objects.filter(id=data["page_id"], lesson=lesson, published=True).first()
            if page is None:
                return Response({"detail": "Published page not found."}, status=status.HTTP_404_NOT_FOUND)
        elif data["action"] != "dashboard_tip" and "exercise_id" not in data and lesson.pages.filter(published=True).exists():
            return Response({"detail": "Select a published lesson page."}, status=status.HTTP_400_BAD_REQUEST)

        context = "\n".join([
            f"Chapter: {lesson.chapter.title}",
            f"Lesson: {lesson.title}",
            lesson.introduction or "",
            lesson.explanation or "",
            lesson.example_code or "",
        ])
        if page:
            blocks = page.blocks.order_by("position", "id")
            context += "\n" + "\n".join(f"{block.block_type}: {block.content}" for block in blocks)
        if "exercise_id" in data:
            # I only use the student's active question, not the hidden answer.
            exercise = Exercise.objects.filter(
                id=data["exercise_id"],
                student=request.user,
                lesson=lesson,
            ).first()
            if exercise is None:
                return Response(
                    {"detail": "Exercise not found."},
                    status=status.HTTP_404_NOT_FOUND,
                )

            context += (
                "\nCurrent coding exercise: " + exercise.title
                + "\nTask: " + exercise.instructions
                + "\nHelp with this exact exercise, not a generic Python topic."
                + "\nDo not reveal the full solution unless explicitly requested."
            )

        if data["action"] == "dashboard_tip":
            completed = min(100, max(0, int(data.get("question", "0")))) if data.get("question", "0").isdigit() else 0
            day = timezone.localdate().isoformat()
            cache_key = f"pylearn:dashboard-tip:{request.user.pk}:{lesson.pk}:{completed}:{day}"
            if not data["refresh"]:
                saved = cache.get(cache_key)
                if saved:
                    return Response({"action": "dashboard_tip", "answer": saved, "cached": True})
            context += f"\nStudent completed {completed} exercise slots in this lesson out of 6."
            previous = cache.get(cache_key)
            if previous:
                context += f"\nPrevious tip (choose a different idea): {previous[:220]}"

        history = []
        if data["action"] == "tutor":
            messages = LessonTutorMessage.objects.filter(
                student=request.user, lesson=lesson
            ).order_by("-id")[:12]
            history = [{"role": msg.role, "content": msg.content[:2500]} for msg in reversed(list(messages))]

        try:
            usage = reserve_ai_request(request.user)
        except AIQuotaExceeded as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_429_TOO_MANY_REQUESTS)
        try:
            answer = generate_lesson_assistance(
                action=data["action"], lesson_title=lesson.title,
                page_title=page.title if page else lesson.title,
                context=context, question=data.get("question", ""), code=data.get("code", ""),
                history=history,
            )
        except LessonAIError as exc:
            finish_ai_request(usage, succeeded=False)
            return Response({"detail": str(exc)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        except Exception:
            finish_ai_request(usage, succeeded=False)
            raise
        if data["action"] == "tutor":
            LessonTutorMessage.objects.bulk_create([
                LessonTutorMessage(student=request.user, lesson=lesson, role="user", content=data["question"].strip()),
                LessonTutorMessage(student=request.user, lesson=lesson, role="assistant", content=answer),
            ])
        finish_ai_request(usage, succeeded=True)
        if data["action"] == "dashboard_tip":
            tip = " ".join(answer.split())[:350]
            cache.set(cache_key, tip, timeout=60 * 60 * 24)
            return Response({"action": "dashboard_tip", "answer": tip, "cached": False})
        return Response({"action": data["action"], "answer": answer})
