"""
Service layer bridging Django REST API with the existing `ml/dengue/` module.

The ML pipeline is loaded lazily on first inference request (never during Django
startup) and cached by `ml.dengue.predict_dengue`. Internal paths and stack
traces are never exposed to API callers.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[3]
ML_DENGUE_DIR = PROJECT_ROOT / "ml" / "dengue"
MODEL_PATH = ML_DENGUE_DIR / "models" / "dengue_model.joblib"
FEATURE_CONFIG_PATH = ML_DENGUE_DIR / "models" / "feature_config.json"
METRICS_PATH = ML_DENGUE_DIR / "models" / "metrics.json"

DISCLAIMER = (
    "This is an experimental academic screening estimate, not a medical diagnosis. "
    "It cannot confirm or rule out dengue, even when the estimate is low, and must "
    "not be used to prescribe medication or treatment. Please consult a qualified "
    "healthcare professional for evaluation and laboratory confirmation."
)

EMERGENCY_WARNING = (
    "Seek urgent emergency medical care immediately if you experience severe warning "
    "signs such as persistent vomiting, severe abdominal pain, bleeding gums or "
    "nosebleeds, difficulty breathing, confusion, or fainting."
)

RISK_LABELS = {
    "Low": "Low Screening Estimate (Not a Rule-Out)",
    "Moderate": "Moderate Screening Estimate (Medical Evaluation Advised)",
    "High": "Elevated Screening Estimate (Prompt Medical Evaluation Advised)",
}


class ScreeningServiceUnavailableError(Exception):
    """Raised when the ML model or required artifacts cannot be loaded or executed."""


def get_model_identifier() -> str:
    """Read the chosen model name from metrics.json if available."""
    try:
        if METRICS_PATH.exists():
            metrics = json.loads(METRICS_PATH.read_text(encoding="utf-8"))
            chosen = metrics.get("chosen_model", "LogisticRegression")
            return metrics.get("model_identifier", f"dengue_{chosen}_v1")
    except Exception:
        pass
    return "dengue_ml_v1"


def run_dengue_screening(patient_features: dict[str, Any]) -> dict[str, Any]:
    """
    Validate artifact availability and invoke `ml.dengue.predict_dengue()`.

    Raises:
        ValueError: If input features fail domain validation.
        ScreeningServiceUnavailableError: If model artifacts are missing or inference fails.
    """
    if not MODEL_PATH.exists() or not FEATURE_CONFIG_PATH.exists():
        raise ScreeningServiceUnavailableError(
            "Dengue screening service is temporarily unavailable."
        )

    try:
        from ml.dengue.predict_dengue import predict_dengue

        raw_result = predict_dengue(patient_features)
    except ValueError:
        raise
    except Exception as exc:
        raise ScreeningServiceUnavailableError(
            "Dengue screening service could not process this request."
        ) from exc

    risk_level = raw_result["risk_level"]
    return {
        "prediction_label": RISK_LABELS.get(risk_level, f"{risk_level} Screening Estimate"),
        "risk_level": risk_level,
        "probability_percent": float(raw_result["probability_percent"]),
        "model_identifier": get_model_identifier(),
        "disclaimer": DISCLAIMER,
        "emergency_warning": EMERGENCY_WARNING,
    }
