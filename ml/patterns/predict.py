"""Small, inspectable multinomial model. Never return a clinical probability."""
from functools import lru_cache
import json
import math
from pathlib import Path

ROOT = Path(__file__).parent
FEATURES = ("fever", "headache", "chills", "fatigue", "muscle_pain",
            "joint_pain", "joint_swelling", "eye_pain", "rash", "nausea",
            "cough", "sore_throat", "runny_nose", "diarrhoea", "constipation", "gradual_fever")
CLASSES = ("Dengue", "Chikungunya", "Malaria", "Influenza", "Typhoid", "Other")
MIN_SYMPTOMS = 3
MIN_SCORE = 0.60
MIN_GAP = 0.25


@lru_cache(maxsize=1)
def load_model():
    model = json.loads((ROOT / "model.json").read_text(encoding="utf-8"))
    if (model["features"] != list(FEATURES) or sorted(model["classes"]) != sorted(CLASSES)
            or len(model["weights"]) != len(CLASSES) or len(model["bias"]) != len(CLASSES)):
        raise ValueError("Unexpected model schema")
    for row, bias in zip(model["weights"], model["bias"]):
        if len(row) != len(FEATURES) or not all(math.isfinite(v) for v in [*row, bias]):
            raise ValueError("Invalid model coefficients")
    return model


def compare(symptoms, model):
    values = [int(key in symptoms) for key in FEATURES]
    scores = [
        bias + sum(x * w for x, w in zip(values, row))
        for row, bias in zip(model["weights"], model["bias"])
    ]
    peak = max(scores)
    weights = [math.exp(s - peak) for s in scores]
    total = sum(weights)
    ranked = sorted(zip(weights, model["classes"]), reverse=True)
    best, label = ranked[0]
    if (sum(values) < MIN_SYMPTOMS or label == "Other" or best / total < MIN_SCORE
            or (best - ranked[1][0]) / total < MIN_GAP):
        return None
    return label
