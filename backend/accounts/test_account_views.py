from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework.test import APIClient, APITestCase

User = get_user_model()


class StudentAccountTests(APITestCase):
    def setUp(self):
        self.password = "StudentPassword123!"
        self.student = User.objects.create_user(
            email="alex@example.com",
            password=self.password,
            first_name="Alex",
            last_name="Smith",
        )
        self.other_student = User.objects.create_user(
            email="robin@example.com",
            password="AnotherPassword123!",
            first_name="Robin",
        )
        self.client = APIClient(enforce_csrf_checks=True)
        self.details_url = reverse("account-details")
        self.password_url = reverse("account-password")

    def sign_in(self):
        self.client.get(reverse("csrf"))
        token = self.client.cookies["csrftoken"].value
        response = self.client.post(
            reverse("login"),
            {"email": self.student.email, "password": self.password},
            format="json",
            HTTP_X_CSRFTOKEN=token,
        )
        self.assertEqual(response.status_code, 200)
        # Login rotates the CSRF token; use the fresh one.
        return self.client.cookies["csrftoken"].value

    def test_profile_update(self):
        token = self.sign_in()

        response = self.client.patch(
            self.details_url,
            {"first_name": "Alexander", "last_name": "Smith"},
            format="json",
            HTTP_X_CSRFTOKEN=token,
        )

        self.assertEqual(response.status_code, 200)
        self.student.refresh_from_db()
        self.assertEqual(self.student.first_name, "Alexander")
        self.assertEqual(self.other_student.first_name, "Robin")
        self.assertNotIn("password", response.data)

    def test_empty_name_rejected(self):
        token = self.sign_in()

        response = self.client.patch(
            self.details_url,
            {"first_name": " ", "last_name": "Smith"},
            format="json",
            HTTP_X_CSRFTOKEN=token,
        )

        self.assertEqual(response.status_code, 400)

    def test_wrong_password_rejected(self):
        token = self.sign_in()

        response = self.client.post(
            self.password_url,
            {
                "current_password": "WrongPassword123!",
                "new_password": "NewStudentPassword456!",
                "confirm_password": "NewStudentPassword456!",
            },
            format="json",
            HTTP_X_CSRFTOKEN=token,
        )

        self.assertEqual(response.status_code, 400)
        self.student.refresh_from_db()
        self.assertTrue(self.student.check_password(self.password))

    def test_password_change_keeps_current_session(self):
        token = self.sign_in()
        new_password = "NewStudentPassword456!"

        response = self.client.post(
            self.password_url,
            {
                "current_password": self.password,
                "new_password": new_password,
                "confirm_password": new_password,
            },
            format="json",
            HTTP_X_CSRFTOKEN=token,
        )

        self.assertEqual(response.status_code, 200)
        self.student.refresh_from_db()
        self.assertTrue(self.student.check_password(new_password))
        self.assertEqual(self.client.get(reverse("current-user")).status_code, 200)

    def test_anonymous_account_changes_rejected(self):
        self.assertIn(
            self.client.patch(
                self.details_url,
                {"first_name": "Someone", "last_name": "Else"},
                format="json",
            ).status_code,
            (401, 403),
        )

    def test_profile_update_requires_csrf(self):
        self.sign_in()

        response = self.client.patch(
            self.details_url,
            {"first_name": "Changed", "last_name": "Name"},
            format="json",
        )

        self.assertEqual(response.status_code, 403)
        self.student.refresh_from_db()
        self.assertEqual(self.student.first_name, "Alex")


