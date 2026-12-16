# AI-Based Dengue Prediction System — ML Phase 1

## Objective

This college project builds a reproducible **educational hematology model comparison** for a dengue-label prediction task. It audits the supplied data, selects among Decision Tree, Logistic Regression, and Random Forest using training-only cross-validation, evaluates once on a held-out split, and exposes a schema-validated prediction interface. It is not a website, API, or clinical diagnostic system.

## Data supplied in this workspace

The original ZIP archives are preserved in the parent workspace and copies are in `data/raw/`.

- `archive_2/dataset.csv`: 1,000 rows and 19 columns; target is `Outcome` (533 positive/1 and 467 negative/0). It has 491 missing `Joint_Pain` values and no duplicate rows.
- `hematological_dataset/.../Dengue Fever Hematological Dataset.csv`: 1,523 rows and 19 columns; target is `Result` (1,042 `positive`, 481 `negative`). It has no missing values and 12 exact duplicate rows.

No source or provenance link was provided with the data, so a source must not be invented. The audit reports are in `results/data_audit.md` and `results/data_audit.json`.

## Important data-quality decision

The 1,000-row `Outcome` dataset is **not used for training**. Its audit found direct leakage: `IgG` exactly matches the target in every row. `NS1` is extremely correlated with the label, and body-temperature ranges are completely separate (Outcome 0: 36.0–37.6; Outcome 1: 38.1–40.6). Platelet and WBC counts are also unusually correlated. A high score on it would be misleading.

The hematology dataset is selected as the less obviously leaked experimental candidate. Its 18 input features are `Gender`, `Age`, and 16 hematological measurements; `Result` is the target and never an input. This does **not** establish that its labels, collection process, or features are appropriate for real clinical use.

## Preprocessing and model

- The 12 exact duplicate rows are removed in memory before the split, so identical records cannot land in both training and test data. The original CSV stays unchanged.
- The split is 80% training / 20% held-out test data, stratified by `Result`, with `random_state=42`.
- Numeric columns are median-imputed and `Gender` is most-frequent-imputed then one-hot encoded. These transformations are fitted on training data only, inside the saved Scikit-learn pipeline.
- Decision Tree, Logistic Regression, and Random Forest candidates use the same preprocessing and split. Five-fold stratified cross-validation on training rows selects highest mean balanced accuracy, with positive-class F1 as the tie-breaker. The selected model is saved as `models/dengue_hematology_selected_pipeline.joblib`; the legacy Decision Tree artifact is preserved.

## Measured held-out results

`positive` is defined as the dengue-positive class. After deduplication, the test set has 303 rows (208 positive, 95 negative). The current selected model is Random Forest.

| Metric | Value |
| --- | ---: |
| Accuracy | 0.7624 |
| Precision, positive | 0.7677 |
| Recall / sensitivity, positive | 0.9375 |
| Specificity, negative | 0.3789 |
| F1-score, positive | 0.8442 |
| ROC-AUC | 0.6525 |

Confusion matrix order is `[negative, positive]`: `[[TN, FP], [FN, TP]] = [[36, 59], [13, 195]]`.

These are real held-out experimental metrics generated in this project; they are **not clinical validation**. In particular, 60 of 95 negative test records were classified positive, so specificity is poor. Do not interpret model output as a diagnosis or a calibrated real-world probability.

## Setup and run (Windows PowerShell)

