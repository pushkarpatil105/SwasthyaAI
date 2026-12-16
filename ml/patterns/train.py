"""Regenerate simulated train/test CSVs, coefficient export and evaluation report."""
import csv
import hashlib
import json

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, confusion_matrix
from sklearn.model_selection import StratifiedGroupKFold

from .predict import CLASSES, FEATURES, ROOT, compare

SEED = 2701
# Hypothetical, overlapping Bernoulli parameters in FEATURES order.
# These are design choices for testing software, not measured frequencies.
PROFILES = {
    "Dengue":      [.92,.75,.32,.68,.72,.53,.06,.66,.47,.50,.09,.08,.06,.09,.05,.12],
    "Chikungunya": [.88,.49,.28,.58,.55,.94,.70,.10,.54,.17,.07,.08,.08,.08,.05,.10],
    "Malaria":     [.95,.76,.89,.72,.40,.14,.04,.07,.04,.41,.10,.06,.06,.10,.04,.15],
    "Influenza":   [.75,.55,.55,.77,.67,.13,.03,.07,.04,.12,.87,.69,.61,.10,.06,.08],
    "Typhoid":     [.93,.65,.29,.78,.29,.10,.04,.05,.17,.31,.12,.07,.04,.52,.31,.85],
    "Other":       [.31,.38,.15,.39,.23,.12,.04,.08,.13,.28,.26,.28,.34,.25,.21,.16],
}


def generate():
    rng = np.random.default_rng(SEED)
    labels = np.repeat(CLASSES, 2400)
    profiles = np.array([PROFILES[label] for label in labels])
    # A shared perturbation induces variation in total symptom burden.
    chances = np.clip(profiles + rng.normal(0, .075, (len(labels), 1)), .01, .99)
    values = rng.binomial(1, chances)
    groups = np.packbits(values, axis=1)
    _, group_ids = np.unique(groups, axis=0, return_inverse=True)
    split = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=SEED)
    train, test = next(split.split(values, labels, group_ids))
    assert set(group_ids[train]).isdisjoint(group_ids[test])
    return values, labels, train, test


def save_json(name, data):
    (ROOT / name).write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def main():
    x, y, train, test = generate()
    for name, indices in (("train", train), ("test", test)):
        with (ROOT / f"synthetic_{name}.csv").open("w", newline="", encoding="utf-8") as stream:
            writer = csv.writer(stream, lineterminator="\n")
            writer.writerow([*FEATURES, "pattern"])
            writer.writerows([*x[i], y[i]] for i in indices)

    estimator = LogisticRegression(max_iter=1000, class_weight="balanced").fit(x[train], y[train])
    model = dict(features=FEATURES, classes=estimator.classes_.tolist(),
                 weights=estimator.coef_.tolist(), bias=estimator.intercept_.tolist())
    digest = hashlib.sha256(json.dumps(model).encode()).hexdigest()[:12]
    model["version"] = f"synthetic-patterns-v2-{digest}"
    save_json("model.json", model)
    predicted = estimator.predict(x[test])
    emitted = [compare([key for key, flag in zip(FEATURES, row) if flag], model)
               for row in x[test]]
    assert all(label is None or label == pred for label, pred in zip(emitted, predicted))
    report = dict(
        warning="Synthetic labels only. No clinical performance can be inferred.",
        version=model["version"], seed=SEED, train_rows=len(train), test_rows=len(test),
        classes=CLASSES, confusion_matrix=confusion_matrix(y[test], predicted, labels=CLASSES).tolist(),
        before_abstention=classification_report(y[test], predicted, output_dict=True),
        inconclusive=emitted.count(None),
        emitted_by_true_class={
            label: sum(out is not None and actual == label for actual, out in zip(y[test].tolist(), emitted))
            for label in CLASSES
        },
    )
    save_json("metrics.json", report)
    print(report["train_rows"], report["test_rows"], report["inconclusive"])


if __name__ == "__main__":
    main()
