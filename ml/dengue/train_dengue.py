"""
Training pipeline for the Dengue screening ML model.

This script:
1. Loads the synthetic dengue dataset (1800 rows).
2. Drops Patient_ID and encodes Gender (Male=1, Female=0).
3. Splits data into stratified 80% train and 20% test sets (random_state=42).
4. Trains three scikit-learn Pipelines (each with median imputation + classifier)
   on the training set only to avoid data leakage.
5. Selects by stratified cross-validation on the training portion only.
6. Evaluates the selected model once on the held-out synthetic test set and saves:
   - ml/dengue/models/dengue_model.joblib
   - ml/dengue/models/metrics.json
   - ml/dengue/models/feature_config.json
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import joblib
import sklearn
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import StratifiedKFold, cross_validate, train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import Pipeline
from sklearn.tree import DecisionTreeClassifier

# Paths relative to the project root
PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATASET_PATH = PROJECT_ROOT / "minor_ai_model" / "dengue_synthetic_dataset.csv"
MODELS_DIR = Path(__file__).resolve().parent / "models"
MODEL_OUTPUT_PATH = MODELS_DIR / "dengue_model.joblib"
METRICS_OUTPUT_PATH = MODELS_DIR / "metrics.json"
FEATURE_CONFIG_PATH = MODELS_DIR / "feature_config.json"

TARGET_COLUMN = "Dengue"
ID_COLUMN = "Patient_ID"
SCREENING_THRESHOLD = 0.40
RANDOM_STATE = 42

# Gender encoding used consistently during training and prediction
GENDER_ENCODING = {"Female": 0, "Male": 1}

# Numeric features vs. binary (0/1) symptom features
NUMERIC_FEATURES = [
    "Age",
    "Gender",
    "Fever_Duration_Days",
    "Body_Temperature_C",
    "Systolic_BP",
    "Diastolic_BP",
]

BINARY_SYMPTOM_FEATURES = [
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
]

# Chatbot question metadata stored in feature_config.json so the UI/chatbot
# is completely config-driven without hardcoded question lists.
QUESTION_DEFINITIONS = {
    "Age": {
        "prompt": "What is your age (in years)?",
        "type": "integer",
        "required": True,
        "min": 1,
        "max": 100,
    },
    "Gender": {
        "prompt": "What is your gender?",
        "type": "choice",
        "options": ["Male", "Female"],
        "required": True,
    },
    "Fever_Duration_Days": {
        "prompt": "How many days have you had a fever? (Enter 0 if no fever)",
        "type": "integer",
        "required": True,
        "min": 0,
        "max": 60,
    },
    "Body_Temperature_C": {
        "prompt": "What is your body temperature in Celsius? (Optional, leave blank or type 'unknown' if not measured)",
        "type": "float",
        "required": False,
        "min": 34.0,
        "max": 42.0,
    },
    "Systolic_BP": {
        "prompt": "What is your Systolic BP (top number, e.g. 120)? (Optional, skip if unavailable)",
        "type": "float",
        "required": False,
        "min": 50.0,
        "max": 250.0,
    },
    "Diastolic_BP": {
        "prompt": "What is your Diastolic BP (bottom number, e.g. 80)? (Optional, skip if unavailable)",
        "type": "float",
        "required": False,
        "min": 30.0,
        "max": 160.0,
    },
    "Headache": {"prompt": "Do you have a headache?", "type": "yes_no_unknown"},
    "Retro_Orbital_Pain": {"prompt": "Do you have pain behind your eyes (retro-orbital pain)?", "type": "yes_no_unknown"},
    "Muscle_Pain": {"prompt": "Do you have muscle pain or body aches?", "type": "yes_no_unknown"},
    "Joint_Pain": {"prompt": "Do you have joint pain?", "type": "yes_no_unknown"},
    "Skin_Rash": {"prompt": "Do you have a skin rash?", "type": "yes_no_unknown"},
    "Nausea_Vomiting": {"prompt": "Are you experiencing nausea or vomiting?", "type": "yes_no_unknown"},
    "Abdominal_Pain": {"prompt": "Do you have abdominal (stomach) pain?", "type": "yes_no_unknown"},
    "Fatigue": {"prompt": "Are you experiencing unusual fatigue or tiredness?", "type": "yes_no_unknown"},
    "Bleeding_Gums_Nose": {"prompt": "Do you have bleeding gums or a nosebleed?", "type": "yes_no_unknown"},
    "Cough": {"prompt": "Do you have a cough?", "type": "yes_no_unknown"},
    "Sore_Throat_Runny_Nose": {"prompt": "Do you have a sore throat or runny nose?", "type": "yes_no_unknown"},
    "Diarrhea": {"prompt": "Do you have diarrhea?", "type": "yes_no_unknown"},
    "Chills": {"prompt": "Are you experiencing chills?", "type": "yes_no_unknown"},
    "Persistent_Vomiting": {"prompt": "Are you experiencing persistent vomiting?", "type": "yes_no_unknown"},
    "Mosquito_Exposure": {"prompt": "Have you had recent mosquito exposure or bites?", "type": "yes_no_unknown"},
}


def load_dataset(csv_path: Path) -> tuple[pd.DataFrame, pd.Series, list[str]]:
    """Load the CSV, drop Patient_ID, encode Gender, and return X, y, feature_names."""
    df = pd.read_csv(csv_path)

    if ID_COLUMN in df.columns:
        df = df.drop(columns=[ID_COLUMN])

    # Encode Gender as 0/1
    df["Gender"] = df["Gender"].map(GENDER_ENCODING)
    if df["Gender"].isna().any():
        raise ValueError("Unexpected Gender values found in dataset.")

    feature_names = [col for col in df.columns if col != TARGET_COLUMN]
    X = df[feature_names]
    y = df[TARGET_COLUMN].astype(int)
    return X, y, feature_names


def evaluate_model(pipeline: Pipeline, X_test: pd.DataFrame, y_test: pd.Series) -> dict:
    """Compute classification metrics on the test set."""
    y_pred = pipeline.predict(X_test)
    y_prob = pipeline.predict_proba(X_test)[:, 1]

    tn, fp, fn, tp = confusion_matrix(y_test, y_pred).ravel()
    specificity = tn / (tn + fp) if (tn + fp) > 0 else 0.0

    # Recall at the lower 0.40 screening threshold (catches more positive cases)
    y_pred_screen = (y_prob >= SCREENING_THRESHOLD).astype(int)
    recall_at_threshold = recall_score(y_test, y_pred_screen, zero_division=0)

    return {
        "accuracy": round(float(accuracy_score(y_test, y_pred)), 4),
        "precision": round(float(precision_score(y_test, y_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_test, y_pred, zero_division=0)), 4),
        "specificity": round(float(specificity), 4),
        "f1": round(float(f1_score(y_test, y_pred, zero_division=0)), 4),
        "roc_auc": round(float(roc_auc_score(y_test, y_prob)), 4),
        "recall_at_0_40": round(float(recall_at_threshold), 4),
        "confusion_matrix": {
            "tn": int(tn),
            "fp": int(fp),
            "fn": int(fn),
            "tp": int(tp),
        },
    }


def print_comparison_table(results: dict[str, dict], chosen_name: str) -> None:
    """Print a clean comparison table of all trained models."""
    header = (
        f"{'Model':<22} {'Acc':>7} {'Prec':>7} {'Recall':>7} "
        f"{'Spec':>7} {'F1':>7} {'AUC':>7} {'Rec@0.40':>9}"
    )
    print("\n" + "=" * len(header))
    print("HELD-OUT SYNTHETIC TEST SET (20% Stratified Split)")
    print("=" * len(header))
    print(header)
    print("-" * len(header))
    for name, m in results.items():
        marker = " *" if name == chosen_name else ""
        print(
            f"{name:<22} {m['accuracy']:>7.4f} {m['precision']:>7.4f} "
            f"{m['recall']:>7.4f} {m['specificity']:>7.4f} {m['f1']:>7.4f} "
            f"{m['roc_auc']:>7.4f} {m['recall_at_0_40']:>9.4f}{marker}"
        )
    print("-" * len(header))
    print(f"* Selected model (by ROC-AUC, tie-break by Recall): {chosen_name}\n")

    for name, m in results.items():
        cm = m["confusion_matrix"]
        print(f"Confusion Matrix [{name}]: TN={cm['tn']}, FP={cm['fp']}, FN={cm['fn']}, TP={cm['tp']}")
    print()


def main() -> None:
    if not DATASET_PATH.exists():
        raise FileNotFoundError(f"Dataset not found at: {DATASET_PATH}")

    X, y, feature_names = load_dataset(DATASET_PATH)

    # Stratified 80/20 train/test split; fit everything on training data only
    X_train, X_test, y_train, y_test = train_test_split(
        X,
        y,
        test_size=0.20,
        stratify=y,
        random_state=RANDOM_STATE,
    )

    # Define the three candidate models, each wrapped in a Pipeline with median imputation
    candidates = {
        "LogisticRegression": Pipeline([
            ("imputer", SimpleImputer(strategy="median")),
            ("scale", StandardScaler()),
            ("classifier", LogisticRegression(max_iter=2000, random_state=RANDOM_STATE)),
        ]),
        "DecisionTree": Pipeline([
            ("imputer", SimpleImputer(strategy="median")),
            ("classifier", DecisionTreeClassifier(max_depth=5, random_state=RANDOM_STATE)),
        ]),
        "RandomForest": Pipeline([
            ("imputer", SimpleImputer(strategy="median")),
            ("classifier", RandomForestClassifier(n_estimators=200, max_depth=8, random_state=RANDOM_STATE)),
        ]),
    }

    folds = StratifiedKFold(n_splits=5, shuffle=True, random_state=RANDOM_STATE)
    validation = {}
    for name, pipeline in candidates.items():
        scores = cross_validate(pipeline, X_train, y_train, cv=folds,
                                scoring=["roc_auc", "recall"], error_score="raise")
        validation[name] = {k: float(scores[f"test_{k}"].mean()) for k in ("roc_auc", "recall")}
    chosen_name = max(
        validation,
        key=lambda k: (validation[k]["roc_auc"], validation[k]["recall"]),
    )
    chosen_pipeline = candidates[chosen_name].fit(X_train, y_train)
    all_metrics = {chosen_name: evaluate_model(chosen_pipeline, X_test, y_test)}

    # Save artifacts
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(chosen_pipeline, MODEL_OUTPUT_PATH)

    metrics_payload = {
        "training_date": datetime.now(timezone.utc).isoformat(),
        "dataset_path": str(DATASET_PATH.relative_to(PROJECT_ROOT)),
        "dataset_row_count": int(len(X)),
        "train_row_count": int(len(X_train)),
        "test_row_count": int(len(X_test)),
        "screening_threshold": SCREENING_THRESHOLD,
        "chosen_model": chosen_name,
        "model_identifier": f"dengue_{chosen_name}_v2",
        "sklearn_version": sklearn.__version__,
        "training_cv_means": validation,
        "models": all_metrics,
    }
    METRICS_OUTPUT_PATH.write_text(json.dumps(metrics_payload, indent=2), encoding="utf-8")

    # Build feature_config.json for prediction and config-driven chatbot UI
    feature_config = {
        "ordered_features": feature_names,
        "numeric_features": NUMERIC_FEATURES,
        "binary_symptoms": BINARY_SYMPTOM_FEATURES,
        "gender_encoding": GENDER_ENCODING,
        "questions": [
            {"name": feat, **QUESTION_DEFINITIONS[feat]}
            for feat in feature_names
        ],
    }
    FEATURE_CONFIG_PATH.write_text(json.dumps(feature_config, indent=2), encoding="utf-8")

    print_comparison_table(all_metrics, chosen_name)
    print(f"Saved model to:          {MODEL_OUTPUT_PATH}")
    print(f"Saved metrics to:        {METRICS_OUTPUT_PATH}")
    print(f"Saved feature config to: {FEATURE_CONFIG_PATH}")


if __name__ == "__main__":
    main()

