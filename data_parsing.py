from datetime import date

import pandas as pd

# --------------------------------------------------
# Clinical codes (LOINC, SNOMED, ICD-10)
# --------------------------------------------------

systoliccode = "8480-6"
diastoliccode = "8462-4"
htn_snomed = ["38341003", "59621000"]
htn_icd10 = ("I10", "I11", "I12", "I13", "I15", "I16")

# --------------------------------------------------
# Helper functions
# --------------------------------------------------


def get_age(birthdate):
    born = date.fromisoformat(birthdate)
    today = date.today()
    age = today.year - born.year

    if (today.month, today.day) < (born.month, born.day):
        age -= 1
    return age


def is_hypertension(code):
    return code in htn_snomed or code.startswith(htn_icd10)


def check_bp_med(medname, medlist):
    for i, row in medlist.iterrows():
        if row["ingredient"] in medname.lower():
            return True, row["other_uses"]
    return False, False


# --------------------------------------------------
# Load all tables from a folder
# --------------------------------------------------


def load_tables(folder, medlist=None):
    # BP Medications master list
    if medlist is None:
        medlist = pd.read_csv("data/bp_medications.csv")

    # Patients
    p = pd.read_csv(f"{folder}/patients.csv", dtype=str)
    patients = pd.DataFrame(
        {
            "patient_id": p["ID"],
            "name": p["FIRST"] + " " + p["LAST"],
            "gender": p["GENDER"],
            "age": [get_age(b) for b in p["BIRTHDATE"]],
            "deceased": p["DEATHDATE"].notna(),
        }
    )

    # Observations(BP Readings)
    obs = pd.read_csv(f"{folder}/observations.csv", dtype={"PATIENT": str, "CODE": str})

    # Dates
    obs["date"] = [date.fromisoformat(d[:10]) for d in obs["DATE"]]
    obs = obs.rename(columns={"PATIENT": "patient_id"})
    systolic = obs[obs["CODE"] == systoliccode][["patient_id", "date", "VALUE"]].rename(
        columns={"VALUE": "systolic"}
    )
    diastolic = obs[obs["CODE"] == diastoliccode][
        ["patient_id", "date", "VALUE"]
    ].rename(columns={"VALUE": "diastolic"})
    bpreadings = systolic.merge(diastolic, on=["patient_id", "date"])

    # Conditions
    c = pd.read_csv(f"{folder}/conditions.csv", dtype=str)
    conditions = pd.DataFrame(
        {
            "patient_id": c["PATIENT"],
            "code": c["CODE"],
            "description": (
                c["DESCRIPTION"] if "DESCRIPTION" in c.columns else c["CODE"]
            ),
            "is_hypertension": [is_hypertension(code) for code in c["CODE"]],
        }
    )

    # Patient Medications
    m = pd.read_csv(f"{folder}/medications.csv", dtype=str)
    bpchecks = [check_bp_med(name, medlist) for name in m["DESCRIPTION"]]
    medications = pd.DataFrame(
        {
            "patient_id": m["PATIENT"],
            "name": m["DESCRIPTION"],
            "is_bp_med": [check[0] for check in bpchecks],
            "other_uses": [check[1] for check in bpchecks],
        }
    )

    return {
        "patients": patients,
        "bp_readings": bpreadings,
        "conditions": conditions,
        "medications": medications,
    }
