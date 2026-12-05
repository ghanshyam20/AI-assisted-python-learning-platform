"""Tests for comparing isolated function execution results."""

from django.test import SimpleTestCase

from .grading_results import function_result_matches


class FunctionResultTests(SimpleTestCase):

    def test_correct_number(self):
        result = {"status_id": 3, "stdout": "5\n"}
        self.assertTrue(function_result_matches(result, 5))

    def test_wrong_number(self):
        result = {"status_id": 3, "stdout": "6\n"}
        self.assertFalse(function_result_matches(result, 5))

    def test_boolean_is_not_number(self):
        result = {"status_id": 3, "stdout": "true\n"}
        self.assertFalse(function_result_matches(result, 1))

    def test_correct_list(self):
        result = {"status_id": 3, "stdout": "[1, 2, 3]\n"}
        self.assertTrue(function_result_matches(result, [1, 2, 3]))

    def test_execution_failure(self):
        result = {"status_id": 11, "stdout": ""}
        self.assertFalse(function_result_matches(result, 5))

    def test_invalid_json(self):
        result = {"status_id": 3, "stdout": "not-json"}
        self.assertFalse(function_result_matches(result, 5))

    def test_missing_output(self):
        result = {"status_id": 3, "stdout": None}
        self.assertFalse(function_result_matches(result, 5))
