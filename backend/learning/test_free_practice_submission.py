"""Tests for independent coding practice submissions."""

from unittest.mock import patch

from .exercise_validation import ExerciseValidationError

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import (
    Chapter,
    Exercise,
    ExerciseAttempt,
    Lesson,
    StudentProgress,
)


class FreePracticeSubmissionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.student = User.objects.create_user(
            email="free-practice-student@example.com",
            password="test-password-123",
        )
        cls.other_student = User.objects.create_user(
            email="other-practice-student@example.com",
            password="test-password-123",
        )

    def setUp(self):
        self.client.force_login(self.student)

        self.exercise = Exercise.objects.create(
            student=self.student,
            topic="variables",
            difficulty="beginner",
            title="Print a number",
            instructions="Print the number 10.",
            starter_code="",
            reference_solution="print(10)",
            test_cases=[{"expected_output": "10"}],
            hints=["Use print", "Print the number", "print(10)"],
        )

        self.url = reverse(
            "free-practice-submit",
            kwargs={"exercise_id": self.exercise.id},
        )

    @patch("learning.exercise_views.submission_feedback", return_value="Good work.")
    @patch("learning.assessment_grader.execute_python")
    def test_correct_answer_awards_three_xp(self, execute, feedback):
        execute.return_value = {"status_id": 3, "stdout": "10\n"}

        response = self.client.post(self.url, {"code": "print(10)"})

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["passed"])
        self.assertEqual(response.json()["xp_awarded"], 3)
        self.assertEqual(response.json()["feedback"], "Good work.")

        self.exercise.refresh_from_db()
        self.assertIsNotNone(self.exercise.completed_at)
        self.assertEqual(self.exercise.saved_code, "print(10)")
        self.assertEqual(
            StudentProgress.objects.get(student=self.student).xp, 3
        )

        attempt = ExerciseAttempt.objects.get(exercise=self.exercise)
        self.assertTrue(attempt.passed)
        self.assertEqual(attempt.xp_awarded, 3)

    @patch("learning.exercise_views.submission_feedback", return_value="Try again.")
    @patch("learning.assessment_grader.execute_python")
    def test_wrong_answer_is_saved_without_xp(self, execute, feedback):
        execute.return_value = {"status_id": 3, "stdout": "9\n"}

        response = self.client.post(self.url, {"code": "print(9)"})

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json()["passed"])
        self.assertEqual(response.json()["xp_awarded"], 0)

        self.exercise.refresh_from_db()
        self.assertIsNone(self.exercise.completed_at)
        self.assertEqual(self.exercise.saved_code, "print(9)")
        self.assertEqual(ExerciseAttempt.objects.count(), 1)

    @patch("learning.exercise_views.submission_feedback", return_value="Good work.")
    @patch("learning.assessment_grader.execute_python")
    def test_hint_levels_control_xp(self, execute, feedback):
        execute.return_value = {"status_id": 3, "stdout": "10\n"}

        for hint_level, expected_xp in [(1, 2), (2, 1), (3, 0)]:
            with self.subTest(hint_level=hint_level):
                exercise = Exercise.objects.create(
                    student=self.student,
                    topic="variables",
                    difficulty="beginner",
                    title="Print a number",
                    instructions="Print 10.",
                    test_cases=[{"expected_output": "10"}],
                    hint_level=hint_level,
                )
                url = reverse(
                    "free-practice-submit",
                    kwargs={"exercise_id": exercise.id},
                )

                response = self.client.post(url, {"code": "print(10)"})

                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json()["xp_awarded"], expected_xp)

    @patch("learning.exercise_views.submission_feedback", return_value="Good work.")
    @patch("learning.assessment_grader.execute_python")
    def test_completed_exercise_cannot_award_xp_twice(self, execute, feedback):
        execute.return_value = {"status_id": 3, "stdout": "10\n"}

        first = self.client.post(self.url, {"code": "print(10)"})
        second = self.client.post(self.url, {"code": "print(10)"})

        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 409)
        self.assertEqual(ExerciseAttempt.objects.count(), 1)
        self.assertEqual(
            StudentProgress.objects.get(student=self.student).xp, 3
        )

    def test_cannot_submit_another_students_exercise(self):
        self.exercise.student = self.other_student
        self.exercise.save(update_fields=["student"])

        response = self.client.post(self.url, {"code": "print(10)"})

        self.assertEqual(response.status_code, 404)
        self.assertEqual(ExerciseAttempt.objects.count(), 0)

    def test_cannot_submit_lesson_exercise_through_free_practice(self):
        chapter = Chapter.objects.create(
            title="Python Basics",
            published=True,
        )
        lesson = Lesson.objects.create(
            chapter=chapter,
            title="Variables",
            slug="free-practice-security-test",
            published=True,
        )

        self.exercise.lesson = lesson
        self.exercise.save(update_fields=["lesson"])

        response = self.client.post(self.url, {"code": "print(10)"})

        self.assertEqual(response.status_code, 404)

    def test_empty_code_is_rejected(self):
        response = self.client.post(self.url, {"code": ""})

        self.assertEqual(response.status_code, 400)
        self.assertEqual(ExerciseAttempt.objects.count(), 0)

    def test_anonymous_student_cannot_submit(self):
        self.client.logout()

        response = self.client.post(self.url, {"code": "print(10)"})

        self.assertIn(response.status_code, (401, 403))
        self.assertEqual(ExerciseAttempt.objects.count(), 0)



class FreePracticeHistoryTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.student = User.objects.create_user(
            email="history-student@example.com",
            password="test-password-123",
        )
        self.other_student = User.objects.create_user(
            email="history-other@example.com",
            password="test-password-123",
        )
        self.client.force_login(self.student)
        self.url = reverse("free-practice-history")

    def test_history_includes_question_code_feedback_and_xp(self):
        exercise = Exercise.objects.create(
            student=self.student,
            topic="loops",
            difficulty="beginner",
            title="Count to three",
            instructions="Print numbers from 1 to 3.",
            hint_level=1,
        )
        ExerciseAttempt.objects.create(
            student=self.student,
            exercise=exercise,
            submitted_code="print(1)",
            passed=False,
            feedback="Try a loop.",
            xp_awarded=0,
        )
        ExerciseAttempt.objects.create(
            student=self.student,
            exercise=exercise,
            submitted_code="for n in range(1, 4): print(n)",
            passed=True,
            feedback="Good work.",
            xp_awarded=2,
        )

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["total_exercises"], 1)
        self.assertEqual(data["total_attempts"], 2)
        self.assertEqual(data["practice_xp"], 2)

        record = data["exercises"][0]
        self.assertEqual(record["title"], "Count to three")
        self.assertEqual(record["hint_level"], 1)
        self.assertEqual(record["xp_awarded"], 2)
        self.assertEqual(record["attempts"][0]["feedback"], "Good work.")
        self.assertEqual(record["attempts"][1]["submitted_code"], "print(1)")

    def test_history_excludes_other_students_exercises(self):
        Exercise.objects.create(
            student=self.other_student,
            topic="loops",
            difficulty="beginner",
            title="Private exercise",
            instructions="Private instructions.",
        )

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["total_exercises"], 0)

    def test_history_requires_login(self):
        self.client.logout()

        response = self.client.get(self.url)

        self.assertIn(response.status_code, (401, 403))


class FreePracticeGenerationTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.student = User.objects.create_user(
            email="generation-student@example.com",
            password="test-password-123",
        )
        self.client.force_login(self.student)
        self.url = reverse("generate-exercise")
        self.content = {
            "title": "Sum even numbers",
            "instructions": (
                "Write sum_even(numbers) returning the sum of even integers."
            ),
            "starter_code": "def sum_even(numbers):\n    pass",
            "reference_solution": (
                "def sum_even(numbers):\n"
                "    return sum(n for n in numbers if n % 2 == 0)"
            ),
            "test_cases": [
                {"type": "function", "function_name": "sum_even",
                 "args": [[1, 2, 3, 4]], "expected": 6},
                {"type": "function", "function_name": "sum_even",
                 "args": [[2, 4, 6]], "expected": 12},
                {"type": "function", "function_name": "sum_even",
                 "args": [[]], "expected": 0},
            ],
            "hints": ["Use a loop", "Check even numbers", "Use modulo"],
        }

    @patch("learning.exercise_views.finish_ai_request")
    @patch("learning.exercise_views.reserve_ai_request")
    @patch("learning.exercise_views.validate_reference_solution")
    @patch("learning.exercise_views.generate_exercise")
    def test_function_challenge_saved_without_lesson(
        self, generate, validate, reserve, finish
    ):
        generate.return_value = self.content
        reserve.return_value = object()

        response = self.client.post(
            self.url, {"topic": "loops", "difficulty": "intermediate"}
        )

        self.assertEqual(response.status_code, 201)
        generate.assert_called_once_with("loops", "intermediate")
        validate.assert_called_once_with(self.content)

        exercise = Exercise.objects.get(id=response.json()["id"])
        self.assertIsNone(exercise.lesson_id)
        self.assertEqual(exercise.topic, "loops")
        self.assertEqual(exercise.difficulty, "intermediate")
        self.assertEqual(len(exercise.test_cases), 3)
        self.assertNotIn("reference_solution", response.json())
        self.assertNotIn("test_cases", response.json())
        finish.assert_called_once_with(reserve.return_value, succeeded=True)

    @patch("learning.exercise_views.finish_ai_request")
    @patch("learning.exercise_views.reserve_ai_request")
    @patch("learning.exercise_views.validate_reference_solution")
    @patch("learning.exercise_views.generate_exercise")
    def test_invalid_generation_retries_before_saving(
        self, generate, validate, reserve, finish
    ):
        generate.return_value = self.content
        reserve.return_value = object()
        validate.side_effect = [
            ExerciseValidationError("Invalid reference solution"),
            None,
        ]

        response = self.client.post(
            self.url, {"topic": "functions", "difficulty": "advanced"}
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(generate.call_count, 2)
        self.assertEqual(validate.call_count, 2)
        self.assertEqual(
            Exercise.objects.filter(student=self.student).count(), 1
        )
        finish.assert_called_once_with(reserve.return_value, succeeded=True)

    @patch("learning.exercise_views.finish_ai_request")
    @patch("learning.exercise_views.reserve_ai_request")
    @patch("learning.exercise_views.validate_reference_solution")
    @patch("learning.exercise_views.generate_exercise")
    def test_three_invalid_generations_save_nothing(
        self, generate, validate, reserve, finish
    ):
        generate.return_value = self.content
        reserve.return_value = object()
        validate.side_effect = ExerciseValidationError(
            "Reference solution failed"
        )

        response = self.client.post(
            self.url, {"topic": "loops", "difficulty": "advanced"}
        )

        self.assertEqual(response.status_code, 503)
        self.assertEqual(generate.call_count, 3)
        self.assertFalse(
            Exercise.objects.filter(student=self.student).exists()
        )
        finish.assert_called_once_with(reserve.return_value, succeeded=False)

    def test_invalid_topic_rejected_without_generation(self):
        response = self.client.post(
            self.url, {"topic": "unknown", "difficulty": "beginner"}
        )
        self.assertEqual(response.status_code, 400)
