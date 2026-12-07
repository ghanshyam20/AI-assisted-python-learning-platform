"""Tests for generated exercise grading formats."""

from django.test import SimpleTestCase

from .grading_schema import (
    InvalidGradingSchema,
    validate_test_cases,
)


class GradingSchemaTests(SimpleTestCase):

    def test_beginner_output_format(self):
        cases = [{"expected_output": "Hello"}]
        self.assertEqual(validate_test_cases(cases), "output")

    def test_function_format(self):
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
        self.assertEqual(validate_test_cases(cases), "function")

    def test_empty_tests_rejected(self):
        with self.assertRaises(InvalidGradingSchema):
            validate_test_cases([])

    def test_missing_expected_output_rejected(self):
        with self.assertRaises(InvalidGradingSchema):
            validate_test_cases([{"type": "output"}])

    def test_mixed_formats_rejected(self):
        with self.assertRaises(InvalidGradingSchema):
            validate_test_cases([
                {"expected_output": "5"},
                {
                    "type": "function",
                    "function_name": "add",
                    "args": [2, 3],
                    "expected": 5,
                },
            ])

    def test_unknown_format_rejected(self):
        with self.assertRaises(InvalidGradingSchema):
            validate_test_cases([
                {"type": "unknown", "expected_output": "5"}
            ])

    def test_multiple_output_cases(self):
        cases = [
            {"type": "output", "expected_output": "5"},
            {"type": "output", "expected_output": "10"},
        ]
        self.assertEqual(validate_test_cases(cases), "output")

    def test_too_many_cases_rejected(self):
        cases = [
            {"type": "output", "expected_output": "5"}
            for _ in range(11)
        ]
        with self.assertRaises(InvalidGradingSchema):
            validate_test_cases(cases)


class VariablePrintTemplateSchemaTests(SimpleTestCase):
    def test_fixed_text_and_personal_value(self):
        cases = [{
            "type": "variable_print_template",
            "variables": [{"name": "name", "type": "str"}],
            "lines": [{"text": "Welcome,"}, {"variable": "name"}],
        }]
        self.assertEqual(validate_test_cases(cases), "variable_print_template")

    def test_unknown_variable_rejected(self):
        cases = [{
            "type": "variable_print_template",
            "variables": [{"name": "name", "type": "str"}],
            "lines": [{"text": "Welcome,"}, {"variable": "city"}],
        }]
        with self.assertRaises(InvalidGradingSchema):
            validate_test_cases(cases)


class StructuredConceptSchemaTests(SimpleTestCase):
    def test_structured_requirements_accepted(self):
        cases = [{"expected_output": "20", "required_concepts": [
            {"type": "variable_value", "name": "price", "value": 5},
            {"type": "binary_operation", "name": "total", "operator": "multiply", "operands": ["price", "quantity"]},
            {"type": "print_variable", "name": "total"},
        ]}]
        self.assertEqual(validate_test_cases(cases), "output")

    def test_invalid_operation_rejected(self):
        cases = [{"expected_output": "20", "required_concepts": [
            {"type": "binary_operation", "name": "total", "operator": "execute", "operands": ["price", "quantity"]},
        ]}]
        with self.assertRaises(InvalidGradingSchema):
            validate_test_cases(cases)

    def test_function_type_and_calls_contract(self):
        case = {"type": "function", "function_name": "convert", "args": ["21"],
                "expected": [21], "expected_type": "tuple", "required_calls": ["int", "type"]}
        self.assertEqual(validate_test_cases([case]), "function")
        case["required_calls"] = ["eval"]
        with self.assertRaises(InvalidGradingSchema):
            validate_test_cases([case])


class UnsupportedGeneratedConceptTests(SimpleTestCase):
    def test_error_identifies_unsupported_ai_concept(self):
        cases = [{
            "type": "output",
            "expected_output": "5\n",
            "required_concepts": [{"type": "arithmetic_operation", "name": "total"}],
        }]
        with self.assertRaisesRegex(InvalidGradingSchema, "arithmetic_operation"):
            validate_test_cases(cases)

    def test_rejects_object_instead_of_concept_list(self):
        cases = [{
            "type": "output",
            "expected_output": "5\n",
            "required_concepts": {"type": "variable_assignment", "name": "total"},
        }]
        with self.assertRaisesRegex(InvalidGradingSchema, "array"):
            validate_test_cases(cases)
