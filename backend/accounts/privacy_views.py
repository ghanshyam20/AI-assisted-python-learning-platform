from django.contrib.auth import logout
from django.db import transaction
from rest_framework import serializers, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from learning.models import (
    AIUsage,
    Exercise,
    ExerciseAttempt,
    LessonExerciseProgress,
    LessonPracticeState,
    LessonQuizAttempt,
    LessonTutorMessage,
    StudentProgress,
)

from .models import PrivacyRequest


class LearningDataEraseView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        password = request.data.get("password", "")

        if not isinstance(password, str) or not request.user.check_password(password):
            return Response(
                {"password": ["Incorrect password."]},
                status=status.HTTP_400_BAD_REQUEST,
            )

        student = request.user

        with transaction.atomic():
            ExerciseAttempt.objects.filter(student=student).delete()
            Exercise.objects.filter(student=student).delete()
            LessonExerciseProgress.objects.filter(student=student).delete()
            LessonPracticeState.objects.filter(student=student).delete()
            LessonQuizAttempt.objects.filter(student=student).delete()
            LessonTutorMessage.objects.filter(student=student).delete()
            StudentProgress.objects.filter(student=student).delete()
            AIUsage.objects.filter(student=student).delete()

        return Response({
            "detail": "Your saved learning activity has been deleted. Your account is still active."
        })


class PrivacyRequestSerializer(serializers.Serializer):
    kind = serializers.ChoiceField(choices=PrivacyRequest.KINDS)
    description = serializers.CharField(max_length=2000, trim_whitespace=True)


class PrivacyRequestView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = PrivacyRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        privacy_request = PrivacyRequest.objects.create(
            student=request.user,
            **serializer.validated_data,
        )

        return Response(
            {
                "detail": "Your privacy request has been received.",
                "request_id": privacy_request.pk,
                "status": privacy_request.status,
            },
            status=status.HTTP_201_CREATED,
        )


class AccountDeleteView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        password = request.data.get("password", "")
        confirmation = request.data.get("confirmation", "")

        if not isinstance(password, str) or not request.user.check_password(password):
            return Response(
                {"password": ["Incorrect password."]},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if confirmation != "DELETE MY ACCOUNT":
            return Response(
                {"confirmation": ["Type DELETE MY ACCOUNT to confirm."]},
                status=status.HTTP_400_BAD_REQUEST,
            )

        with transaction.atomic():
            request.user.delete()
            logout(request)

        return Response({"detail": "Your PyLearn account has been deleted."})
