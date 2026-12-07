import logging
import ast

from django.db import connection, transaction
from django.shortcuts import get_object_or_404
from rest_framework import serializers, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .ai_quota import AIQuotaExceeded, finish_ai_request, reserve_ai_request
from .exercise_generator import ExerciseGenerationError, generate_lesson_exercises
from .exercise_validation import ExerciseValidationError, validate_reference_solution
from .models import Exercise, Lesson, LessonExerciseProgress, LessonPracticeState

logger = logging.getLogger(__name__)


def solution_pattern(code):
    """Normalize identifiers and literal values to spot repeated code structures."""
    try:
        tree = ast.parse(code)
    except (SyntaxError, ValueError, TypeError):
        return None

    class Normalize(ast.NodeTransformer):
        def visit_Name(self, node):
            if node.id not in {"print", "len", "range", "int", "float", "str", "sum", "min", "max", "enumerate"}:
                node.id = "variable"
            return node

        def visit_Constant(self, node):
            node.value = 0 if isinstance(node.value, (int, float, bool)) else "value"
            return node

    return ast.dump(Normalize().visit(tree), include_attributes=False)



class LessonExerciseRequestSerializer(serializers.Serializer):
    slot = serializers.IntegerField(min_value=1, max_value=6)


def exercise_response(exercise, progress):
    """Expose the current question without leaking solutions or unused variants."""
    return {
        "id": exercise.id,
        "title": exercise.title,
        "instructions": exercise.instructions,
        "starter_code": exercise.starter_code,
        "saved_code": exercise.saved_code,
        "slot": progress.slot,
        "variant_number": exercise.variant_number,
        "hint_level": progress.hint_level,
        "completed": progress.completed_at is not None,
        "xp_awarded": progress.xp_awarded,
    }


def create_lesson_question(student, lesson, slot, variant):
    """Generate and validate one new variant; never persist unverified AI output.

    Callers serialize student/lesson generation with the database advisory lock.
    """
    usage = reserve_ai_request(student)
    feedback = ""
    existing = list(Exercise.objects.filter(
        student=student, lesson=lesson
    ).values("title", "instructions", "reference_solution", "lesson_slot", "round_number"))

    try:
        for attempt in range(3):
            content = None
            try:
                # Feed the model concrete prior tasks so it can choose a different pattern.
                prior = "\n".join(
                    f"- slot {item['lesson_slot']}: "
                    f"{item['title']} — {item['instructions'][:180]}"
                    for item in existing[-30:]
                )
                diversity = (
                    "Previously used tasks (do not repeat their learning pattern, "
                    "scenario or reference solution):\n" + prior
                ) if prior else ""
                candidates = generate_lesson_exercises(
                    lesson, slot, feedback=(feedback + "\n" + diversity)[:4500], count=1
                )
                if len(candidates) != 1:
                    raise ExerciseGenerationError("Expected one generated question.")
                content = candidates[0]

                # Reject equivalent questions, even if AI changes the title.
                instructions = " ".join(content["instructions"].split()).casefold()
                solution = " ".join(content["reference_solution"].split())
                pattern = solution_pattern(content["reference_solution"])
                if any(
                    " ".join(item["instructions"].split()).casefold() == instructions
                    or " ".join(item["reference_solution"].split()) == solution
                    or (item["lesson_slot"] != slot and pattern is not None
                        and solution_pattern(item["reference_solution"]) == pattern)
                    for item in existing
                ):
                    raise ExerciseGenerationError(
                        "Question repeats a previous task or code pattern. "
                        "Use a different algorithm, operation, scenario and reference solution "
                        "while respecting the lesson topic and slot learning goal."
                    )

                validate_reference_solution(content)
                state, _ = LessonPracticeState.objects.get_or_create(
                    student=student, lesson=lesson
                )
                question = Exercise.objects.create(
                    round_number=state.current_round,
                    student=student,
                    lesson=lesson,
                    lesson_slot=slot,
                    variant_number=variant,
                    topic=lesson.title[:100],
                    difficulty="beginner",
                    title=content["title"][:200],
                    instructions=content["instructions"],
                    starter_code=content["starter_code"],
                    reference_solution=content["reference_solution"],
                    test_cases=content["test_cases"],
                    hints=content["hints"],
                )
                finish_ai_request(usage, succeeded=True)
                return question
            except (ExerciseGenerationError, ExerciseValidationError) as error:
                feedback = str(error)
                if isinstance(error, ExerciseValidationError) and isinstance(content, dict):
                    import json
                    feedback += (
                        "\nFailed reference solution:\n"
                        + str(content.get("reference_solution", ""))[:1200]
                        + "\nFailed test cases:\n"
                        + json.dumps(content.get("test_cases", []))[:1200]
                        + "\nGenerate a new exercise whose reference solution "
                        "passes the specified grading requirements."
                    )
                logger.warning(
                    "Exercise generation retry %s/3: lesson=%s slot=%s variant=%s reason=%s",
                    attempt + 1, lesson.pk, slot, variant, feedback,
                )
        raise ExerciseGenerationError(feedback or "Could not validate question.")
    except Exception:
        finish_ai_request(usage, succeeded=False)
        raise


class LessonPracticeAgainView(APIView):
    """Start a new six-slot round, preserving every old submission and its XP."""
    permission_classes = [IsAuthenticated]

    def post(self, request, slug):
        lesson = get_object_or_404(
            Lesson, slug=slug, published=True, chapter__published=True
        )
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute("SELECT pg_advisory_xact_lock(%s, %s)", [request.user.pk, lesson.pk])
            completed = LessonExerciseProgress.objects.filter(
                student=request.user, lesson=lesson, completed_at__isnull=False
            ).count()
            if completed != 6:
                return Response(
                    {"detail": "Complete all six exercises before starting another round."},
                    status=status.HTTP_409_CONFLICT,
                )
            state, _ = LessonPracticeState.objects.select_for_update().get_or_create(
                student=request.user, lesson=lesson
            )
            # Previous questions and submissions remain intact under their round number.
            LessonExerciseProgress.objects.filter(
                student=request.user, lesson=lesson
            ).delete()
            state.current_round += 1
            state.save(update_fields=["current_round"])
            return Response({"round": state.current_round, "current_slot": 1})


