"""Run a schema-validated educational prediction with the saved pipeline."""
from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import joblib
import pandas as pd


PROJECT_DIR = Path(__file__).resolve().parents[1]
MODEL_PATH = PROJECT_DIR / "models" / "dengue_hematology_selected_pipeline.joblib"
METADATA_PATH = PROJECT_DIR / "models" / "hematology_selected_metadata.json"


@dataclass(frozen=True)
class HematologyPrediction:
    """Structured output for the blood-test model; probability is intentionally absent."""

    model_available: bool
    class_prediction: str | None
    probability: float | None
    limitations: tuple[str, ...]


def load_and_validate(input_path: Path, metadata: dict) -> pd.DataFrame:
    try:
        record = json.loads(input_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise ValueError(f"Input must be valid JSON: {error}") from error
    if not isinstance(record, dict):
        raise ValueError("Input JSON must be one object containing feature names and values.")
    features = metadata["features"]
    missing = [feature for feature in features if feature not in record]
    extra = [key for key in record if key not in features]
    if missing:
        raise ValueError("Missing required features: " + ", ".join(missing))
    if extra:
        raise ValueError("Unexpected feature names: " + ", ".join(extra))
    row = pd.DataFrame([{feature: record[feature] for feature in features}])
    for feature in metadata["numeric_features"]:
        try:
            row[feature] = pd.to_numeric(row[feature], errors="raise")
        except (TypeError, ValueError) as error:
            raise ValueError(f"'{feature}' must be a number.") from error
    return row


def predict_record(
    record: dict,
    metadata: dict | None = None,
    model_path: Path = MODEL_PATH,
    model_loader: Callable[[Path], object] = joblib.load,
) -> HematologyPrediction:
    """Validate and predict one hematology record, never symptom-only input."""
    if metadata is None:
        if not METADATA_PATH.exists():
            return HematologyPrediction(False, None, None, ("Hematology model metadata is unavailable.",))
        metadata = json.loads(METADATA_PATH.read_text(encoding="utf-8"))
    if not isinstance(record, dict):
        raise ValueError("Input must be one object containing hematology feature names and values.")
    features = metadata["features"]
    missing = [feature for feature in features if feature not in record]
    extra = [key for key in record if key not in features]
    if missing:
        raise ValueError("Missing required features: " + ", ".join(missing))
    if extra:
        raise ValueError("Unexpected feature names: " + ", ".join(extra))
    row = pd.DataFrame([{feature: record[feature] for feature in features}])
    for feature in metadata["numeric_features"]:
        try:
            row[feature] = pd.to_numeric(row[feature], errors="raise")
        except (TypeError, ValueError) as error:
            raise ValueError(f"'{feature}' must be a number.") from error
    if not model_path.exists():
        return HematologyPrediction(False, None, None, ("Hematology model file is unavailable.",))
    model = model_loader(model_path)
    prediction = str(model.predict(row)[0])
    return HematologyPrediction(
        True,
        prediction,
        None,
        (metadata.get("warning", "This is an educational model, not a diagnosis."),),
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Educational dengue-model demonstration prediction.")
    parser.add_argument("--input", required=True, type=Path, help="JSON file with exactly the saved model's feature names.")
    args = parser.parse_args()
    if not MODEL_PATH.exists() or not METADATA_PATH.exists():
        raise FileNotFoundError("Saved model/metadata missing. Run prepare_data.py and train_model.py first.")
    metadata = json.loads(METADATA_PATH.read_text(encoding="utf-8"))
    row = load_and_validate(args.input, metadata)
    result = predict_record(
        {feature: row.iloc[0][feature] for feature in metadata["features"]},
        metadata=metadata,
    )
    if not result.model_available:
        raise FileNotFoundError("Saved hematology model is unavailable.")
    prediction = result.class_prediction
    if prediction == metadata["positive_class"]:
        print("Model classified this input as dengue-positive.")
    else:
        print("Model classified this input as dengue-negative.")
    print("Educational demonstration only — this is not a medical diagnosis or a calibrated disease probability.")


if __name__ == "__main__":
    try:
        main()
    except (FileNotFoundError, ValueError) as error:
        print(f"Input error: {error}")
        raise SystemExit(2)
