from datetime import date

import pandas as pd
from streamlit.testing.v1 import AppTest

from charts import age_chart, bp_history_chart, get_age_group, get_patient_readings, latest_summary, readings_table, tier_chart
from data_parsing import load_tables
from flags import build_worklist, daily_readings, get_stage, get_tier, summarize_readings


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
flagged = worklist[worklist["flagged"]]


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


# --------------------------------------------------
# Settings tests, sprint 5 target
# --------------------------------------------------

def test_default_settings_match_old_results():
    #passing the defaults on purpose should change nothing
    same = build_worklist(tables, "Stage 1", 2, 2).set_index("patient_id")
    assert list(same.index) == list(worklist.index)
    assert list(same["flagged"]) == list(worklist["flagged"])
    assert list(same["priority_score"]) == list(worklist["priority_score"])


def test_stage2_threshold():
    #tp-05 only has Stage 1 readings and no meds, so it drops off
    stage2 = build_worklist(tables, threshold="Stage 2").set_index("patient_id")
    assert not stage2.loc["tp-05", "flagged"]
    assert stage2.loc["tp-04", "flagged"]
    assert stage2.loc["tp-05", "high_days"] == 0


def test_more_high_days_needed():
    #tp-04 and tp-05 only have 2 high days, tp-01 still flags from its BP med
    three = build_worklist(tables, mindays=3).set_index("patient_id")
    assert not three.loc["tp-04", "flagged"]
    assert not three.loc["tp-05", "flagged"]
    assert three.loc["tp-01", "flagged"]


def test_lookback_years():
    readings = pd.DataFrame({
        "patient_id": ["a", "a"],
        "date": [date(2020, 1, 1), date(2024, 1, 1)],
        "systolic": [150, 150],
        "diastolic": [95, 95],
    })
    #2 years only sees the 2024 day, 5 years sees both
    assert summarize_readings(readings).iloc[0]["high_days"] == 1
    assert not summarize_readings(readings).iloc[0]["high_bp"]
    assert summarize_readings(readings, years=5).iloc[0]["high_days"] == 2
    assert summarize_readings(readings, years=5).iloc[0]["high_bp"]


# --------------------------------------------------
# Chart tests
# --------------------------------------------------

def test_tier_chart():
    #High, Medium, Low bars should add up to everyone flagged
    fig = tier_chart(flagged)
    assert list(fig.data[0].x) == ["High", "Medium", "Low"]
    assert sum(fig.data[0].y) == len(flagged)


def test_age_chart():
    assert get_age_group(18) == "0-18"
    assert get_age_group(19) == "19-30"
    assert get_age_group(50) == "31-50"
    assert get_age_group(65) == "51-65"
    assert get_age_group(66) == "66+"
    fig = age_chart(flagged)
    assert sum(fig.data[0].y) == len(flagged)


def test_bp_history_chart():
    #one line for the top number, one for the bottom number
    fig = bp_history_chart(get_patient_readings(tables["bp_readings"], "tp-04"))
    assert len(fig.data) == 2


# --------------------------------------------------
# Patient summary tests
# --------------------------------------------------

def test_latest_summary():
    summary = latest_summary(get_patient_readings(tables["bp_readings"], "tp-04"))
    assert summary["bp"] == "150/95"
    assert summary["stage"] == "Stage 2"


def test_summary_never_diagnoses():
    #describes the reading only, never says the person has hypertension
    for pid in ["tp-01", "tp-04", "tp-05", "tp-09"]:
        summary = latest_summary(get_patient_readings(tables["bp_readings"], pid))
        text = summary["meaning"].lower()
        assert "you have" not in text
        assert "diagnos" not in text


def test_no_readings():
    assert latest_summary(get_patient_readings(tables["bp_readings"], "tp-10")) is None


def test_readings_table_newest_first():
    table = readings_table(get_patient_readings(tables["bp_readings"], "tp-08"))
    assert table.iloc[0]["Reading (mmHg)"] == "120/75"
    assert table.iloc[1]["Reading (mmHg)"] == "150/95"


# --------------------------------------------------
# App test (runs app.py without a browser)
# --------------------------------------------------

def test_app_runs():
    at = AppTest.from_file("app.py", default_timeout=30).run()
    assert not at.exception


def test_patient_view_has_no_settings():
    #the patient view should only show the patient picker, no settings or filters
    at = AppTest.from_file("app.py", default_timeout=30).run()
    at.sidebar.radio[0].set_value("Patient view").run()
    assert not at.exception
    assert len(at.sidebar.slider) == 0
    assert len(at.sidebar.multiselect) == 0
