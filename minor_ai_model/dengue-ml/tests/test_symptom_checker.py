"""Automated checks for the educational symptom checker."""
from __future__ import annotations

import sys
import json
import tempfile
import unittest
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import symptom_checker as checker  # noqa: E402


class SymptomExtractionTests(unittest.TestCase):
    def test_recognises_supported_terms_and_duration(self):
        state = checker.extract_symptoms(
            "I have had fever for 3 days, headache, joint pain, cough, muscle aches, a skin rash, nausea, bleeding gums, and pain behind my eyes."
        )
        for key in ("fever", "headache", "joint_pain", "cough", "muscle_pain", "rash", "nausea_vomiting", "bleeding", "pain_behind_eyes"):
            self.assertEqual(state["symptoms"][key], checker.STATUS_REPORTED)
        self.assertEqual(state["fever_duration_days"], 3)

    def test_basic_negation_is_not_reported_as_symptom(self):
        state = checker.extract_symptoms("I do not have a fever, no cough, and without a rash.")
        self.assertEqual(state["symptoms"]["fever"], checker.STATUS_DENIED)
        self.assertEqual(state["symptoms"]["cough"], checker.STATUS_DENIED)
        self.assertEqual(state["symptoms"]["rash"], checker.STATUS_DENIED)

    def test_ambiguous_and_missing_are_unknown(self):
        state = checker.extract_symptoms("Maybe I have a fever.")
        self.assertEqual(state["symptoms"]["fever"], checker.STATUS_AMBIGUOUS)
        self.assertEqual(state["symptoms"]["bleeding"], checker.STATUS_UNKNOWN)

    def test_warning_sign_triggers_urgent_state(self):
        state = checker.extract_symptoms("I have fever and severe abdominal pain with trouble breathing.")
        self.assertIn("severe abdominal pain", state["warning_signs"])
        self.assertIn("breathing difficulty", state["warning_signs"])
        report = checker.build_report(state)
        self.assertIn("Please seek urgent medical assessment now", report)


class FollowUpAndSafetyTests(unittest.TestCase):
    def test_known_answers_skip_their_follow_up_questions(self):
        state = checker.extract_symptoms("I have fever for 2 days and 39 C. I have a rash but no joint pain.")
        keys = [question.key for question in checker.follow_up_questions(state)]
        self.assertNotIn("fever_duration_days", keys)
        self.assertNotIn("temperature_c", keys)
        self.assertNotIn("rash", keys)
        self.assertNotIn("joint_pain", keys)

    def test_unknown_answer_is_not_converted_to_denied(self):
        state = checker.extract_symptoms("I have fever.")
        answers = iter(["unknown", "unknown", "unknown", "unknown", "unknown", "unknown", "unknown", "unknown", "unknown"])
        checker.ask_follow_ups(state, input_fn=lambda _prompt: next(answers), output_fn=lambda _message: None)
        self.assertEqual(state["symptoms"]["pain_behind_eyes"], checker.STATUS_UNKNOWN)
        self.assertNotEqual(state["symptoms"]["pain_behind_eyes"], checker.STATUS_DENIED)

    def test_follow_up_warning_stops_further_questions(self):
        state = checker.extract_symptoms("I have fever.")
        # duration, temperature, eye pain, joint pain, muscle pain, rash, nausea, bleeding, then warning signs
        answers = iter(["2", "38 C", "no", "no", "no", "no", "no", "no", "yes"])
        result = checker.ask_follow_ups(state, input_fn=lambda _prompt: next(answers), output_fn=lambda _message: None)
        self.assertTrue(result["warning_signs"])

    def test_report_does_not_claim_confirmed_diagnosis(self):
        report = checker.build_report(checker.extract_symptoms("I have fever and headache."))
        self.assertIn("not a machine-learning prediction or a diagnosis", report)
        self.assertNotIn("you have dengue", report.lower())
        self.assertNotIn("dengue-positive", report.lower())

    def test_symptom_checker_never_references_hematology_model(self):
        source = Path(checker.__file__).read_text(encoding="utf-8").lower()
        self.assertNotIn("dengue_decision_tree_pipeline", source)

    def test_complete_conversation_reaches_final_experimental_summary(self):
        state = checker.extract_symptoms("I have fever, headache, pain behind my eyes, muscle pain, and a rash.")
        # fever duration, temperature, joint pain, nausea/vomiting, bleeding, warning signs
        answers = iter(["2", "39 C", "no", "no", "no", "no"])
        report = checker.complete_session(state, input_fn=lambda _prompt: next(answers), output_fn=lambda _message: None)
        self.assertIn("Educational symptom-screen summary", report)
        self.assertIn("Experimental symptom-model output: dataset class", report)

    def test_model_receives_exact_symptom_schema(self):
        class StubModel:
            def __init__(self):
                self.received = None

            def predict(self, frame):
                self.received = frame
                return [1]

        state = checker.extract_symptoms("I have headache, pain behind my eyes, muscle pain, and a rash.")
        stub = StubModel()
        loaded_paths = []
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            model_path = root / "symptom.joblib"
            metadata_path = root / "metadata.json"
            model_path.touch()
            metadata_path.write_text(json.dumps({
                "model_kind": "symptom_experimental",
                "features": ["Headache", "Retro_Orbital_Pain", "Myalgia", "Rash"],
                "feature_definitions": {
                    "Headache": {"questionnaire_field": "headache", "reported_encoding": 1, "denied_encoding": 0},
                    "Retro_Orbital_Pain": {"questionnaire_field": "pain_behind_eyes", "reported_encoding": 1, "denied_encoding": 0},
                    "Myalgia": {"questionnaire_field": "muscle_pain", "reported_encoding": 1, "denied_encoding": 0},
                    "Rash": {"questionnaire_field": "rash", "reported_encoding": 1, "denied_encoding": 0},
                },
                "label_mapping": {"1": "dataset class 1"},
                "reliability_warning": "test warning",
            }), encoding="utf-8")
            result = checker.run_experimental_symptom_model(
                state, model_path, metadata_path, model_loader=lambda path: (loaded_paths.append(path), stub)[1]
            )
        self.assertEqual(result["status"], "ran")
        self.assertEqual(loaded_paths, [model_path])
        self.assertEqual(stub.received.iloc[0].to_dict(), {"Headache": 1, "Retro_Orbital_Pain": 1, "Myalgia": 1, "Rash": 1})

    def test_missing_model_files_produce_clear_message(self):
        state = checker.extract_symptoms("I have headache and a rash.")
        result = checker.run_experimental_symptom_model(state, Path("missing-model"), Path("missing-metadata"))
        self.assertEqual(result["status"], "unavailable")
        self.assertIn("not available", result["message"])

    def test_invalid_answer_is_rejected(self):
        self.assertIsNone(checker.parse_answer("two weeks", "days"))


if __name__ == "__main__":
    unittest.main()
