from .privacy_views import LearningDataEraseView, PrivacyRequestView, AccountDeleteView
from .data_export import StudentDataExportView
from .password_reset import PasswordResetRequestView, PasswordResetConfirmView
from .account_views import EmailChangeRequestView, EmailChangeConfirmView
from .account_views import AccountDetailsView, PasswordChangeView, RevokeOtherSessionsView
from django.urls import path

from .user_management import ManagedUsersView, ManagedUserActivityView, ManagedUserDeleteView

from .views import (
    CSRFTokenView,
    CurrentUserView,
    LoginView,
    LogoutView,
    RegisterView,
)

urlpatterns = [
    path("account/delete/", AccountDeleteView.as_view(), name="account-delete"),
    path("account/privacy-requests/", PrivacyRequestView.as_view(), name="account-privacy-requests"),
    path("account/learning-data/erase/", LearningDataEraseView.as_view(), name="account-learning-erase"),
    path("account/exports/", StudentDataExportView.as_view(), name="account-data-export"),
    path("password-reset/", PasswordResetRequestView.as_view(), name="password-reset"),
    path("password-reset/confirm/", PasswordResetConfirmView.as_view(), name="password-reset-confirm"),
    path("account/email-change/confirm/", EmailChangeConfirmView.as_view(), name="account-email-confirm"),
    path("account/email-change/", EmailChangeRequestView.as_view(), name="account-email-change"),
    path("account/sessions/revoke/", RevokeOtherSessionsView.as_view(), name="account-sessions-revoke"),
    path("account/password/", PasswordChangeView.as_view(), name="account-password"),
    path("account/details/", AccountDetailsView.as_view(), name="account-details"),
    path("csrf/", CSRFTokenView.as_view(), name="csrf"),
    path("register/", RegisterView.as_view(), name="register"),
    path("login/", LoginView.as_view(), name="login"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("me/", CurrentUserView.as_view(), name="current-user"),
    path("manage/users/", ManagedUsersView.as_view(), name="managed-users"),
    path("manage/users/<int:pk>/", ManagedUserDeleteView.as_view(), name="managed-user-delete"),
    path("manage/users/<int:pk>/activity/", ManagedUserActivityView.as_view(), name="managed-user-activity"),
]
