from django.contrib.sessions.models import Session
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView


class AccountDetailsSerializer(serializers.Serializer):
    first_name = serializers.CharField(max_length=150, trim_whitespace=True)
    last_name = serializers.CharField(max_length=150, trim_whitespace=True)

    def validate_first_name(self, value):
        if not value.strip():
            raise serializers.ValidationError("First name is required.")
        return value

    def validate_last_name(self, value):
        if not value.strip():
            raise serializers.ValidationError("Last name is required.")
        return value


class AccountDetailsView(APIView):
    permission_classes = [IsAuthenticated]

    def patch(self, request):
        serializer = AccountDetailsSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user = request.user
        user.first_name = serializer.validated_data["first_name"]
        user.last_name = serializer.validated_data["last_name"]
        user.save(update_fields=["first_name", "last_name"])

        return Response({
            "id": user.id,
            "first_name": user.first_name,
            "last_name": user.last_name,
            "email": user.email,
            "is_staff": user.is_staff,
            "date_joined": user.date_joined.isoformat(),
        })


class PasswordChangeView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        current = request.data.get("current_password", "")
        new = request.data.get("new_password", "")
        confirm = request.data.get("confirm_password", "")

        if not all(isinstance(value, str) for value in (current, new, confirm)):
            return Response(
                {"detail": "Invalid password fields."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not request.user.check_password(current):
            return Response(
                {"current_password": ["Current password is incorrect."]},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if new != confirm:
            return Response(
                {"confirm_password": ["New passwords do not match."]},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if new == current:
            return Response(
                {"new_password": ["Choose a different password."]},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not 12 <= len(new) <= 128:
            return Response(
                {"new_password": ["Use 12 to 128 characters."]},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            validate_password(new, user=request.user)
        except DjangoValidationError as error:
            return Response(
                {"new_password": error.messages},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Keep the current browser session after the password change.
        request.user.set_password(new)
        request.user.save(update_fields=["password"])
        update_session_auth_hash(request, request.user)

        return Response({"detail": "Password changed successfully."})


class RevokeOtherSessionsView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        password = request.data.get("password", "")

        if not isinstance(password, str) or not request.user.check_password(password):
            return Response(
                {"password": ["Incorrect password."]},
                status=status.HTTP_400_BAD_REQUEST,
            )

        current_key = request.session.session_key
        revoked = 0

        # Remove other database sessions belonging to this student.
        for session in Session.objects.all().iterator():
            if session.session_key == current_key:
                continue

            try:
                session_data = session.get_decoded()
            except Exception:
                continue

            if str(session_data.get("_auth_user_id")) == str(request.user.pk):
                session.delete()
                revoked += 1

        return Response({
            "detail": "Other sessions signed out successfully.",
            "revoked_sessions": revoked,
        })


class EmailChangeRequestView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        from django.conf import settings
        from django.contrib.auth import get_user_model
        from django.core import signing
        from django.core.mail import send_mail

        email = request.data.get("email", "")
        password = request.data.get("password", "")

        if not isinstance(email, str) or not isinstance(password, str):
            return Response(
                {"detail": "Invalid email or password."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not request.user.check_password(password):
            return Response(
                {"password": ["Incorrect password."]},
                status=status.HTTP_400_BAD_REQUEST,
            )

        email_field = serializers.EmailField()
        try:
            email = email_field.run_validation(email.strip()).lower()
        except serializers.ValidationError as error:
            return Response(
                {"email": error.detail},
                status=status.HTTP_400_BAD_REQUEST,
            )

        User = get_user_model()

        if email == request.user.email.lower():
            return Response(
                {"email": ["Enter a different email address."]},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if User.objects.filter(email__iexact=email).exists():
            return Response(
                {"email": ["This email address is already registered."]},
                status=status.HTTP_400_BAD_REQUEST,
            )

        token = signing.dumps(
            {
                "user_id": request.user.pk,
                "email": email,
                "old_email": request.user.email,
                "password_hash": request.user.password,
            },
            salt="account-email-change",
        )

        frontend_url = getattr(settings, "FRONTEND_URL", "http://localhost:5173")
        verification_url = (
            f"{frontend_url.rstrip('/')}/verify-email"
            f"?token={token}"
        )

        send_mail(
            subject="Confirm your PyLearn email address",
            message=(
                "You requested to change your PyLearn email address.\n\n"
                f"Confirm your new email here:\n{verification_url}\n\n"
                "This link expires in 1 hour.\n"
                "If you did not request this change, ignore this email."
            ),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[email],
            fail_silently=False,
        )

        return Response({
            "detail": "Verification instructions have been sent to the new email address."
        })


class EmailChangeConfirmView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        from django.contrib.auth import get_user_model
        from django.core import signing
        from django.db import IntegrityError, transaction

        token = request.data.get("token", "")

        if not isinstance(token, str) or not token:
            return Response(
                {"detail": "Verification token is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            payload = signing.loads(
                token,
                salt="account-email-change",
                max_age=3600,
            )
        except (signing.BadSignature, signing.SignatureExpired):
            return Response(
                {"detail": "Verification link is invalid or expired."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not isinstance(payload, dict) or payload.get("user_id") != request.user.pk:
            return Response(
                {"detail": "Verification link does not belong to this account."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        User = get_user_model()

        try:
            with transaction.atomic():
                user = User.objects.select_for_update().get(pk=request.user.pk)

                if (
                    user.email != payload.get("old_email")
                    or user.password != payload.get("password_hash")
                ):
                    return Response(
                        {"detail": "This verification link is no longer valid."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                new_email = payload.get("email")

                if not isinstance(new_email, str):
                    return Response(
                        {"detail": "Invalid verification data."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                if User.objects.filter(email__iexact=new_email).exclude(pk=user.pk).exists():
                    return Response(
                        {"detail": "This email address is already registered."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                user.email = new_email
                user.save(update_fields=["email"])

        except IntegrityError:
            return Response(
                {"detail": "This email address is already registered."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response({"detail": "Email address updated successfully."})
