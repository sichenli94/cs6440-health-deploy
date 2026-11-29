import os
import numpy as np
import pandas as pd
import streamlit as st
from sqlalchemy import create_engine

AGE_BINS = [0, 30, 40, 50, 60, 70, 200]
AGE_LABELS = ["< 30", "30–39", "40–49", "50–59", "60–69", "≥ 70"]
RISK_LEVELS = ["High Risk", "Medium Risk", "Low Risk"]
DIAGNOSES = [
    "Type 2 Diabetes",
    "Type 1 Diabetes",
    "Diabetes with CKD",
    "Diabetes with CHF",
    "Diabetes with HTN",
    "Gestational Diabetes",
]


@st.cache_data
def load_patients() -> pd.DataFrame:
    db_url = os.environ.get("DB_URL")
    if not db_url:
        db_url = st.secrets["DB_URL"]
        
    engine = create_engine(db_url)

    df = pd.read_sql("SELECT * FROM diabetic_encounters;", engine)

    # In case there is descrepancy on the patient id naming
    if "patient_nbr" in df.columns and "patient_id" not in df.columns:
        df = df.rename(columns={"patient_nbr": "patient_id"})

    df = df.rename(columns={
        "time_in_hospital": "length_of_stay",
    })

    df["age_group"] = df["age"]

    rng = np.random.default_rng(42)
    n = len(df)

    df["primary_diagnosis"] = "Type 2 Diabetes"

    df["hba1c"] = df["A1Cresult"]

    df["readmission_risk"] = pd.to_numeric(df["readmission_risk"], errors="coerce").fillna(0.0)
    df["risk_level"] = df["risk_level"].fillna("Low Risk")
    return df
