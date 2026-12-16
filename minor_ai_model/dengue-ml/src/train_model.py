"""Leakage-aware comparison and final held-out evaluation for hematology models."""
from __future__ import annotations

import json
from pathlib import Path

import joblib
import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score, make_scorer, precision_score, recall_score, roc_auc_score
from sklearn.model_selection import StratifiedKFold, cross_validate, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.tree import DecisionTreeClassifier


PROJECT_DIR = Path(__file__).resolve().parents[1]
LEGACY_METADATA_PATH = PROJECT_DIR / "models" / "feature_metadata.json"
SELECTED_METADATA_PATH = PROJECT_DIR / "models" / "hematology_selected_metadata.json"
SELECTED_MODEL_PATH = PROJECT_DIR / "models" / "dengue_hematology_selected_pipeline.joblib"
RESULTS_DIR = PROJECT_DIR / "results"
RANDOM_STATE = 42


def make_preprocessor(numeric_features: list[str], categorical_features: list[str]) -> ColumnTransformer:
    return ColumnTransformer([
        ("numeric", Pipeline([("imputer", SimpleImputer(strategy="median")), ("scale", StandardScaler())]), numeric_features),
        ("categorical", Pipeline([("imputer", SimpleImputer(strategy="most_frequent")), ("onehot", OneHotEncoder(handle_unknown="ignore"))]), categorical_features),
    ])


def build_candidates(numeric_features: list[str], categorical_features: list[str]) -> dict[str, Pipeline]:
    def wrapped(model):
        return Pipeline([("preprocess", make_preprocessor(numeric_features, categorical_features)), ("model", model)])

    return {
        "decision_tree": wrapped(DecisionTreeClassifier(max_depth=4, min_samples_leaf=10, random_state=RANDOM_STATE)),
        "logistic_regression": wrapped(LogisticRegression(max_iter=2000, class_weight="balanced", random_state=RANDOM_STATE)),
        "random_forest": wrapped(RandomForestClassifier(n_estimators=300, max_depth=8, min_samples_leaf=5, class_weight="balanced_subsample", random_state=RANDOM_STATE, n_jobs=-1)),
    }


