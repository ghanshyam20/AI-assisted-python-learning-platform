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


class GeneratedCalculationContractTests(SimpleTestCase):
    @patch("learning.exercise_validation.grade_lesson_code")
    def test_multi_step_output_is_rejected_before_execution(self, grade):
        exercise = {
            "instructions": "Multiply three prices by quantities and add the costs.",
            "reference_solution": "a=5\nb=2\nc=7\nd=3\ntotal=a*b+c*d\nprint(total)",
            "test_cases": [{"type": "output", "expected_output": "31\n", "required_concepts": []}],
        }
        with self.assertRaisesRegex(ExerciseValidationError, "Multi-step"):
            validate_reference_solution(exercise)
        grade.assert_not_called()

    @patch("learning.exercise_validation.grade_lesson_code")
    def test_single_arithmetic_without_concept_is_rejected(self, grade):
        exercise = {
            "instructions": "Print the sum of a and b.",
            "reference_solution": "a=2\nb=3\nprint(a+b)",
            "test_cases": [{"type": "output", "expected_output": "5\n", "required_concepts": []}],
        }
        with self.assertRaisesRegex(ExerciseValidationError, "operation check"):
            validate_reference_solution(exercise)
        grade.assert_not_called()

    @patch("learning.exercise_validation.grade_lesson_code", return_value=True)
    def test_single_supported_arithmetic_is_accepted(self, grade):
        exercise = {
            "instructions": "Multiply price and quantity and print total.",
            "reference_solution": "price=5\nquantity=4\ntotal=price*quantity\nprint(total)",
            "test_cases": [{"type": "output", "expected_output": "20\n", "required_concepts": [
                {"type": "binary_operation", "name": "total", "operator": "multiply", "operands": ["price", "quantity"]},
                {"type": "print_variable", "name": "total"},
            ]}],
        }
        self.assertTrue(validate_reference_solution(exercise))
        grade.assert_called_once()

    @patch("learning.exercise_validation.grade_lesson_code", return_value=True)
    def test_function_contract_accepts_multiple_cases(self, grade):
        exercise = {
            "instructions": "Write total(prices, quantities) to return their sum of products.",
            "reference_solution": "def total(prices, quantities):\n    return sum(a*b for a,b in zip(prices, quantities))",
            "test_cases": [
                {"type": "function", "function_name": "total", "args": [[5, 12, 7.5], [2, 1, 4]], "expected": 52.0},
                {"type": "function", "function_name": "total", "args": [[2], [3]], "expected": 6},
                {"type": "function", "function_name": "total", "args": [[], []], "expected": 0},
            ],
        }
        self.assertTrue(validate_reference_solution(exercise))
        grade.assert_called_once()

    @patch("learning.exercise_validation.grade_lesson_code", return_value=True)
    def test_discards_conversion_rejected(self, grade):
        exercise = {
            "instructions": "Convert height_text to float and return the age next year.",
            "reference_solution": "def solve(age_text, height_text):\n    age = int(age_text)\n    height = float(height_text)\n    return age + 1",
            "test_cases": [{"type": "function", "function_name": "solve", "args": ["30", "1.75"], "expected": 31}],
        }
        with self.assertRaisesRegex(ExerciseValidationError, "discarded"):
            validate_reference_solution(exercise)
        grade.assert_not_called()
