import csv
import unittest

from .predict import ROOT, FEATURES, compare, load_model


class ModelTests(unittest.TestCase):
    def test_no_duplicate_vectors_across_splits(self):
        def vectors(split):
            with (ROOT / f"synthetic_{split}.csv").open(encoding="utf-8") as stream:
                rows = csv.reader(stream)
                self.assertEqual(next(rows), [*FEATURES, "pattern"])
                return {tuple(row[:-1]) for row in rows}

        self.assertTrue(vectors("train").isdisjoint(vectors("test")))

    def test_reference_patterns(self):
        for expected, symptoms in [
            ("Dengue", "fever headache eye_pain muscle_pain rash nausea"),
            ("Chikungunya", "fever joint_pain joint_swelling rash"),
            ("Malaria", "fever headache chills fatigue nausea"),
            ("Influenza", "fever cough sore_throat runny_nose"),
            (None, "fever headache"),
        ]:
            with self.subTest(expected):
                self.assertEqual(compare(symptoms.split(), load_model()), expected)
