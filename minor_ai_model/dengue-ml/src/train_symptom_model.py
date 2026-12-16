"""Train a clearly labelled, unreliable symptom-only demonstration model."""
from __future__ import annotations

import json
from pathlib import Path

import joblib
import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns
from sklearn.impute import SimpleImputer
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score, precision_score, recall_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.tree import DecisionTreeClassifier


PROJECT_DIR = Path(__file__).resolve().parents[1]
SOURCE_PATH = PROJECT_DIR / "data" / "raw" / "archive_2" / "dataset.csv"
MODEL_PATH = PROJECT_DIR / "models" / "dengue_symptom_experimental.joblib"
METADATA_PATH = PROJECT_DIR / "models" / "dengue_symptom_experimental_metadata.json"
RESULTS_DIR = PROJECT_DIR / "results"
FEATURES = ["Headache", "Retro_Orbital_Pain", "Myalgia", "Rash"]
TARGET = "Outcome"
RANDOM_STATE = 42


def main() -> None:
    frame = pd.read_csv(SOURCE_PATH)
    raw_rows = len(frame)
    duplicate_rows = int(frame.duplicated().sum())
    frame = frame.drop_duplicates().copy()
    required = FEATURES + [TARGET]
    missing_columns = [column for column in required if column not in frame.columns]
    if missing_columns:
        raise ValueError("Missing expected columns: " + ", ".join(missing_columns))
    for feature in FEATURES:
        values = set(frame[feature].dropna().unique())
        if not values.issubset({0, 1}):
            raise ValueError(f"{feature} is not a clearly binary 0/1 feature: {sorted(values)}")
    if frame[FEATURES].isna().any().any() or frame[TARGET].isna().any():
        raise ValueError("This experimental schema expects no missing feature or target values.")

    X = frame[FEATURES]
    y = frame[TARGET].astype(int)
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.20, stratify=y, random_state=RANDOM_STATE
    )
    pipeline = Pipeline([
        ("imputer", SimpleImputer(strategy="median")),
        ("model", DecisionTreeClassifier(max_depth=3, min_samples_leaf=20, random_state=RANDOM_STATE)),
    ])
    pipeline.fit(X_train, y_train)
    train_predictions = pipeline.predict(X_train)
    test_predictions = pipeline.predict(X_test)
    matrix = confusion_matrix(y_test, test_predictions, labels=[0, 1])
    tn, fp, fn, tp = matrix.ravel()
    metrics = {
        "dataset": str(SOURCE_PATH.relative_to(PROJECT_DIR)),
        "raw_rows": raw_rows,
        "duplicate_rows_removed_before_split": duplicate_rows,
        "rows_after_deduplication": int(len(frame)),
        "features": FEATURES,
        "excluded_from_symptom_model": {
            "IgG": "Exactly equals Outcome: direct target leakage.",
            "NS1": "Almost matches Outcome: severe leakage concern.",
            "IgM": "Diagnostic test field, not a symptom.",
            "Body_Temperature": "Class ranges do not overlap: artificial separation/leakage concern.",
            "Fever_Duration": "Nearly class-separating (0-2 only Outcome 0; 4-7 only Outcome 1), so excluded as an artificial-pattern concern.",
            "Joint_Pain": "Values are Moderate/Severe/missing; missing has no documented no-pain meaning, so it cannot be safely mapped from yes/no answers.",
            "Platelet_Count and WBC_Count": "Blood-test measurements, not symptom inputs; also strongly associated with target.",
        },
        "train_rows": int(len(X_train)),
        "test_rows": int(len(X_test)),
        "random_state": RANDOM_STATE,
        "model": {"type": "DecisionTreeClassifier", "max_depth": 3, "min_samples_leaf": 20},
        "training_accuracy": float(accuracy_score(y_train, train_predictions)),
        "test_accuracy": float(accuracy_score(y_test, test_predictions)),
        "precision_dataset_class_1": float(precision_score(y_test, test_predictions, pos_label=1, zero_division=0)),
        "recall_sensitivity_dataset_class_1": float(recall_score(y_test, test_predictions, pos_label=1, zero_division=0)),
        "specificity_dataset_class_0": float(tn / (tn + fp)) if tn + fp else 0.0,
        "f1_dataset_class_1": float(f1_score(y_test, test_predictions, pos_label=1, zero_division=0)),
        "confusion_matrix_labels": [0, 1],
        "confusion_matrix": matrix.tolist(),
        "classification_report": classification_report(y_test, test_predictions, labels=[0, 1], output_dict=True, zero_division=0),
        "warning": "This is an unreliable educational experiment on an undocumented, apparently artificial dataset. It is not clinically validated and its classes must not be interpreted as a real diagnosis or probability.",
    }
    metadata = {
        "model_kind": "symptom_experimental",
        "source_dataset": str(SOURCE_PATH.relative_to(PROJECT_DIR)),
        "target_column": TARGET,
        "features": FEATURES,
        "label_mapping": {"0": "dataset class 0", "1": "dataset class 1"},
        "feature_definitions": {
            "Headache": {"questionnaire_field": "headache", "reported_encoding": 1, "denied_encoding": 0},
            "Retro_Orbital_Pain": {"questionnaire_field": "pain_behind_eyes", "reported_encoding": 1, "denied_encoding": 0},
            "Myalgia": {"questionnaire_field": "muscle_pain", "reported_encoding": 1, "denied_encoding": 0},
            "Rash": {"questionnaire_field": "rash", "reported_encoding": 1, "denied_encoding": 0},
        },
        "reliability_warning": metrics["warning"],
    }
    RESULTS_DIR.mkdir(exist_ok=True)
    MODEL_PATH.parent.mkdir(exist_ok=True)
    joblib.dump(pipeline, MODEL_PATH)
    METADATA_PATH.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    (RESULTS_DIR / "symptom_experimental_metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    report = [
        "# Experimental symptom-model evaluation",
        "",
        "This separate model is an unreliable educational demonstration, not a clinical model.",
        "",
        f"- Features: {', '.join(FEATURES)} (each uses documented dataset encoding 0=no/denied, 1=yes/reported)",
        f"- Train/test rows: {len(X_train)}/{len(X_test)}; stratified split, random_state={RANDOM_STATE}",
        f"- Training accuracy: {metrics['training_accuracy']:.4f}",
        f"- Held-out test accuracy: {metrics['test_accuracy']:.4f}",
        f"- Precision, dataset class 1: {metrics['precision_dataset_class_1']:.4f}",
        f"- Recall/sensitivity, dataset class 1: {metrics['recall_sensitivity_dataset_class_1']:.4f}",
        f"- Specificity, dataset class 0: {metrics['specificity_dataset_class_0']:.4f}",
        f"- F1-score, dataset class 1: {metrics['f1_dataset_class_1']:.4f}",
        f"- Confusion matrix [[TN, FP], [FN, TP]]: {matrix.tolist()}",
        "",
        "Dataset warning: IgG exactly equals Outcome; NS1 and body temperature also show leakage/artificial separation. Fever duration was excluded because it is nearly class-separating. The remaining symptom patterns may still be artificial, and no dataset provenance or clinical validation was provided.",
    ]
    (RESULTS_DIR / "symptom_experimental_metrics.txt").write_text("\n".join(report), encoding="utf-8")
    assessment = [
        "# Symptom-only experimental-model data assessment",
        "",
        "Source: `data/raw/archive_2/dataset.csv` (1,000 rows, 0 exact duplicates, target `Outcome`).",
        "",
        "## Leakage and exclusion decision",
        "",
        "- `IgG` exactly equals `Outcome` in every row: direct target leakage.",
        "- `NS1` has absolute correlation 0.972 with `Outcome`.",
        "- `Body_Temperature` has completely separated class ranges: Outcome 0 is 36.0-37.6 and Outcome 1 is 38.1-40.6.",
        "- `Fever_Duration` is also near-separated: values 0-2 occur only in Outcome 0 and values 4-7 occur only in Outcome 1; value 3 occurs in both. It is excluded.",
        "- `IgM`, blood counts, NS1, IgG, and body temperature are not questionnaire symptoms and are excluded.",
        "- `Joint_Pain` is excluded: it contains `Moderate`, `Severe`, and 491 missing values. The dataset does not document that a missing value means no joint pain, so yes/no questionnaire answers cannot be mapped safely.",
        "",
        "## Selected schema",
        "",
        "Only `Headache`, `Retro_Orbital_Pain`, `Myalgia`, and `Rash` are used. Each is an actual binary 0/1 column with no missing values, and the questionnaire maps only explicit reported/denied answers to 1/0. Unknown answers prevent a model prediction.",
        "",
        "## Target-pattern evidence",
        "",
    ]
    for feature in FEATURES:
        assessment += [f"### {feature}", "", "```text", pd.crosstab(frame[feature], frame[TARGET]).to_string(), "```", ""]
    assessment += [
        "## Conclusion",
        "",
        "A pipeline is saved only as an educational experimental demonstration. The target provenance is undocumented and the excluded-field patterns strongly suggest artificial data generation or leakage. The measured held-out score must not be treated as meaningful clinical performance.",
    ]
    (RESULTS_DIR / "symptom_model_data_assessment.md").write_text("\n".join(assessment), encoding="utf-8")
    plt.figure(figsize=(5, 4))
    sns.heatmap(matrix, annot=True, fmt="d", cmap="Oranges", xticklabels=["dataset class 0", "dataset class 1"], yticklabels=["dataset class 0", "dataset class 1"])
    plt.xlabel("Predicted class")
    plt.ylabel("Actual class")
    plt.title("Experimental symptom model: held-out test")
    plt.tight_layout()
    plt.savefig(RESULTS_DIR / "symptom_experimental_confusion_matrix.png", dpi=160)
    plt.close()
    print((RESULTS_DIR / "symptom_experimental_metrics.txt").read_text(encoding="utf-8"))
    print(f"Saved separate experimental symptom model to {MODEL_PATH}")


if __name__ == "__main__":
    main()
