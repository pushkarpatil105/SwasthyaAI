"""
Prediction module for Dengue screening.

Exposes `predict_dengue(patient: dict) -> dict` with:
- Lazy loading and caching of the saved scikit-learn Pipeline and feature config.
- Input validation for impossible clinical values.
- Automatic median imputation for missing/None values (including unknown symptoms).

Note on missing binary symptoms:
    Chatbot answers map Yes -> 1, No -> 0, Unknown -> None (missing).
    When a binary symptom is None/missing, the saved SimpleImputer(strategy="median")
    replaces it with the training set's median value for that symptom (typically 0 or 1
    depending on prevalence in the training data).
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd

MODELS_DIR = Path(__file__).resolve().parent / "models"
MODEL_PATH = MODELS_DIR / "dengue_model.joblib"
FEATURE_CONFIG_PATH = MODELS_DIR / "feature_config.json"

# Risk level cutoffs (in percentage 0-100):
#   Low:      < 30
#   Moderate: 30 to 60 (inclusive)
#   High:     > 60
RISK_THRESHOLDS = {
    "low_max": 30.0,
    "moderate_max": 60.0,
}

DISCLAIMER = (
    "This is a preliminary screening estimate, not a medical diagnosis. "
    "Please consult a doctor and get tested for confirmation."
)

# Valid ranges for numeric inputs
NUMERIC_BOUNDS = {
    "Age": (1, 100),
    "Fever_Duration_Days": (0, 60),
    "Body_Temperature_C": (34.0, 42.0),
    "Systolic_BP": (50.0, 250.0),
    "Diastolic_BP": (30.0, 160.0),
}

# Module-level cache so the model and config are loaded only once
_MODEL_CACHE: Any = None
_CONFIG_CACHE: dict | None = None


def _load_artifacts() -> tuple[Any, dict]:
    """Load and cache the trained pipeline and feature_config.json."""
    global _MODEL_CACHE, _CONFIG_CACHE
    if _MODEL_CACHE is None:
        if not MODEL_PATH.exists():
            raise FileNotFoundError(
                f"Trained model not found at {MODEL_PATH}. Run ml/dengue/train_dengue.py first."
            )
        _MODEL_CACHE = joblib.load(MODEL_PATH)
    if _CONFIG_CACHE is None:
        if not FEATURE_CONFIG_PATH.exists():
            raise FileNotFoundError(
                f"Feature config not found at {FEATURE_CONFIG_PATH}. Run ml/dengue/train_dengue.py first."
            )
        _CONFIG_CACHE = json.loads(FEATURE_CONFIG_PATH.read_text(encoding="utf-8"))
    return _MODEL_CACHE, _CONFIG_CACHE


def _is_missing(value: Any) -> bool:
    """Return True if value represents an unknown/missing entry."""
    if value is None:
        return True
    if isinstance(value, float) and math.isnan(value):
        return True
    if isinstance(value, str) and value.strip().lower() in {"", "unknown", "none", "skip"}:
        return True
    return False


def _encode_gender(value: Any, gender_encoding: dict[str, int]) -> float:
    """Validate and encode Gender as 0/1 (or np.nan if missing)."""
    if _is_missing(value):
        return float("nan")
    if isinstance(value, (int, float)) and value in (0, 1):
        return float(value)
    if isinstance(value, str):
        cleaned = value.strip().capitalize()
        if cleaned in gender_encoding:
            return float(gender_encoding[cleaned])
    raise ValueError(f"Invalid Gender value: {value!r}. Expected 'Male', 'Female', 0, or 1.")


def _validate_numeric(name: str, value: Any) -> float:
    """Validate a numeric feature against clinical bounds (or return np.nan if missing)."""
    if _is_missing(value):
        return float("nan")
    if isinstance(value, bool):
        raise ValueError(f"{name} must be a number, not a boolean.")
    try:
        num = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} must be a valid number, got {value!r}.") from exc

    if not math.isfinite(num):
        raise ValueError(f"{name} must be finite, got {value!r}.")

    low, high = NUMERIC_BOUNDS[name]
    if num < low or num > high:
        raise ValueError(f"{name} must be between {low} and {high}, got {num}.")
    return num


def _validate_binary_symptom(name: str, value: Any) -> float:
    """
    Validate a binary symptom (1 = Yes, 0 = No, None/missing = Unknown).
    Missing values become np.nan and are imputed using the training median.
    """
    if _is_missing(value):
        return float("nan")
    if isinstance(value, bool):
        return 1.0 if value else 0.0
    if isinstance(value, (int, float)) and value in (0, 1):
        return float(value)
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in {"yes", "y", "1", "true"}:
            return 1.0
        if lowered in {"no", "n", "0", "false"}:
            return 0.0
    raise ValueError(f"Invalid value for symptom '{name}': {value!r}. Expected 1 (Yes), 0 (No), or None (Unknown).")


def _risk_level(probability_percent: float) -> str:
    """Map probability percentage (0-100) to Low / Moderate / High."""
    if probability_percent < RISK_THRESHOLDS["low_max"]:
        return "Low"
    if probability_percent <= RISK_THRESHOLDS["moderate_max"]:
        return "Moderate"
    return "High"


def predict_dengue(patient: dict) -> dict:
    """
    Predict dengue screening probability and risk level for one patient.

    Args:
        patient: Dictionary mapping feature names to values. Missing keys or None
                 represent unknown values and are imputed automatically.

    Returns:
        dict with keys:
            - probability_percent (float, 0-100, 1 decimal)
            - risk_level ("Low" | "Moderate" | "High")
            - disclaimer (str)
    """
    if not isinstance(patient, dict):
        raise ValueError("patient must be a dictionary of feature values.")

    model, config = _load_artifacts()
    ordered_features: list[str] = config["ordered_features"]
    binary_symptoms: set[str] = set(config["binary_symptoms"])
    gender_encoding: dict[str, int] = config["gender_encoding"]

    row: dict[str, float] = {}
    for feature in ordered_features:
        raw_val = patient.get(feature, None)
        if feature == "Gender":
            row[feature] = _encode_gender(raw_val, gender_encoding)
        elif feature in binary_symptoms:
            row[feature] = _validate_binary_symptom(feature, raw_val)
        elif feature in NUMERIC_BOUNDS:
            row[feature] = _validate_numeric(feature, raw_val)
        else:
            row[feature] = float("nan") if _is_missing(raw_val) else float(raw_val)

    # Cross-field check: if both BP values are provided, systolic must exceed diastolic
    sys_bp = row.get("Systolic_BP", float("nan"))
    dia_bp = row.get("Diastolic_BP", float("nan"))
    if not math.isnan(sys_bp) and not math.isnan(dia_bp) and sys_bp <= dia_bp:
        raise ValueError(
            f"Systolic_BP ({sys_bp}) must be greater than Diastolic_BP ({dia_bp})."
        )

    df_input = pd.DataFrame([row], columns=ordered_features)
    prob_positive = float(model.predict_proba(df_input)[0, 1])
    probability_percent = round(max(0.0, min(100.0, prob_positive * 100.0)), 1)

    return {
        "probability_percent": probability_percent,
        "risk_level": _risk_level(probability_percent),
        "disclaimer": DISCLAIMER,
    }

