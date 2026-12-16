"""Permission classes for approved doctors in the consultations module."""

from rest_framework.permissions import BasePermission

from accounts.models import User
from profiles.models import DoctorProfile


class IsApprovedDoctor(BasePermission):
    """Allow access only to authenticated doctors whose DoctorProfile is APPROVED."""

    message = "Only administrator-approved doctors can manage availability or consultations."

    def has_permission(self, request, view) -> bool:
        user = request.user
        if not (user and user.is_authenticated and user.role == User.Role.DOCTOR and user.is_verified):
            return False
        return DoctorProfile.objects.filter(
            user=user,
            verification_status=DoctorProfile.VerificationStatus.APPROVED,
        ).exists()
