# Phase 1 project summary

## What was accomplished

- Created a reproducible Python ML project with a local `.venv` and only the requested ML libraries.
- Preserved and copied both supplied dataset archives under `data/raw/`, then inspected each CSV separately.
- Generated `results/data_audit.md` and `results/data_audit.json` with columns, dtypes, missing values, duplicates, target distributions, ranges, categorical values, and leakage checks.
- Rejected the 1,000-row `Outcome` dataset for model training because `IgG` is an exact target proxy and other features show suspicious, separated patterns.
- Trained and evaluated a shallow Decision Tree pipeline on the selected hematology dataset using a stratified held-out test split.
- Saved the pipeline, feature metadata, metrics, a confusion-matrix figure, and a synthetic-schema prediction example.

## Dataset and features used

Selected dataset: `Dengue Fever Hematological Dataset.csv`, 1,523 rows, 19 columns, target `Result`.

- Class distribution: 1,042 `positive`, 481 `negative`.
- Input features: 18 — `Gender`, `Age`, and 16 hematological measurements.
- Data issues: no missing values; 12 exact duplicate rows.
- The 12 duplicates were removed in memory before splitting, leaving 1,511 records for the model. Split: 1,208 training rows and 303 stratified held-out test rows, `random_state=42`.

## Actual held-out evaluation

Positive class: `positive`.

- Accuracy: 0.7657
- Precision: 0.7665
- Recall / sensitivity: 0.9471
- Specificity: 0.3684
- F1-score: 0.8473
- Confusion matrix `[[TN, FP], [FN, TP]]`: `[[35, 60], [11, 197]]`

The saved `confusion_matrix.png` visualizes this result. These values are experimental held-out results, not clinical evidence; especially, the low specificity shows that the model incorrectly labels 60 of 95 negative test records as positive.

## Created files

- `src/inspect_data.py`, `src/prepare_data.py`, `src/train_model.py`, `src/predict.py`
- `requirements.txt`, `.gitignore`, `README.md`
- `models/feature_metadata.json`, `models/dengue_decision_tree_pipeline.joblib`
- `results/data_audit.md`, `results/data_audit.json`, `results/metrics.txt`, `results/metrics.json`, `results/confusion_matrix.png`
- `data/sample_input_synthetic.json`

## Known limitations and next logical phase

No dataset source or clinical validation information was supplied. The selected dataset may still have unknown collection bias, label issues, or artificial patterns. No probability calibration, external test data, clinical review, or fairness study was performed. Next, obtain a documented clinical dataset and define a clinically valid prediction moment before doing cross-validation, external validation, calibration, and expert review.
