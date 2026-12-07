from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient


class AdminUserDeletionTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.admin = User.objects.create_user(
            email="admin-delete-test@example.com",
            password="TestPassword123!",
            is_staff=True,
        )
        self.student = User.objects.create_user(
            email="student-delete-test@example.com",
            password="TestPassword123!",
        )
        self.other_staff = User.objects.create_user(
            email="staff-delete-test@example.com",
            password="TestPassword123!",
            is_staff=True,
        )
        self.client = APIClient()

    def delete_user(self, user):
        return self.client.delete(f"/api/auth/manage/users/{user.pk}/")

    def test_staff_can_delete_student(self):
        self.client.force_authenticate(user=self.admin)
        response = self.delete_user(self.student)

        self.assertEqual(response.status_code, 204)
        self.assertFalse(
            get_user_model().objects.filter(pk=self.student.pk).exists()
        )

    def test_staff_cannot_delete_self(self):
        self.client.force_authenticate(user=self.admin)
        response = self.delete_user(self.admin)

        self.assertEqual(response.status_code, 403)
        self.assertTrue(
            get_user_model().objects.filter(pk=self.admin.pk).exists()
        )

    def test_staff_cannot_delete_other_staff(self):
        self.client.force_authenticate(user=self.admin)
        response = self.delete_user(self.other_staff)

        self.assertEqual(response.status_code, 403)
        self.assertTrue(
            get_user_model().objects.filter(pk=self.other_staff.pk).exists()
        )

    def test_student_cannot_delete_user(self):
        self.client.force_authenticate(user=self.student)
        response = self.delete_user(self.other_staff)

        self.assertEqual(response.status_code, 403)
        self.assertTrue(
            get_user_model().objects.filter(pk=self.other_staff.pk).exists()
        )

    def test_anonymous_cannot_delete_user(self):
        response = self.delete_user(self.student)

        self.assertIn(response.status_code, (401, 403))
        self.assertTrue(
            get_user_model().objects.filter(pk=self.student.pk).exists()
        )

    def test_deleting_nonexistent_user_returns_404(self):
        self.client.force_authenticate(user=self.admin)
        response = self.client.delete("/api/auth/manage/users/999999999/")

        self.assertEqual(response.status_code, 404)
