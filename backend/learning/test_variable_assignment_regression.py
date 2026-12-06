from unittest.mock import patch

from django.test import SimpleTestCase

from learning.assessment_grader import (
    check_required_concepts,
    grade_lesson_code,
)


class VariableAssignmentRegressionTests(SimpleTestCase):
    def setUp(self):
        self.code = (
            'product_name = "Chocolate Bar"\n'
            'price = 2\n'
            'quantity = 5\n'
            'total_cost = price * quantity\n'
            'print(product_name)\n'
            'print(total_cost)\n'
        )
        self.concepts = [
            {"type": "variable_assignment", "name": name}
            for name in ("product_name", "price", "quantity", "total_cost")
        ]

    def test_intermediate_variables_are_valid(self):
        self.assertTrue(
            check_required_concepts(self.code, self.concepts)
        )

    def test_missing_assignment_fails(self):
        code = self.code.replace("quantity = 5\n", "")
        self.assertFalse(
            check_required_concepts(code, self.concepts)
        )

    @patch("learning.assessment_grader.execute_python")
    def test_production_exercise_passes(self, execute):
        execute.return_value = {
            "status_id": 3,
            "stdout": "Chocolate Bar\n10\n",
        }

        self.assertTrue(
            grade_lesson_code(
                self.code,
                [{
                    "type": "output",
                    "expected_output": "Chocolate Bar\n10\n",
                    "required_concepts": self.concepts,
                }],
            )
        )

    @patch("learning.assessment_grader.execute_python")
    def test_incorrect_output_fails(self, execute):
        execute.return_value = {
            "status_id": 3,
            "stdout": "Chocolate Bar\n9\n",
        }

        self.assertFalse(
            grade_lesson_code(
                self.code,
                [{
                    "type": "output",
                    "expected_output": "Chocolate Bar\n10\n",
                    "required_concepts": self.concepts,
                }],
            )
        )
