from urllib.parse import urlparse

from django.contrib.auth import get_user_model
from django.core import mail
from django.test import override_settings
from django.urls import reverse
from rest_framework.test import APITestCase

User = get_user_model()


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    FRONTEND_URL="http://localhost:5173",
    PASSWORD_RESET_TIMEOUT=3600,
)
class PasswordResetTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email="student@example.com",
            password="OriginalPassword123!",
            first_name="Alex",
        )
        self.request_url = reverse("password-reset")
        self.confirm_url = reverse("password-reset-confirm")

    def request_reset(self, email="student@example.com"):
        return self.client.post(
            self.request_url,
            {"email": email},
            format="json",
        )

    def reset_details(self):
        self.request_reset()
        self.assertEqual(len(mail.outbox), 1)

        reset_url = next(
            line.split("Reset password: ", 1)[1].strip()
            for line in mail.outbox[0].body.splitlines()
            if line.startswith("Reset password: ")
        )

        parts = urlparse(reset_url).path.strip("/").split("/")
        return parts[-2], parts[-1]

    def test_registered_email_receives_reset_link(self):
        response = self.request_reset()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("Reset your PyLearn password", mail.outbox[0].subject)
        self.assertIn("/reset-password/", mail.outbox[0].body)

    def test_unknown_email_receives_same_response(self):
        known_response = self.request_reset()
        mail.outbox.clear()

        unknown_response = self.request_reset("unknown@example.com")

        self.assertEqual(unknown_response.status_code, 200)
        self.assertEqual(known_response.data, unknown_response.data)
        self.assertEqual(len(mail.outbox), 0)

    def test_invalid_token_is_rejected(self):
        uid, _ = self.reset_details()

        response = self.client.post(
            self.confirm_url,
            {
                "uid": uid,
                "token": "invalid-token",
                "password": "NewPassword123!",
                "confirm_password": "NewPassword123!",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("OriginalPassword123!"))

    def test_password_mismatch_is_rejected(self):
        uid, token = self.reset_details()

        response = self.client.post(
            self.confirm_url,
            {
                "uid": uid,
                "token": token,
                "password": "NewPassword123!",
                "confirm_password": "DifferentPassword123!",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)

    def test_weak_password_is_rejected(self):
        uid, token = self.reset_details()

        response = self.client.post(
            self.confirm_url,
            {
                "uid": uid,
                "token": token,
                "password": "123",
                "confirm_password": "123",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("password", response.data)

    def test_successful_reset_invalidates_old_token(self):
        uid, token = self.reset_details()

        data = {
            "uid": uid,
            "token": token,
            "password": "NewPassword123!",
            "confirm_password": "NewPassword123!",
        }

        response = self.client.post(
            self.confirm_url,
            data,
            format="json",
        )

        self.assertEqual(response.status_code, 200)

        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("NewPassword123!"))
        self.assertFalse(self.user.check_password("OriginalPassword123!"))

        repeated_response = self.client.post(
            self.confirm_url,
            data,
            format="json",
        )

        self.assertEqual(repeated_response.status_code, 400)
