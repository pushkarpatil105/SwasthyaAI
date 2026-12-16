"""Patient-only views for HealthRecord CRUD, search/filtering, and private attachments."""

from datetime import date

from django.db import transaction
from django.db.models import Q
from django.http import FileResponse
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsPatient

from .models import HealthRecord, HealthRecordAttachment
from .serializers import HealthRecordAttachmentSerializer, HealthRecordSerializer


class HealthRecordListCreateView(APIView):
    """GET / POST /api/health-records/ — List (with filtering) or create a record."""

    permission_classes = [IsPatient]

    def get(self, request: Request) -> Response:
        qs = HealthRecord.objects.filter(patient=request.user).prefetch_related("attachments")

        record_type = request.query_params.get("record_type", "").strip()
        if record_type:
            if record_type not in HealthRecord.RecordType.values:
                return Response(
                    {"record_type": "Invalid record type filter."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            qs = qs.filter(record_type=record_type)

        date_from_raw = request.query_params.get("date_from", "").strip()
        date_to_raw = request.query_params.get("date_to", "").strip()
        parsed_from = None
        parsed_to = None

        if date_from_raw:
            try:
                parsed_from = date.fromisoformat(date_from_raw)
            except ValueError:
                return Response(
                    {"date_from": "Use YYYY-MM-DD format."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            qs = qs.filter(record_date__gte=parsed_from)

        if date_to_raw:
            try:
                parsed_to = date.fromisoformat(date_to_raw)
            except ValueError:
                return Response(
                    {"date_to": "Use YYYY-MM-DD format."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            qs = qs.filter(record_date__lte=parsed_to)

        if parsed_from and parsed_to and parsed_from > parsed_to:
            return Response(
                {"date_from": "date_from cannot be after date_to."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        search = request.query_params.get("search", "").strip()
        if search:
            qs = qs.filter(
                Q(title__icontains=search) | Q(healthcare_provider__icontains=search)
            )

        return Response(HealthRecordSerializer(qs, many=True).data, status=status.HTTP_200_OK)

    def post(self, request: Request) -> Response:
        serializer = HealthRecordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        record = serializer.save(patient=request.user)
        return Response(HealthRecordSerializer(record).data, status=status.HTTP_201_CREATED)


class HealthRecordDetailView(APIView):
    """GET / PATCH / DELETE /api/health-records/<id>/ — Patient's own record."""

    permission_classes = [IsPatient]

    def get(self, request: Request, record_id) -> Response:
        record = get_object_or_404(
            HealthRecord.objects.prefetch_related("attachments"),
            id=record_id,
            patient=request.user,
        )
        return Response(HealthRecordSerializer(record).data, status=status.HTTP_200_OK)

    def patch(self, request: Request, record_id) -> Response:
        record = get_object_or_404(HealthRecord, id=record_id, patient=request.user)
        serializer = HealthRecordSerializer(record, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        record = serializer.save()
        return Response(HealthRecordSerializer(record).data, status=status.HTTP_200_OK)

    def delete(self, request: Request, record_id) -> Response:
        record = get_object_or_404(
            HealthRecord.objects.prefetch_related("attachments"),
            id=record_id,
            patient=request.user,
        )
        with transaction.atomic():
            for attachment in record.attachments.all():
                attachment.file.delete(save=False)
            record.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class HealthRecordAttachmentUploadView(APIView):
    """POST /api/health-records/<id>/attachments/ — Upload private medical attachment."""

    permission_classes = [IsPatient]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request: Request, record_id) -> Response:
        record = get_object_or_404(HealthRecord, id=record_id, patient=request.user)
        serializer = HealthRecordAttachmentSerializer(
            data=request.data,
            context={"health_record": record},
        )
        serializer.is_valid(raise_exception=True)
        attachment = serializer.save()
        return Response(
            HealthRecordAttachmentSerializer(attachment).data,
            status=status.HTTP_201_CREATED,
        )


class HealthRecordAttachmentDownloadView(APIView):
    """GET /api/health-records/attachments/<attachment_id>/download/ — Owner-only download."""

    permission_classes = [IsPatient]

    def get(self, request: Request, attachment_id):
        attachment = get_object_or_404(
            HealthRecordAttachment,
            id=attachment_id,
            health_record__patient=request.user,
        )
        return FileResponse(
            attachment.file.open("rb"),
            as_attachment=True,
            filename=attachment.original_filename,
            content_type=attachment.content_type,
        )


class HealthRecordAttachmentDeleteView(APIView):
    """DELETE /api/health-records/attachments/<attachment_id>/ — Owner-only delete."""

    permission_classes = [IsPatient]

    def delete(self, request: Request, attachment_id) -> Response:
        attachment = get_object_or_404(
            HealthRecordAttachment,
            id=attachment_id,
            health_record__patient=request.user,
        )
        with transaction.atomic():
            attachment.file.delete(save=False)
            attachment.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