From the `dengue-ml` directory:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe src\inspect_data.py
.\.venv\Scripts\python.exe src\prepare_data.py
.\.venv\Scripts\python.exe src\train_model.py
```

Installed direct package versions are recorded in `requirements.txt`: pandas 3.0.6, numpy 2.4.6, scikit-learn 1.9.1, matplotlib 3.11.2, seaborn 0.13.2, and joblib 1.6.0.

## Minimal frontend demo

Install the dependencies and launch the local Streamlit interface from the `dengue-ml` directory:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

The browser interface guides the user through the existing symptom extraction and follow-up functions. It preserves answers across reruns, records Yes/No/Unknown explicitly, supports corrections and restart, shows progress and a final summary, and prioritizes urgent warning signs. It is deliberately a rule-based symptom assessment: the unreliable experimental symptom model is not called, no probability or confidence percentage is shown, and symptoms are never passed to the separate hematology model.

## Demonstration prediction

After training, run:

```powershell
.\.venv\Scripts\python.exe src\predict.py --input data\sample_input_synthetic.json
```

`sample_input_synthetic.json` contains median/mode values derived from the dataset and is explicitly a synthetic demonstration record, not a patient. For another demonstration, provide a JSON object containing exactly the feature names listed in `models/hematology_selected_metadata.json`. Numeric fields must contain numbers; missing or unexpected fields produce a clear error. `src/predict.py` never accepts symptom-only fields and does not return a disease probability.

## Conversational symptom-screen prototype

The hematology Decision Tree must not receive symptom answers: it was trained on blood-test fields, not symptoms. `src/symptom_checker.py` first provides a transparent rule-based educational screen. If, and only if, all required answers are explicitly known, it may also run the separate experimental symptom model described below. It never loads the hematology model, calculates a real-world probability, or gives a diagnosis.

Start it from the `dengue-ml` directory:

```powershell
.\.venv\Scripts\python.exe src\symptom_checker.py
```

Type a normal sentence, for example: `I have fever, cough, headache and joint pain.` The dictionary-based parser looks for fever/high temperature, headache, joint pain, muscle or body pain, pain behind the eyes, rash, nausea/vomiting, bleeding, cough, fever duration, and common serious warning signs. It recognises basic variations and local negation such as `I do not have fever`; it records missing or uncertain information as `unknown`, never as `no`.

It then asks only for missing information, such as fever days, a measured temperature, eye pain, muscle/joint pain, rash, nausea/vomiting, bleeding, and serious warning signs. Enter `yes`, `no`, `unknown`, a number of days, or a temperature such as `39 C` or `102 F` when requested. Invalid or ambiguous answers are asked again. If serious warning signs are reported, ordinary questions stop and the program advises urgent medical assessment and contacting local emergency services for an emergency.

The final report lists reported, denied, and unknown symptoms and gives cautious next steps. It always completes with a summary. It explicitly says that symptom information cannot determine dengue and that a healthcare professional may need an examination and appropriate laboratory testing.

### Separate experimental symptom model

`src/train_symptom_model.py` creates a **separate experimental Decision Tree** at `models/dengue_symptom_experimental.joblib`. It uses only four actual, clearly binary dataset columns: `Headache`, `Retro_Orbital_Pain`, `Myalgia`, and `Rash`. The questionnaire maps only an explicit `yes/reported` to 1 and `no/denied` to 0. Any unknown/unclear required answer prevents prediction; no value is invented.

It deliberately excludes `IgG`, `NS1`, `IgM`, body temperature, platelet/WBC fields, and `Fever_Duration`. `IgG` exactly matches `Outcome`, NS1 nearly matches it, temperature ranges do not overlap by class, and fever duration is nearly class-separating. `Joint_Pain` is also excluded because its `Moderate`/`Severe`/missing encoding cannot be safely mapped from a yes/no answer. See `results/symptom_model_data_assessment.md`.

Train or regenerate only this separate experimental model:

```powershell
.\.venv\Scripts\python.exe src\train_symptom_model.py
```

Actual held-out experiment results: training accuracy 0.8950; test accuracy 0.8650; precision (dataset class 1) 0.9255; sensitivity 0.8131; specificity 0.9247; F1 0.8657; confusion matrix `[[86, 7], [20, 87]]`. These are not clinically meaningful performance claims: the target provenance is undocumented and the dataset displays strong artificial/leakage patterns. The terminal displays only `dataset class 0` or `dataset class 1`, never a diagnosis.

A genuine symptom model would require a documented source, an unambiguous and clinically appropriate target label, symptom features available at the intended screening time, leakage review, sufficient real-world variation, independent/temporal validation, calibration, bias review, and clinical expert oversight.

### Professor demonstration modes

Interactive symptom screen (rule summary and, only when the four required answers are known, experimental dataset-class output):

```powershell
.\.venv\Scripts\python.exe src\symptom_checker.py
```

Existing blood-test model (requires its separate hematology JSON schema; the provided record is synthetic):

```powershell
.\.venv\Scripts\python.exe src\predict.py --input data\sample_input_synthetic.json
```

Display the two distinct metric reports:

```powershell
Get-Content results\metrics.txt
Get-Content results\symptom_experimental_metrics.txt
```

### Tests performed

Run the required test command from the project directory:

```powershell
\.\.venv\Scripts\python.exe -m pytest -q
```

The tests cover symptom extraction, follow-ups, Unknown handling, correction, warning-sign priority, unavailable models, exact separate schemas, and the no-fabricated-probability contract.

## Outputs

- `results/data_audit.md` and `.json`: audit of every supplied CSV.
- `models/feature_metadata.json`: selected schema and data decision.
- `models/dengue_hematology_selected_pipeline.joblib`: selected fitted preprocessing + model pipeline.
- `models/hematology_selected_metadata.json`: selected model schema and selection record.
- `results/hematology_selected_metrics.txt` and `.json`: cross-validation and held-out evaluation.
- `results/hematology_selected_confusion_matrix.png`: selected-model confusion-matrix image.
- `src/symptom_checker.py`: rule-based educational symptom screening prototype.
- `app.py`: minimal local Streamlit frontend for the rule-based symptom assessment.
- `src/train_symptom_model.py`: separate, unreliable experimental symptom-model trainer.
- `models/dengue_symptom_experimental.joblib` and `_metadata.json`: separate experimental symptom pipeline and exact schema.
- `results/symptom_experimental_metrics.txt`, `.json`, and `_confusion_matrix.png`: separate experimental results.
- `results/symptom_model_data_assessment.md`: symptom feature/leakage selection evidence.
- `tests/test_symptom_checker.py`: automated symptom-checker tests.

## Limitations and next phase

The dataset source, patient population, label definition, and clinical collection process are unknown. The selected dataset also contains duplicate rows, and no external validation, calibration, clinical review, temporal split, or bias analysis was performed. The symptom checker and frontend are keyword/rule based and will not understand every sentence. The next logical ML work is to obtain a documented, ethically sourced dataset; deduplicate and define a clinically valid prediction time point; use cross-validation and an untouched external test set; assess calibration/fairness; and involve domain experts. A clinical tool should not be built from this baseline.