class LessonExercisePoolView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, slug):
        serializer = LessonExerciseRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        slot = serializer.validated_data["slot"]
        lesson = get_object_or_404(
            Lesson, slug=slug, published=True, chapter__published=True
        )

        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT pg_advisory_xact_lock(%s, %s)",
                    [request.user.pk, lesson.pk],
                )

            if slot > 1 and not LessonExerciseProgress.objects.filter(
                student=request.user, lesson=lesson, slot=slot - 1,
                completed_at__isnull=False,
            ).exists():
                return Response(
                    {"detail": "Complete the previous exercise first."},
                    status=status.HTTP_403_FORBIDDEN,
                )

            progress, _ = LessonExerciseProgress.objects.get_or_create(
                student=request.user, lesson=lesson, slot=slot,
                defaults={"round_number": (LessonPracticeState.objects.filter(
                    student=request.user, lesson=lesson
                ).values_list("current_round", flat=True).first() or 1)},
            )
            question = Exercise.objects.filter(
                student=request.user, lesson=lesson, lesson_slot=slot,
                variant_number=progress.active_variant,
                round_number=progress.round_number,
            ).first()
            if question is None:
                try:
                    question = create_lesson_question(
                        request.user, lesson, slot, progress.active_variant
                    )
                except AIQuotaExceeded as error:
                    return Response(
                        {"detail": str(error)},
                        status=status.HTTP_429_TOO_MANY_REQUESTS,
                    )
                except (ExerciseGenerationError, ExerciseValidationError) as error:
                    logger.warning(
                        "Lesson question failed: lesson=%s slot=%s: %s",
                        slug, slot, error,
                    )
                    return Response(
                        {"detail": "Could not prepare this question. Try again."},
                        status=status.HTTP_503_SERVICE_UNAVAILABLE,
                    )
            return Response(exercise_response(question, progress))


class LessonExerciseVariantSerializer(serializers.Serializer):
    variant = serializers.IntegerField(min_value=1, max_value=3)


class LessonExerciseVariantView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, slug, slot):
        serializer = LessonExerciseVariantSerializer(data=request.data)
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

        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT pg_advisory_xact_lock(%s, %s)",
                    [request.user.pk, lesson.pk],
                )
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

            variant = serializer.validated_data["variant"]

            exercise = Exercise.objects.filter(
                student=request.user, lesson=lesson, lesson_slot=slot,
                variant_number=variant,
                round_number=progress.round_number,
            ).first()
            if exercise is None:
                try:
                    exercise = create_lesson_question(request.user, lesson, slot, variant)
                except AIQuotaExceeded as error:
                    return Response(
                        {"detail": str(error)},
                        status=status.HTTP_429_TOO_MANY_REQUESTS,
                    )
                except (ExerciseGenerationError, ExerciseValidationError):
                    return Response(
                        {"detail": "Could not prepare another question. Try again."},
                        status=status.HTTP_503_SERVICE_UNAVAILABLE,
                    )

            progress.active_variant = variant
            progress.save(update_fields=["active_variant"])

            return Response(exercise_response(exercise, progress))


class LessonExerciseCodeSerializer(serializers.Serializer):
    exercise_id = serializers.IntegerField(min_value=1)
    code = serializers.CharField(
        allow_blank=True,
        trim_whitespace=False,
        max_length=20000,
    )


class LessonExerciseCodeView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, slug, slot):
        serializer = LessonExerciseCodeSerializer(data=request.data)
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

        with transaction.atomic():
            progress = get_object_or_404(
                LessonExerciseProgress.objects.select_for_update(),
                student=request.user,
                lesson=lesson,
                slot=slot,
            )

            if progress.completed_at is not None:
                return Response(
                    {"detail": "Completed exercises cannot be edited."},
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

            if exercise.id != serializer.validated_data["exercise_id"]:
                return Response(
                    {"detail": "Question changed. Code was not saved."},
                    status=status.HTTP_409_CONFLICT,
                )

            exercise.saved_code = serializer.validated_data["code"]
            exercise.save(update_fields=["saved_code"])

            return Response({
                "id": exercise.id,
                "saved_code": exercise.saved_code,
                "variant_number": exercise.variant_number,
            })


class LessonExerciseHintView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, slug, slot):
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

            exercise = get_object_or_404(
                Exercise,
                student=request.user,
                lesson=lesson,
                lesson_slot=slot,
                variant_number=progress.active_variant,
                round_number=progress.round_number,
            )

            if progress.hint_level >= 3:
                return Response({
                    "hint_level": 3,
                    "hint": "All hints have been revealed.",
                    "max_points": 0,
                })

            next_level = progress.hint_level + 1

            if next_level < 3 and (
                not isinstance(exercise.hints, list)
                or len(exercise.hints) < next_level
            ):
                return Response(
                    {"detail": "This question has no further hint available."},
                    status=status.HTTP_409_CONFLICT,
                )

            # Hint usage belongs to the slot, not the current question.
            progress.hint_level = next_level
            progress.save(update_fields=["hint_level"])

            return Response({
                "hint_level": next_level,
                "hint": (
                    exercise.reference_solution
                    if next_level == 3
                    else exercise.hints[next_level - 1]
                ),
                "max_points": 3 - next_level,
            })
