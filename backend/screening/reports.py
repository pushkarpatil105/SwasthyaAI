"""Patient-only analysis and revocable access to an original file for one visit."""
import json
import os
from pathlib import Path
import subprocess
import sys
from threading import BoundedSemaphore

from django.core.exceptions import ValidationError
from django.db.models import F
from django.http import FileResponse
from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from rest_framework.views import APIView

from accounts.permissions import IsPatient, IsVerifiedDoctor
from consultations.models import Consultation
from health_records.models import HealthRecordAttachment
from health_records.validators import inspect_attachment_file
from .models import ReportShare
from .services.labs import extract

WORKER = Path(__file__).parent / "services" / "report_reader.py"
CAPACITY = BoundedSemaphore(2)


class ReportThrottle(UserRateThrottle):
    scope = "report-reader"
    rate = "10/minute"


class ReportInput(serializers.Serializer):
    file = serializers.FileField(required=False)
    attachment = serializers.UUIDField(required=False)

    def validate(self, data):
        if len(data) != 1:
            raise serializers.ValidationError("Choose one file or an existing attachment.")
        return data


class AnalyseReport(APIView):
    permission_classes = [IsPatient]
    throttle_classes = [ReportThrottle]

    def post(self, request):
        incoming = ReportInput(data=request.data)
        incoming.is_valid(raise_exception=True)
        data = incoming.validated_data
        file = data.get("file")
        if "attachment" in data:
            file = get_object_or_404(HealthRecordAttachment, pk=data["attachment"],
                                     health_record__patient=request.user).file
        if not CAPACITY.acquire(blocking=False):
            return Response({"detail": "Reader busy. Please try again shortly."}, status=503)
        try:
            with file.open("rb") as stream:
                inspect_attachment_file(stream)
                worker_env = {k: v for k, v in os.environ.items() if k.upper() in {
                    "SYSTEMROOT", "WINDIR", "PATH", "TEMP", "TMP", "TMPDIR", "LANG", "LC_ALL"
                }}
                worker = subprocess.run([sys.executable, "-I", str(WORKER)], input=stream.read(), env=worker_env,
                                        capture_output=True, timeout=60, check=True)
            result = json.loads(worker.stdout)
        except ValidationError as exc:
            return Response({"detail": exc.messages[0]}, status=400)
        except (subprocess.SubprocessError, ValueError, OSError):
            return Response({"detail": "Cannot process this report right now."}, status=503)
        finally:
            CAPACITY.release()
        if "error" in result:
            return Response({"detail": result["error"]}, status=422)
        pages = result["pages"]
        response = Response({"rows": extract(pages), "pages": len(pages)})
        response["Cache-Control"] = "private, no-store"
        return response


class ShareInput(serializers.Serializer):
    visit = serializers.UUIDField()
    attachment = serializers.UUIDField()


def active_visits():
    return Consultation.objects.filter(status="ACCEPTED", doctor__verification_status="APPROVED",
                                       doctor__user__is_verified=True, doctor__user__is_active=True,
                                       doctor__user__role="DOCTOR")


def active_shares():
    return ReportShare.objects.select_related("attachment", "visit__doctor").filter(
        visit__in=active_visits(), visit__patient=F("attachment__health_record__patient"))


class Shares(APIView):
    def get_permissions(self):
        if self.request.method == "POST":
            return [IsPatient()]
        return [(IsPatient | IsVerifiedDoctor)()]

    def get(self, request):
        if request.user.role == "PATIENT":
            shares = active_shares().filter(visit__patient=request.user)
        else:
            shares = active_shares().filter(visit__doctor__user=request.user)
        return Response([{"id": share.pk, "visit": share.visit_id, "attachment": share.attachment_id,
                          "doctor": share.visit.doctor.full_name, "name": share.attachment.original_filename}
                         for share in shares])

    def post(self, request):
        incoming = ShareInput(data=request.data)
        incoming.is_valid(raise_exception=True)
        data = incoming.validated_data
        visit = get_object_or_404(active_visits(), pk=data["visit"], patient=request.user)
        attachment = get_object_or_404(HealthRecordAttachment, pk=data["attachment"],
                                       health_record__patient=request.user)
        share, created = ReportShare.objects.get_or_create(visit=visit, attachment=attachment)
        return Response({"id": share.id}, status=201 if created else 200)


class RevokeShare(APIView):
    permission_classes = [IsPatient]

    def delete(self, request, pk):
        get_object_or_404(ReportShare, pk=pk, attachment__health_record__patient=request.user).delete()
        return Response(status=204)


class DownloadSharedReport(APIView):
    permission_classes = [IsVerifiedDoctor]

    def get(self, request, pk):
        share = get_object_or_404(active_shares(), pk=pk, visit__doctor__user=request.user)
        file = share.attachment
        response = FileResponse(file.file.open("rb"), as_attachment=True, filename=file.original_filename,
                                content_type=file.content_type)
        response["Cache-Control"] = "private, no-store"
        return response
