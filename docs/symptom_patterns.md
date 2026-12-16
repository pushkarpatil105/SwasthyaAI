# Experimental symptom comparison

This is an educational demonstration. It cannot diagnose, rule out, rank medical urgency, or recommend treatment. No patient records were used. The app links to the [CDC dengue](https://www.cdc.gov/dengue/signs-symptoms/index.html), [CDC chikungunya](https://www.cdc.gov/chikungunya/signs-symptoms/index.html), [CDC influenza](https://www.cdc.gov/flu/signs-symptoms/index.html) and [WHO malaria](https://www.who.int/news-room/fact-sheets/detail/malaria) pages for symptom education and warning signs. Those pages do not validate this software or supply its numeric assumptions.

## How the model works

From the project root run `backend\.venv\Scripts\python.exe -m ml.patterns.train` to regenerate [training data](../ml/patterns/synthetic_train.csv), [held-out data](../ml/patterns/synthetic_test.csv), [coefficients](../ml/patterns/model.json) and [metrics](../ml/patterns/metrics.json). Restart API workers to reload cached coefficients.

The generator uses seed 2701 and 2,400 simulated rows for each of dengue, malaria, chikungunya, influenza, typhoid and an artificial Other class. Sixteen binary symptoms are sampled from invented, overlapping distributions with a shared random perturbation per row. Unselected symptoms count as absent. Groups keep identical feature vectors together across the split. The training set contains 11,520 examples and the test set contains 2,880.

Multinomial logistic regression achieved 77.6% agreement with simulated labels before abstention. This measures recovery of the generator's assumptions. The classifier abstains on fewer than three model features, a top Other class, a score below 0.60 or a lead below 0.25. These thresholds are illustrative. It abstained on 1,014 held-out rows and gave a named match to 70 Other examples. No score is a patient probability.

## Independent modules

[Screening modules](../backend/screening/services/modules.py) combine the classifier with symptom rules. A rule can return a match even if the classifier abstains. The metrics above cover only the underlying classifier. There is no clinical performance estimate for the combined results. Missing conditions, exposures, prevalence and personal history can change interpretation.

- The fever module also checks for shared features so fever, headache, chills and nausea can surface both malaria and dengue. It includes [CDC guidance on typhoid](https://www.cdc.gov/typhoid-fever/hcp/clinical-guidance/index.html).
- Respiratory follow-ups cover cough duration, night sweats and nighttime cough. See [WHO tuberculosis](https://www.who.int/news-room/fact-sheets/detail/tuberculosis) and [NHLBI asthma](https://www.nhlbi.nih.gov/health/asthma/symptoms).
- The urinary check uses burning and urgency and asks about back or side pain. See [NIDDK bladder infection symptoms](https://www.niddk.nih.gov/health-information/urologic-diseases/bladder-infection-uti-in-adults/symptoms-causes).

## API and privacy

Patients use `POST /api/screening/checks/` with JSON such as

```json
{"symptoms":["fever","cough","runny_nose","sore_throat"],"warning_signs":false,"save":false}
```

The warning question gates comparison. A positive or uncertain answer interrupts it in the UI. The API rejects positive flags, missing flags, unknown keys, duplicate symptoms and orphan follow-ups. A successful response includes selected symptoms, model identifier, a disclaimer and unranked `matches` containing name, module and evidence. The legacy `pattern` field is populated for a single match. Saving is off by default (HTTP 200). With explicit saving (HTTP 201), `GET /api/screening/checks/` returns that patient's checks, newest first. The separate detailed dengue questionnaire saves every submitted result. Neither workflow sends the result to doctors.

For another condition, review the feature list and educational references with a clinician, update CLASSES and PROFILES, update the symptom labels and links in SymptomChecker.jsx, regenerate artifacts, and add reference and ambiguity tests. A future clinical model would need independently collected, appropriately consented data, external evaluation and clinical oversight.
