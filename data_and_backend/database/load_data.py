from pathlib import Path
import pandas as pd
from sqlalchemy import create_engine

DB_URL = "postgresql://group95_final_user:iR0vYr6cnxKXjOoprB3pfKIDr5nU4m4B@dpg-dc5i5duc6qcc7395l87g-a.oregon-postgres.render.com/group95_final"

BASE_DIR = Path(__file__).resolve().parents[2]
CSV_FILE = BASE_DIR / "Data" / "diabetes_readmission_features.csv"

def load_csv_to_postgres():
    df = pd.read_csv(CSV_FILE)
    df = df.drop(columns=['readmitted', 'readmitted_within_30_days'], errors='ignore')
    engine = create_engine(DB_URL)
    df.to_sql('diabetic_encounters', engine, if_exists='append', index=False)


if __name__ == "__main__":
    load_csv_to_postgres()