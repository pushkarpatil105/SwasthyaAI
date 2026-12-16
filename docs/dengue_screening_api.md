# Dengue Screening API & ML Integration

## 1. Overview

The detailed questionnaire retains the existing REST contract and history. Version 2 selects among three pipelines by five-fold stratified cross-validation on training rows, then evaluates only the winner on the 360 held-out synthetic rows. Earlier experiments used this same split for selection, so this is not an independent clinical validation. Regenerate the artifacts with `python -m ml.dengue.train_dengue` from the project root and restart API workers.

```text
React (/patient/screening/dengue)
   -> POST /api/screening/dengue/predict/ (DRF + IsPatient)
   -> DenguePredictInputSerializer (21-feature strict validation)
   -> screening/services/dengue_predictor.py (lazy model load)
   -> ml/dengue/predict_dengue.py (median imputation + scaling + logistic regression)
   -> DengueScreeningAssessment (saved in Supabase PostgreSQL)
```

## 2. Required Artifacts (`ml/dengue/models/`)

- `dengue_model.joblib` contains a scikit-learn pipeline with a median imputer, StandardScaler and LogisticRegression. Only load artifacts generated from trusted code.
- `feature_config.json`: Ordered 21-feature schema, numeric vs. binary symptoms, and gender encoding (`Female=0`, `Male=1`).
- `metrics.json`: Evaluation metrics and chosen model identifier.

The model is loaded lazily on the first prediction request and cached in memory (`_MODEL_CACHE`, `_CONFIG_CACHE`). Missing artifacts return `503 Service Unavailable` without crashing unrelated Django endpoints.

## 3. Exact Input Feature Schema (21 Features)

**Demographics & Vitals:**
- `Age`: integer (`1`–`100`, required)
- `Gender`: `"Male"` or `"Female"` (required)
- `Fever_Duration_Days`: integer (`0`–`60`, required)
- `Body_Temperature_C`: float (`34.0`–`42.0`, optional / `null`)
- `Systolic_BP`: float (`50.0`–`250.0`, optional / `null`)
- `Diastolic_BP`: float (`30.0`–`160.0`, optional / `null`, must be `< Systolic_BP` if both provided)

**15 Binary Symptoms (`1` = Yes, `0` = No, `null` = Unknown):**
`Headache`, `Retro_Orbital_Pain`, `Muscle_Pain`, `Joint_Pain`, `Skin_Rash`, `Nausea_Vomiting`, `Abdominal_Pain`, `Fatigue`, `Bleeding_Gums_Nose`, `Cough`, `Sore_Throat_Runny_Nose`, `Diarrhea`, `Chills`, `Persistent_Vomiting`, `Mosquito_Exposure`.

## 4. API Endpoints (Patient Only)

- `POST /api/screening/dengue/predict/` — validates inputs, runs ML inference, persists assessment, returns prediction label, risk level, raw probability estimate (`0`–`100`), disclaimer, and emergency warning.
- `GET /api/screening/dengue/history/` — returns the authenticated patient's saved assessments, ordered newest first.

## 5. Known ML Limitations

- **Synthetic Data:** Trained on `minor_ai_model/dengue_synthetic_dataset.csv` (1,800 synthetic rows; 1,440 train / 360 test).
- Version 2 had synthetic accuracy 0.8333, precision and recall 0.7987, specificity 0.8578 and ROC-AUC 0.8997. See [metrics](../ml/dengue/models/metrics.json) for the validation and test breakdown.
- **Not Clinically Validated:** Probability outputs are raw `predict_proba` estimates on synthetic data, not calibrated clinical probabilities or a medical diagnosis.
