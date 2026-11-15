from pathlib import Path

import pandas as pd
import streamlit as st

from data_parsing import load_tables
from flags import build_worklist


# --------------------------------------------------
# Global color configuration
# --------------------------------------------------

COLOR_TEXT_SECONDARY = "#666666"

COLOR_PRIORITY_HIGH = "#D32F2F"
COLOR_PRIORITY_MEDIUM = "#F57C00"
COLOR_PRIORITY_LOW = "#D4A000"

COLOR_PRIORITY_TOTAL = "var(--text-color)"
COLOR_METRIC_DEFAULT = "var(--text-color)"


# --------------------------------------------------
# Page configuration
# --------------------------------------------------

st.set_page_config(
    page_title="Undiagnosed Hypertension Risk Dashboard",
    layout="wide"
)

st.title("Undiagnosed Hypertension Risk Dashboard")
st.caption(
    "Patients determined to be at risk of undiagnosed hypertension. Inclusion is not a diagnoses, but indicates need for further review"
)


# --------------------------------------------------
# Data loading
# --------------------------------------------------

@st.cache_data
def get_worklist(folder):
    return build_worklist(load_tables(folder))


has_synthea = Path("data/synthea/patients.csv").exists()

start_choice = 0 if has_synthea else 1

data_source = st.sidebar.radio(
    "Data source",
    ["Synthea data", "Test patients"],
    index=start_choice
)

st.sidebar.caption(
    "All patients are synthetic (Synthea or our test patients). "
    "No real patient data."
)

if data_source == "Synthea data" and not has_synthea:
    st.warning("No Synthea data yet. Run import_synthea.py first (see README).")
    st.stop()


# --------------------------------------------------
# Load selected dataset
# --------------------------------------------------

if data_source == "Synthea data":
    worklist = get_worklist("data/synthea")
else:
    worklist = get_worklist("data/test_patients")


# --------------------------------------------------
# Keep only flagged patients
# --------------------------------------------------

flagged = worklist[worklist["flagged"]].copy()

if flagged.empty:
    st.warning("No flagged patients.")
    st.stop()


# --------------------------------------------------
# Sidebar filters
# --------------------------------------------------

st.sidebar.header("Filters")

tier_choice = st.sidebar.multiselect(
    "Priority",
    ["High", "Medium", "Low"],
    default=[]
)

youngest = int(flagged["age"].min())
oldest = int(flagged["age"].max())

if youngest == oldest:
    age_choice = (youngest, oldest)
    st.sidebar.caption(f"Age: {youngest}")
else:
    age_choice = st.sidebar.slider(
        "Age",
        min_value=youngest,
        max_value=oldest,
        value=(youngest, oldest)
    )

med_choice = st.sidebar.selectbox(
    "BP medication",
    ["Any", "On a BP medication", "Not on a BP medication"]
)

name_search = st.sidebar.text_input("Search by name")


# --------------------------------------------------
# Apply filters
# --------------------------------------------------

if tier_choice:
    shown = flagged[
        flagged["priority_tier"].isin(tier_choice)
    ]
else:
    shown = flagged.copy()

shown = shown[
    (shown["age"] >= age_choice[0]) &
    (shown["age"] <= age_choice[1])
]

if med_choice == "On a BP medication":
    shown = shown[shown["on_bp_med"]]
elif med_choice == "Not on a BP medication":
    shown = shown[~shown["on_bp_med"]]

if name_search:
    shown = shown[
        shown["name"].fillna("").str.contains(
            name_search,
            case=False,
            regex=False
        )
    ]


# --------------------------------------------------
# Summary metrics
# --------------------------------------------------

high_count = int(
    (flagged["priority_tier"] == "High").sum()
)

medium_count = int(
    (flagged["priority_tier"] == "Medium").sum()
)

low_count = int(
    (flagged["priority_tier"] == "Low").sum()
)

total_count = len(flagged)

col1, col2, col3, col4 = st.columns(4)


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
        unsafe_allow_html=True
    )


priority_metric(
    col1, "High Priority", high_count, COLOR_PRIORITY_HIGH
)

priority_metric(
    col2, "Medium Priority", medium_count, COLOR_PRIORITY_MEDIUM
)

