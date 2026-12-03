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
    def test_missing_solution(self, grade):
        self.exercise["reference_solution"] = ""

        with self.assertRaises(ExerciseValidationError):
            validate_reference_solution(self.exercise)

        grade.assert_not_called()
