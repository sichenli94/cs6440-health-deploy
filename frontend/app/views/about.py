import streamlit as st

st.title("About this project")
st.caption("Diabetes Patient 30-Day Readmission Prediction • CS 6440 • Group 095")

with st.container(border=True):
    st.subheader("Purpose")
    st.write(
        "An educational application for exploring diabetes patient information, "
        "population trends, and 30-day readmission risk. The project is designed "
        "around the needs of care managers and hospital quality improvement analysts."
    )
    st.info("Educational use only — not validated for clinical decisions.")

sources, workflow = st.columns(2)
with sources:
    with st.container(border=True):
        st.subheader("Data sources")
        st.markdown("#### Historical training data")
        st.write("UCI Diabetes 130-US Hospitals dataset (1999–2008).")
        st.caption("Used to develop the readmission prediction model.")

        st.divider()
        st.markdown("#### Synthetic demonstration data")
        st.write("Synthea-generated patient records in FHIR R4 format.")
        st.caption("Used to demonstrate patient upload and analytics.")
        st.write("Training data and demonstration records serve separate purposes.")

with workflow:
    with st.container(border=True):
        st.subheader("How the application works")
        st.markdown("#### Explore the cohort")
        st.write("View patient summaries and population patterns on the Dashboard.")
        st.markdown("#### Review patient information")
        st.write("Explore clinical measurements and prior healthcare visits in Patient Analytics.")
        st.markdown("#### Understand readmission risk")
        st.write(
            "The planned prediction workflow lets users review individual risk "
            "estimates alongside the patient inputs used by the model."
        )

with st.container(border=True):
    st.subheader("Important information")
    st.markdown(
        "- Demonstration records are synthetic.\n"
        "- Risk estimates depend on the quality and completeness of patient data.\n"
        "- This course prototype is not intended for clinical decision-making."
    )

with st.container(border=True):
    st.subheader("Project team")
    member_a, member_b, member_c = st.columns(3)
    with member_a:
        st.markdown("**Yiyuan Cui**")
        st.write("Data and machine learning")
    with member_b:
        st.markdown("**Lang Xu**")
        st.write("Data and backend")
    with member_c:
        st.markdown("**Sichen Li**")
        st.write("Application and deployment")

st.divider()
st.markdown(
    "**Sources and documentation:** "
    "[UCI dataset](https://archive.ics.uci.edu/dataset/296/diabetes+130-us+hospitals+for+years+1999-2008) · "
    "[Synthea](https://synthetichealth.github.io/synthea) · "
    "[HL7 FHIR R4](https://www.hl7.org/fhir/R4/)"
)
st.caption("Built with Python, Streamlit, scikit-learn, XGBoost, PostgreSQL, and Render.")
