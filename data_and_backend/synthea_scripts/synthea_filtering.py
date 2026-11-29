import os
import json
from datetime import datetime, timedelta

# Directory for raw Synthea data
INPUT_DIR = '/Users/langxu/Documents/George_tech/CS6440/Final_Project/synthea/output/fhir'
# Directory for saved the filtered data
OUTPUT_DIR = '/Users/langxu/Documents/George_tech/CS6440/Final_Project/CS6440_2026Fall_FinalProject/Data/diabetes_cohort'


def parse_date(date_str):
    """
    Helper function to convert FHIR date strings to datetime objects.
    """
    if not date_str:
        return None
    try:
        return datetime.strptime(date_str[:10], "%Y-%m-%d")
    except ValueError:
        return None

def get_resource_date(resource):
    """
    Extract the relevant date from FHIR resource types.
    """
    date_str = None
    if 'period' in resource:
        date_str = resource['period'].get('start') or resource['period'].get('end')
    elif 'onsetDateTime' in resource:
        date_str = resource['onsetDateTime']
    elif 'effectiveDateTime' in resource:
        date_str = resource['effectiveDateTime']
    elif 'issued' in resource:
        date_str = resource['issued']
    elif 'authoredOn' in resource:
        date_str = resource['authoredOn']
    elif 'created' in resource:
        date_str = resource['created']
    elif 'recordedDate' in resource:
        date_str = resource['recordedDate']
    elif 'performedPeriod' in resource:
        date_str = resource['performedPeriod'].get('start') or resource['performedPeriod'].get('end')
    return parse_date(date_str)

def get_diabetes_onset_date(data):
    """
    Find the earliest diagnosis date for diabetes in the patient's record.
    Returns None if the patient does not have diabetes.
    """
    earliest_date = None
    for entry in data.get('entry', []):
        resource = entry.get('resource', {})
        if resource.get('resourceType') == 'Condition':
            for coding in resource.get('code', {}).get('coding', []):
                code_val = str(coding.get('code'))
                # 44054006: Type 2 Diabetes,
                # 73211009: general diabetes,
                # 250.*: ICD-9 diabetes
                if code_val in ['44054006', '73211009'] or code_val.startswith('250.'):
                    date_str = resource.get('onsetDateTime') or resource.get('recordedDate')
                    dt = parse_date(date_str)
                    if dt:
                        if earliest_date is None or dt < earliest_date:
                            earliest_date = dt
    return earliest_date


def get_index_encounter_window(data, diabetes_onset_date):
    """
    Find the first inpatient admission after the diabetes diagnosis.
    Return the inpatient admission window index.
    """
    if not diabetes_onset_date:
        return None, None

    first_imp_start = None
    first_imp_end = None

    for entry in data.get('entry', []):
        resource = entry.get('resource', {})
        # Check for Inpatient visit (IMP)
        if resource.get('resourceType') == 'Encounter' and resource.get('class', {}).get('code') == 'IMP':
            period = resource.get('period', {})
            start_dt = parse_date(period.get('start'))
            end_dt = parse_date(period.get('end'))

            if start_dt and start_dt >= diabetes_onset_date:
                if first_imp_start is None or start_dt < first_imp_start:
                    first_imp_start = start_dt
                    first_imp_end = end_dt

    return first_imp_start, first_imp_end


def process_file(filepath, dest_path):
    """
    Read the JSON file, apply clinical logic (diabetes + inpatient) and time filters.
    Saves the truncated file.
    """
    with open(filepath, 'r') as f:
        data = json.load(f)

    # Check if patient has diabetes
    diabetes_date = get_diabetes_onset_date(data)
    if not diabetes_date:
        return False

    # Check if the diabetic patient has a subsequent inpatient admission
    t_admission, t_discharge = get_index_encounter_window(data, diabetes_date)
    if not t_admission:
        return False
    # Assume the discharge date is the same as admission date if discharge date is missing
    if not t_discharge:
        t_discharge = t_admission

    # Define the observation window: 1 year prior to admission, 30 days post discharge
    window_start = t_admission - timedelta(days=365)
    window_end = t_discharge + timedelta(days=30)

    # Filter resources based on the time window
    new_entries = []
    target_resources = ['Encounter', 'Condition', 'MedicationRequest', 'Observation', 'Procedure', 'MedicationAdministration']

    # Add a new variable as a switch to check whether we have kept the diabetes record
    kept_diabetes_onset = False

    for entry in data.get('entry', []):
        resource = entry.get('resource', {})
        res_type = resource.get('resourceType')

        # Keep demographic data
        if res_type == 'Patient':
            new_entries.append(entry)
            continue

        # Keep the first diabetes record
        if res_type == 'Condition' and not kept_diabetes_onset:
            is_diabetes = False
            for coding in resource.get('code', {}).get('coding', []):
                code_val = str(coding.get('code'))
                if code_val in ['44054006', '73211009'] or code_val.startswith('250.'):
                    is_diabetes = True
                    break

            if is_diabetes:
                dt = parse_date(resource.get('onsetDateTime') or resource.get('recordedDate'))
                if dt == diabetes_date:
                    new_entries.append(entry)
                    kept_diabetes_onset = True
                    continue

        # Shrink the size of the date by keep relative date info or info without a date
        if res_type in target_resources:
            res_date = get_resource_date(resource)
            if res_date is None or (window_start <= res_date <= window_end):
                new_entries.append(entry)

    data['entry'] = new_entries

    # Save the filtered data
    with open(dest_path, 'w') as f:
        json.dump(data, f, separators=(',', ':'))

    return True

def get_clean_filename(filename):
    """
    Reduce the file name to the name sections only.
    """
    if not filename.endswith('.json'):
        return filename
    parts = filename.split('_')
    if len(parts) >= 2 and '-' in parts[-1]:
        return "_".join(parts[:-1]) + ".json"
    return filename


def main():
    # 95 : 5 split the population patient and front-end test patient
    test_dir = os.path.join(OUTPUT_DIR, 'Test_patient')

    for folder in [OUTPUT_DIR, test_dir]:
        os.makedirs(folder, exist_ok=True)
        for f in os.listdir(folder):
            file_path = os.path.join(folder, f)
            if os.path.isfile(file_path) and f.endswith('.json'):
                os.remove(file_path)

    processed_count = 0
    train_count = 95
    target_count = 100

    for filename in os.listdir(INPUT_DIR):
        if not filename.endswith('.json'):
            continue

        clean_filename = get_clean_filename(filename)
        src_path = os.path.join(INPUT_DIR, filename)

        if processed_count < train_count:
            dest_dir = OUTPUT_DIR
        else:
            dest_dir = test_dir

        dest_path = os.path.join(dest_dir, clean_filename)

        if process_file(src_path, dest_path):
            processed_count += 1
            if processed_count >= target_count:
                break


if __name__ == "__main__":
    main()