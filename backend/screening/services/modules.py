"""Educational matches only. Each module owns its evidence and entry criteria."""
from ml.patterns.predict import FEATURES, compare

FOLLOW_UPS = {
    "gradual_fever": {"fever"},
    "prolonged_cough": {"cough"},
    "night_sweats": {"cough"},
    "night_cough": {"cough"},
    "side_pain": {"burning", "frequency"},
}
SYMPTOMS = (*FEATURES, "burning", "frequency", "wheezing", "prolonged_cough",
            "night_sweats", "night_cough", "side_pain")

FEVER_PATTERNS = {
    "Dengue": "fever headache muscle_pain eye_pain joint_pain rash nausea",
    "Malaria": "fever chills headache fatigue",
    "Chikungunya": "fever joint_pain joint_swelling rash headache muscle_pain",
    "Typhoid": "fever headache fatigue diarrhoea constipation gradual_fever",
    "Influenza": "fever headache cough runny_nose sore_throat fatigue muscle_pain chills",
}


def fever(s, model):
    # Preserve the top model match only when supported. The independent rules
    # also capture overlaps the single-label synthetic classifier cannot express.
    top = compare(s, model)
    for label, terms in FEVER_PATTERNS.items():
        evidence = [key for key in terms.split() if key in s]
        if len(evidence) < 3:
            continue
        if label == "Influenza":
            eligible = s & {"cough", "runny_nose", "sore_throat"} and top == label
        elif "fever" not in s:
            continue
        elif label == "Malaria":
            eligible = "chills" in s or top == label
        elif label == "Dengue":
            eligible = top == label or s & {"eye_pain", "rash", "nausea", "muscle_pain", "joint_pain"}
        elif label == "Chikungunya":
            eligible = "joint_pain" in s and (top == label or "joint_swelling" in s)
        else:
            eligible = s & {"constipation", "diarrhoea"} and (top == label or "gradual_fever" in s)
        if eligible:
            yield {"name": label, "evidence": evidence, "module": "Fever"}


def urinary(s):
    if {"burning", "frequency"} <= s:
        yield {"name": "Urinary tract infection", "evidence": ["burning", "frequency"], "module": "Urinary"}


def respiratory(s):
    if {"cough", "wheezing", "night_cough"} <= s:
        yield {"name": "Asthma", "evidence": ["cough", "wheezing", "night_cough"], "module": "Respiratory"}
    if "prolonged_cough" in s and s & {"night_sweats", "fever"}:
        yield {"name": "Tuberculosis", "module": "Respiratory",
               "evidence": [k for k in ("prolonged_cough", "night_sweats", "fever") if k in s]}


def needs_fever_model(symptoms):
    return len(set(symptoms).intersection(FEATURES)) >= 3


def assess(symptoms, model):
    s = set(symptoms)
    fever_matches = fever(s, model) if model else ()
    return [*fever_matches, *respiratory(s), *urinary(s)]
