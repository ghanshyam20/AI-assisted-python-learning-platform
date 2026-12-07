"""Tests for validating AI-generated exercise solutions."""

from unittest.mock import patch

from django.test import SimpleTestCase

from .exercise_validation import (
    ExerciseValidationError,
    validate_reference_solution,
)
from .judge0_client import Judge0Error


class ExerciseValidationTests(SimpleTestCase):

    def setUp(self):
        self.exercise = {
            "reference_solution": "print(10)",
            "test_cases": [{"expected_output": "10"}],
        }

    @patch("learning.exercise_validation.grade_lesson_code")
    def test_correct_solution(self, grade):
        grade.return_value = True

        self.assertTrue(
            validate_reference_solution(self.exercise)
        )
        grade.assert_called_once_with(
            "print(10)",
            [{"expected_output": "10"}],
        )

    @patch("learning.exercise_validation.grade_lesson_code")
    def test_incorrect_solution(self, grade):
        grade.return_value = False

        with self.assertRaises(ExerciseValidationError):
            validate_reference_solution(self.exercise)

    @patch("learning.exercise_validation.grade_lesson_code")
    def test_judge0_unavailable(self, grade):
        grade.side_effect = Judge0Error("Unavailable")

        with self.assertRaises(ExerciseValidationError):
            validate_reference_solution(self.exercise)

    @patch("learning.exercise_validation.grade_lesson_code")
    def test_personal_name_cannot_require_alice(self, grade):
        exercise = {
            "instructions": (
                "Assign your own name to name and print Welcome, "
                "followed by your name on the next line."
            ),
            "reference_solution": 'name = "Alice"\nprint("Welcome,")\nprint(name)',
            "test_cases": [{
                "type": "output",
                "expected_output": "Welcome,\nAlice\n",
                "required_concepts": [{"type": "variable_assignment", "name": "name"}],
            }],
        }
        with self.assertRaisesRegex(ExerciseValidationError, "student-chosen"):
            validate_reference_solution(exercise)
        grade.assert_not_called()

    @patch("learning.exercise_validation.grade_lesson_code", return_value=True)
    def test_specified_name_can_use_exact_output(self, grade):
        exercise = {
            "instructions": 'Assign the exact string "Alice" to name and print it.',
            "reference_solution": 'name = "Alice"\nprint(name)',
            "test_cases": [{"type": "output", "expected_output": "Alice\n"}],
        }
        self.assertTrue(validate_reference_solution(exercise))
        grade.assert_called_once()

    @patch("learning.exercise_validation.grade_lesson_code")
    def test_missing_solution(self, grade):
        self.exercise["reference_solution"] = ""

        with self.assertRaises(ExerciseValidationError):
            validate_reference_solution(self.exercise)

        grade.assert_not_called()
