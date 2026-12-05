from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from .exercise_validation import ExerciseValidationError
from .models import Chapter, Exercise, Lesson, LessonExerciseProgress


class LessonLazyGenerationTests(TestCase):
    def setUp(self):
        self.student = get_user_model().objects.create_user(
            email="lazy-lesson@example.com", password="test-password-123"
        )
        self.client = APIClient()
        self.client.force_authenticate(user=self.student)
        chapter = Chapter.objects.create(title="Python Error Handling", published=True)
        self.lesson = Lesson.objects.create(
            chapter=chapter, title="Handling Errors with try and except",
            slug="lazy-lesson-test", published=True,
        )
        self.pool_url = reverse("lesson-exercise-pool", kwargs={"slug": self.lesson.slug})
        self.variant_url = reverse(
            "lesson-exercise-variant", kwargs={"slug": self.lesson.slug, "slot": 1}
        )

    @staticmethod
    def question(title):
        return {
            "title": title,
            "instructions": "Catch ZeroDivisionError and print 'Cannot divide'.",
            "starter_code": "",
            "reference_solution": "try:\n    print(1 / 0)\nexcept ZeroDivisionError:\n    print('Cannot divide')",
            "test_cases": [{"type": "output", "expected_output": "Cannot divide\\n", "required_concepts": []}],
            "hints": ["Use try.", "Catch ZeroDivisionError.", "Use except ZeroDivisionError."],
        }

    @patch("learning.lesson_exercise_views.validate_reference_solution", return_value=True)
    @patch("learning.lesson_exercise_views.generate_lesson_exercises")
    def test_first_question_is_available_without_three_variants(self, generate, validate):
        generate.return_value = [self.question("Catch division by zero")]
        response = self.client.post(self.pool_url, {"slot": 1}, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["variant_number"], 1)
        self.assertEqual(Exercise.objects.filter(lesson=self.lesson).count(), 1)
        self.assertEqual(generate.call_args.kwargs["count"], 1)
        again = self.client.post(self.pool_url, {"slot": 1}, format="json")
        self.assertEqual(again.data["id"], response.data["id"])
        self.assertEqual(generate.call_count, 1)

    @patch("learning.lesson_exercise_views.validate_reference_solution", return_value=True)
    @patch("learning.lesson_exercise_views.generate_lesson_exercises")
    def test_variant_is_generated_only_when_requested(self, generate, validate):
        generate.side_effect = [
            [self.question("Catch division by zero")],
            [{**self.question("Catch missing value"),
              "instructions": "Catch a missing dictionary key and print Missing key.",
              "reference_solution": "try:\n    print({}['name'])\nexcept KeyError:\n    print('Missing key')",
              "test_cases": [{"type": "output", "expected_output": "Missing key\n", "required_concepts": []}]}],
        ]
        first = self.client.post(self.pool_url, {"slot": 1}, format="json")
        self.assertEqual(first.status_code, 200, first.data)
        second = self.client.post(self.variant_url, {"variant": 2}, format="json")
        self.assertEqual(second.status_code, 200, second.data)
        self.assertEqual(second.data["variant_number"], 2)
        self.assertEqual(Exercise.objects.filter(lesson=self.lesson).count(), 2)
        again = self.client.post(self.variant_url, {"variant": 1}, format="json")
        self.assertEqual(again.data["id"], first.data["id"])
        self.assertEqual(generate.call_count, 2)

    @patch("learning.lesson_exercise_views.validate_reference_solution")
    @patch("learning.lesson_exercise_views.generate_lesson_exercises")
    def test_invalid_question_is_not_saved(self, generate, validate):
        generate.return_value = [self.question("Invalid reference")]
        validate.side_effect = ExerciseValidationError("Reference solution failed")
        response = self.client.post(self.pool_url, {"slot": 1}, format="json")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(Exercise.objects.filter(lesson=self.lesson).count(), 0)
        self.assertEqual(generate.call_count, 3)

    @patch("learning.lesson_exercise_views.generate_lesson_exercises")
    def test_next_slot_stays_locked(self, generate):
        response = self.client.post(self.pool_url, {"slot": 2}, format="json")
        self.assertEqual(response.status_code, 403)
        self.assertFalse(LessonExerciseProgress.objects.filter(lesson=self.lesson).exists())
        generate.assert_not_called()

    @patch("learning.lesson_exercise_views.validate_reference_solution", return_value=True)
    @patch("learning.lesson_exercise_views.generate_lesson_exercises")
    def test_duplicate_variant_retries_with_feedback(self, generate, validate):
        first = self.question("First exercise")
        distinct = {
            **self.question("Different exercise"),
            "instructions": "Catch a missing dictionary key and print Missing key.",
            "reference_solution": "try:\n    print({}['name'])\nexcept KeyError:\n    print('Missing key')",
            "test_cases": [{"type": "output", "expected_output": "Missing key\n", "required_concepts": []}],
        }
        generate.side_effect = [[first], [first], [distinct]]
        created = self.client.post(self.pool_url, {"slot": 1}, format="json")
        self.assertEqual(created.status_code, 200, created.data)
        switched = self.client.post(self.variant_url, {"variant": 2}, format="json")
        self.assertEqual(switched.status_code, 200, switched.data)
        self.assertEqual(generate.call_count, 3)
        self.assertIn("repeats", generate.call_args.kwargs["feedback"])
        self.assertEqual(Exercise.objects.filter(lesson=self.lesson).count(), 2)

    @patch("learning.lesson_exercise_views.validate_reference_solution", return_value=True)
    @patch("learning.lesson_exercise_views.generate_lesson_exercises")
    def test_failed_variant_does_not_change_active_variant(self, generate, validate):
        generate.return_value = [self.question("Same task")]
        first = self.client.post(self.pool_url, {"slot": 1}, format="json")
        self.assertEqual(first.status_code, 200, first.data)
        second = self.client.post(self.variant_url, {"variant": 2}, format="json")
        self.assertEqual(second.status_code, 503, second.data)
        progress = LessonExerciseProgress.objects.get(student=self.student, lesson=self.lesson, slot=1)
        self.assertEqual(progress.active_variant, 1)
        self.assertEqual(Exercise.objects.filter(lesson=self.lesson).count(), 1)
        again = self.client.post(self.pool_url, {"slot": 1}, format="json")
        self.assertEqual(again.status_code, 200, again.data)
        self.assertEqual(again.data["id"], first.data["id"])
