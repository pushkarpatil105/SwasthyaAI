"""Serializers for dengue screening input validation and assessment history."""

from rest_framework import serializers

from .models import DengueScreeningAssessment, SymptomCheck
from .services.modules import FOLLOW_UPS, SYMPTOMS


class SymptomInputSerializer(serializers.Serializer):
    symptoms = serializers.ListField(child=serializers.ChoiceField(choices=SYMPTOMS),
                                     min_length=1, max_length=len(SYMPTOMS))
    save = serializers.BooleanField(default=False)
    warning_signs = serializers.BooleanField()

    def validate(self, attrs):
        if set(self.initial_data) - set(self.fields):
            raise serializers.ValidationError("Unexpected field.")
        if len(set(attrs["symptoms"])) != len(attrs["symptoms"]):
            raise serializers.ValidationError("Each symptom must be unique.")
        selected = set(attrs["symptoms"])
        if any(k in selected and not selected.intersection(required) for k, required in FOLLOW_UPS.items()):
            raise serializers.ValidationError("Check the follow-up selections.")
        if attrs["warning_signs"]:
            raise serializers.ValidationError("Seek emergency care now. Do not wait for a screening result.")
        return attrs


class SymptomCheckSerializer(serializers.ModelSerializer):
    class Meta:
        model = SymptomCheck
        fields = ("id", "symptoms", "pattern", "matches", "model_identifier", "created_at")
        read_only_fields = fields

BINARY_SYMPTOM_FIELDS = (
    "Headache",
    "Retro_Orbital_Pain",
    "Muscle_Pain",
    "Joint_Pain",
    "Skin_Rash",
    "Nausea_Vomiting",
    "Abdominal_Pain",
    "Fatigue",
    "Bleeding_Gums_Nose",
    "Cough",
    "Sore_Throat_Runny_Nose",
    "Diarrhea",
    "Chills",
    "Persistent_Vomiting",
    "Mosquito_Exposure",
)

ALLOWED_INPUT_FIELDS = {
    "Age",
    "Gender",
    "Fever_Duration_Days",
    "Body_Temperature_C",
    "Systolic_BP",
    "Diastolic_BP",
    *BINARY_SYMPTOM_FIELDS,
}


class DenguePredictInputSerializer(serializers.Serializer):
    """Strict schema matching `ml/dengue/models/feature_config.json` (21 features)."""

    Age = serializers.IntegerField(min_value=1, max_value=100, required=True)
    Gender = serializers.ChoiceField(choices=["Male", "Female"], required=True)
    Fever_Duration_Days = serializers.IntegerField(min_value=0, max_value=60, required=True)
    Body_Temperature_C = serializers.FloatField(
        min_value=34.0, max_value=42.0, required=False, allow_null=True, default=None
    )
    Systolic_BP = serializers.FloatField(
        min_value=50.0, max_value=250.0, required=False, allow_null=True, default=None
    )
    Diastolic_BP = serializers.FloatField(
        min_value=30.0, max_value=160.0, required=False, allow_null=True, default=None
    )

    Headache = serializers.ChoiceField(choices=[0, 1], required=True, allow_null=True)
    Retro_Orbital_Pain = serializers.ChoiceField(choices=[0, 1], required=True, allow_null=True)
    Muscle_Pain = serializers.ChoiceField(choices=[0, 1], required=True, allow_null=True)
    Joint_Pain = serializers.ChoiceField(choices=[0, 1], required=True, allow_null=True)
    Skin_Rash = serializers.ChoiceField(choices=[0, 1], required=True, allow_null=True)
    Nausea_Vomiting = serializers.ChoiceField(choices=[0, 1], required=True, allow_null=True)
    Abdominal_Pain = serializers.ChoiceField(choices=[0, 1], required=True, allow_null=True)
    Fatigue = serializers.ChoiceField(choices=[0, 1], required=True, allow_null=True)
    Bleeding_Gums_Nose = serializers.ChoiceField(choices=[0, 1], required=True, allow_null=True)
    Cough = serializers.ChoiceField(choices=[0, 1], required=True, allow_null=True)
    Sore_Throat_Runny_Nose = serializers.ChoiceField(choices=[0, 1], required=True, allow_null=True)
    Diarrhea = serializers.ChoiceField(choices=[0, 1], required=True, allow_null=True)
    Chills = serializers.ChoiceField(choices=[0, 1], required=True, allow_null=True)
    Persistent_Vomiting = serializers.ChoiceField(choices=[0, 1], required=True, allow_null=True)
    Mosquito_Exposure = serializers.ChoiceField(choices=[0, 1], required=True, allow_null=True)

    def validate(self, attrs: dict) -> dict:
        if isinstance(self.initial_data, dict):
            extra_keys = set(self.initial_data.keys()) - ALLOWED_INPUT_FIELDS
            if extra_keys:
                raise serializers.ValidationError(
                    {k: "Unexpected field is not permitted." for k in sorted(extra_keys)}
                )

        sys_bp = attrs.get("Systolic_BP")
        dia_bp = attrs.get("Diastolic_BP")
        if sys_bp is not None and dia_bp is not None and sys_bp <= dia_bp:
            raise serializers.ValidationError(
                {"Systolic_BP": "Systolic BP must be greater than Diastolic BP."}
            )
        return attrs


class DengueScreeningAssessmentSerializer(serializers.ModelSerializer):
    """Read-only serializer for a patient's persisted dengue screening history."""

    class Meta:
        model = DengueScreeningAssessment
        fields = (
            "id",
            "submitted_features",
            "prediction_label",
            "risk_level",
            "probability_percent",
            "model_identifier",
            "created_at",
        )
        read_only_fields = fields
