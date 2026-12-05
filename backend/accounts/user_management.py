from django.contrib.auth import get_user_model
from rest_framework import generics, serializers
from rest_framework.permissions import BasePermission


class IsActiveStaff(BasePermission):
    """Authorize this sensitive endpoint on the server, not from the UI."""

    message = "Administrator access is required."

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user.is_authenticated and user.is_active and user.is_staff
        )


class ManagedUserSerializer(serializers.ModelSerializer):
    """Return only account details required by the read-only admin table."""

    class Meta:
        model = get_user_model()
        fields = (
            "id", "email", "first_name", "last_name", "is_active",
            "is_staff", "date_joined",
        )
        read_only_fields = fields


class ManagedUsersView(generics.ListAPIView):
    """List registered accounts for authenticated active staff members."""

    serializer_class = ManagedUserSerializer
    permission_classes = [IsActiveStaff]
    # The frontend expects a JSON array, not DRF's paginated envelope.
    pagination_class = None
    http_method_names = ["get", "head", "options"]

    def get_queryset(self):
        # A stable ordering keeps the table consistent after refresh.
        return get_user_model().objects.order_by("-date_joined", "-id")
