"""Tests for lesson submission, completion and XP."""

from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import (
    Chapter,
    Exercise,
    ExerciseAttempt,
    Lesson,
    LessonExerciseProgress,
    StudentProgress,
)


class LessonSubmissionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.student = User.objects.create_user(
            email="submission-student@example.com",
            password="test-password-123",
        )

        cls.chapter = Chapter.objects.create(
            title="Python Basics",
            published=True,
        )
        cls.lesson = Lesson.objects.create(
            chapter=cls.chapter,
            title="Variables",
            slug="submission-variables",
            published=True,
        )

    def setUp(self):
        self.client.force_login(self.student)

        self.progress = LessonExerciseProgress.objects.create(
            student=self.student,
            lesson=self.lesson,
            slot=1,
            active_variant=1,
        )

        self.exercise = Exercise.objects.create(
            student=self.student,
            lesson=self.lesson,
            lesson_slot=1,
            variant_number=1,
            topic="variables",
            difficulty="beginner",
            title="Print a number",
            instructions="Print the number 10.",
            starter_code="",
            reference_solution="print(10)",
            test_cases=[{"type": "output", "expected_output": "10"}],
            hints=["Small clue", "Use print()", "print(10)"],
        )

        self.url = reverse(
            "lesson-exercise-submit",
            kwargs={"slug": self.lesson.slug, "slot": 1},
        )

    @patch("learning.assessment_grader.execute_python")
    def test_check_correct_answer_does_not_change_progress(self, execute):
        execute.return_value = {"status_id": 3, "stdout": "10\n"}

        url = reverse(
            "lesson-exercise-check",
            kwargs={"slug": self.lesson.slug, "slot": 1},
        )

        response = self.client.post(url, {"code": "print(10)"})

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["passed"])
        self.assertEqual(ExerciseAttempt.objects.count(), 0)
        self.assertFalse(StudentProgress.objects.filter(
            student=self.student,
        ).exists())

        self.progress.refresh_from_db()
        self.assertIsNone(self.progress.completed_at)

    @patch("learning.assessment_grader.execute_python")
    def test_check_wrong_answer_does_not_change_progress(self, execute):
        execute.return_value = {"status_id": 3, "stdout": "9\\n"}

        url = reverse(
            "lesson-exercise-check",
            kwargs={"slug": self.lesson.slug, "slot": 1},
        )

        response = self.client.post(url, {"code": "print(9)"})

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json()["passed"])
        self.assertEqual(ExerciseAttempt.objects.count(), 0)
        self.assertFalse(StudentProgress.objects.filter(
            student=self.student,
        ).exists())

        self.progress.refresh_from_db()
        self.assertIsNone(self.progress.completed_at)

    @patch("learning.assessment_grader.execute_python")
    def test_wrong_answer_does_not_award_xp(self, execute):
        execute.return_value = {"status_id": 3, "stdout": "9\n"}

        response = self.client.post(
            self.url,
            {"code": "print(9)"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json()["passed"])
        self.assertEqual(response.json()["xp_awarded"], 0)

        self.progress.refresh_from_db()
        self.assertIsNone(self.progress.completed_at)
        self.assertEqual(ExerciseAttempt.objects.count(), 1)

    @patch("learning.assessment_grader.execute_python")
    def test_correct_answer_awards_three_xp(self, execute):
        execute.return_value = {"status_id": 3, "stdout": "10\n"}

        response = self.client.post(
            self.url,
            {"code": "print(10)"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["passed"])
        self.assertEqual(response.json()["xp_awarded"], 3)

        self.progress.refresh_from_db()
        self.assertIsNotNone(self.progress.completed_at)
        self.assertEqual(
            StudentProgress.objects.get(student=self.student).xp,
            3,
        )

    @patch("learning.assessment_grader.execute_python")
    def test_two_hints_awards_one_xp(self, execute):
        self.progress.hint_level = 2
        self.progress.save(update_fields=["hint_level"])

        execute.return_value = {"status_id": 3, "stdout": "10\n"}

        response = self.client.post(
            self.url,
            {"code": "print(10)"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["xp_awarded"], 1)

    @patch("learning.assessment_grader.execute_python")
    def test_full_solution_completes_without_xp(self, execute):
        self.progress.hint_level = 3
        self.progress.save(update_fields=["hint_level"])

        execute.return_value = {"status_id": 3, "stdout": "10\n"}

        response = self.client.post(
            self.url,
            {"code": "print(10)"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["completed"])
        self.assertEqual(response.json()["xp_awarded"], 0)

    @patch("learning.assessment_grader.execute_python")
    def test_cannot_award_xp_twice(self, execute):
        execute.return_value = {"status_id": 3, "stdout": "10\n"}

        first = self.client.post(self.url, {"code": "print(10)"})
        second = self.client.post(self.url, {"code": "print(10)"})

        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 409)
        self.assertEqual(
            StudentProgress.objects.get(student=self.student).xp,
            3,
        )
        self.assertEqual(ExerciseAttempt.objects.count(), 1)

    @patch("learning.assessment_grader.execute_python")
    def test_variant_change_during_execution(self, execute):
        def switch_variant(code):
            self.progress.active_variant = 2
            self.progress.save(update_fields=["active_variant"])
            return {"status_id": 3, "stdout": "10\n"}

        execute.side_effect = switch_variant

        response = self.client.post(
            self.url, {"code": "print(10)"}
        )

        self.assertEqual(response.status_code, 409)
        self.assertEqual(ExerciseAttempt.objects.count(), 0)
        self.assertFalse(
            StudentProgress.objects.filter(student=self.student).exists()
        )

    @patch("learning.assessment_grader.execute_python")
    def test_hint_revealed_during_execution_reduces_xp(self, execute):
        def reveal_hint(code):
            self.progress.hint_level = 2
            self.progress.save(update_fields=["hint_level"])
            return {"status_id": 3, "stdout": "10\n"}

        execute.side_effect = reveal_hint

        response = self.client.post(
            self.url, {"code": "print(10)"}
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["xp_awarded"], 1)
        self.assertEqual(
            StudentProgress.objects.get(student=self.student).xp, 1
        )

    @patch("learning.assessment_grader.execute_python")
    def test_completion_during_execution_prevents_duplicate_xp(self, execute):
        def complete_elsewhere(code):
            from django.utils import timezone

            self.progress.completed_at = timezone.now()
            self.progress.xp_awarded = 3
            self.progress.save(
                update_fields=["completed_at", "xp_awarded"]
            )
            return {"status_id": 3, "stdout": "10\n"}

        execute.side_effect = complete_elsewhere

        response = self.client.post(
            self.url, {"code": "print(10)"}
        )

        self.assertEqual(response.status_code, 409)
        self.assertEqual(ExerciseAttempt.objects.count(), 0)

    @patch("learning.assessment_grader.execute_python")
    def test_multiple_output_cases_are_not_partially_graded(self, execute):
        self.exercise.test_cases = [
            {"type": "output", "expected_output": "10"},
            {"type": "output", "expected_output": "20"},
        ]
        self.exercise.save(update_fields=["test_cases"])

        response = self.client.post(
            self.url,
            {"code": "print(10)"},
        )

        self.assertEqual(response.status_code, 503)
        self.assertEqual(execute.call_count, 0)
        self.assertEqual(ExerciseAttempt.objects.count(), 0)
        self.assertFalse(
            StudentProgress.objects.filter(student=self.student).exists()
        )

    @patch("learning.assessment_grader.execute_python")
    def test_function_submission_passes_all_hidden_cases(self, execute):
        self.exercise.test_cases = [
            {
                "type": "function",
                "function_name": "add",
                "args": [2, 3],
                "expected": 5,
            },
            {
                "type": "function",
                "function_name": "add",
                "args": [10, 5],
                "expected": 15,
            },
        ]
        self.exercise.save(update_fields=["test_cases"])

        execute.side_effect = [
            {"status_id": 3, "stdout": "5\n"},
            {"status_id": 3, "stdout": "15\n"},
        ]

        response = self.client.post(
            self.url,
            {"code": "def add(a, b): return a + b"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["passed"])
        self.assertEqual(response.json()["xp_awarded"], 3)
        self.assertEqual(execute.call_count, 2)

    @patch("learning.assessment_grader.execute_python")
    def test_function_submission_fails_second_hidden_case(self, execute):
        self.exercise.test_cases = [
            {
                "type": "function",
                "function_name": "add",
                "args": [2, 3],
                "expected": 5,
            },
            {
                "type": "function",
                "function_name": "add",
                "args": [10, 5],
                "expected": 15,
            },
        ]
        self.exercise.save(update_fields=["test_cases"])

        execute.side_effect = [
            {"status_id": 3, "stdout": "5\n"},
            {"status_id": 3, "stdout": "14\n"},
        ]

        response = self.client.post(
            self.url,
            {"code": "def add(a, b): return 5"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json()["passed"])
        self.assertEqual(response.json()["xp_awarded"], 0)
        self.assertEqual(execute.call_count, 2)

        self.progress.refresh_from_db()
        self.assertIsNone(self.progress.completed_at)
        self.assertFalse(
            StudentProgress.objects.filter(student=self.student).exists()
        )
