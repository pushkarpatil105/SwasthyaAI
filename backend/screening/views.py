"""REST API views for dengue screening prediction and patient history."""

from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsPatient

from .models import DengueScreeningAssessment, SymptomCheck
from .serializers import (
    DenguePredictInputSerializer, DengueScreeningAssessmentSerializer,
    SymptomCheckSerializer, SymptomInputSerializer,
)
from .services.dengue_predictor import ScreeningServiceUnavailableError, run_dengue_screening
from ml.patterns.predict import load_model
from .services.modules import assess, needs_fever_model


class SymptomCheckView(APIView):
    permission_classes = [IsPatient]

    def get(self, request):
        history = SymptomCheck.objects.filter(patient=request.user)
        return Response(SymptomCheckSerializer(history, many=True).data)

    def post(self, request):
        serializer = SymptomInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            model = load_model() if needs_fever_model(data["symptoms"]) else None
            matches = assess(data["symptoms"], model)
            check = SymptomCheck(
                patient=request.user, symptoms=data["symptoms"],
                matches=matches, pattern=matches[0]["name"] if len(matches) == 1 else None,
                model_identifier=model["version"] + "/rules-v1" if model else "rules-v1",
            )
        except (OSError, ValueError, TypeError, KeyError, ArithmeticError):
            return Response({"detail": "Symptom comparison is temporarily unavailable."}, status=503)
        if data["save"]:
            check.save()
        return Response({
            **SymptomCheckSerializer(check).data,
            "disclaimer": "These experimental rules and synthetic examples cannot diagnose or exclude illness. Speak with a clinician about testing.",
        }, status=201 if data["save"] else 200)


class DenguePredictView(APIView):
    """POST /api/screening/dengue/predict/ — Patient-only dengue ML screening."""

    permission_classes = [IsPatient]

    def post(self, request: Request) -> Response:
        serializer = DenguePredictInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        validated_features = serializer.validated_data

        try:
            prediction = run_dengue_screening(validated_features)
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        except ScreeningServiceUnavailableError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)

        assessment = DengueScreeningAssessment.objects.create(
            patient=request.user,
            submitted_features=validated_features,
            prediction_label=prediction["prediction_label"],
            risk_level=prediction["risk_level"],
            probability_percent=prediction["probability_percent"],
            model_identifier=prediction["model_identifier"],
        )

        return Response(
            {
                "assessment_id": assessment.id,
                "prediction_label": assessment.prediction_label,
                "risk_level": assessment.risk_level,
                "probability_percent": float(assessment.probability_percent),
                "model_identifier": assessment.model_identifier,
                "disclaimer": prediction["disclaimer"],
                "emergency_warning": prediction["emergency_warning"],
                "created_at": assessment.created_at,
            },
            status=status.HTTP_201_CREATED,
        )


class DengueHistoryView(APIView):
    """GET /api/screening/dengue/history/ — Authenticated patient's own screening history."""

    permission_classes = [IsPatient]

    def get(self, request: Request) -> Response:
        assessments = DengueScreeningAssessment.objects.filter(patient=request.user).order_by(
            "-created_at", "-pk"
        )
        return Response(
            DengueScreeningAssessmentSerializer(assessments, many=True).data,
            status=status.HTTP_200_OK,
        )