def main() -> None:
    if not LEGACY_METADATA_PATH.exists():
        raise FileNotFoundError("Run `python src/prepare_data.py` before training.")
    legacy = json.loads(LEGACY_METADATA_PATH.read_text(encoding="utf-8"))
    frame = pd.read_csv(PROJECT_DIR / legacy["source_dataset"])
    raw_rows, duplicates_removed = len(frame), int(frame.duplicated().sum())
    frame = frame.drop_duplicates().copy()
    target, features = legacy["target_column"], legacy["features"]
    X, y = frame[features].copy(), frame[target].astype(str).copy()
    negative, positive = legacy["negative_class"], legacy["positive_class"]
    if y.isna().any() or set(y.unique()) != {negative, positive}:
        raise ValueError("Unexpected or missing target labels; inspect the dataset before training.")

    # No patient ID or repeated-patient group exists in the CSV, so a group split is not possible.
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.20, stratify=y, random_state=RANDOM_STATE)
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=RANDOM_STATE)
    scoring = {
        "balanced_accuracy": "balanced_accuracy",
        "f1_positive": make_scorer(f1_score, pos_label=positive, zero_division=0),
        "recall_positive": make_scorer(recall_score, pos_label=positive, zero_division=0),
    }
    candidates = build_candidates(legacy["numeric_features"], legacy["categorical_features"])
    cv_results = {}
    for name, pipeline in candidates.items():
        scores = cross_validate(pipeline, X_train, y_train, scoring=scoring, cv=cv, n_jobs=-1, return_train_score=False)
        cv_results[name] = {metric: {"mean": float(scores[f"test_{metric}"].mean()), "std": float(scores[f"test_{metric}"].std())} for metric in scoring}
    # Selection is only on training folds. Balanced accuracy weights sensitivity and specificity equally.
    selected_name = max(cv_results, key=lambda name: (cv_results[name]["balanced_accuracy"]["mean"], cv_results[name]["f1_positive"]["mean"]))
    selected = candidates[selected_name].fit(X_train, y_train)
    test_predictions = selected.predict(X_test)
    probabilities = selected.predict_proba(X_test)
    positive_scores = probabilities[:, list(selected.classes_).index(positive)]
    matrix = confusion_matrix(y_test, test_predictions, labels=[negative, positive])
    tn, fp, fn, tp = matrix.ravel()
    metrics = {
        "dataset": legacy["source_dataset"], "raw_rows": int(raw_rows), "duplicate_rows_removed_before_split": duplicates_removed,
        "rows_after_deduplication": int(len(frame)), "class_balance_after_deduplication": {str(label): int(count) for label, count in y.value_counts().items()},
        "train_rows": int(len(X_train)), "test_rows": int(len(X_test)), "random_state": RANDOM_STATE,
        "group_split": "Not possible: no patient identifier or repeated-patient group column is available.",
        "selection_method": "Five-fold stratified CV on training data only; choose highest mean balanced accuracy, then positive-class F1.",
        "cv_results": cv_results, "selected_model": selected_name, "selected_hyperparameters": selected.named_steps["model"].get_params(), "positive_class": positive,
        "accuracy": float(accuracy_score(y_test, test_predictions)), "precision_positive": float(precision_score(y_test, test_predictions, pos_label=positive, zero_division=0)),
        "recall_sensitivity_positive": float(recall_score(y_test, test_predictions, pos_label=positive, zero_division=0)), "specificity_negative": float(tn / (tn + fp)) if tn + fp else 0.0,
        "f1_positive": float(f1_score(y_test, test_predictions, pos_label=positive, zero_division=0)), "roc_auc": float(roc_auc_score((y_test == positive).astype(int), positive_scores)),
        "confusion_matrix_labels": [negative, positive], "confusion_matrix": matrix.tolist(), "false_positives": int(fp), "false_negatives": int(fn),
        "classification_report": classification_report(y_test, test_predictions, labels=[negative, positive], output_dict=True, zero_division=0),
        "warning": "Experimental dataset evaluation only. The label source, patient identity, clinical timing, and representativeness are unknown; these metrics are not clinical validation.",
    }
    metadata = {
        "model_kind": "hematology_selected", "model_path": str(SELECTED_MODEL_PATH.relative_to(PROJECT_DIR)), "source_dataset": legacy["source_dataset"],
        "target_column": target, "positive_class": positive, "negative_class": negative, "features": features,
        "numeric_features": legacy["numeric_features"], "categorical_features": legacy["categorical_features"],
        "selection_method": metrics["selection_method"], "selected_model": selected_name, "warning": metrics["warning"],
    }
    RESULTS_DIR.mkdir(exist_ok=True)
    joblib.dump(selected, SELECTED_MODEL_PATH)
    SELECTED_METADATA_PATH.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    (RESULTS_DIR / "hematology_selected_metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    report = ["# Hematology model selection and held-out evaluation", "", f"Selected model: `{selected_name}`.", "", "## Training-only cross-validation", ""]
    for name, values in cv_results.items():
        report.append(f"- `{name}`: balanced accuracy {values['balanced_accuracy']['mean']:.4f} +/- {values['balanced_accuracy']['std']:.4f}; positive F1 {values['f1_positive']['mean']:.4f}; positive recall {values['recall_positive']['mean']:.4f}.")
    report += ["", "## Final held-out test", "", f"- Class balance after deduplication: {metrics['class_balance_after_deduplication']}", f"- Accuracy: {metrics['accuracy']:.4f}", f"- Precision (positive): {metrics['precision_positive']:.4f}", f"- Sensitivity/recall (positive): {metrics['recall_sensitivity_positive']:.4f}", f"- Specificity (negative): {metrics['specificity_negative']:.4f}", f"- F1 (positive): {metrics['f1_positive']:.4f}", f"- ROC-AUC: {metrics['roc_auc']:.4f}", f"- Confusion matrix [[TN, FP], [FN, TP]]: {matrix.tolist()}", f"- False positives: {fp}; false negatives: {fn}.", "", "Selection used only training folds. No patient IDs are available, so a patient-level split was not possible. " + metrics["warning"]]
    (RESULTS_DIR / "hematology_selected_metrics.txt").write_text("\n".join(report), encoding="utf-8")
    # Keep the original report paths current for callers of the first baseline interface.
    (RESULTS_DIR / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    (RESULTS_DIR / "metrics.txt").write_text("\n".join(report), encoding="utf-8")
    plt.figure(figsize=(5, 4))
    sns.heatmap(matrix, annot=True, fmt="d", cmap="Blues", xticklabels=[negative, positive], yticklabels=[negative, positive])
    plt.xlabel("Predicted label"); plt.ylabel("True label"); plt.title(f"Selected hematology model ({selected_name})"); plt.tight_layout()
    plt.savefig(RESULTS_DIR / "hematology_selected_confusion_matrix.png", dpi=160); plt.close()
    print((RESULTS_DIR / "hematology_selected_metrics.txt").read_text(encoding="utf-8"))
    print(f"Saved selected hematology pipeline to {SELECTED_MODEL_PATH}")


if __name__ == "__main__":
    main()
