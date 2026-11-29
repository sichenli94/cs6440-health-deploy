import os
import json
import pandas as pd
from pathlib import Path
from datetime import datetime, timedelta
from data_and_backend.ml_predictor import add_readmission_predictions

# Input and Output directory for cleaned version raw data and csv output file
BASE_DIR = Path(__file__).resolve().parents[2]

INPUT_DIR = BASE_DIR / "Data" / "diabetes_cohort"
OUTPUT_CSV = BASE_DIR / "Data" / "diabetes_readmission_features.csv"


def parse_date(date_str):
    """
    Helper function to parse FHIR date strings.
    """
    if not date_str:
        return None
    try:
        return datetime.strptime(date_str[:10], "%Y-%m-%d")
    except ValueError:
        return None


def get_age_bucket(age):
    """
    Categorize age into UCI format in a 10 interval bucket, such as [0, 10).
    """
    if age is None:
        return 'Unknown'

    lower = (age // 10) * 10
    upper = lower + 10

    return f"[{lower}-{upper})"


def is_diabetes_medication(med_name_or_code):
    """
    Diabetes medication checker to check if data contains diabetes drug usage.
    """
    if not med_name_or_code:
        return False
    med_str = str(med_name_or_code).lower()

    # current list of diabetes medication
    diabetes_drugs = ['insulin', 'metformin', 'glipizide', 'glyburide', 'pioglitazone',
                      'rosiglitazone', 'glimepiride', 'sitagliptin', 'liraglutide',
                      'empagliflozin', 'dapagliflozin']

    return any(drug in med_str for drug in diabetes_drugs)


def extract_features(filepath):
    """
    Feature extraction for diabetes dataset.
    """
    with open(filepath, 'r') as f:
        data = json.load(f)

    patient_id = None
    birth_date = None
    gender = None
    race = 'Unknown'

    # Extract Demographics
    for entry in data.get('entry', []):
        res = entry.get('resource', {})
        if res.get('resourceType') == 'Patient':
            patient_id = res.get('id')
            birth_date = parse_date(res.get('birthDate'))
            gender = res.get('gender')

            # Extract Race
            for ext in res.get('extension', []):
                if 'us-core-race' in ext.get('url', ''):
                    for sub_ext in ext.get('extension', []):
                        if sub_ext.get('url') == 'text':
                            race = sub_ext.get('valueString')
            break

    # Extract the diabetes time
    diabetes_onset_date = None
    for entry in data.get('entry', []):
        res = entry.get('resource', {})
        if res.get('resourceType') == 'Condition':
            for coding in res.get('code', {}).get('coding', []):
                code_val = str(coding.get('code'))
                if code_val in ['44054006', '73211009'] or code_val.startswith('250.'):
                    dt_str = res.get('onsetDateTime') or res.get('recordedDate')
                    dt = parse_date(dt_str)
                    if dt:
                        if diabetes_onset_date is None or dt < diabetes_onset_date:
                            diabetes_onset_date = dt

    # Extract Encounters
    encounters = []
    for entry in data.get('entry', []):
        res = entry.get('resource', {})
        if res.get('resourceType') == 'Encounter':
            start_dt = parse_date(res.get('period', {}).get('start'))
            end_dt = parse_date(res.get('period', {}).get('end'))
            enc_class = res.get('class', {}).get('code')
            if start_dt:
                # assign start_dt to end_dt if end_dt is missing
                if end_dt is None:
                    final_end = start_dt
                else:
                    final_end = end_dt

                encounters.append({
                    'start': start_dt,
                    'end': final_end,
                    'class': enc_class
                })

    # Sort the encounter
    encounters.sort(key=lambda x: x['start'])

    # Find the first inpatient after diabetes
    index_admission = None
    for enc in encounters:
        if enc['class'] == 'IMP' and diabetes_onset_date and enc['start'] >= diabetes_onset_date:
            index_admission = enc
            break

    if not index_admission:
        return None

    index_start = index_admission['start']
    index_end = index_admission['end']

    # Calculate the 365-day lookback window
    lookback_start = index_start - timedelta(days=365)

    # Derive target variable: Readmission in 30 days
    # This is not needed for the final project as we are using ML model to predict it
    # Just keep it as a reference for the true target value
    readmitted = 0
    for enc in encounters:
        # Check for another inpatient admission after the index discharge
        if enc['class'] == 'IMP' and enc['start'] > index_end:
            days_to_readmission = (enc['start'] - index_end).days
            if 0 < days_to_readmission <= 30:
                readmitted = 1
                break

    # Derive age group feature
    age_group = 'Unknown'
    if birth_date:
        raw_age = (index_start.year - birth_date.year)
        age_group = get_age_bucket(raw_age)

    # Derive time_in_hospital (same day stay is consider 1 day)
    time_in_hospital = max((index_end - index_start).days, 1)

    # Baseline (-365 days) Visits
    num_outpatient = 0
    num_emergency = 0
    num_inpatient = 0

    for enc in encounters:
        # Only count visits that occurred in the year prior to the index admission
        if lookback_start <= enc['start'] and enc['end'] < index_start:
            if enc['class'] == 'AMB':
                num_outpatient += 1
            elif enc['class'] == 'EMER':
                num_emergency += 1
            elif enc['class'] == 'IMP':
                num_inpatient += 1

    # Clinical Features (During Index Admission + Historical Diagnoses)
    num_diagnoses = 0
    num_procedures = 0
    diabetes_med = 'No'
    a1c_result = 'None'
    unique_meds = set()
    unique_lab_codes = set()

    for entry in data.get('entry', []):
        res = entry.get('resource', {})
        res_type = res.get('resourceType')

        if res_type == 'Condition':
            # Count diagnoses active or recorded up to the end of the index admission
            dt = parse_date(res.get('onsetDateTime') or res.get('recordedDate'))
            if dt and lookback_start <= dt <= index_end:
                num_diagnoses += 1

        elif res_type in ['MedicationRequest', 'MedicationAdministration']:
            # Handle both prescriptions and actual administrations
            dt_str = res.get('authoredOn') or res.get('effectiveDateTime')

            # If neither is found, try effectivePeriod
            if not dt_str and 'effectivePeriod' in res:
                dt_str = res['effectivePeriod'].get('start')

            dt = parse_date(dt_str)

            # 365-day lookback window up to index discharge
            if dt and lookback_start <= dt <= index_end:
                med_text = res.get('medicationCodeableConcept', {}).get('text', '')

                # Check coding display if text is empty
                if not med_text:
                    codings = res.get('medicationCodeableConcept', {}).get('coding', [])
                    if codings:
                        med_text = codings[0].get('display', '')

                # Count distinct medications by name or reference
                med_key = med_text.strip().lower() if med_text else res.get('medicationReference', {}).get('reference', '')
                if med_key:
                    unique_meds.add(med_key)

                if med_text and is_diabetes_medication(med_text):
                    diabetes_med = 'Yes'

        elif res_type == 'Observation':
            # Lab results during the index admission
            dt = parse_date(res.get('effectiveDateTime') or res.get('issued'))
            if dt and index_start <= dt <= index_end:
                # only the unique lab code is counted
                coding_list = res.get('code', {}).get('coding', [])
                if coding_list:
                    test_code = coding_list[0].get('code')
                    if test_code:
                        unique_lab_codes.add(str(test_code))

                # Check for A1C readings
                code_txt = str(res.get('code', {}).get('text', '')).lower()
                if 'hba1c' in code_txt or 'hemoglobin a1c' in code_txt:
                    val = res.get('valueQuantity', {}).get('value')
                    if val:
                        if val > 8:
                            a1c_result = '>8'
                        elif val >= 7:
                            a1c_result = '7'
                        else:
                            a1c_result = 'Norm'

        elif res_type == 'Procedure':
            # Procedures performed during the index admission
            period = res.get('performedPeriod', {})
            dt = parse_date(period.get('start') or period.get('end'))
            if dt and index_start <= dt <= index_end:
                num_procedures += 1

    num_meds = len(unique_meds)
    num_lab_procedures = len(unique_lab_codes)

    return {
        'patient_id': patient_id,
        'age': age_group,
        'gender': gender,
        'race': race,
        'time_in_hospital': time_in_hospital,
        'num_lab_procedures': num_lab_procedures,
        'num_procedures': num_procedures,
        'num_medications': num_meds,
        'number_outpatient': num_outpatient,
        'number_emergency': num_emergency,
        'number_inpatient': num_inpatient,
        'number_diagnoses': num_diagnoses,
        'diabetesMed': diabetes_med,
        'A1Cresult': a1c_result,
        'admission_type_id': 'Unknown',
        'discharge_disposition_id': 'Unknown',
        'admission_source_id': 'Unknown',
        'readmitted_within_30_days': readmitted
    }


'''
Add a function to map the column to the UCI data file
'''
def UCI_mapping(features):
    """
    Map raw FHIR extracted features to match UCI diabetic_data.csv schema.
    """
    # Race mapping
    race_map = {
        'White': 'Caucasian',
        'Black or African American': 'AfricanAmerican',
        'Asian': 'Asian',
        'Other': 'Other',
        'American Indian or Alaska Native': 'Other',
        'Native Hawaiian or Other Pacific Islander': 'Other'
    }
    mapped_race = race_map.get(features.get('race'), 'Other')

    # Gender mapping
    raw_gender = features.get('gender')
    mapped_gender = raw_gender.capitalize() if raw_gender else 'Unknown/Invalid'

    # Age mapping (cap at UCI max range [90-100))
    raw_age = features.get('age', 'Unknown')
    mapped_age = '[90-100)' if raw_age == '[100-110)' else raw_age

    # A1Cresult mapping (assume 7 means >7 in UCI data)
    raw_a1c = features.get('A1Cresult', 'None')
    mapped_a1c = '>7' if raw_a1c == '7' else raw_a1c

    # Target variable mapping
    mapped_readmitted = '<30' if features.get('readmitted_within_30_days') == 1 else 'NO'

    # Return UCI schema
    return {
        'patient_id': features.get('patient_id'),
        'race': mapped_race,
        'gender': mapped_gender,
        'age': mapped_age,
        'time_in_hospital': int(features.get('time_in_hospital', 1)),
        'num_lab_procedures': int(features.get('num_lab_procedures', 0)),
        'num_procedures': int(features.get('num_procedures', 0)),
        'num_medications': int(features.get('num_medications', 0)),
        'number_outpatient': int(features.get('number_outpatient', 0)),
        'number_emergency': int(features.get('number_emergency', 0)),
        'number_inpatient': int(features.get('number_inpatient', 0)),
        'number_diagnoses': int(features.get('number_diagnoses', 0)),
        'A1Cresult': mapped_a1c,
        'diabetesMed': features.get('diabetesMed', 'No'),
        'readmitted': mapped_readmitted
    }


def main():
    results = []

    for filename in os.listdir(INPUT_DIR):
        if not filename.endswith('.json'):
            continue

        filepath = os.path.join(INPUT_DIR, filename)
        features = extract_features(filepath)
        if features:
            results.append(UCI_mapping(features))

    if not results:
        return

    df = pd.DataFrame(results)
    df = add_readmission_predictions(df)
    df.to_csv(OUTPUT_CSV, index=False, encoding='utf-8')


if __name__ == "__main__":
    main()