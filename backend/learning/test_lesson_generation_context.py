from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from django.test import SimpleTestCase

from .exercise_generator import ExerciseGenerationError, generate_lesson_exercises


class LessonGenerationContextTests(SimpleTestCase):
    @patch("learning.models.LessonPage.objects.filter")
    @patch("learning.exercise_generator.OpenAI")
    def test_prompt_uses_chapter_lesson_and_published_content(
        self, mock_openai, mock_pages
    ):
        block = SimpleNamespace(content="Use try and except to handle ValueError.")
        page = SimpleNamespace(
            title="Handling invalid values",
            blocks=SimpleNamespace(all=lambda: [block]),
        )

        mock_pages.return_value.prefetch_related.return_value.order_by.return_value = [page]

        lesson = SimpleNamespace(
            chapter=SimpleNamespace(title="Python Errors"),
            title="How to handle error",
            introduction="Learn how Python errors work.",
            explanation="Handle invalid conversions with try and except.",
            example_code="try:\n    int('abc')\nexcept ValueError:\n    print('Invalid number')",
        )

        response = MagicMock()
        response.choices[0].message.content = '{"exercises": []}'
        mock_openai.return_value.chat.completions.create.return_value = response

        with patch.dict("os.environ", {"OPENAI_API_KEY": "test-key"}):
            with self.assertRaises(ExerciseGenerationError):
                generate_lesson_exercises(lesson, 1)

        messages = mock_openai.return_value.chat.completions.create.call_args.kwargs["messages"]
        prompt = messages[1]["content"]

        self.assertIn("Chapter: Python Errors", prompt)
        self.assertIn("Lesson: How to handle error", prompt)
        self.assertIn("Use try and except to handle ValueError", prompt)
        self.assertIn("Every exercise must directly practice", prompt)
        self.assertIn("Do not replace the lesson topic", prompt)

    @patch("learning.models.LessonPage.objects.filter")
    @patch("learning.exercise_generator.OpenAI")
    def test_titles_are_enough_without_lesson_body(self, mock_openai, mock_pages):
        mock_pages.return_value.prefetch_related.return_value.order_by.return_value = []
        lesson = SimpleNamespace(
            chapter=SimpleNamespace(title="Data Structures"), title="Searching lists",
            introduction="", explanation="", example_code="",
        )
        response = MagicMock()
        response.choices[0].message.content = '{"exercises": []}'
        mock_openai.return_value.chat.completions.create.return_value = response
        with patch.dict("os.environ", {"OPENAI_API_KEY": "test-key"}):
            with self.assertRaises(ExerciseGenerationError):
                generate_lesson_exercises(lesson, 6, count=1)
        prompt = mock_openai.return_value.chat.completions.create.call_args.kwargs["messages"][1]["content"]
        self.assertIn("Searching lists", prompt)
        self.assertIn("independent multi-step", prompt)
        self.assertIn("even when the material is empty", prompt)


class LessonGenerationContractTests(SimpleTestCase):
    @patch("learning.models.LessonPage.objects.filter")
    @patch("learning.exercise_generator.OpenAI")
    def test_function_questions_are_supported(self, mock_openai, mock_pages):
        import json
        mock_pages.return_value.prefetch_related.return_value.order_by.return_value = []
        lesson = SimpleNamespace(
            chapter=SimpleNamespace(title="Python Basics"), title="Working with Variables",
            introduction="", explanation="", example_code="",
        )
        question = {
            "title": "Total cost", "instructions": "Define total(price, quantity) returning price times quantity.",
            "starter_code": "", "reference_solution": "def total(price, quantity):\n    return price * quantity",
            "hints": ["Use variables", "Multiply inputs", "Return price * quantity"],
            "test_cases": [
                {"type": "function", "function_name": "total", "args": [5, 4], "expected": 20},
                {"type": "function", "function_name": "total", "args": [2, 3], "expected": 6},
                {"type": "function", "function_name": "total", "args": [0, 9], "expected": 0},
            ],
        }
        mock_openai.return_value.chat.completions.create.return_value.choices[0].message.content = json.dumps({"exercises": [question]})
        with patch.dict("os.environ", {"OPENAI_API_KEY": "test-key"}):
            result = generate_lesson_exercises(lesson, 2, count=1)
        self.assertEqual(result[0]["test_cases"], question["test_cases"])
        prompt = mock_openai.return_value.chat.completions.create.call_args.kwargs["messages"][1]["content"]
        self.assertNotIn("Each required_concepts item must contain exactly type and name", prompt)
        self.assertIn("3 to 6 distinct", prompt)
        self.assertIn("JSON ARRAY", prompt)
        self.assertIn("Do not instruct students to write test cases", prompt)
        self.assertEqual(
            mock_openai.return_value.chat.completions.create.call_args.kwargs["max_completion_tokens"],
            2200,
        )


class StrictLessonGradingContractTests(SimpleTestCase):
    @patch("learning.models.LessonPage.objects.filter")
    @patch("learning.exercise_generator.OpenAI")
    def test_variables_lesson_rejects_output_only_ai_response(self, mock_openai, mock_pages):
        import json
        mock_pages.return_value.prefetch_related.return_value.order_by.return_value = []
        lesson = SimpleNamespace(
            chapter=SimpleNamespace(title="Python Basics"),
            title="Working with Variables and Data Types",
            introduction="", explanation="", example_code="",
        )
        question = {
            "title": "Student profile", "instructions": "Calculate a student score.",
            "starter_code": "", "reference_solution": "print(40)",
            "test_cases": [{"type": "output", "expected_output": "40\n", "required_concepts": []}],
            "hints": ["Think", "Plan", "Print"],
        }
        mock_openai.return_value.chat.completions.create.return_value.choices[0].message.content = json.dumps({"exercises": [question]})
        with patch.dict("os.environ", {"OPENAI_API_KEY": "test-key"}):
            with self.assertRaisesRegex(ExerciseGenerationError, "parameterized function"):
                generate_lesson_exercises(lesson, 1, count=1)
        prompt = mock_openai.return_value.chat.completions.create.call_args.kwargs["messages"][1]["content"]
        self.assertIn("FUNCTION TESTS ONLY", prompt)
        self.assertIn("3 to 6 distinct", prompt)

    @patch("learning.models.LessonPage.objects.filter")
    @patch("learning.exercise_generator.OpenAI")
    def test_invalid_ai_concept_schema_rejected_before_save(self, mock_openai, mock_pages):
        import json
        mock_pages.return_value.prefetch_related.return_value.order_by.return_value = []
        lesson = SimpleNamespace(
            chapter=SimpleNamespace(title="Python Basics"),
            title="Working with Variables and Data Types",
            introduction="", explanation="", example_code="",
        )
        question = {
            "title": "Student profile", "instructions": "Calculate a student score.",
            "starter_code": "", "reference_solution": "print(40)",
            "test_cases": [{"type": "output", "expected_output": "40\n", "required_concepts": {"function_call": "print"}}],
            "hints": ["Think", "Plan", "Print"],
        }
        mock_openai.return_value.chat.completions.create.return_value.choices[0].message.content = json.dumps({"exercises": [question]})
        with patch.dict("os.environ", {"OPENAI_API_KEY": "test-key"}):
            with self.assertRaisesRegex(ExerciseGenerationError, "required_concepts"):
                generate_lesson_exercises(lesson, 1, count=1)
