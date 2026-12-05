from django.db import transaction
from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .ai_quota import AIQuotaExceeded, finish_ai_request, reserve_ai_request
from .lesson_quiz_generator import QuizGenerationError, generate_lesson_quiz
from .models import Lesson, LessonQuizAttempt


def find_lesson(slug):
    return Lesson.objects.filter(
        slug=slug,
        published=True,
        chapter__published=True,
    ).first()


def quiz_context(lesson):
    content = [
        lesson.chapter.title,
        lesson.title,
        lesson.introduction,
        lesson.explanation,
        lesson.example_code,
    ]

    for page in lesson.pages.filter(published=True).order_by("position", "id"):
        content.append(page.title)
        for block in page.blocks.order_by("position", "id"):
            content.append(str(block.content))

    return "\n".join(str(value) for value in content if value)[:12000]


def quiz_response(attempt):
    answers = attempt.answers or {}
    questions = []

    for index, question in enumerate(attempt.questions):
        submitted = answers.get(str(index))
        item = {
            "number": index + 1,
            "question": question["question"],
            "options": question["options"],
            "multiple": len(question["correct_answers"]) > 1,
            "answered": submitted is not None,
        }

        if submitted is not None:
            item["selected_answers"] = submitted
            item["correct_answers"] = question["correct_answers"]
            item["correct"] = set(submitted) == set(question["correct_answers"])
            item["explanation"] = question["explanation"]

        questions.append(item)

    return {
        "id": attempt.id,
        "questions": questions,
        "answered_count": len(answers),
        "score": attempt.score,
        "completed": attempt.completed_at is not None,
        "completed_at": attempt.completed_at,
    }


class LessonQuizView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, slug):
        lesson = find_lesson(slug)
        if lesson is None:
            return Response({"detail": "Lesson not found."}, status=404)

        attempt = LessonQuizAttempt.objects.filter(
            student=request.user,
            lesson=lesson,
            completed_at__isnull=True,
        ).order_by("-id").first()

        return Response({"attempt": quiz_response(attempt) if attempt else None})

    def post(self, request, slug):
        lesson = find_lesson(slug)
        if lesson is None:
            return Response({"detail": "Lesson not found."}, status=404)

        existing = LessonQuizAttempt.objects.filter(
            student=request.user,
            lesson=lesson,
            completed_at__isnull=True,
        ).order_by("-id").first()

        if existing:
            return Response({"attempt": quiz_response(existing)})

        previous = LessonQuizAttempt.objects.filter(
            student=request.user,
            lesson=lesson,
        ).order_by("-id")[:5]

        previous_questions = [
            question["question"]
            for attempt in previous
            for question in attempt.questions
        ]

        try:
            usage = reserve_ai_request(request.user)
        except AIQuotaExceeded as exc:
            return Response({"detail": str(exc)}, status=429)

        try:
            questions = generate_lesson_quiz(
                chapter_title=lesson.chapter.title,
                lesson_title=lesson.title,
                context=quiz_context(lesson),
                previous_questions=previous_questions,
            )
        except QuizGenerationError as exc:
            finish_ai_request(usage, succeeded=False)
            return Response({"detail": str(exc)}, status=503)
        except Exception:
            finish_ai_request(usage, succeeded=False)
            raise

        attempt = LessonQuizAttempt.objects.create(
            student=request.user,
            lesson=lesson,
            questions=questions,
        )
        finish_ai_request(usage, succeeded=True)

        return Response({"attempt": quiz_response(attempt)}, status=201)


class QuizAnswerSerializer(serializers.Serializer):
    answers = serializers.ListField(
        child=serializers.IntegerField(min_value=0, max_value=3),
        min_length=1,
        max_length=4,
    )

    def validate_answers(self, value):
        if len(set(value)) != len(value):
            raise serializers.ValidationError("Duplicate options are not allowed.")
        return value


class LessonQuizAnswerView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, slug, attempt_id, number):
        serializer = QuizAnswerSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        lesson = find_lesson(slug)
        if lesson is None:
            return Response({"detail": "Lesson not found."}, status=404)

        with transaction.atomic():
            attempt = LessonQuizAttempt.objects.select_for_update().filter(
                id=attempt_id,
                student=request.user,
                lesson=lesson,
            ).first()

            if attempt is None:
                return Response({"detail": "Quiz not found."}, status=404)

            if attempt.completed_at is not None:
                return Response({"detail": "Quiz already completed."}, status=409)

            index = number - 1
            if index < 0 or index >= len(attempt.questions):
                return Response({"detail": "Invalid question number."}, status=400)

            answers = dict(attempt.answers or {})

            if str(index) in answers:
                return Response({"detail": "Question already answered."}, status=409)

            if index != len(answers):
                return Response({"detail": "Answer questions in order."}, status=400)

            selected = sorted(serializer.validated_data["answers"])
            correct = attempt.questions[index]["correct_answers"]

            answers[str(index)] = selected
            attempt.answers = answers

            if selected == correct:
                attempt.score += 1

            if len(answers) == len(attempt.questions):
                attempt.completed_at = timezone.now()

            attempt.save(update_fields=["answers", "score", "completed_at"])

        return Response({"attempt": quiz_response(attempt)})


class LessonQuizHistoryView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, slug):
        lesson = find_lesson(slug)
        if lesson is None:
            return Response({"detail": "Lesson not found."}, status=404)

        attempts = LessonQuizAttempt.objects.filter(
            student=request.user,
            lesson=lesson,
            completed_at__isnull=False,
        ).order_by("-completed_at", "-id")[:20]

        return Response({
            "history": [
                {
                    "id": attempt.id,
                    "score": attempt.score,
                    "total": len(attempt.questions),
                    "completed_at": attempt.completed_at,
                }
                for attempt in attempts
            ]
        })