class SessionRevocationTests(APITestCase):
    def setUp(self):
        self.password = "StudentPassword123!"
        self.student = User.objects.create_user(
            email="sessionstudent@example.com",
            password=self.password,
        )
        self.first = APIClient(enforce_csrf_checks=True)
        self.second = APIClient(enforce_csrf_checks=True)

    def login_client(self, client):
        client.get(reverse("csrf"))
        token = client.cookies["csrftoken"].value
        response = client.post(
            reverse("login"),
            {"email": self.student.email, "password": self.password},
            format="json",
            HTTP_X_CSRFTOKEN=token,
        )
        self.assertEqual(response.status_code, 200)
        return client.cookies["csrftoken"].value

    def test_other_session_is_revoked(self):
        self.login_client(self.first)
        token = self.login_client(self.second)

        response = self.second.post(
            reverse("account-sessions-revoke"),
            {"password": self.password},
            format="json",
            HTTP_X_CSRFTOKEN=token,
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["revoked_sessions"], 1)

        self.assertIn(
            self.first.get(reverse("current-user")).status_code,
            (401, 403),
        )
        self.assertEqual(
            self.second.get(reverse("current-user")).status_code,
            200,
        )

    def test_wrong_password_does_not_revoke_sessions(self):
        self.login_client(self.first)
        token = self.login_client(self.second)

        response = self.second.post(
            reverse("account-sessions-revoke"),
            {"password": "WrongPassword123!"},
            format="json",
            HTTP_X_CSRFTOKEN=token,
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            self.first.get(reverse("current-user")).status_code,
            200,
        )


class EmailChangeTests(APITestCase):
    def setUp(self):
        from django.core import mail
        from django.test import override_settings

        self.email_settings = override_settings(
            EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
            FRONTEND_URL="http://localhost:5173",
        )
        self.email_settings.enable()
        self.addCleanup(self.email_settings.disable)

        mail.outbox = []

        self.password = "StudentPassword123!"
        self.student = User.objects.create_user(
            email="emailstudent@example.com",
            password=self.password,
        )
        self.client = APIClient(enforce_csrf_checks=True)
        self.request_url = reverse("account-email-change")
        self.confirm_url = reverse("account-email-confirm")

        self.client.get(reverse("csrf"))
        token = self.client.cookies["csrftoken"].value
        response = self.client.post(
            reverse("login"),
            {"email": self.student.email, "password": self.password},
            format="json",
            HTTP_X_CSRFTOKEN=token,
        )
        self.assertEqual(response.status_code, 200)
        self.csrf = self.client.cookies["csrftoken"].value

    def request_change(self, email, password=None):
        return self.client.post(
            self.request_url,
            {
                "email": email,
                "password": password or self.password,
            },
            format="json",
            HTTP_X_CSRFTOKEN=self.csrf,
        )

    def confirmation_token(self):
        from django.core import mail
        from urllib.parse import parse_qs, urlparse

        self.assertEqual(len(mail.outbox), 1)
        message = mail.outbox[0].body

        verification_url = next(
            line.strip()
            for line in message.splitlines()
            if "/verify-email?token=" in line
        )
        return parse_qs(urlparse(verification_url).query)["token"][0]

    def confirm_change(self, token):
        return self.client.post(
            self.confirm_url,
            {"token": token},
            format="json",
            HTTP_X_CSRFTOKEN=self.csrf,
        )

    def test_email_changes_only_after_confirmation(self):
        response = self.request_change("newemail@example.com")
        self.assertEqual(response.status_code, 200)

        self.student.refresh_from_db()
        self.assertEqual(self.student.email, "emailstudent@example.com")

        token = self.confirmation_token()
        response = self.confirm_change(token)

        self.assertEqual(response.status_code, 200)
        self.student.refresh_from_db()
        self.assertEqual(self.student.email, "newemail@example.com")

    def test_wrong_password_rejected(self):
        from django.core import mail

        response = self.request_change(
            "newemail@example.com",
            password="WrongPassword123!",
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(len(mail.outbox), 0)

    def test_registered_email_rejected(self):
        from django.core import mail

        User.objects.create_user(
            email="taken@example.com",
            password="AnotherPassword123!",
        )

        response = self.request_change("taken@example.com")

        self.assertEqual(response.status_code, 400)
        self.assertEqual(len(mail.outbox), 0)

    def test_invalid_token_rejected(self):
        response = self.confirm_change("invalid-token")

        self.assertEqual(response.status_code, 400)
        self.student.refresh_from_db()
        self.assertEqual(self.student.email, "emailstudent@example.com")

    def test_password_change_invalidates_email_token(self):
        response = self.request_change("newemail@example.com")
        self.assertEqual(response.status_code, 200)

        token = self.confirmation_token()

        self.student.set_password("ChangedPassword456!")
        self.student.save(update_fields=["password"])

        response = self.confirm_change(token)

        self.assertIn(response.status_code, (400, 401, 403))
        self.student.refresh_from_db()
        self.assertEqual(self.student.email, "emailstudent@example.com")
