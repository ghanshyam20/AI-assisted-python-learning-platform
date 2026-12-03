"""Tests for preparing isolated Python function assessments."""

import ast

from django.test import SimpleTestCase

from .function_grading import build_function_test_code


class FunctionGradingTests(SimpleTestCase):

    def test_builds_valid_python(self):
        code = build_function_test_code(
            "def add(a, b):\n    return a + b",
            "add",
            [2, 3],
        )
        ast.parse(code)
        self.assertIn("arguments = json.loads(", code)

    def test_different_inputs_produce_different_programs(self):
        student_code = "def add(a, b):\n    return a + b"

        first = build_function_test_code(
            student_code, "add", [2, 3]
        )
        second = build_function_test_code(
            student_code, "add", [10, 5]
        )

        self.assertNotEqual(first, second)

    def test_rejects_invalid_function_name(self):
        with self.assertRaises(ValueError):
            build_function_test_code(
                "pass", "add(); print('unsafe')", [2, 3]
            )

    def test_rejects_invalid_arguments(self):
        with self.assertRaises(ValueError):
            build_function_test_code(
                "def add(a, b): return a + b",
                "add",
                "2, 3",
            )

    def test_student_code_is_stored_as_data(self):
        code = build_function_test_code(
            "print('hello')",
            "solve",
            [],
        )
        ast.parse(code)
        self.assertIn("source = ", code)
        self.assertIn("compile(source, '<student>', 'exec')", code)
