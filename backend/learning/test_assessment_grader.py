"""Tests for grading lesson exercises through Judge0."""

from unittest.mock import patch

from django.test import SimpleTestCase

from .assessment_grader import (
    AssessmentConfigurationError,
    grade_lesson_code,
)


class AssessmentGraderTests(SimpleTestCase):

    @patch("learning.assessment_grader.execute_python")
    def test_function_requires_explicit_teaching_calls(self, execute):
        execute.return_value = {"status_id": 3, "stdout": '{"__pylearn_result_type__":"tuple","value":["Sam","int","Age next year: 31"]}\n'}
        tests = [{"type": "function", "function_name": "convert_and_describe",
                  "args": ["Sam", "30", "1.75"],
                  "expected": ["Sam", "int", "Age next year: 31"],
                  "expected_type": "tuple", "required_calls": ["int", "float", "type"]}]
        wrong = 'def convert_and_describe(name, age_text, height_text):\n    age = int(age_text)\n    return name, "int", f"Age next year: {age + 1}"'
        self.assertFalse(grade_lesson_code(wrong, tests))
        self.assertEqual(execute.call_count, 0)
        right = 'def convert_and_describe(name, age_text, height_text):\n    age = int(age_text)\n    height = float(height_text)\n    return name, type(age).__name__, f"Age next year: {age + 1}"'
        self.assertTrue(grade_lesson_code(right, tests))


    @patch("learning.assessment_grader.execute_python")
    def test_print_variable_requires_direct_print(self, execute):
        execute.return_value = {"status_id": 3, "stdout": "20\n"}
        cases = [{
            "type": "output",
            "expected_output": "20\n",
            "required_concepts": [
                {"type": "print_variable", "name": "total_cost"},
            ],
        }]

        self.assertFalse(grade_lesson_code(
            'total_cost = 20\nprint("Result:", total_cost)', cases
        ))
        self.assertFalse(grade_lesson_code(
            'total_cost = 20\nprint(20)', cases
        ))
        self.assertTrue(grade_lesson_code(
            'total_cost = 20\nprint(total_cost)', cases
        ))


    @patch("learning.assessment_grader.execute_python")
    def test_required_variable_must_be_used(self, execute):
        execute.return_value = {
            "status_id": 3,
            "stdout": "helsinki\\n",
        }

        cases = [{
            "expected_output": "helsinki",
            "required_concepts": [
                {"type": "variable_assignment", "name": "city"}
            ],
        }]

        self.assertFalse(
            grade_lesson_code(
                'city = "London"\nprint("helsinki")',
                cases,
            )
        )

    @patch("learning.assessment_grader.execute_python")
    def test_required_variable_assignment(self, execute):
        execute.return_value = {
            "status_id": 3,
            "stdout": "helsinki\n",
        }

        cases = [{
            "expected_output": "helsinki",
            "required_concepts": [
                {"type": "variable_assignment", "name": "city"}
            ],
        }]

        self.assertFalse(
            grade_lesson_code('print("helsinki")', cases)
        )

        self.assertTrue(
            grade_lesson_code(
                'city = "helsinki"\nprint(city)',
                cases,
            )
        )

    @patch("learning.assessment_grader.execute_python")
    def test_correct_output(self, execute):
        execute.return_value = {
            "status_id": 3,
            "stdout": "Hello\n",
        }

        passed = grade_lesson_code(
            'print("Hello")',
            [{"expected_output": "Hello"}],
        )

        self.assertTrue(passed)
        self.assertEqual(execute.call_count, 1)

    @patch("learning.assessment_grader.execute_python")
    def test_wrong_output(self, execute):
        execute.return_value = {
            "status_id": 3,
            "stdout": "Wrong\n",
        }

        passed = grade_lesson_code(
            'print("Wrong")',
            [{"expected_output": "Hello"}],
        )

        self.assertFalse(passed)

    @patch("learning.assessment_grader.execute_python")
    def test_all_function_cases_pass(self, execute):
        execute.side_effect = [
            {"status_id": 3, "stdout": "5\n"},
            {"status_id": 3, "stdout": "15\n"},
        ]

        cases = [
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

        passed = grade_lesson_code(
            "def add(a, b): return a + b",
            cases,
        )

        self.assertTrue(passed)
        self.assertEqual(execute.call_count, 2)

    @patch("learning.assessment_grader.execute_python")
    def test_second_hidden_case_fails(self, execute):
        execute.side_effect = [
            {"status_id": 3, "stdout": "5\n"},
            {"status_id": 3, "stdout": "14\n"},
        ]

        cases = [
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

        passed = grade_lesson_code(
            "def add(a, b): return a + b",
            cases,
        )

        self.assertFalse(passed)
        self.assertEqual(execute.call_count, 2)

    @patch("learning.assessment_grader.execute_python")
    def test_multiple_output_cases_rejected(self, execute):
        with self.assertRaises(AssessmentConfigurationError):
            grade_lesson_code(
                "print(5)",
                [
                    {"expected_output": "5"},
                    {"expected_output": "10"},
                ],
            )

        execute.assert_not_called()

    @patch("learning.assessment_grader.execute_python")
    def test_invalid_tests_rejected(self, execute):
        with self.assertRaises(AssessmentConfigurationError):
            grade_lesson_code("print(5)", [])

        execute.assert_not_called()


    def test_personal_variable_values_accepted(self):
        cases = [{
            "type": "variable_print_types",
            "variables": [
                {"name": "name", "type": "str"},
                {"name": "age", "type": "int"},
                {"name": "height", "type": "float"},
            ],
        }]

        code = (
            'name = "Ghan"\n'
            'age = 24\n'
            'height = 5.6\n'
            'print(name)\n'
            'print(age)\n'
            'print(height)\n'
        )

        with patch(
            "learning.assessment_grader.execute_python",
            return_value={
                "status_id": 3,
                "stdout": "Ghan\n24\n5.6\n",
            },
        ):
            self.assertTrue(grade_lesson_code(code, cases))

    def test_personal_string_value_accepted(self):
        cases = [{
            "type": "variable_print_types",
            "variables": [{"name": "city", "type": "str"}],
        }]

        with patch(
            "learning.assessment_grader.execute_python",
            return_value={"status_id": 3, "stdout": "Espoo\n"},
        ):
            self.assertTrue(
                grade_lesson_code('city = "Espoo"\nprint(city)', cases)
            )

    def test_personal_variable_wrong_type_rejected(self):
        cases = [{
            "type": "variable_print_types",
            "variables": [
                {"name": "name", "type": "str"},
                {"name": "age", "type": "int"},
                {"name": "height", "type": "float"},
            ],
        }]

        code = (
            'name = "Ghan"\\n'
            'age = "24"\\n'
            'height = 5.6\\n'
            'print(name)\\n'
            'print(age)\\n'
            'print(height)\\n'
        )

        with patch(
            "learning.assessment_grader.execute_python"
        ) as execute:
            self.assertFalse(grade_lesson_code(code, cases))
            execute.assert_not_called()

    def test_personal_variable_wrong_order_rejected(self):
        cases = [{
            "type": "variable_print_types",
            "variables": [
                {"name": "name", "type": "str"},
                {"name": "age", "type": "int"},
            ],
        }]

        code = (
            'name = "Ghan"\\n'
            'age = 24\\n'
            'print(age)\\n'
            'print(name)\\n'
        )

        with patch(
            "learning.assessment_grader.execute_python"
        ) as execute:
            self.assertFalse(grade_lesson_code(code, cases))
            execute.assert_not_called()

    def test_personal_variable_hardcoded_print_rejected(self):
        cases = [{
            "type": "variable_print_types",
            "variables": [{"name": "city", "type": "str"}],
        }]

        with patch(
            "learning.assessment_grader.execute_python"
        ) as execute:
            self.assertFalse(
                grade_lesson_code(
                    'city = "Espoo"\\nprint("Helsinki")',
                    cases,
                )
            )
            execute.assert_not_called()

    def test_personal_variable_runtime_failure_rejected(self):
        cases = [{
            "type": "variable_print_types",
            "variables": [{"name": "city", "type": "str"}],
        }]

        with patch(
            "learning.assessment_grader.execute_python",
            return_value={
                "status_id": 11,
                "stdout": "",
                "stderr": "Execution failed",
            },
        ):
            self.assertFalse(
                grade_lesson_code(
                    'city = "Espoo"\\nprint(city)',
                    cases,
                )
            )



class ConversionContractTests(SimpleTestCase):
    @patch("learning.assessment_grader.execute_python")
    def test_conversion_requires_real_int_call(self, execute):
        execute.return_value = {"status_id": 3, "stdout": "24\n"}
        cases = [{"type": "output", "expected_output": "24\n", "required_concepts": [
            {"type": "int_conversion", "name": "age_number"},
        ]}]
        self.assertFalse(grade_lesson_code('age_number = 24\nprint(age_number)', cases))
        self.assertTrue(grade_lesson_code('age_text = "24"\nage_number = int(age_text)\nprint(age_number)', cases))

    def test_conversion_question_rejected_with_variable_only_tests(self):
        from .exercise_validation import ExerciseValidationError, validate_reference_solution
        exercise = {
            "instructions": "Convert your age to an integer and print it.",
            "reference_solution": 'age = 24\nprint(age)',
            "test_cases": [{"type": "variable_print_types", "variables": [
                {"name": "age", "type": "int"},
            ]}],
        }
        with self.assertRaises(ExerciseValidationError):
            validate_reference_solution(exercise)


class VariablePrintTemplateGradingTests(SimpleTestCase):
    def setUp(self):
        self.cases = [{
            "type": "variable_print_template",
            "variables": [{"name": "name", "type": "str"}],
            "lines": [{"text": "Welcome,"}, {"variable": "name"}],
        }]

    @patch("learning.assessment_grader.execute_python")
    def test_student_chosen_name_passes(self, execute):
        execute.return_value = {"status_id": 3, "stdout": "Welcome,\nBaidehi\n"}
        code = 'name = "Baidehi"\nprint("Welcome,")\nprint(name)'
        self.assertTrue(grade_lesson_code(code, self.cases))

    @patch("learning.assessment_grader.execute_python")
    def test_different_name_passes(self, execute):
        execute.return_value = {"status_id": 3, "stdout": "Welcome,\nAlice\n"}
        code = 'name = "Alice"\nprint("Welcome,")\nprint(name)'
        self.assertTrue(grade_lesson_code(code, self.cases))

    @patch("learning.assessment_grader.execute_python")
    def test_wrong_greeting_rejected(self, execute):
        code = 'name = "Baidehi"\nprint("welcome,")\nprint(name)'
        self.assertFalse(grade_lesson_code(code, self.cases))
        execute.assert_not_called()

    @patch("learning.assessment_grader.execute_python")
    def test_hardcoded_name_rejected(self, execute):
        code = 'name = "Baidehi"\nprint("Welcome,")\nprint("Baidehi")'
        self.assertFalse(grade_lesson_code(code, self.cases))
        execute.assert_not_called()

    @patch("learning.assessment_grader.execute_python")
    def test_wrong_variable_type_rejected(self, execute):
        code = 'name = 123\nprint("Welcome,")\nprint(name)'
        self.assertFalse(grade_lesson_code(code, self.cases))
        execute.assert_not_called()

    @patch("learning.assessment_grader.execute_python")
    def test_runtime_failure_rejected(self, execute):
        execute.return_value = {"status_id": 11, "stdout": ""}
        code = 'name = "Baidehi"\nprint("Welcome,")\nprint(name)'
        self.assertFalse(grade_lesson_code(code, self.cases))

    @patch("learning.assessment_grader.execute_python")
    def test_free_practice_accepts_alternative_algorithms(self, execute):
        cases = [
            {"type": "function", "function_name": "sum_even",
             "args": [[1, 2, 3, 4]], "expected": 6},
            {"type": "function", "function_name": "sum_even",
             "args": [[2, 4, 6]], "expected": 12},
            {"type": "function", "function_name": "sum_even",
             "args": [[]], "expected": 0},
        ]

        solutions = [
            """
def sum_even(numbers):
    return sum(n for n in numbers if n % 2 == 0)
""",
            """
def sum_even(numbers):
    total = 0
    for number in numbers:
        if number % 2 == 0:
            total += number
    return total
""",
        ]

        for solution in solutions:
            with self.subTest(solution=solution):
                execute.reset_mock()
                execute.side_effect = [
                    {"status_id": 3, "stdout": "6\n"},
                    {"status_id": 3, "stdout": "12\n"},
                    {"status_id": 3, "stdout": "0\n"},
                ]
                self.assertTrue(grade_lesson_code(solution, cases))
                self.assertEqual(execute.call_count, 3)

    @patch("learning.assessment_grader.execute_python")
    def test_free_practice_rejects_failed_edge_case(self, execute):
        cases = [
            {"type": "function", "function_name": "sum_even",
             "args": [[1, 2, 3, 4]], "expected": 6},
            {"type": "function", "function_name": "sum_even",
             "args": [[]], "expected": 0},
        ]

        execute.side_effect = [
            {"status_id": 3, "stdout": "6\n"},
            {"status_id": 3, "stdout": "1\n"},
        ]

        self.assertFalse(
            grade_lesson_code(
                "def sum_even(numbers): return sum(numbers)",
                cases,
            )
        )
        self.assertEqual(execute.call_count, 2)


class StructuredConceptRegressionTests(SimpleTestCase):
    @patch("learning.assessment_grader.execute_python")
    def test_wrong_values_and_hardcoded_total_rejected(self, execute):
        execute.return_value = {"status_id": 3, "stdout": "Notebook\n20\n"}
        cases = [{"type": "output", "expected_output": "Notebook\n20\n", "required_concepts": [
            {"type": "variable_value", "name": "price", "value": 5},
            {"type": "variable_value", "name": "quantity", "value": 4},
            {"type": "binary_operation", "name": "total_cost", "operator": "multiply", "operands": ["price", "quantity"]},
            {"type": "print_variable", "name": "total_cost"},
        ]}]
        wrong = 'price = 100\nquantity = 200\ntotal_cost = 0\nprint("Notebook")\nprint(20)'
        self.assertFalse(grade_lesson_code(wrong, cases))
        correct = 'price = 5\nquantity = 4\ntotal_cost = quantity * price\nprint("Notebook")\nprint(total_cost)'
        self.assertTrue(grade_lesson_code(correct, cases))

    @patch("learning.assessment_grader.execute_python")
    def test_hardcoded_addition_rejected(self, execute):
        execute.return_value = {"status_id": 3, "stdout": "15\n"}
        cases = [{"expected_output": "15\n", "required_concepts": [
            {"type": "variable_value", "name": "a", "value": 10},
            {"type": "variable_value", "name": "b", "value": 5},
            {"type": "binary_operation", "name": "result", "operator": "add", "operands": ["a", "b"]},
            {"type": "print_variable", "name": "result"},
        ]}]
        self.assertFalse(grade_lesson_code('print(15)', cases))
        self.assertTrue(grade_lesson_code('a=10\nb=5\nresult=b+a\nprint(result)', cases))

    @patch("learning.assessment_grader.execute_python")
    def test_wrong_favorite_food_rejected(self, execute):
        execute.return_value = {"status_id": 3, "stdout": "pizza\n"}
        cases = [{"expected_output": "pizza\n", "required_concepts": [
            {"type": "variable_value", "name": "favorite_food", "value": "pizza"},
            {"type": "print_variable", "name": "favorite_food"},
        ]}]
        self.assertFalse(grade_lesson_code("favorite_food='burger'\nprint('pizza')", cases))
        self.assertTrue(grade_lesson_code("favorite_food='pizza'\nprint(favorite_food)", cases))
