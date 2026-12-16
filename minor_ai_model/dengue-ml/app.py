"""Streamlit frontend for config-driven ML dengue screening."""
from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

SRC_DIR = Path(__file__).resolve().parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import symptom_checker as checker  # noqa: E402


st.set_page_config(
    page_title="Dengue Screening Chatbot",
    page_icon="+",
    layout="centered",
)

st.markdown(
    """
    <style>
    .block-container { max-width: 860px; padding-top: 2.2rem; }
    .risk-low { border-left: 5px solid #2e7d32; background: #edf7ed; padding: 1rem 1.1rem; }
    .risk-moderate { border-left: 5px solid #ed6c02; background: #fff4e5; padding: 1rem 1.1rem; }
    .risk-high { border-left: 5px solid #c62828; background: #fff1f1; padding: 1rem 1.1rem; }
    </style>
    """,
    unsafe_allow_html=True,
)


def _reset() -> None:
    st.session_state.screening_state = checker.new_state()
    st.session_state.submitted_screening = False
    for key in list(st.session_state):
        if key.startswith("q_"):
            del st.session_state[key]


def _format_answer(value: object, answer_type: str) -> str:
    if value is None:
        return "Unknown / Skipped"
    if answer_type == "yes_no_unknown":
        return "Yes" if value == 1 else "No"
    return str(value)


def _render_question_input(question: checker.Question, current_val: object) -> str:
    key = f"q_{question.key}"
    if question.answer_type == "choice":
        options = list(question.options)
        idx = options.index(current_val) if current_val in options else 0
        return st.selectbox(question.prompt, options, index=idx, key=key)

    if question.answer_type in {"integer", "float"}:
        placeholder = "Required" if question.required else "Optional (leave blank to skip)"
        default_text = "" if current_val is None else str(current_val)
        return st.text_input(question.prompt, value=default_text, placeholder=placeholder, key=key)

    labels = ["Unknown", "Yes", "No"]
    if current_val == 1:
        idx = 1
    elif current_val == 0:
        idx = 2
    else:
        idx = 0
    return st.selectbox(question.prompt, labels, index=idx, key=key)


def _render_result(state: dict) -> None:
    st.subheader("Screening Result")
    try:
        result = checker.assess_patient(state)
    except ValueError as err:
        st.error(f"Could not compute screening estimate: {err}")
        return

    risk = result["risk_level"]
    css_class = {
        "Low": "risk-low",
        "Moderate": "risk-moderate",
        "High": "risk-high",
    }.get(risk, "risk-moderate")

    st.markdown(
        f"<div class='{css_class}'>"
        f"<strong>Estimated Dengue Probability:</strong> {result['probability_percent']:.1f}%<br>"
        f"<strong>Risk Level:</strong> {risk}<br><br>"
        f"<em>{result['disclaimer']}</em>"
        f"</div>",
        unsafe_allow_html=True,
    )

    with st.expander("Review recorded answers"):
        for q in checker.get_questions():
            val = state["answers"].get(q.key)
            st.write(f"**{q.key.replace('_', ' ')}**: {_format_answer(val, q.answer_type)}")


def main() -> None:
    if "screening_state" not in st.session_state:
        _reset()

    st.title("Dengue Screening Chatbot")
    st.caption("Preliminary ML-based dengue screening powered by feature_config.json")

    state = st.session_state.screening_state
    questions = checker.get_questions()

    with st.form("dengue_screening_form"):
        st.subheader("Patient Information & Symptoms")
        st.caption(
            "Please enter your age, gender, and fever duration. "
            "Body temperature and blood pressure are optional (leave blank to skip). "
            "For symptoms, select Yes, No, or Unknown."
        )
        raw_inputs: dict[str, str] = {}
        for q in questions:
            raw_inputs[q.key] = _render_question_input(q, state["answers"].get(q.key))

        submitted = st.form_submit_button("Get Screening Estimate", type="primary")

    if submitted:
        errors: list[str] = []
        temp_state = checker.new_state()
        for q in questions:
            try:
                checker.set_answer(temp_state, q, raw_inputs[q.key])
            except ValueError as err:
                errors.append(f"{q.key}: {err}")

        if not errors:
            # Also validate cross-field constraints (e.g. Systolic > Diastolic BP)
            try:
                checker.assess_patient(temp_state)
            except ValueError as err:
                errors.append(str(err))

        if errors:
            for err in errors:
                st.error(err)
        else:
            st.session_state.screening_state = temp_state
            st.session_state.submitted_screening = True
            st.rerun()

    if st.session_state.submitted_screening:
        _render_result(st.session_state.screening_state)

    if st.button("Start New Screening"):
        _reset()
        st.rerun()


if __name__ == "__main__":
    main()
