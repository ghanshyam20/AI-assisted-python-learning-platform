"""Regression tests for repeat rounds, persistence and XP safety."""
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from .models import Chapter, Exercise, ExerciseAttempt, Lesson, LessonExerciseProgress, LessonPracticeState, StudentProgress


class PracticeAgainTests(TestCase):
    def setUp(self):
        self.student = get_user_model().objects.create_user(email="rounds@example.com", password="test-pass")
        self.client = APIClient()
        self.client.force_authenticate(user=self.student)
        chapter = Chapter.objects.create(title="Algorithms", published=True)
        self.lesson = Lesson.objects.create(chapter=chapter, title="Lists and searching", slug="round-test", published=True)
        self.url = reverse("lesson-practice-again", kwargs={"slug": self.lesson.slug})

    def fill_completed_round(self):
        for slot in range(1, 7):
            LessonExerciseProgress.objects.create(student=self.student, lesson=self.lesson, slot=slot, completed_at=timezone.now(), xp_awarded=3)
            exercise = Exercise.objects.create(student=self.student, lesson=self.lesson, lesson_slot=slot, variant_number=1,
                topic="search", difficulty="beginner", title=f"Question {slot}", instructions="Print the answer",
                reference_solution=f"print({slot})", test_cases=[{"expected_output": str(slot)}])
            ExerciseAttempt.objects.create(exercise=exercise, student=self.student, submitted_code=f"print({slot})", passed=True, xp_awarded=3)
        StudentProgress.objects.create(student=self.student, xp=18)

    def test_incomplete_round_cannot_restart(self):
        response = self.client.post(self.url, {}, format="json")
        self.assertEqual(response.status_code, 409)
        self.assertFalse(LessonPracticeState.objects.exists())

    def test_repeat_round_preserves_attempts_and_xp(self):
        self.fill_completed_round()
        response = self.client.post(self.url, {}, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["round"], 2)
        self.assertEqual(ExerciseAttempt.objects.count(), 6)
        self.assertEqual(Exercise.objects.count(), 6)
        self.assertEqual(LessonExerciseProgress.objects.count(), 0)
        self.assertEqual(StudentProgress.objects.get(student=self.student).xp, 18)
        self.assertEqual(self.client.post(self.url, {}, format="json").status_code, 409)
        history = self.client.get(reverse("lesson-exercise-history", kwargs={"slug": self.lesson.slug})).data
        self.assertEqual(history["current_round"], 2)
        self.assertEqual(len(history["attempts"]), 6)
        self.assertEqual(history["attempts"][0]["round"], 1)

    @patch("learning.lesson_exercise_views.validate_reference_solution", return_value=True)
    @patch("learning.lesson_exercise_views.generate_lesson_exercises")
    def test_new_round_generates_new_question(self, generate, validate):
        self.fill_completed_round()
        self.client.post(self.url, {}, format="json")
        generate.return_value = [{"title": "Search for missing value", "instructions": "Find missing value in list and print its index.",
            "starter_code": "", "reference_solution": "values = [1, 2, 3]\nprint(values.index(2))",
            "test_cases": [{"type": "output", "expected_output": "1\n", "required_concepts": []}],
            "hints": ["Use a list.", "Find the index.", "Use index()."]}]
        response = self.client.post(reverse("lesson-exercise-pool", kwargs={"slug": self.lesson.slug}), {"slot": 1}, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(Exercise.objects.filter(lesson=self.lesson).count(), 7)
        self.assertEqual(Exercise.objects.latest("id").round_number, 2)
        self.assertEqual(LessonExerciseProgress.objects.get(slot=1).round_number, 2)