priority_metric(
    col3, "Low Priority", low_count, COLOR_PRIORITY_LOW
)

priority_metric(
    col4, "Total Flagged", total_count, COLOR_PRIORITY_TOTAL
)


# Additional spacing between metric rows
st.write("")
st.write("")

col5, col6 = st.columns(2)

priority_metric(
    col5, "Patients checked", len(worklist), COLOR_METRIC_DEFAULT
)

priority_metric(
    col6,
    "Shown with current filters",
    f"{len(shown)}/{len(flagged)}",
    COLOR_METRIC_DEFAULT
)


# --------------------------------------------------
# Flagged patient list
# --------------------------------------------------

st.subheader("Flagged patients")

sort_choice = st.selectbox(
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
        "Latest BP (Low → High)"
    ]
)


if not shown.empty:

    # --------------------------------------------------
    # Prepare and render patient table
    # --------------------------------------------------

    with st.skeleton(height=450):

        # Explicit priority ranking
        priority_order = {
            "High": 0,
            "Medium": 1,
            "Low": 2
        }

        # Apply selected sorting
        if sort_choice == "Priority (High → Low)":
            shown = shown.assign(
                _sort_priority=shown["priority_tier"].map(priority_order)
            ).sort_values(
                "_sort_priority",
                ascending=True,
                kind="stable"
            )

        elif sort_choice == "Priority (Low → High)":
            shown = shown.assign(
                _sort_priority=shown["priority_tier"].map(priority_order)
            ).sort_values(
                "_sort_priority",
                ascending=False,
                kind="stable"
            )

        elif sort_choice == "Age (Youngest → Oldest)":
            shown = shown.sort_values(
                "age",
                ascending=True,
                kind="stable"
            )

        elif sort_choice == "Age (Oldest → Youngest)":
            shown = shown.sort_values(
                "age",
                ascending=False,
                kind="stable"
            )

        elif sort_choice == "Name (A → Z)":
            shown = shown.sort_values(
                "name",
                ascending=True,
                kind="stable"
            )

        elif sort_choice == "Last reading (Newest first)":
            shown = shown.sort_values(
                "last_reading_date",
                ascending=False,
                kind="stable"
            )

        elif sort_choice == "High readings (Most first)":
            shown = shown.sort_values(
                "high_days",
                ascending=False,
                kind="stable"
            )
        elif sort_choice == "Latest BP (High → Low)":
            shown = shown.sort_values(
                "last_systolic",
                ascending=False,
                kind="stable",
                na_position="last"
            )

        elif sort_choice == "Latest BP (Low → High)":
            shown = shown.sort_values(
                "last_systolic",
                ascending=True,
                kind="stable",
                na_position="last"
            )


        # --------------------------------------------------
        # Prepare display-friendly BP values
        # --------------------------------------------------

        latest_bp = []

        for sys_val, dia_val in zip(
            shown["last_systolic"],
            shown["last_diastolic"]
        ):
            if pd.notna(sys_val) and pd.notna(dia_val):
                latest_bp.append(f"{sys_val:.0f}/{dia_val:.0f}")
            else:
                latest_bp.append("-")


        # --------------------------------------------------
        # Prepare table with numeric sorting columns
        # --------------------------------------------------

        display_table = pd.DataFrame({
            "Patient": shown["name"],
            "Age": shown["age"],
            "Priority": pd.Categorical(
                shown["priority_tier"],
                categories=["High", "Medium", "Low"],
                ordered=True
            ),
            "Latest BP": latest_bp,
            "Last reading": shown["last_reading_date"],
            "High readings": shown["high_days"],
            "BP medication": shown["bp_meds"].replace("", "None"),
            "Why flagged": shown["reasons"],
        })


        # Render patient table
        st.dataframe(
            display_table,
            hide_index=True,
            width="stretch",
            height=450,
            key="flagged_patients_table",
            column_config={
                "Priority": st.column_config.TextColumn(
                    "Priority"
                ),
                "Latest BP": st.column_config.TextColumn(
                    "Latest BP"
                ),
            }
        )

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
                "priority_tier"
            ]
        ],
        hide_index=True,
        width="stretch"
    )







