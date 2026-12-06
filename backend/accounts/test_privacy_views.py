import json

from django.contrib.auth import get_user_model
from django.test import TestCase

from learning.models import Chapter, Exercise, ExerciseAttempt, Lesson, StudentProgress
from .models import PrivacyRequest


class StudentPrivacyTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.student = User.objects.create_user(
            email="student@example.com",
            password="StudentPass123!safe",
        )
        cls.other = User.objects.create_user(
            email="other@example.com",
            password="OtherPass123!safe",
        )
        chapter = Chapter.objects.create(title="Python basics")
        cls.lesson = Lesson.objects.create(
            chapter=chapter,
            title="Variables",
            slug="privacy-test-variables",
        )
        cls.exercise = Exercise.objects.create(
            student=cls.student,
            lesson=cls.lesson,
            topic="variables",
            difficulty="beginner",
            title="Print a variable",
            test_cases=[{"input": "", "expected": "42"}],
            reference_solution="print(42)",
        )
        cls.other_exercise = Exercise.objects.create(
            student=cls.other,
            lesson=cls.lesson,
            topic="variables",
            difficulty="beginner",
            title="Other student's exercise",
        )

    def test_account_endpoints_require_login(self):
        requests = [
            ("get", "/api/auth/account/exports/", None),
            ("post", "/api/auth/account/learning-data/erase/", {"password": "x"}),
            ("post", "/api/auth/account/privacy-requests/", {
                "kind": "access",
                "description": "I want my personal data.",
            }),
            ("post", "/api/auth/account/delete/", {
                "password": "x",
                "confirmation": "DELETE MY ACCOUNT",
            }),
        ]
        for method, url, data in requests:
            with self.subTest(url=url):
                response = getattr(self.client, method)(url, data=data or {})
                self.assertIn(response.status_code, (401, 403))

    def test_export_contains_only_own_records_and_no_answer_keys(self):
        self.client.force_login(self.student)
        response = self.client.get("/api/auth/account/exports/")
        self.assertEqual(response.status_code, 200)

        data = json.loads(response.content)
        exercise_ids = {item["id"] for item in data["saved_exercises"]}

        self.assertIn(self.exercise.pk, exercise_ids)
        self.assertNotIn(self.other_exercise.pk, exercise_ids)
        self.assertNotIn("password", data["account"])
        self.assertNotIn("reference_solution", response.content.decode())
        self.assertNotIn("test_cases", response.content.decode())
        self.assertEqual(response["Cache-Control"], "no-store")

    def test_learning_deletion_requires_correct_password(self):
        self.client.force_login(self.student)
        response = self.client.post(
            "/api/auth/account/learning-data/erase/",
            {"password": "wrong"},
        )
        self.assertEqual(response.status_code, 400)
        self.assertTrue(Exercise.objects.filter(pk=self.exercise.pk).exists())

    def test_learning_deletion_preserves_account_and_other_students(self):
        StudentProgress.objects.create(student=self.student, xp=60)
        ExerciseAttempt.objects.create(
            student=self.student,
            exercise=self.exercise,
            submitted_code="print(42)",
        )

        self.client.force_login(self.student)
        response = self.client.post(
            "/api/auth/account/learning-data/erase/",
            {"password": "StudentPass123!safe"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(get_user_model().objects.filter(pk=self.student.pk).exists())
        self.assertFalse(Exercise.objects.filter(pk=self.exercise.pk).exists())
        self.assertFalse(StudentProgress.objects.filter(student=self.student).exists())
        self.assertTrue(Exercise.objects.filter(pk=self.other_exercise.pk).exists())
        self.assertTrue(Lesson.objects.filter(pk=self.lesson.pk).exists())

    def test_privacy_request_is_saved_for_review(self):
        self.client.force_login(self.student)
        response = self.client.post(
            "/api/auth/account/privacy-requests/",
            {
                "kind": "access",
                "description": "Please review my account records.",
            },
        )

        self.assertEqual(response.status_code, 201)
        record = PrivacyRequest.objects.get(student=self.student)
        self.assertEqual(record.kind, "access")
        self.assertEqual(record.status, "pending")

    def test_account_deletion_requires_exact_confirmation(self):
        self.client.force_login(self.student)
        response = self.client.post(
            "/api/auth/account/delete/",
            {
                "password": "StudentPass123!safe",
                "confirmation": "DELETE",
            },
        )
        self.assertEqual(response.status_code, 400)
        self.assertTrue(get_user_model().objects.filter(pk=self.student.pk).exists())

    def test_account_deletion_removes_only_selected_student(self):
        self.client.force_login(self.student)
        response = self.client.post(
            "/api/auth/account/delete/",
            {
                "password": "StudentPass123!safe",
                "confirmation": "DELETE MY ACCOUNT",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(get_user_model().objects.filter(pk=self.student.pk).exists())
        self.assertTrue(get_user_model().objects.filter(pk=self.other.pk).exists())
        self.assertTrue(Exercise.objects.filter(pk=self.other_exercise.pk).exists())
        self.assertTrue(Lesson.objects.filter(pk=self.lesson.pk).exists())
        self.assertNotIn("_auth_user_id", self.client.session)
