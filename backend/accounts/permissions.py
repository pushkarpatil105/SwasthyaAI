"""Role-based permission classes for Django REST Framework views."""

from rest_framework.permissions import BasePermission

from .models import User


class IsPatient(BasePermission):
    """Allow access only to authenticated users with the PATIENT role."""

    def has_permission(self, request, view) -> bool:
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role == User.Role.PATIENT
        )


class IsDoctor(BasePermission):
    """Allow access only to authenticated users with the DOCTOR role."""

    def has_permission(self, request, view) -> bool:
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role == User.Role.DOCTOR
        )


class IsVerifiedDoctor(BasePermission):
    """Allow access only to verified DOCTOR users."""

    message = "Doctor account is pending administrator verification."

    def has_permission(self, request, view) -> bool:
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role == User.Role.DOCTOR
            and request.user.is_verified
        )


class IsAdminRole(BasePermission):
    """Allow access only to users with the ADMIN role (or superusers)."""

    def has_permission(self, request, view) -> bool:
        return bool(
            request.user
            and request.user.is_authenticated
            and (request.user.role == User.Role.ADMIN or request.user.is_superuser)
        )
