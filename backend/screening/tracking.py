"""Private logs and in-app reminders."""
from datetime import timedelta

from django.utils import timezone
from rest_framework import generics, serializers
from accounts.permissions import IsPatient
from .models import FollowUp, Measurement


class ReadingSerializer(serializers.ModelSerializer):
    bmi = serializers.SerializerMethodField()

    class Meta:
        model = Measurement
        fields = ("id", "measured_at", "systolic", "diastolic", "glucose", "weight", "height", "bmi", "a1c", "egfr")

    def get_bmi(self, obj):
        if obj.height and obj.weight:
            return round(float(obj.weight) / (float(obj.height) / 100) ** 2, 1)

    def validate(self, attrs):
        if attrs["measured_at"] > timezone.now() + timedelta(minutes=1):
            raise serializers.ValidationError("Choose a measurement time in the past.")
        limits = {"systolic": 400, "diastolic": 300, "weight": 800, "height": 300,
                  "glucose": 3000, "a1c": 100, "egfr": 500}
        values = {k: attrs[k] for k in limits if attrs.get(k) is not None}
        if not values:
            raise serializers.ValidationError("Add at least one measurement.")
        for key, value in values.items():
            if value <= 0 or value > limits[key]:
                raise serializers.ValidationError(f"Check {key} and its units.")
        if ("systolic" in values) != ("diastolic" in values):
            raise serializers.ValidationError("Add both blood pressure numbers.")
        if "systolic" in values and values["systolic"] <= values["diastolic"]:
            raise serializers.ValidationError("Systolic pressure must be greater than diastolic pressure.")
        if "height" in values and "weight" not in values:
            raise serializers.ValidationError("Add weight with your height to calculate BMI.")
        return attrs


class FollowUpSerializer(serializers.ModelSerializer):
    class Meta:
        model = FollowUp
        fields = ("id", "title", "due", "done")


class PatientLog(generics.GenericAPIView):
    permission_classes = [IsPatient]

    def get_queryset(self):
        return self.serializer_class.Meta.model.objects.filter(patient=self.request.user)

    def perform_create(self, serializer):
        serializer.save(patient=self.request.user)


class Readings(PatientLog, generics.ListCreateAPIView):
    serializer_class = ReadingSerializer


class ReadingDetail(PatientLog, generics.DestroyAPIView):
    serializer_class = ReadingSerializer


class Reminders(PatientLog, generics.ListCreateAPIView):
    serializer_class = FollowUpSerializer


class ReminderDetail(PatientLog, generics.RetrieveUpdateDestroyAPIView):
    serializer_class = FollowUpSerializer
