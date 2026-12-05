from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from .models import Chapter, Lesson, LessonQuizAttempt


def sample_questions():
    return [
        {
            "number": i + 1,
            "question": f"What is Python question {i + 1}?",
            "options": ["Option A", "Option B", "Option C", "Option D"],
            "correct_answers": [0, 2],
            "explanation": "A and C are correct.",
        }
        for i in range(10)
    ]


class LessonQuizAPITests(TestCase):
    def setUp(self):
        self.student = get_user_model().objects.create_user(
            email="quiz_student@example.com",
            password="test-password",
        )
        self.other_student = get_user_model().objects.create_user(
            email="other_quiz_student@example.com",
            password="test-password",
        )
        self.chapter = Chapter.objects.create(
            title="Python Basics",
            published=True,
        )
        self.lesson = Lesson.objects.create(
            chapter=self.chapter,
            title="Python Variables",
            slug="quiz-variables-test",
            introduction="Learn Python variables.",
            explanation="Variables store values.",
            example_code="x = 5",
            published=True,
        )
        self.client = APIClient()
        self.client.force_authenticate(user=self.student)
        self.url = f"/api/learning/lessons/{self.lesson.slug}/quiz/"

    @patch("learning.lesson_quiz_views.finish_ai_request")
    @patch("learning.lesson_quiz_views.reserve_ai_request")
    @patch("learning.lesson_quiz_views.generate_lesson_quiz")
    def test_quiz_flow(self, generate, reserve, finish):
        generate.return_value = sample_questions()

        response = self.client.post(self.url, {}, format="json")
        self.assertEqual(response.status_code, 201)

        attempt = response.data["attempt"]
        attempt_id = attempt["id"]

        self.assertEqual(len(attempt["questions"]), 10)
        self.assertNotIn("correct_answers", attempt["questions"][0])
        self.assertNotIn("explanation", attempt["questions"][0])

        for number in range(1, 11):
            answer_url = (
                f"{self.url}{attempt_id}/questions/{number}/answer/"
            )
            result = self.client.post(
                answer_url,
                {"answers": [0, 2]},
                format="json",
            )
            self.assertEqual(result.status_code, 200)
            self.assertTrue(
                result.data["attempt"]["questions"][number - 1]["correct"]
            )

        saved = LessonQuizAttempt.objects.get(id=attempt_id)
        self.assertEqual(saved.score, 10)
        self.assertIsNotNone(saved.completed_at)

        history = self.client.get(f"{self.url}history/")
        self.assertEqual(history.status_code, 200)
        self.assertEqual(history.data["history"][0]["score"], 10)

        finish.assert_called_once()

    @patch("learning.lesson_quiz_views.finish_ai_request")
    @patch("learning.lesson_quiz_views.reserve_ai_request")
    @patch("learning.lesson_quiz_views.generate_lesson_quiz")
    def test_resume_and_prevent_duplicate_answers(self, generate, reserve, finish):
        generate.return_value = sample_questions()

        created = self.client.post(self.url, {}, format="json")
        attempt_id = created.data["attempt"]["id"]

        resumed = self.client.get(self.url)
        self.assertEqual(resumed.data["attempt"]["id"], attempt_id)

        answer_url = f"{self.url}{attempt_id}/questions/1/answer/"

        first = self.client.post(
            answer_url, {"answers": [0]}, format="json"
        )
        self.assertEqual(first.status_code, 200)

        repeated = self.client.post(
            answer_url, {"answers": [0, 2]}, format="json"
        )
        self.assertEqual(repeated.status_code, 409)

        saved = LessonQuizAttempt.objects.get(id=attempt_id)
        self.assertEqual(saved.score, 0)

    def test_other_student_cannot_answer(self):
        attempt = LessonQuizAttempt.objects.create(
            student=self.other_student,
            lesson=self.lesson,
            questions=sample_questions(),
        )

        url = f"{self.url}{attempt.id}/questions/1/answer/"
        response = self.client.post(
            url, {"answers": [0, 2]}, format="json"
        )
        self.assertEqual(response.status_code, 404)

    def test_anonymous_student_cannot_access_quiz(self):
        self.client.force_authenticate(user=None)
        response = self.client.get(self.url)
        self.assertIn(response.status_code, (401, 403))
