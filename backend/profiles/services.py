"""Shared transactional service functions for doctor verification (API + Django Admin)."""

from django.db import transaction
from django.utils import timezone

from .models import DoctorProfile, DoctorVerificationAudit, DoctorVerificationDocument


def approve_doctor_profile(profile_id: int, admin_user, notes: str = "") -> DoctorProfile:
    """Approve a DoctorProfile, verify its User, update pending docs, and record audit."""
    with transaction.atomic():
        profile = (
            DoctorProfile.objects.select_for_update()
            .select_related("user")
            .get(id=profile_id)
        )
        previous_status = profile.verification_status
        profile.verification_status = DoctorProfile.VerificationStatus.APPROVED
        profile.rejection_reason = ""
        profile.reviewed_at = timezone.now()
        profile.reviewed_by = admin_user
        profile.save(
            update_fields=[
                "verification_status",
                "rejection_reason",
                "reviewed_at",
                "reviewed_by",
                "updated_at",
            ]
        )
        profile.user.is_verified = True
        profile.user.save(update_fields=["is_verified"])

        profile.documents.filter(
            verification_status=DoctorVerificationDocument.DocumentStatus.PENDING
        ).update(verification_status=DoctorVerificationDocument.DocumentStatus.APPROVED)

        DoctorVerificationAudit.objects.create(
            doctor_profile=profile,
            previous_status=previous_status,
            new_status=DoctorProfile.VerificationStatus.APPROVED,
            reviewed_by=admin_user,
            reason=notes or "Application approved by administrator.",
        )
        return profile


def reject_doctor_profile(profile_id: int, admin_user, reason: str) -> DoctorProfile:
    """Reject a DoctorProfile with mandatory reason, revoke verification, and record audit."""
    clean_reason = reason.strip()
    if not clean_reason:
        raise ValueError("Rejection reason is required.")

    with transaction.atomic():
        profile = (
            DoctorProfile.objects.select_for_update()
            .select_related("user")
            .get(id=profile_id)
        )
        previous_status = profile.verification_status
        profile.verification_status = DoctorProfile.VerificationStatus.REJECTED
        profile.rejection_reason = clean_reason
        profile.reviewed_at = timezone.now()
        profile.reviewed_by = admin_user
        profile.save(
            update_fields=[
                "verification_status",
                "rejection_reason",
                "reviewed_at",
                "reviewed_by",
                "updated_at",
            ]
        )
        profile.user.is_verified = False
        profile.user.save(update_fields=["is_verified"])

        profile.documents.filter(
            verification_status=DoctorVerificationDocument.DocumentStatus.PENDING
        ).update(verification_status=DoctorVerificationDocument.DocumentStatus.REJECTED)

        DoctorVerificationAudit.objects.create(
            doctor_profile=profile,
            previous_status=previous_status,
            new_status=DoctorProfile.VerificationStatus.REJECTED,
            reviewed_by=admin_user,
            reason=clean_reason,
        )
        return profile
