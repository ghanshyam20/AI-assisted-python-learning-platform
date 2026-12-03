from django.db import connection, transaction
from django.shortcuts import get_object_or_404
from rest_framework import serializers, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .ai_quota import AIQuotaExceeded, finish_ai_request, reserve_ai_request
from .exercise_generator import ExerciseGenerationError, generate_lesson_exercises
from .exercise_validation import ExerciseValidationError, validate_reference_solution
from .models import Exercise, Lesson, LessonExerciseProgress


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


class LessonExercisePoolView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, slug):
        serializer = LessonExerciseRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        slot = serializer.validated_data["slot"]

        lesson = get_object_or_404(
            Lesson,
            slug=slug,
            published=True,
            chapter__published=True,
        )

        # A transaction-level lock serializes generation for this student
        # and lesson. A second request waits and then reuses the saved pool.
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT pg_advisory_xact_lock(%s, %s)",
                    [request.user.pk, lesson.pk],
                )

            if slot > 1 and not LessonExerciseProgress.objects.filter(
                student=request.user,
                lesson=lesson,
                slot=slot - 1,
                completed_at__isnull=False,
            ).exists():
                return Response(
                    {"detail": "Complete the previous exercise first."},
                    status=status.HTTP_403_FORBIDDEN,
                )

            progress, _ = LessonExerciseProgress.objects.get_or_create(
                student=request.user,
                lesson=lesson,
                slot=slot,
            )

            questions = list(
                Exercise.objects.filter(
                    student=request.user,
                    lesson=lesson,
                    lesson_slot=slot,
                ).order_by("variant_number")
            )

            if not questions:
                try:
                    usage = reserve_ai_request(request.user)
                except AIQuotaExceeded as error:
                    return Response(
                        {"detail": str(error)},
                        status=status.HTTP_429_TOO_MANY_REQUESTS,
                    )

                try:
                    # Retry invalid AI questions with validation feedback.
                    feedback = ""
                    for attempt in range(3):
                        try:
                            generated = generate_lesson_exercises(
                                lesson, slot, feedback=feedback
                            )

                            if len(generated) != 3:
                                raise ExerciseGenerationError(
                                    "Expected exactly three questions."
                                )

                            for index, content in enumerate(generated, start=1):
                                try:
                                    validate_reference_solution(content)
                                except ExerciseValidationError as error:
                                    feedback = (
                                        f"Question {index}: {error}.\n"
                                        f"Instructions: {content.get('instructions')}\n"
                                        f"Reference solution: "
                                        f"{content.get('reference_solution')}\n"
                                        f"Tests: {content.get('test_cases')}"
                                    )
                                    raise

                            break
                        except (ExerciseGenerationError, ExerciseValidationError) as error:
                            if not feedback:
                                feedback = str(error)
                            if attempt == 2:
                                raise

                    questions = [
                        Exercise(
                            student=request.user,
                            lesson=lesson,
                            lesson_slot=slot,
                            variant_number=index,
                            topic=lesson.title[:100],
                            difficulty="beginner",
                            title=content["title"][:200],
                            instructions=content["instructions"],
                            starter_code=content["starter_code"],
                            reference_solution=content["reference_solution"],
                            test_cases=content["test_cases"],
                            hints=content["hints"],
                        )
                        for index, content in enumerate(generated, start=1)
                    ]

                    Exercise.objects.bulk_create(questions)
                    finish_ai_request(usage, succeeded=True)

                except (ExerciseGenerationError, ExerciseValidationError) as error:
                    import logging
                    logging.getLogger(__name__).exception(
                        "Lesson exercise generation failed: lesson=%s slot=%s error=%s",
                        slug, slot, error,
                    )
                    finish_ai_request(usage, succeeded=False)
                    return Response(
                        {"detail": "Could not generate lesson exercises. Try again."},
                        status=status.HTTP_503_SERVICE_UNAVAILABLE,
                    )
                except Exception:
                    finish_ai_request(usage, succeeded=False)
                    raise

            if len(questions) != 3:
                return Response(
                    {"detail": "Exercise pool is incomplete."},
                    status=status.HTTP_409_CONFLICT,
                )

            current = next(
                (
                    question for question in questions
                    if question.variant_number == progress.active_variant
                ),
                None,
            )

            if current is None:
                return Response(
                    {"detail": "Active question is unavailable."},
                    status=status.HTTP_409_CONFLICT,
                )

            return Response(
                exercise_response(current, progress),
                status=status.HTTP_200_OK,
            )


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

            exercise = get_object_or_404(
                Exercise,
                student=request.user,
                lesson=lesson,
                lesson_slot=slot,
                variant_number=variant,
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
