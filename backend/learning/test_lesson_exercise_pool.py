from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from .models import Chapter, Exercise, Lesson, LessonExerciseProgress


class LessonExercisePoolTests(TestCase):
    def setUp(self):
        self.student = get_user_model().objects.create_user(
            email="lesson-pool@example.com",
            password="test-password-123",
        )
        self.client = APIClient()
        self.client.force_authenticate(user=self.student)

        self.chapter = Chapter.objects.create(
            title="Python Basics",
            published=True,
        )
        self.lesson = Lesson.objects.create(
            chapter=self.chapter,
            title="Variables",
            slug="variables-pool-test",
            published=True,
        )
        self.url = reverse(
            "lesson-exercise-pool",
            kwargs={"slug": self.lesson.slug},
        )

    @staticmethod
    def generated_questions():
        return [
            {
                "title": f"Variable exercise {number}",
                "instructions": f"Print the number {number}.",
                "starter_code": "# Write your code",
                "reference_solution": f"print({number})",
                "test_cases": [{"expected_output": str(number)}],
                "hints": [
                    "Think about printing.",
                    "Use the print function.",
                    f"print({number})",
                ],
            }
            for number in range(1, 4)
        ]

    @patch("learning.lesson_exercise_views.validate_reference_solution", return_value=True)
    @patch("learning.lesson_exercise_views.generate_lesson_exercises")
    def test_pool_is_saved_and_reused(self, mock_generate, mock_validate):
        mock_generate.side_effect = [[question] for question in self.generated_questions()]

        first = self.client.post(self.url, {"slot": 1}, format="json")
        self.assertEqual(first.status_code, 200, first.data)

        self.assertEqual(
            Exercise.objects.filter(
                student=self.student,
                lesson=self.lesson,
                lesson_slot=1,
            ).count(),
            1,
        )

        second = self.client.post(self.url, {"slot": 1}, format="json")
        self.assertEqual(second.status_code, 200, second.data)
        self.assertEqual(first.data["id"], second.data["id"])
        self.assertEqual(mock_generate.call_count, 1)

        self.assertNotIn("reference_solution", first.data)
        self.assertNotIn("test_cases", first.data)
        self.assertNotIn("hints", first.data)

    @patch("learning.lesson_exercise_views.validate_reference_solution", return_value=True)
    @patch("learning.lesson_exercise_views.generate_lesson_exercises")
    def test_next_slot_stays_locked(self, mock_generate, mock_validate):
        response = self.client.post(self.url, {"slot": 2}, format="json")

        self.assertEqual(response.status_code, 403)
        self.assertEqual(mock_generate.call_count, 0)
        self.assertFalse(
            LessonExerciseProgress.objects.filter(
                student=self.student,
                lesson=self.lesson,
                slot=2,
            ).exists()
        )

    @patch("learning.lesson_exercise_views.validate_reference_solution", return_value=True)
    @patch("learning.lesson_exercise_views.generate_lesson_exercises")
    def test_variant_switch_is_saved_and_reused(self, mock_generate, mock_validate):
        mock_generate.side_effect = [[question] for question in self.generated_questions()]

        first = self.client.post(self.url, {"slot": 1}, format="json")
        self.assertEqual(first.status_code, 200, first.data)
        self.assertEqual(first.data["variant_number"], 1)

        variant_url = reverse(
            "lesson-exercise-variant",
            kwargs={"slug": self.lesson.slug, "slot": 1},
        )

        switched = self.client.post(
            variant_url,
            {"variant": 2},
            format="json",
        )
        self.assertEqual(switched.status_code, 200, switched.data)
        self.assertEqual(switched.data["variant_number"], 2)

        restored = self.client.post(self.url, {"slot": 1}, format="json")
        self.assertEqual(restored.status_code, 200, restored.data)
        self.assertEqual(restored.data["id"], switched.data["id"])
        self.assertEqual(restored.data["variant_number"], 2)

        self.assertEqual(mock_generate.call_count, 2)
        self.assertEqual(
            Exercise.objects.filter(
                student=self.student,
                lesson=self.lesson,
                lesson_slot=1,
            ).count(),
            2,
        )

    @patch("learning.lesson_exercise_views.validate_reference_solution", return_value=True)
    @patch("learning.lesson_exercise_views.generate_lesson_exercises")
    def test_completed_slot_cannot_switch_variant(self, mock_generate, mock_validate):
        mock_generate.side_effect = [[question] for question in self.generated_questions()]

        created = self.client.post(self.url, {"slot": 1}, format="json")
        self.assertEqual(created.status_code, 200, created.data)

        from django.utils import timezone

        progress = LessonExerciseProgress.objects.get(
            student=self.student,
            lesson=self.lesson,
            slot=1,
        )
        progress.completed_at = timezone.now()
        progress.save(update_fields=["completed_at"])

        variant_url = reverse(
            "lesson-exercise-variant",
            kwargs={"slug": self.lesson.slug, "slot": 1},
        )
        response = self.client.post(
            variant_url,
            {"variant": 2},
            format="json",
        )

        self.assertEqual(response.status_code, 409, response.data)
        progress.refresh_from_db()
        self.assertEqual(progress.active_variant, 1)

    @patch("learning.lesson_exercise_views.validate_reference_solution", return_value=True)
    @patch("learning.lesson_exercise_views.generate_lesson_exercises")
    def test_code_is_saved_separately_for_each_variant(self, mock_generate, mock_validate):
        mock_generate.side_effect = [[question] for question in self.generated_questions()]

        created = self.client.post(self.url, {"slot": 1}, format="json")
        self.assertEqual(created.status_code, 200, created.data)

        code_url = reverse(
            "lesson-exercise-code",
            kwargs={"slug": self.lesson.slug, "slot": 1},
        )
        variant_url = reverse(
            "lesson-exercise-variant",
            kwargs={"slug": self.lesson.slug, "slot": 1},
        )

        first_code = "name = 'Alice'\nprint(name)"
        saved = self.client.post(
            code_url, {"exercise_id": created.data["id"], "code": first_code}, format="json"
        )
        self.assertEqual(saved.status_code, 200, saved.data)
        self.assertEqual(saved.data["saved_code"], first_code)

        switched = self.client.post(
            variant_url, {"variant": 2}, format="json"
        )
        self.assertEqual(switched.status_code, 200, switched.data)
        self.assertEqual(switched.data["saved_code"], "")

        stale_save = self.client.post(
            code_url,
            {"exercise_id": created.data["id"], "code": "wrong variant"},
            format="json",
        )
        self.assertEqual(stale_save.status_code, 409)

        second_code = "age = 30\nprint(age)"
        saved_second = self.client.post(
            code_url, {"exercise_id": switched.data["id"], "code": second_code}, format="json"
        )
        self.assertEqual(saved_second.status_code, 200, saved_second.data)

        restored_second = self.client.post(
            self.url, {"slot": 1}, format="json"
        )
        self.assertEqual(restored_second.data["saved_code"], second_code)

        switched_back = self.client.post(
            variant_url, {"variant": 1}, format="json"
        )
        self.assertEqual(switched_back.status_code, 200, switched_back.data)
        self.assertEqual(switched_back.data["saved_code"], first_code)

        self.assertEqual(mock_generate.call_count, 2)

    @patch("learning.lesson_exercise_views.validate_reference_solution", return_value=True)
    @patch("learning.lesson_exercise_views.generate_lesson_exercises")
    def test_hints_remain_shared_across_variants(self, mock_generate, mock_validate):
        mock_generate.side_effect = [[question] for question in self.generated_questions()]

        created = self.client.post(self.url, {"slot": 1}, format="json")
        self.assertEqual(created.status_code, 200, created.data)

        hint_url = reverse(
            "lesson-exercise-hint",
            kwargs={"slug": self.lesson.slug, "slot": 1},
        )
        variant_url = reverse(
            "lesson-exercise-variant",
            kwargs={"slug": self.lesson.slug, "slot": 1},
        )

        first_hint = self.client.post(hint_url, {}, format="json")
        self.assertEqual(first_hint.status_code, 200, first_hint.data)
        self.assertEqual(first_hint.data["hint_level"], 1)
        self.assertEqual(first_hint.data["max_points"], 2)

        switched = self.client.post(
            variant_url, {"variant": 2}, format="json"
        )
        self.assertEqual(switched.status_code, 200, switched.data)
        self.assertEqual(switched.data["hint_level"], 1)

        second_hint = self.client.post(hint_url, {}, format="json")
        self.assertEqual(second_hint.status_code, 200, second_hint.data)
        self.assertEqual(second_hint.data["hint_level"], 2)
        self.assertEqual(second_hint.data["max_points"], 1)

        restored = self.client.post(self.url, {"slot": 1}, format="json")
        self.assertEqual(restored.status_code, 200, restored.data)
        self.assertEqual(restored.data["hint_level"], 2)

        third_hint = self.client.post(hint_url, {}, format="json")
        self.assertEqual(third_hint.status_code, 200, third_hint.data)
        self.assertEqual(third_hint.data["hint_level"], 3)
        self.assertEqual(third_hint.data["max_points"], 0)

        progress = LessonExerciseProgress.objects.get(
            student=self.student,
            lesson=self.lesson,
            slot=1,
        )
        self.assertEqual(progress.hint_level, 3)
        self.assertEqual(mock_generate.call_count, 2)

    @patch("learning.lesson_exercise_views.validate_reference_solution")
    @patch("learning.lesson_exercise_views.generate_lesson_exercises")
    def test_invalid_reference_solution_is_not_saved(
        self, mock_generate, mock_validate
    ):
        """Reject a variant if its reference solution never validates."""
        from .exercise_validation import ExerciseValidationError

        mock_generate.side_effect = [[question] for question in self.generated_questions()]
        mock_validate.side_effect = ExerciseValidationError(
            "Reference solution failed."
        )

        response = self.client.post(
            self.url, {"slot": 1}, format="json"
        )

        self.assertEqual(response.status_code, 503)
        self.assertEqual(
            Exercise.objects.filter(
                student=self.student,
                lesson=self.lesson,
                lesson_slot=1,
            ).count(),
            0,
        )
        self.assertEqual(mock_generate.call_count, 3)
        self.assertEqual(mock_validate.call_count, 3)

    @patch("learning.lesson_exercise_views.validate_reference_solution")
    @patch("learning.lesson_exercise_views.generate_lesson_exercises")
    def test_generation_recovers_after_invalid_first_batch(
        self, mock_generate, mock_validate
    ):
        """A valid retry saves exactly one verified question."""
        from .exercise_validation import ExerciseValidationError

        mock_generate.side_effect = [[question] for question in self.generated_questions()]
        mock_validate.side_effect = [
            ExerciseValidationError("Reference solution failed."),
            True,
        ]

        response = self.client.post(
            self.url, {"slot": 1}, format="json"
        )

        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(mock_generate.call_count, 2)
        self.assertEqual(mock_validate.call_count, 2)
        self.assertEqual(
            Exercise.objects.filter(
                student=self.student,
                lesson=self.lesson,
                lesson_slot=1,
            ).count(),
            1,
        )
