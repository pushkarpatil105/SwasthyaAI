"""Tests for the dengue ML prediction module (Step 5)."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ml.dengue.predict_dengue import DISCLAIMER, predict_dengue  # noqa: E402


def test_dengue_like_patient_scores_higher_than_flu_like_patient() -> None:
    dengue_like = {
        "Age": 28,
        "Gender": "Male",
        "Fever_Duration_Days": 5,
        "Body_Temperature_C": 39.6,
        "Systolic_BP": 100,
        "Diastolic_BP": 65,
        "Headache": 1,
        "Retro_Orbital_Pain": 1,
        "Muscle_Pain": 1,
        "Joint_Pain": 1,
        "Skin_Rash": 1,
        "Nausea_Vomiting": 1,
        "Abdominal_Pain": 0,
        "Fatigue": 1,
        "Bleeding_Gums_Nose": 0,
        "Cough": 0,
        "Sore_Throat_Runny_Nose": 0,
        "Diarrhea": 0,
        "Chills": 1,
        "Persistent_Vomiting": 0,
        "Mosquito_Exposure": 1,
    }

    flu_like = {
        "Age": 28,
        "Gender": "Male",
        "Fever_Duration_Days": 2,
        "Body_Temperature_C": 38.0,
        "Systolic_BP": 120,
        "Diastolic_BP": 80,
        "Headache": 1,
        "Retro_Orbital_Pain": 0,
        "Muscle_Pain": 0,
        "Joint_Pain": 0,
        "Skin_Rash": 0,
        "Nausea_Vomiting": 0,
        "Abdominal_Pain": 0,
        "Fatigue": 1,
        "Bleeding_Gums_Nose": 0,
        "Cough": 1,
        "Sore_Throat_Runny_Nose": 1,
        "Diarrhea": 0,
        "Chills": 0,
        "Persistent_Vomiting": 0,
        "Mosquito_Exposure": 0,
    }

    dengue_res = predict_dengue(dengue_like)
    flu_res = predict_dengue(flu_like)

    assert dengue_res["probability_percent"] > flu_res["probability_percent"]


def test_missing_bp_and_temperature_returns_valid_result() -> None:
    patient = {
        "Age": 35,
        "Gender": "Female",
        "Fever_Duration_Days": 4,
        "Body_Temperature_C": None,
        # Systolic_BP and Diastolic_BP omitted completely
        "Headache": 1,
        "Retro_Orbital_Pain": 1,
        "Muscle_Pain": 1,
        "Joint_Pain": 0,
        "Skin_Rash": None,  # Unknown symptom
        "Mosquito_Exposure": 1,
    }

    res = predict_dengue(patient)
    assert 0.0 <= res["probability_percent"] <= 100.0
    assert res["risk_level"] in {"Low", "Moderate", "High"}
    assert res["disclaimer"] == DISCLAIMER


def test_output_probability_bounds() -> None:
    minimal = {"Age": 20, "Gender": "Male", "Fever_Duration_Days": 1}
    res = predict_dengue(minimal)
    assert 0.0 <= res["probability_percent"] <= 100.0


@pytest.mark.parametrize(
    "bad_patient",
    [
        {"Age": 0, "Gender": "Male", "Fever_Duration_Days": 2},
        {"Age": 150, "Gender": "Female", "Fever_Duration_Days": 2},
        {"Age": 25, "Gender": "Male", "Fever_Duration_Days": 2, "Body_Temperature_C": 45.0},
        {"Age": 25, "Gender": "Male", "Fever_Duration_Days": 2, "Body_Temperature_C": 30.0},
        {"Age": 25, "Gender": "Other", "Fever_Duration_Days": 2},
        {"Age": 25, "Gender": "Male", "Fever_Duration_Days": 2, "Systolic_BP": 80, "Diastolic_BP": 90},
        {"Age": 25, "Gender": "Male", "Fever_Duration_Days": 2, "Headache": 5},
    ],
)
def test_invalid_inputs_raise_value_error(bad_patient: dict) -> None:
    with pytest.raises(ValueError):
        predict_dengue(bad_patient)

