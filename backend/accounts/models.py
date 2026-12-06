from django.contrib.auth.models import AbstractUser, UserManager
from django.db import models


class CustomUserManager(UserManager):
    """Manage users authenticated by email instead of username."""

    def _create_user(self, email, password, **extra_fields):
        if not email:
            raise ValueError("An email address is required.")

        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        return self._create_user(email, password, **extra_fields)

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)

        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superuser must have is_staff=True.")

        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superuser must have is_superuser=True.")

        return self._create_user(email, password, **extra_fields)


class User(AbstractUser):
    username = None
    email = models.EmailField(unique=True)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    objects = CustomUserManager()

    def __str__(self):
        return self.email


class PrivacyRequest(models.Model):
    KINDS = [
        ("access", "Access"),
        ("rectification", "Rectification"),
        ("restriction", "Restriction"),
        ("objection", "Objection"),
        ("erasure", "Erasure"),
    ]

    STATUSES = [
        ("pending", "Pending"),
        ("in_review", "In review"),
        ("completed", "Completed"),
        ("rejected", "Rejected"),
    ]

    student = models.ForeignKey(
        "accounts.User",
        on_delete=models.CASCADE,
        related_name="privacy_requests",
    )
    kind = models.CharField(max_length=20, choices=KINDS)
    description = models.TextField(max_length=2000)
    status = models.CharField(max_length=20, choices=STATUSES, default="pending")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
