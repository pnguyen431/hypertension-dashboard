from datetime import date

import pandas as pd

from data_parsing import load_tables
from flags import build_worklist, daily_readings, get_stage, get_tier


# --------------------------------------------------
# Test setup
# --------------------------------------------------

#test BP med list
medlist = pd.DataFrame([
    {"ingredient": "lisinopril", "drug_class": "ACE inhibitor", "other_uses": False},
    {"ingredient": "metoprolol", "drug_class": "Beta blocker", "other_uses": True},
])

#test patients
tables = load_tables("data/test_patients", medlist)
worklist = build_worklist(tables).set_index("patient_id")


# --------------------------------------------------
# Parsing tests
# --------------------------------------------------

def test_load_test_patients():
    assert len(tables["patients"]) == 10
    assert len(tables["bp_readings"]) > 0
    assert tables["bp_readings"]["systolic"].notna().all()


# --------------------------------------------------
# Staging tests
# --------------------------------------------------

def test_get_stage():
    assert get_stage(118, 76) == "Normal"
    assert get_stage(125, 79) == "Elevated"
    assert get_stage(130, 80) == "Stage 1"
    assert get_stage(128, 85) == "Stage 1"
    assert get_stage(140, 70) == "Stage 2"
    assert get_stage(185, 95) == "Severe"


def test_same_day_readings_are_averaged():
    readings = pd.DataFrame({
        "patient_id": ["a", "a"],
        "date": [date(2024, 1, 1), date(2024, 1, 1)],
        "systolic": [150, 130],
        "diastolic": [90, 80],
    })
    daily = daily_readings(readings)
    assert len(daily) == 1
    assert daily.iloc[0]["systolic"] == 140


# --------------------------------------------------
# Flagging tests
# --------------------------------------------------

def test_matches_expected_csv():
    expected = pd.read_csv("data/test_patients/expected.csv")
    for i, row in expected.iterrows():
        shouldflag = row["should_flag"] == "yes"
        assert worklist.loc[row["patient_id"], "flagged"] == shouldflag, row["patient_id"] + ": " + row["why"]


def test_diagnosed_not_flagged():
    assert worklist.loc["tp-06", "diagnosed"] and not worklist.loc["tp-06", "flagged"]
    assert worklist.loc["tp-07", "diagnosed"] and not worklist.loc["tp-07", "flagged"]


# --------------------------------------------------
# Med check tests
# --------------------------------------------------

def test_med_check():
    assert worklist.loc["tp-02", "on_bp_med"] and worklist.loc["tp-02", "strong_bp_med"]
    assert worklist.loc["tp-03", "on_bp_med"] and not worklist.loc["tp-03", "strong_bp_med"]


# --------------------------------------------------
# Priority tests
# --------------------------------------------------

def test_priority():
    assert worklist.index[0] == "tp-01"
    assert worklist.loc["tp-01", "priority_tier"] == "High"
    assert worklist.loc["tp-01", "priority_score"] > worklist.loc["tp-02", "priority_score"]
    assert worklist.loc["tp-04", "priority_score"] > worklist.loc["tp-05", "priority_score"]
    assert worklist.loc["tp-03", "priority_tier"] == "Low"
    assert worklist.loc["tp-05", "priority_tier"] == "Low"


def test_get_tier():
    assert get_tier(60) == "High"
    assert get_tier(30) == "Medium"
    assert get_tier(29) == "Low"
