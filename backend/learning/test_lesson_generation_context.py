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
