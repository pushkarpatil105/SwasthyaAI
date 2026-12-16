"""Validate and document the conservative experimental dataset selection."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd


PROJECT_DIR = Path(__file__).resolve().parents[1]
SOURCE_PATH = PROJECT_DIR / "data" / "raw" / "hematological_dataset" / "Dengue Fever Hematological Dataset Clinical Insights for Improved Diagnosis and Patient Management" / "Dengue Fever Hematological Dataset.csv"
METADATA_PATH = PROJECT_DIR / "models" / "feature_metadata.json"
SAMPLE_PATH = PROJECT_DIR / "data" / "sample_input_synthetic.json"


def main() -> None:
    if not SOURCE_PATH.exists():
        raise FileNotFoundError(f"Selected dataset is missing: {SOURCE_PATH}")
    frame = pd.read_csv(SOURCE_PATH)
    target = "Result"
    if target not in frame.columns:
        raise ValueError(f"Expected target column '{target}' was not found.")
    if frame[target].isna().any():
        raise ValueError("Target contains missing labels. Resolve this explicitly before training.")
    labels = sorted(frame[target].astype(str).unique().tolist())
    if set(labels) != {"negative", "positive"}:
        raise ValueError(f"Expected labels 'negative' and 'positive', got {labels}")

    features = [column for column in frame.columns if column != target]
    numeric_features = frame[features].select_dtypes(include="number").columns.tolist()
    categorical_features = [column for column in features if column not in numeric_features]
    metadata = {
        "source_dataset": str(SOURCE_PATH.relative_to(PROJECT_DIR)),
        "target_column": target,
        "positive_class": "positive",
        "negative_class": "negative",
        "features": features,
        "numeric_features": numeric_features,
        "categorical_features": categorical_features,
        "excluded_features": {
            "Outcome dataset columns": "The separate 1,000-row Outcome dataset is excluded because its audit shows direct leakage/artificial separation (notably IgG, NS1, and temperature).",
            target: "The label is never used as a model input.",
        },
        "cleaning": "No source rows are altered. Exact duplicate rows are removed in memory before the train/test split. Numeric missing values are median-imputed and categorical missing values are most-frequent-imputed inside the training pipeline.",
        "warning": "This is an educational, experimental dataset selection. Dataset provenance and clinical validity were not provided and must be independently verified.",
    }
    METADATA_PATH.parent.mkdir(exist_ok=True)
    METADATA_PATH.write_text(json.dumps(metadata, indent=2), encoding="utf-8")

    # A non-patient demonstration record: medians/modes computed from the selected dataset.
    example = {}
    for column in features:
        if column in numeric_features:
            example[column] = float(frame[column].median())
        else:
            example[column] = str(frame[column].mode(dropna=True).iloc[0])
    SAMPLE_PATH.write_text(json.dumps(example, indent=2), encoding="utf-8")
    print(f"Selected {len(features)} features from {len(frame)} rows.")
    print(f"Saved metadata to {METADATA_PATH}")
    print(f"Saved synthetic demonstration input to {SAMPLE_PATH}")


if __name__ == "__main__":
    main()
