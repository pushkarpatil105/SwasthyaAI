"""Views for Patient profiles, Doctor profiles, private documents, and Admin verification."""

from django.core.paginator import Paginator
from django.db.models import Q
from django.http import FileResponse
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User
from accounts.permissions import IsAdminRole, IsDoctor, IsPatient
from accounts.serializers import UserSerializer
from consultations.models import Consultation
from notifications.models import Notification
from notifications.services import notify_user

from .models import (
    DoctorProfile,
    DoctorVerificationAudit,
    DoctorVerificationDocument,
    PatientProfile,
)
from .services import approve_doctor_profile, reject_doctor_profile
from .serializers import (
    AdminAuditLogSerializer,
    AdminDecisionReasonSerializer,
    AdminDoctorDetailSerializer,
    AdminDoctorListSerializer,
    AdminPatientSummarySerializer,
    DoctorProfileSerializer,
    DoctorVerificationAuditSerializer,
    DoctorVerificationDocumentSerializer,
    PatientProfileSerializer,
)


def _paginate_queryset(queryset, request: Request, serializer_class):
    try:
        page_num = max(1, int(request.query_params.get("page", "1")))
        page_size = min(50, max(1, int(request.query_params.get("page_size", "10"))))
    except ValueError:
        page_num, page_size = 1, 10
    paginator = Paginator(queryset, page_size)
    page_obj = paginator.get_page(page_num)
    return {
        "results": serializer_class(page_obj.object_list, many=True).data,
        "count": paginator.count,
        "page": page_obj.number,
        "total_pages": paginator.num_pages,
    }


