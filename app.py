from pathlib import Path

import pandas as pd
import streamlit as st

from charts import (
    COLOR_METRIC_DEFAULT,
    COLOR_PRIORITY_HIGH,
    COLOR_PRIORITY_LOW,
    COLOR_PRIORITY_MEDIUM,
    COLOR_PRIORITY_TOTAL,
    age_chart,
    bp_history_chart,
    get_patient_readings,
    latest_summary,
    not_a_diagnosis,
    readings_table,
    tier_chart,
)
from data_parsing import load_tables
from flags import build_worklist

# --------------------------------------------------
# Page configuration
# --------------------------------------------------

st.set_page_config(page_title="Undiagnosed Hypertension Risk Dashboard", layout="wide")


# --------------------------------------------------
# Metric styling
# --------------------------------------------------


def priority_metric(column, label, value, color):
    column.markdown(
        f"""
        <div style="padding: 0.25rem 0;">
            <div style="font-size: 0.875rem; color: var(--text-color);
                        font-weight: bold;">
                {label}
            </div>
            <div style="font-size: 1.8rem; font-weight: 600;
                        color: {color};">
                {value}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def clear_patient_selection():
    st.session_state["flagged_patients_table"] = {"selection": {"cells": []}}


@st.dialog(
    "Patient History",
    width="large",
    position="right",
    on_dismiss=clear_patient_selection,
)
def show_patient_history(patient_id, tables):

    # Get patient information
    patient = tables["patients"][tables["patients"]["patient_id"] == patient_id].iloc[0]

    st.subheader(patient["name"])

    col1, col2, col3 = st.columns(3)

    col1.metric("Age", patient["age"])
    col2.metric("Gender", patient["gender"])
    col3.metric("Status", "Deceased" if patient["deceased"] else "Living")

    # --------------------------------------------------
    # Blood pressure history
    # --------------------------------------------------

    st.divider()
    st.subheader("Blood Pressure History")

    bp_readings = get_patient_readings(tables["bp_readings"], patient_id)

    if not bp_readings.empty:

        st.plotly_chart(bp_history_chart(bp_readings), use_container_width=True)

        st.dataframe(readings_table(bp_readings), hide_index=True, width="stretch")

    else:
        st.info("No blood pressure readings available.")

    # --------------------------------------------------
    # Medications
    # --------------------------------------------------

    st.divider()
    st.subheader("Medications")

    medications = tables["medications"]

    patient_meds = medications[medications["patient_id"] == patient_id]

    if not patient_meds.empty:

        medication_display = patient_meds[["name", "is_bp_med"]].rename(
            columns={"name": "Medication", "is_bp_med": "BP Medication"}
        )

        st.dataframe(medication_display, hide_index=True, width="stretch")

    else:
        st.info("No medication records available.")

    # --------------------------------------------------
    # Conditions
    # --------------------------------------------------

    st.divider()
    st.subheader("Existing Conditions")

    conditions = tables["conditions"]

    patient_conditions = conditions[conditions["patient_id"] == patient_id]

    if not patient_conditions.empty:

        condition_display = patient_conditions[
            ["description", "code", "is_hypertension"]
        ].rename(
            columns={
                "description": "Condition",
                "code": "Clinical Code",
                "is_hypertension": "Hypertension-related",
            }
        )

        st.dataframe(condition_display, hide_index=True, width="stretch")

    else:
        st.info("No condition records available.")


# --------------------------------------------------
# Doctor view
# --------------------------------------------------


def show_doctor_view(worklist, tables):

    st.caption(
        "Included patients are determined to be at risk of undiagnosed hypertension. Inclusion is not a diagnosis, but indicates need for further review."
    )

    # --------------------------------------------------
    # Keep only flagged patients
    # --------------------------------------------------

    flagged = worklist[worklist["flagged"]].copy()

    if flagged.empty:
        st.warning(
            "No flagged patients. Try a different BP threshold or number of high readings."
        )
        return

    # --------------------------------------------------
    # Sidebar filters
    # --------------------------------------------------

    st.sidebar.header("Filters")

    tier_choice = st.sidebar.multiselect(
        "Priority", ["High", "Medium", "Low"], default=[]
    )

    youngest = int(flagged["age"].min())
    oldest = int(flagged["age"].max())

    if youngest == oldest:
        age_choice = (youngest, oldest)
        st.sidebar.caption(f"Age: {youngest}")
    else:
        age_choice = st.sidebar.slider(
            "Age", min_value=youngest, max_value=oldest, value=(youngest, oldest)
        )

    med_choice = st.sidebar.selectbox(
        "BP medication", ["Any", "On a BP medication", "Not on a BP medication"]
    )

    name_search = st.sidebar.text_input("Search by name")

    # --------------------------------------------------
    # Apply filters
    # --------------------------------------------------

    if tier_choice:
        shown = flagged[flagged["priority_tier"].isin(tier_choice)]
    else:
        shown = flagged.copy()

    shown = shown[(shown["age"] >= age_choice[0]) & (shown["age"] <= age_choice[1])]

    if med_choice == "On a BP medication":
        shown = shown[shown["on_bp_med"]]
    elif med_choice == "Not on a BP medication":
        shown = shown[~shown["on_bp_med"]]

    if name_search:
        shown = shown[
            shown["name"].fillna("").str.contains(name_search, case=False, regex=False)
        ]

    # --------------------------------------------------
    # Summary metrics
    # --------------------------------------------------

    high_count = int((flagged["priority_tier"] == "High").sum())

    medium_count = int((flagged["priority_tier"] == "Medium").sum())

    low_count = int((flagged["priority_tier"] == "Low").sum())

    total_count = len(flagged)

    col1, col2, col3, col4, col5 = st.columns(5)

    priority_metric(col1, "High Priority", high_count, COLOR_PRIORITY_HIGH)

    priority_metric(col2, "Medium Priority", medium_count, COLOR_PRIORITY_MEDIUM)

    priority_metric(col3, "Low Priority", low_count, COLOR_PRIORITY_LOW)

    priority_metric(col4, "Total Flagged", total_count, COLOR_PRIORITY_TOTAL)

    priority_metric(col5, "Patients checked", len(worklist), COLOR_METRIC_DEFAULT)

    # --------------------------------------------------
    # Charts (only the patients left after the filters)
    # --------------------------------------------------

    chartcol1, chartcol2 = st.columns(2)

    chartcol2.plotly_chart(age_chart(shown))
    chartcol1.plotly_chart(tier_chart(shown))

    # --------------------------------------------------
    # Flagged patient list
    # --------------------------------------------------

    st.subheader("Flagged patients")

    # How many patients the filters left, next to the sort choice
    listcol1, listcol2 = st.columns(2)

    priority_metric(
        listcol1,
        "Shown with current filters",
        f"{len(shown)}/{len(flagged)}",
        COLOR_METRIC_DEFAULT,
    )

    sort_choice = listcol2.selectbox(
        "Sort patients by",
        [
            "Priority (High → Low)",
            "Priority (Low → High)",
            "Age (Youngest → Oldest)",
            "Age (Oldest → Youngest)",
            "Name (A → Z)",
            "Last reading (Newest first)",
            "High readings (Most first)",
            "Latest BP (High → Low)",
            "Latest BP (Low → High)",
        ],
    )

    if not shown.empty:

        # --------------------------------------------------
        # Prepare and render patient table
        # --------------------------------------------------

        with st.skeleton(height=450):

            # Explicit priority ranking
            priority_order = {"High": 0, "Medium": 1, "Low": 2}

            # Apply selected sorting
            if sort_choice == "Priority (High → Low)":
                shown = shown.assign(
                    _sort_priority=shown["priority_tier"].map(priority_order)
                ).sort_values("_sort_priority", ascending=True, kind="stable")

            elif sort_choice == "Priority (Low → High)":
                shown = shown.assign(
                    _sort_priority=shown["priority_tier"].map(priority_order)
                ).sort_values("_sort_priority", ascending=False, kind="stable")

            elif sort_choice == "Age (Youngest → Oldest)":
                shown = shown.sort_values("age", ascending=True, kind="stable")

            elif sort_choice == "Age (Oldest → Youngest)":
                shown = shown.sort_values("age", ascending=False, kind="stable")

            elif sort_choice == "Name (A → Z)":
                shown = shown.sort_values("name", ascending=True, kind="stable")

            elif sort_choice == "Last reading (Newest first)":
                shown = shown.sort_values(
                    "last_reading_date", ascending=False, kind="stable"
                )

            elif sort_choice == "High readings (Most first)":
                shown = shown.sort_values("high_days", ascending=False, kind="stable")

            elif sort_choice == "Latest BP (High → Low)":
                shown = shown.sort_values(
                    "last_systolic", ascending=False, kind="stable", na_position="last"
                )

            elif sort_choice == "Latest BP (Low → High)":
                shown = shown.sort_values(
                    "last_systolic", ascending=True, kind="stable", na_position="last"
                )

            # --------------------------------------------------
            # Prepare display-friendly BP values
            # --------------------------------------------------

            latest_bp = []

            for sys_val, dia_val in zip(
                shown["last_systolic"], shown["last_diastolic"]
            ):
                if pd.notna(sys_val) and pd.notna(dia_val):
                    latest_bp.append(f"{sys_val:.0f}/{dia_val:.0f}")
                else:
                    latest_bp.append("-")

            # --------------------------------------------------
            # Prepare table with numeric sorting columns
            # --------------------------------------------------

            shown = shown.reset_index(drop=True)

            display_table = pd.DataFrame(
                {
                    "Patient": shown["name"],
                    "Age": shown["age"],
                    "Priority": pd.Categorical(
                        shown["priority_tier"],
                        categories=["High", "Medium", "Low"],
                        ordered=True,
                    ),
                    "Latest BP": latest_bp,
                    "Last reading": shown["last_reading_date"],
                    "High readings": shown["high_days"],
                    "BP medication": shown["bp_meds"].replace("", "None"),
                    "Why flagged": shown["reasons"],
                }
            )

            # Render patient table
            patient_table = st.dataframe(
                display_table,
                hide_index=True,
                width="stretch",
                height=450,
                key="flagged_patients_table",
                on_select="rerun",
                selection_mode="single-cell",
                column_config={
                    "Priority": st.column_config.TextColumn("Priority"),
                    "Latest BP": st.column_config.TextColumn("Latest BP"),
                },
            )

            # Check whether a patient was selected
            selected_cells = patient_table.selection.cells

            if selected_cells:

                selected_row = selected_cells[0][0]

                selected_patient_id = shown.iloc[selected_row]["patient_id"]

                show_patient_history(selected_patient_id, tables)

    else:
        st.info("No patients match the filters.")

    # --------------------------------------------------
    # All patients (including unflagged)
    # --------------------------------------------------

    with st.expander("All patients"):
        st.dataframe(
            worklist[
                [
                    "name",
                    "age",
                    "flagged",
                    "diagnosed",
                    "high_days",
                    "bp_meds",
                    "priority_tier",
                ]
            ],
            hide_index=True,
            width="stretch",
        )


# --------------------------------------------------
# Patient view
#    Only the patient's own readings, no settings or filters
# --------------------------------------------------


def show_patient_view(tables):

    # --------------------------------------------------
    # Patient selector (stands in for the patient logging in)
    # --------------------------------------------------

    patients = tables["patients"]

    patient_choice = st.sidebar.selectbox("Viewing as", list(patients["name"]))

    # finds the patient id for the chosen name
    pid = patients[patients["name"] == patient_choice]["patient_id"].iloc[0]

    preadings = get_patient_readings(tables["bp_readings"], pid)
    summary = latest_summary(preadings)

    if summary is None:
        st.info("No blood pressure readings on file yet.")
        return

    # --------------------------------------------------
    # Latest reading and what this means
    # --------------------------------------------------

    col1, col2 = st.columns(2)

    box1 = col1.container(border=True)
    priority_metric(
        box1, "Latest reading", summary["bp"] + " mmHg", COLOR_METRIC_DEFAULT
    )
    box1.write(f"**{summary['stage']} range**, measured {summary['date']}")

    box2 = col2.container(border=True)
    box2.markdown("#### What this means")
    box2.write(summary["meaning"])
    box2.caption(not_a_diagnosis)

    # --------------------------------------------------
    # Chart and table of your readings
    # --------------------------------------------------

    st.plotly_chart(bp_history_chart(preadings))

    st.subheader("Your readings")
    st.caption("Readings taken on the same day are averaged.")
    st.dataframe(readings_table(preadings), hide_index=True)


# --------------------------------------------------
# Data loading
# --------------------------------------------------


@st.cache_data
def get_tables(folder):
    return load_tables(folder)


# --------------------------------------------------
# Choose a view (Doctor view or Patient view)
# --------------------------------------------------

view_choice = st.sidebar.radio("View", ["Doctor view", "Patient view"])


# --------------------------------------------------
# Data source
# --------------------------------------------------

has_synthea = Path("data/synthea/patients.csv").exists()

start_choice = 0 if has_synthea else 1

data_source = st.sidebar.radio(
    "Data source", ["Synthea data", "Test patients"], index=start_choice
)

st.sidebar.caption(
    "All patients are synthetic (Synthea or our test patients). "
    "No real patient data."
)

if data_source == "Synthea data" and not has_synthea:
    st.warning("No Synthea data yet. Run import_synthea.py first (see README).")
    st.stop()

if data_source == "Synthea data":
    tables = get_tables("data/synthea")
else:
    tables = get_tables("data/test_patients")


# --------------------------------------------------
# Doctor view: settings, then the flagged patient list
# --------------------------------------------------

if view_choice == "Doctor view":

    st.title("Undiagnosed Hypertension Dashboard")

    st.sidebar.header("Settings")

    threshold_choice = st.sidebar.selectbox(
        "BP threshold",
        ["Stage 1", "Stage 2"],
        help="Stage 1 is 130/80 or higher. Stage 2 is 140/90 or higher.",
    )

    days_choice = st.sidebar.slider(
        "High readings needed",
        min_value=1,
        max_value=5,
        value=2,
        help="Number of separate days at or above the BP threshold. Readings on the same day are averaged.",
    )

    years_choice = st.sidebar.slider(
        "Time window (years)",
        min_value=1,
        max_value=5,
        value=2,
        help="Only readings from this many years before the patient's latest reading count.",
    )

    # Shows the settings being used right under the title
    st.markdown(f"""
    Patients are flagged for further review if they meet any of the following criteria
    without an existing hypertension diagnosis:
    - **Elevated BP readings:** {threshold_choice}-range or higher on at least
      {days_choice} separate days within the past {years_choice} year(s).
    - **Severe BP reading:** 180/120 mmHg or higher.
    - **BP medication:** Documented use of blood pressure medication.
    """)

    worklist = build_worklist(tables, threshold_choice, days_choice, years_choice)
    show_doctor_view(worklist, tables)


# --------------------------------------------------
# Patient view: one patient's own readings
# --------------------------------------------------

else:

    st.title("My Blood Pressure Dashboard")

    show_patient_view(tables)
