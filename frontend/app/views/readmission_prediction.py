import math

import pandas as pd
import streamlit as st

from sidebar import get_filtered_patients


def display_value(value) -> str:
    """Preserve categorical strings such as the HbA1c category 'None'."""
    if value is None or pd.isna(value) or str(value).strip() == "":
        return "Not available"
    if isinstance(value, (int, float)) and float(value).is_integer():
        return str(int(value))
    return str(value)


st.title("Readmission Prediction")
st.caption("Review saved risk estimates and the inputs used by the model.")

patients = get_filtered_patients()
if patients.empty:
    st.info("No patients match the sidebar filters. Clear or adjust the filters to select a patient.")
    st.stop()

patient_ids = patients["patient_id"].dropna().drop_duplicates().tolist()
if not patient_ids:
    st.warning("No patient IDs are available for this selection.")
    st.stop()

# Keep a selection where possible; reset it when sidebar filters exclude it.
selection_key = "prediction_patient_id"
if st.session_state.get(selection_key) not in patient_ids:
    st.session_state[selection_key] = patient_ids[0]

with st.container(border=True):
    selector, demographics = st.columns([2, 1])
    with selector:
        patient_id = st.selectbox("Select patient", patient_ids, key=selection_key)
        st.caption(f"{len(patient_ids)} patients available with the current sidebar filters.")
    patient = patients.loc[patients["patient_id"] == patient_id].iloc[0]
    with demographics:
        st.metric("Age group", display_value(patient.get("age")))
        st.caption(f"Gender: {display_value(patient.get('gender'))}")

inputs, result = st.columns([3, 2])
with inputs:
    with st.container(border=True):
        st.subheader("Prediction inputs")
        st.caption("Patient feature values stored with the prediction.")
        feature_fields = [
            ("Age group", "age"),
            ("Length of stay (days)", "length_of_stay"),
            ("Lab procedures", "num_lab_procedures"),
            ("Procedures", "num_procedures"),
            ("Medications", "num_medications"),
            ("HbA1c result", "A1Cresult"),
            ("Diabetes medication", "diabetesMed"),
            ("Prior emergency visits", "number_emergency"),
            ("Prior inpatient visits", "number_inpatient"),
        ]
        feature_rows = []
        for label, field in feature_fields:
            value = patient.get(field)
            if field == "A1Cresult" and value == "None":
                value = "Not measured / not recorded (None)"
            feature_rows.append({"Feature": label, "Value": display_value(value)})
        st.dataframe(pd.DataFrame(feature_rows), hide_index=True, use_container_width=True)
        st.caption(
            "Age is a 10-year interval: [50-60) means ages 50–59. "
            "HbA1c is a category, not an exact laboratory measurement. "
            "Prior visits refer to the year before the index admission."
        )

with result:
    with st.container(border=True):
        st.subheader("30-day readmission risk")
        try:
            probability = float(patient.get("readmission_risk"))
        except (TypeError, ValueError):
            probability = float("nan")
        risk_level = patient.get("risk_level")
        valid_score = math.isfinite(probability) and 0 <= probability <= 1
        if valid_score:
            st.metric("Predicted probability", f"{probability:.2%}")
            st.progress(probability)
            st.caption("0% — 100%")
            risk_messages = {
                "Low Risk": st.success,
                "Medium Risk": st.warning,
                "High Risk": st.error,
            }
            if isinstance(risk_level, str) and risk_level in risk_messages:
                risk_messages[risk_level](risk_level)
            else:
                st.info("Risk category unavailable.")
            st.caption("Saved prediction · Loaded from the patient record.")
        else:
            st.warning("Prediction unavailable. This record has no valid saved probability.")

        st.divider()
        st.markdown("#### Risk bands")
        st.markdown(
            "- **Low:** below 10%\n"
            "- **Medium:** 10% to below 20%\n"
            "- **High:** 20% or above"
        )
        st.caption("Project-defined bands; not clinical thresholds.")

with st.expander("Model information and limitations", expanded=True):
    st.write(
        "The model was trained on the UCI diabetes readmission dataset to estimate "
        "the probability of hospital readmission within 30 days. It uses the nine "
        "features shown above. This app demonstrates the model with synthetic "
        "Synthea patient data mapped to the model's input categories."
    )
    st.write(
        "A probability is an estimate, not a confirmed outcome. Differences between "
        "the training data and synthetic patient records, along with missing or "
        "approximated inputs, can affect predictions. Selecting a patient displays "
        "the saved result and does not run the model again."
    )

st.caption("For educational demonstration. Predictions are not clinical advice.")