class PatientProfileView(APIView):
    """GET / PATCH /api/profiles/patient/ — Patient's own profile."""

    permission_classes = [IsPatient]

    def get(self, request: Request) -> Response:
        profile = PatientProfile.objects.filter(user=request.user).first()
        return Response(
            {
                "account": UserSerializer(request.user).data,
                "profile": PatientProfileSerializer(profile).data if profile else None,
            },
            status=status.HTTP_200_OK,
        )

    def patch(self, request: Request) -> Response:
        profile = PatientProfile.objects.filter(user=request.user).first()
        if profile is None:
            serializer = PatientProfileSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            profile = serializer.save(user=request.user)
            return Response(
                {
                    "account": UserSerializer(request.user).data,
                    "profile": PatientProfileSerializer(profile).data,
                },
                status=status.HTTP_201_CREATED,
            )

        serializer = PatientProfileSerializer(profile, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        profile = serializer.save()
        return Response(
            {
                "account": UserSerializer(request.user).data,
                "profile": PatientProfileSerializer(profile).data,
            },
            status=status.HTTP_200_OK,
        )


def notify_reviewers(profile):
    for admin in User.objects.filter(role=User.Role.ADMIN, is_active=True):
        notify_user(
            admin, Notification.NotificationType.DOCTOR_REVIEW_REQUESTED,
            "Doctor verification requested",
            f"{profile.full_name} is awaiting review in Doctor Verification.",
        )


class DoctorProfileView(APIView):
    """GET / PATCH /api/profiles/doctor/ — Doctor's own profile and verification status."""

    permission_classes = [IsDoctor]

    def get(self, request: Request) -> Response:
        profile = DoctorProfile.objects.filter(user=request.user).first()
        audits = (
            DoctorVerificationAuditSerializer(profile.verification_audits.all(), many=True).data
            if profile
            else []
        )
        return Response(
            {
                "account": UserSerializer(request.user).data,
                "profile": DoctorProfileSerializer(profile).data if profile else None,
                "audit_history": audits,
            },
            status=status.HTTP_200_OK,
        )

    def patch(self, request: Request) -> Response:
        profile = DoctorProfile.objects.filter(user=request.user).first()
        if profile is None:
            serializer = DoctorProfileSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            profile = serializer.save(
                user=request.user,
                verification_status=DoctorProfile.VerificationStatus.PENDING,
            )
            notify_reviewers(profile)
            return Response(
                {
                    "account": UserSerializer(request.user).data,
                    "profile": DoctorProfileSerializer(profile).data,
                    "audit_history": [],
                },
                status=status.HTTP_201_CREATED,
            )

        serializer = DoctorProfileSerializer(profile, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        previous_status = profile.verification_status
        profile = serializer.save()
        if previous_status != profile.verification_status and profile.verification_status == DoctorProfile.VerificationStatus.PENDING:
            notify_reviewers(profile)
        audits = DoctorVerificationAuditSerializer(profile.verification_audits.all(), many=True).data
        return Response(
            {
                "account": UserSerializer(request.user).data,
                "profile": DoctorProfileSerializer(profile).data,
                "audit_history": audits,
            },
            status=status.HTTP_200_OK,
        )


class DoctorDocumentListCreateView(APIView):
    """GET / POST /api/profiles/doctor/documents/ — List or upload doctor verification documents."""

    permission_classes = [IsDoctor]
    parser_classes = [MultiPartParser, FormParser]

    def get(self, request: Request) -> Response:
        profile = DoctorProfile.objects.filter(user=request.user).first()
        if profile is None:
            return Response([], status=status.HTTP_200_OK)
        docs = profile.documents.order_by("-uploaded_at")
        return Response(DoctorVerificationDocumentSerializer(docs, many=True).data)

    def post(self, request: Request) -> Response:
        profile = DoctorProfile.objects.filter(user=request.user).first()
        if profile is None:
            return Response(
                {"detail": "Please create your doctor profile before uploading documents."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        serializer = DoctorVerificationDocumentSerializer(
            data=request.data,
            context={"doctor_profile": profile},
        )
        serializer.is_valid(raise_exception=True)
        doc = serializer.save()
        return Response(
            DoctorVerificationDocumentSerializer(doc).data,
            status=status.HTTP_201_CREATED,
        )


class DoctorDocumentDeleteView(APIView):
    """DELETE /api/profiles/doctor/documents/<id>/ — Delete an unreviewed document."""

    permission_classes = [IsDoctor]

    def delete(self, request: Request, doc_id: int) -> Response:
        doc = get_object_or_404(
            DoctorVerificationDocument,
            id=doc_id,
            doctor_profile__user=request.user,
        )
        if doc.verification_status != DoctorVerificationDocument.DocumentStatus.PENDING:
            return Response(
                {"detail": "Documents used in a completed verification decision cannot be deleted."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        doc.file.delete(save=False)
        doc.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class DoctorDocumentDownloadView(APIView):
    """GET /api/profiles/doctor/documents/<id>/download/ — Authenticated owner-only download."""

    permission_classes = [IsDoctor]

    def get(self, request: Request, doc_id: int):
        doc = get_object_or_404(
            DoctorVerificationDocument,
            id=doc_id,
            doctor_profile__user=request.user,
        )
        return FileResponse(
            doc.file.open("rb"),
            as_attachment=True,
            filename=doc.original_filename,
            content_type=doc.content_type,
        )


class AdminPendingDoctorsView(APIView):
    """GET /api/profiles/admin/doctors/pending/ — List PENDING doctor applications."""

    permission_classes = [IsAdminRole]

    def get(self, request: Request) -> Response:
        qs = DoctorProfile.objects.filter(
            verification_status=DoctorProfile.VerificationStatus.PENDING
        ).select_related("user").order_by("created_at")
        return Response(AdminDoctorListSerializer(qs, many=True).data)


class AdminReviewedDoctorsView(APIView):
    """GET /api/profiles/admin/doctors/reviewed/ — List APPROVED and REJECTED applications."""

    permission_classes = [IsAdminRole]

    def get(self, request: Request) -> Response:
        qs = DoctorProfile.objects.filter(
            verification_status__in=[
                DoctorProfile.VerificationStatus.APPROVED,
                DoctorProfile.VerificationStatus.REJECTED,
            ]
        ).select_related("user").order_by("-reviewed_at")
        return Response(AdminDoctorListSerializer(qs, many=True).data)


class AdminDoctorDetailView(APIView):
    """GET /api/profiles/admin/doctors/<id>/ — Detailed doctor application for review."""

    permission_classes = [IsAdminRole]

    def get(self, request: Request, doctor_id: int) -> Response:
        profile = get_object_or_404(DoctorProfile.objects.select_related("user"), id=doctor_id)
        return Response(AdminDoctorDetailSerializer(profile).data)


class AdminDoctorDocumentDownloadView(APIView):
    """GET /api/profiles/admin/doctors/<id>/documents/<doc_id>/download/ — Admin-only document review."""

    permission_classes = [IsAdminRole]

    def get(self, request: Request, doctor_id: int, doc_id: int):
        doc = get_object_or_404(
            DoctorVerificationDocument,
            id=doc_id,
            doctor_profile_id=doctor_id,
        )
        return FileResponse(
            doc.file.open("rb"),
            as_attachment=True,
            filename=doc.original_filename,
            content_type=doc.content_type,
        )


class AdminApproveDoctorView(APIView):
    """POST /api/profiles/admin/doctors/<id>/approve/ — Transactional doctor approval."""

    permission_classes = [IsAdminRole]

    def post(self, request: Request, doctor_id: int) -> Response:
        notes = str(request.data.get("notes", "")).strip()
        get_object_or_404(DoctorProfile, id=doctor_id)
        profile = approve_doctor_profile(doctor_id, request.user, notes=notes)
        return Response(AdminDoctorDetailSerializer(profile).data, status=status.HTTP_200_OK)


class AdminRejectDoctorView(APIView):
    """POST /api/profiles/admin/doctors/<id>/reject/ — Transactional rejection with mandatory reason."""

    permission_classes = [IsAdminRole]

    def post(self, request: Request, doctor_id: int) -> Response:
        serializer = AdminDecisionReasonSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        reason = serializer.validated_data["reason"]
        get_object_or_404(DoctorProfile, id=doctor_id)
        profile = reject_doctor_profile(doctor_id, request.user, reason=reason)
        return Response(AdminDoctorDetailSerializer(profile).data, status=status.HTTP_200_OK)


class AdminOverviewStatsView(APIView):
    """GET /api/profiles/admin/overview/ — Real aggregate counts for admin dashboard."""

    permission_classes = [IsAdminRole]

    def get(self, request: Request) -> Response:
        return Response(
            {
                "total_patients": User.objects.filter(role=User.Role.PATIENT).count(),
                "total_doctors": User.objects.filter(role=User.Role.DOCTOR).count(),
                "pending_doctors": DoctorProfile.objects.filter(
                    verification_status=DoctorProfile.VerificationStatus.PENDING
                ).count(),
                "approved_doctors": DoctorProfile.objects.filter(
                    verification_status=DoctorProfile.VerificationStatus.APPROVED
                ).count(),
                "rejected_doctors": DoctorProfile.objects.filter(
                    verification_status=DoctorProfile.VerificationStatus.REJECTED
                ).count(),
                "total_consultations": Consultation.objects.count(),
                "pending_consultations": Consultation.objects.filter(
                    status=Consultation.ConsultationStatus.PENDING
                ).count(),
            },
            status=status.HTTP_200_OK,
        )


class AdminAllDoctorsView(APIView):
    """GET /api/profiles/admin/doctors/ — Filterable, paginated list of all DoctorProfiles."""

    permission_classes = [IsAdminRole]

    def get(self, request: Request) -> Response:
        qs = DoctorProfile.objects.select_related("user").order_by("-created_at")
        status_filter = request.query_params.get("status", "").strip().upper()
        if status_filter:
            if status_filter not in DoctorProfile.VerificationStatus.values:
                return Response(
                    {"status": "Invalid verification status filter."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            qs = qs.filter(verification_status=status_filter)

        search = request.query_params.get("search", "").strip()
        if search:
            qs = qs.filter(
                Q(full_name__icontains=search)
                | Q(user__email__icontains=search)
                | Q(specialization__icontains=search)
                | Q(medical_registration_number__icontains=search)
            )
        return Response(_paginate_queryset(qs, request, AdminDoctorListSerializer), status=status.HTTP_200_OK)


class AdminPatientsListView(APIView):
    """GET /api/profiles/admin/patients/ — Paginated, searchable list of registered patients."""

    permission_classes = [IsAdminRole]

    def get(self, request: Request) -> Response:
        qs = (
            User.objects.filter(role=User.Role.PATIENT)
            .select_related("patient_profile")
            .order_by("-date_joined")
        )
        search = request.query_params.get("search", "").strip()
        if search:
            qs = qs.filter(
                Q(username__icontains=search)
                | Q(email__icontains=search)
                | Q(first_name__icontains=search)
                | Q(last_name__icontains=search)
                | Q(patient_profile__full_name__icontains=search)
            )
        return Response(_paginate_queryset(qs, request, AdminPatientSummarySerializer), status=status.HTTP_200_OK)


class AdminVerificationAuditListView(APIView):
    """GET /api/profiles/admin/audits/ — Paginated verification audit log."""

    permission_classes = [IsAdminRole]

    def get(self, request: Request) -> Response:
        qs = DoctorVerificationAudit.objects.select_related(
            "doctor_profile", "doctor_profile__user", "reviewed_by"
        ).order_by("-created_at")
        status_filter = request.query_params.get("status", "").strip().upper()
        if status_filter:
            if status_filter not in DoctorProfile.VerificationStatus.values:
                return Response(
                    {"status": "Invalid status filter."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            qs = qs.filter(new_status=status_filter)

        search = request.query_params.get("search", "").strip()
        if search:
            qs = qs.filter(
                Q(doctor_profile__full_name__icontains=search)
                | Q(doctor_profile__user__email__icontains=search)
                | Q(reviewed_by__email__icontains=search)
            )
        return Response(_paginate_queryset(qs, request, AdminAuditLogSerializer), status=status.HTTP_200_OK)
