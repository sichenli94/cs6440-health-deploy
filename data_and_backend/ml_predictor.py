from pathlib import Path
import joblib
import pandas as pd


MODEL_PATH = Path(__file__).resolve().parents[1] / "ml_models" / "diabetes_readmission_xgb_model.joblib"

MODEL_FEATURES = [
    "age",
    "time_in_hospital",
    "num_lab_procedures",
    "num_procedures",
    "num_medications",
    "A1Cresult",
    "diabetesMed",
    "number_emergency",
    "number_inpatient",
]


_MODEL = joblib.load(MODEL_PATH)

def classify_risk_level(prob: float) -> str:
    if prob >= 0.20:
        return "High Risk"
    elif prob >= 0.10:
        return "Medium Risk"
    return "Low Risk"


def add_readmission_predictions(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return df

    df = df.copy()
    X = df[MODEL_FEATURES].copy()

    probs = _MODEL.predict_proba(X)[:, 1]
    df["readmission_risk"] = [round(float(p), 4) for p in probs]
    df["risk_level"] = [classify_risk_level(p) for p in probs]
    return df