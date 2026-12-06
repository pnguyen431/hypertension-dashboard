from pathlib import Path

import pandas as pd


# --------------------------------------------------
# Folder paths - culled locally due to size of raw output
# --------------------------------------------------

syntheafolder = Path(r"C:\Users\nguye\Downloads\synthea\output\csv")
outputfolder = Path(r"C:\Users\nguye\Downloads\hypertension-dashboard\data\synthea")

# --------------------------------------------------
# Helper functions
# --------------------------------------------------

def read_synthea_csv(filename):
    df = pd.read_csv(syntheafolder / filename, dtype=str)
    df.columns = [col.upper() for col in df.columns]
    return df

# --------------------------------------------------
# Keep only the columns and rows the dashboard uses
# --------------------------------------------------

patients = read_synthea_csv("patients.csv")
patients = patients[["ID", "BIRTHDATE", "DEATHDATE", "FIRST", "LAST", "GENDER"]]

observations = read_synthea_csv("observations.csv")
observations = observations[observations["CODE"].isin(["8480-6", "8462-4"])]
observations = observations[["DATE", "PATIENT", "CODE", "VALUE"]]

conditions = read_synthea_csv("conditions.csv")
conditions = conditions[["PATIENT", "CODE", "DESCRIPTION"]]

medications = read_synthea_csv("medications.csv")
medications = medications[["PATIENT", "CODE", "DESCRIPTION"]]

# --------------------------------------------------
# Save the smaller files
# --------------------------------------------------

patients.to_csv(outputfolder / "patients.csv", index=False)
observations.to_csv(outputfolder / "observations.csv", index=False)
conditions.to_csv(outputfolder / "conditions.csv", index=False)
medications.to_csv(outputfolder / "medications.csv", index=False)
print(len(patients), "patients,", len(observations), "BP rows,", len(conditions), "conditions,", len(medications), "medications")
