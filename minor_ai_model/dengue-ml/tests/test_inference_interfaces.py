"""Contract tests for the separate hematology and symptom interfaces."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import predict  # noqa: E402
import symptom_checker as checker  # noqa: E402
import app  # noqa: E402


class InterfaceContractTests(unittest.TestCase):
    def test_hematology_requires_its_saved_feature_schema(self):
        with self.assertRaises(ValueError):
            predict.predict_record({"fever": "yes"})

    def test_hematology_output_does_not_fabricate_probability(self):
        record = json.loads((Path(__file__).parents[1] / "data" / "sample_input_synthetic.json").read_text(encoding="utf-8"))
        result = predict.predict_record(record)
        self.assertTrue(result.model_available)
        self.assertIsNone(result.probability)
        self.assertIsNotNone(result.class_prediction)

    def test_symptom_model_uses_only_separate_model_path(self):
        state = checker.extract_symptoms("I have headache, pain behind my eyes, muscle pain, and a rash.")
        loaded = []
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
                "reliability_warning": "experimental only",
            }), encoding="utf-8")

            class Model:
                def predict(self, frame):
                    return [1]

            result = checker.run_experimental_symptom_model(
                state, model_path, metadata_path,
                model_loader=lambda path: (loaded.append(path), Model())[1],
            )

        self.assertEqual(result["status"], "ran")
        self.assertEqual(loaded, [model_path])
        self.assertIsNone(result["probability"])
        self.assertNotIn("dengue_decision_tree_pipeline.joblib", str(loaded[0]))

    def test_correction_replaces_previous_answer(self):
        state = checker.extract_symptoms("I have headache.")
        checker.correct_answer(state, "headache", "no")
        self.assertEqual(state["symptoms"]["headache"], checker.STATUS_DENIED)
        checker.correct_answer(state, "headache", "unknown")
        self.assertEqual(state["symptoms"]["headache"], checker.STATUS_UNKNOWN)

    def test_warning_sign_report_has_priority_over_model_output(self):
        state = checker.extract_symptoms("I have fever and severe abdominal pain.")
        report = checker.build_report(state, {"status": "ran", "label": "dataset class 1", "warning": "test"})
        self.assertIn("Please seek urgent medical assessment now", report)
        self.assertNotIn("Experimental symptom-model output", report)


class FrontendStateTests(unittest.TestCase):
    def setUp(self):
        app.st.session_state.clear()
        app._reset()

    def test_several_answers_persist_and_count_as_seven_of_eleven(self):
        state = checker.extract_symptoms("I have headache.")
        questions = checker.follow_up_questions(state)
        values = {question.key: ("No" if question.key == "bleeding" else "Yes") for question in questions}
        self.assertEqual(app._save_answers(state, questions, values), [])
        self.assertEqual(app._answered_count(state), 7)
        self.assertEqual(state["symptoms"]["pain_behind_eyes"], checker.STATUS_REPORTED)
        self.assertEqual(state["symptoms"]["bleeding"], checker.STATUS_DENIED)

    def test_answered_questions_are_not_requested_again(self):
        state = checker.extract_symptoms("I have headache.")
        questions = checker.follow_up_questions(state)
        values = {question.key: "Yes" for question in questions}
        app._save_answers(state, questions, values)
        app.st.session_state.assessment = state
        app.st.session_state.asked_questions = {question.key for question in questions}
        self.assertEqual(app._current_questions(), [])

    def test_yes_and_no_appear_in_summary_and_unknown_stays_distinct(self):
        state = checker.extract_symptoms("I have headache.")
        questions = checker.follow_up_questions(state)
        values = {question.key: "Unknown" for question in questions}
        app._save_answers(state, questions, values)
        self.assertEqual(app._answered_count(state), 1)
        self.assertNotEqual(state["symptoms"]["pain_behind_eyes"], checker.STATUS_DENIED)

        checker.correct_answer(state, "pain_behind_eyes", "Yes")
        checker.correct_answer(state, "bleeding", "No")
        report = checker.build_report(state)
        self.assertIn("pain behind eyes", report)
        self.assertIn("bleeding", report)
        self.assertNotIn("pain behind eyes,", report.split("Unknown or unclear:", 1)[-1])

    def test_correction_updates_summary(self):
        state = checker.extract_symptoms("I have headache.")
        checker.correct_answer(state, "headache", "No")
        self.assertIn("headache", checker.build_report(state).split("Reported absent:", 1)[1].split("Unknown", 1)[0])
        checker.correct_answer(state, "headache", "Yes")
        self.assertIn("headache", checker.build_report(state).split("Reported symptoms:", 1)[1].split("Reported absent", 1)[0])

    def test_restart_clears_chatbot_state_but_not_unrelated_state(self):
        app.st.session_state.assessment = checker.extract_symptoms("I have headache.")
        app.st.session_state.asked_questions = {"headache"}
        app.st.session_state.question_headache = "Yes"
        app.st.session_state.unrelated_value = "keep"
        app._reset()
        self.assertIsNone(app.st.session_state.assessment)
        self.assertEqual(app.st.session_state.asked_questions, set())
        self.assertNotIn("question_headache", app.st.session_state)
        self.assertEqual(app.st.session_state.unrelated_value, "keep")

    def test_warning_signs_keep_urgent_priority(self):
        state = checker.extract_symptoms("I have fever and severe abdominal pain.")
        report = checker.build_report(state)
        self.assertIn("Please seek urgent medical assessment now", report)

    def test_frontend_does_not_route_symptoms_to_hematology(self):
        source = Path(app.__file__).read_text(encoding="utf-8")
        self.assertNotIn("predict_record", source)
        self.assertNotIn("dengue_hematology_selected_pipeline", source)


if __name__ == "__main__":
    unittest.main()
