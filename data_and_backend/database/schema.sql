DROP TABLE IF EXISTS diabetic_encounters;

CREATE TABLE diabetic_encounters (
    patient_id VARCHAR(100) PRIMARY KEY,
    race VARCHAR(100),
    gender VARCHAR(20),
    age VARCHAR(20),
    time_in_hospital INT,
    num_lab_procedures INT,
    num_procedures INT,
    num_medications INT,
    number_outpatient INT,
    number_emergency INT,
    number_inpatient INT,
    number_diagnoses INT,
    "A1Cresult" VARCHAR(20),
    "diabetesMed" VARCHAR(10),
    readmission_risk FLOAT,
    risk_level VARCHAR(20)
);