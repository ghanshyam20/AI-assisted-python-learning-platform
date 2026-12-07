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

    def test_float_rounding_is_accepted(self):
        result = {"status_id": 3, "stdout": "0.30000000000000004"}
        self.assertTrue(function_result_matches(result, 0.3))

    def test_incorrect_float_is_rejected(self):
        result = {"status_id": 3, "stdout": "0.300001"}
        self.assertFalse(function_result_matches(result, 0.3))

    def test_float_and_integer_are_distinct(self):
        result = {"status_id": 3, "stdout": "3.0"}
        self.assertFalse(function_result_matches(result, 3))

    def test_nonfinite_float_is_rejected(self):
        for value in ("NaN", "Infinity", "-Infinity"):
            with self.subTest(value=value):
                result = {"status_id": 3, "stdout": value}
                self.assertFalse(function_result_matches(result, 0.3))

    def test_typed_float_rounding_is_accepted(self):
        result = {
            "status_id": 3,
            "stdout": '{"__pylearn_result_type__":"float","value":0.30000000000000004}',
        }
        self.assertTrue(function_result_matches(result, 0.3, "float"))

    def test_explicit_return_type_is_preserved(self):
        result = {
            "status_id": 3,
            "stdout": '{"__pylearn_result_type__":"int","value":3}',
        }
        self.assertFalse(function_result_matches(result, 3, "float"))

    def test_execution_failure(self):
        result = {"status_id": 11, "stdout": ""}
        self.assertFalse(function_result_matches(result, 5))

    def test_invalid_json(self):
        result = {"status_id": 3, "stdout": "not-json"}
        self.assertFalse(function_result_matches(result, 5))

    def test_missing_output(self):
        result = {"status_id": 3, "stdout": None}
        self.assertFalse(function_result_matches(result, 5))

    def test_typed_tuple_and_list_are_distinct(self):
        tuple_result = {"status_id": 3, "stdout": '{"__pylearn_result_type__":"tuple","value":["Sam","int"]}\n'}
        list_result = {"status_id": 3, "stdout": '{"__pylearn_result_type__":"list","value":["Sam","int"]}\n'}
        self.assertTrue(function_result_matches(tuple_result, ["Sam", "int"], "tuple"))
        self.assertFalse(function_result_matches(list_result, ["Sam", "int"], "tuple"))
        self.assertTrue(function_result_matches(list_result, ["Sam", "int"], "list"))
