from datetime import datetime, timedelta
import pandas as pd


'''
Depends where you run this app.
If you deploy the app under the frontend folder, then you will need this code 
'''
import sys
from pathlib import Path
ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from data_and_backend.ml_predictor import add_readmission_predictions

'''
This code mirrors Json_to_CSV for frontend data processing
'''
def parse_date(date_str):
    if not date_str:
        return None
    try:
        return datetime.strptime(date_str[:10], "%Y-%m-%d")
    except ValueError:
        return None


def get_age_bucket(age):
    if age is None:
        return 'Unknown'
    lower = (age // 10) * 10
    upper = lower + 10
    return f"[{lower}-{upper})"


def is_diabetes_medication(med_name_or_code):
    if not med_name_or_code:
        return False
    med_str = str(med_name_or_code).lower()

    diabetes_drugs = ['insulin', 'metformin', 'glipizide', 'glyburide', 'pioglitazone',
                      'rosiglitazone', 'glimepiride', 'sitagliptin', 'liraglutide',
                      'empagliflozin', 'dapagliflozin']

    return any(drug in med_str for drug in diabetes_drugs)


def extract_features(bundle_data):
    patient_id = None
    birth_date = None
    gender = None
    race = 'Unknown'

    # Patient demographics
    for entry in bundle_data.get('entry', []):
        res = entry.get('resource', {})
        if res.get('resourceType') == 'Patient':
            patient_id = res.get('id')
            birth_date = parse_date(res.get('birthDate'))
            gender = res.get('gender')

            for ext in res.get('extension', []):
                if 'us-core-race' in ext.get('url', ''):
                    for sub_ext in ext.get('extension', []):
                        if sub_ext.get('url') == 'text':
                            race = sub_ext.get('valueString')
            break

    # Earliest diabetes diagnosis date
    diabetes_onset_date = None
    for entry in bundle_data.get('entry', []):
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

    # Encounters
    encounters = []
    for entry in bundle_data.get('entry', []):
        res = entry.get('resource', {})
        if res.get('resourceType') == 'Encounter':
            start_dt = parse_date(res.get('period', {}).get('start'))
            end_dt = parse_date(res.get('period', {}).get('end'))
            enc_class = res.get('class', {}).get('code')
            if start_dt:
                final_end = start_dt if end_dt is None else end_dt
                encounters.append({
                    'start': start_dt,
                    'end': final_end,
                    'class': enc_class
                })

    encounters.sort(key=lambda x: x['start'])

    # First inpatient visit after diabetes onset
    index_admission = None
    for enc in encounters:
        if enc['class'] == 'IMP':
            if not diabetes_onset_date or enc['start'] >= diabetes_onset_date:
                index_admission = enc
                break

    if not index_admission:
        return None

    index_start = index_admission['start']
    index_end = index_admission['end']
    lookback_start = index_start - timedelta(days=365)

    raw_age = (index_start.year - birth_date.year) if birth_date else None
    age_group = get_age_bucket(raw_age)
    time_in_hospital = max((index_end - index_start).days, 1)

    num_outpatient = 0
    num_emergency = 0
    num_inpatient = 0

    for enc in encounters:
        if lookback_start <= enc['start'] and enc['end'] < index_start:
            if enc['class'] == 'AMB':
                num_outpatient += 1
            elif enc['class'] == 'EMER':
                num_emergency += 1
            elif enc['class'] == 'IMP':
                num_inpatient += 1

    num_diagnoses = 0
    num_procedures = 0
    diabetes_med = 'No'
    a1c_result = 'None'
    unique_meds = set()
    unique_lab_codes = set()

    for entry in bundle_data.get('entry', []):
        res = entry.get('resource', {})
        res_type = res.get('resourceType')

        if res_type == 'Condition':
            dt = parse_date(res.get('onsetDateTime') or res.get('recordedDate'))
            if dt and lookback_start <= dt <= index_end:
                num_diagnoses += 1

        elif res_type in ['MedicationRequest', 'MedicationAdministration']:
            dt_str = res.get('authoredOn') or res.get('effectiveDateTime')
            if not dt_str and 'effectivePeriod' in res:
                dt_str = res['effectivePeriod'].get('start')

            dt = parse_date(dt_str)
            if dt and lookback_start <= dt <= index_end:
                med_text = res.get('medicationCodeableConcept', {}).get('text', '')
                if not med_text:
                    codings = res.get('medicationCodeableConcept', {}).get('coding', [])
                    if codings:
                        med_text = codings[0].get('display', '')

                med_key = med_text.strip().lower() if med_text else res.get('medicationReference', {}).get('reference', '')
                if med_key:
                    unique_meds.add(med_key)

                if med_text and is_diabetes_medication(med_text):
                    diabetes_med = 'Yes'

        elif res_type == 'Observation':
            dt = parse_date(res.get('effectiveDateTime') or res.get('issued'))
            if dt and index_start <= dt <= index_end:
                coding_list = res.get('code', {}).get('coding', [])
                if coding_list:
                    test_code = coding_list[0].get('code')
                    if test_code:
                        unique_lab_codes.add(str(test_code))

                code_txt = str(res.get('code', {}).get('text', '')).lower()
                if 'hba1c' in code_txt or 'hemoglobin a1c' in code_txt:
                    val = res.get('valueQuantity', {}).get('value')
                    if val is not None:
                        if val > 8:
                            a1c_result = '>8'
                        elif val >= 7:
                            a1c_result = '7'
                        else:
                            a1c_result = 'Norm'

        elif res_type == 'Procedure':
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
        'A1Cresult': a1c_result
    }


def UCI_mapping(features):
    """
    Same algorithm without readmitted
    """
    race_map = {
        'White': 'Caucasian',
        'Black or African American': 'AfricanAmerican',
        'Asian': 'Asian',
        'Other': 'Other',
        'American Indian or Alaska Native': 'Other',
        'Native Hawaiian or Other Pacific Islander': 'Other'
    }
    mapped_race = race_map.get(features.get('race'), 'Other')

    raw_gender = features.get('gender')
    mapped_gender = raw_gender.capitalize() if raw_gender else 'Unknown/Invalid'

    raw_age = features.get('age', 'Unknown')
    mapped_age = '[90-100)' if raw_age == '[100-110)' else raw_age

    raw_a1c = features.get('A1Cresult', 'None')
    mapped_a1c = '>7' if raw_a1c == '7' else raw_a1c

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
        'diabetesMed': features.get('diabetesMed', 'No')
    }


def parse_fhir_bundle_to_df(bundle_data: dict) -> pd.DataFrame:
    extracted_records = []

    if isinstance(bundle_data, list):
        for bundle in bundle_data:
            features = extract_features(bundle)
            if features:
                extracted_records.append(UCI_mapping(features))
    elif bundle_data.get("resourceType") == "Bundle":
        features = extract_features(bundle_data)
        if features:
            extracted_records.append(UCI_mapping(features))

    df = pd.DataFrame(extracted_records)
    return add_readmission_predictions(df)