import pandas as pd
import plotly.graph_objects as go

from flags import daily_readings

# --------------------------------------------------
# Global color configuration
#    Moved here from app.py so both doctor & patient views can use them
# --------------------------------------------------

COLOR_PRIORITY_HIGH = "#D32F2F"
COLOR_PRIORITY_MEDIUM = "#F57C00"
COLOR_PRIORITY_LOW = "#D4A000"

COLOR_PRIORITY_TOTAL = "var(--text-color)"
COLOR_METRIC_DEFAULT = "var(--text-color)"

# Plotly can't read css variables, so the charts need a plain color
COLOR_BAR_DEFAULT = "#1F77B4"


# --------------------------------------------------
# Flagged patients by priority tier
# --------------------------------------------------


def tier_chart(flagged):
    tiers = ["High", "Medium", "Low"]

    # counts how many flagged patients are in each tier
    counts = []
    for tier in tiers:
        counts.append(len(flagged[flagged["priority_tier"] == tier]))

    fig = go.Figure(
        go.Bar(
            x=tiers,
            y=counts,
            text=counts,
            marker_color=[
                COLOR_PRIORITY_HIGH,
                COLOR_PRIORITY_MEDIUM,
                COLOR_PRIORITY_LOW,
            ],
        )
    )
    fig.update_layout(
        title="Flagged by priority (current filters)",
        xaxis_title="Priority",
        yaxis_title="Patients",
    )
    return fig


# --------------------------------------------------
# Flagged patients by age group
#    Same age groups as the Sprint 2 mockup
# --------------------------------------------------


def get_age_group(age):
    if age >= 66:
        return "66+"
    if age >= 51:
        return "51-65"
    if age >= 31:
        return "31-50"
    if age >= 19:
        return "19-30"
    return "0-18"


def age_chart(flagged):
    groups = ["0-18", "19-30", "31-50", "51-65", "66+"]

    # puts every flagged patient in an age group, then counts each group
    patientgroups = [get_age_group(age) for age in flagged["age"]]
    counts = []
    for group in groups:
        counts.append(patientgroups.count(group))

    fig = go.Figure(
        go.Bar(x=groups, y=counts, text=counts, marker_color=COLOR_BAR_DEFAULT)
    )
    fig.update_layout(
        title="Flagged by age group (current filters)",
        xaxis_title="Age group",
        yaxis_title="Patients",
    )
    return fig


# --------------------------------------------------
# One patient's blood pressure over time
#    preadings is that patient's daily readings
# --------------------------------------------------


def bp_history_chart(preadings):
    fig = go.Figure()

    # top number line
    fig.add_trace(
        go.Scatter(
            x=preadings["date"],
            y=preadings["systolic"],
            mode="lines+markers",
            name="Systolic (top number)",
            line_color=COLOR_PRIORITY_HIGH,
        )
    )

    # bottom number line
    fig.add_trace(
        go.Scatter(
            x=preadings["date"],
            y=preadings["diastolic"],
            mode="lines+markers",
            name="Diastolic (bottom number)",
            line_color=COLOR_BAR_DEFAULT,
        )
    )

    # Dashed lines where Stage 1 starts (130 top, 80 bottom)
    # Stage 1 reference thresholds
    fig.add_hline(
        y=130,
        line_dash="dash",
        line_color=COLOR_PRIORITY_HIGH,
        annotation_text="Systolic threshold (130 mmHg)",
        annotation_position="top left",
        annotation_font_color=COLOR_PRIORITY_HIGH,
    )

    fig.add_hline(
        y=80,
        line_dash="dash",
        line_color=COLOR_BAR_DEFAULT,
        annotation_text="Diastolic threshold (80 mmHg)",
        annotation_position="bottom left",
        annotation_font_color=COLOR_BAR_DEFAULT,
    )

    fig.update_layout(
        title="Patient blood pressure over time",
        xaxis_title="Date",
        yaxis_title="Blood pressure (mmHg)",
    )
    return fig


# --------------------------------------------------
# Patient summary (used by the patient tab)
#    Plain-language meaning of each reading range
#    These describe the reading, but they *never* say the person has a condition
# --------------------------------------------------

stage_meanings = {
    "Normal": "This reading is in the normal range (below 120/80).",
    "Elevated": "The top number is a little above the normal range (120 to 129).",
    "Stage 1": "This reading is above the normal range (130/80 or higher).",
    "Stage 2": "This reading is well above the normal range (140/90 or higher).",
    "Severe": "This reading is very high (180/120 or higher). If you also have chest pain, "
    "shortness of breath, vision changes, or trouble speaking, call 911.",
}

# Shown under every summary
not_a_diagnosis = (
    "One reading on its own doesn't tell you whether you have high blood pressure. "
    "Readings can change with stress, activity, or caffeine. "
    "Your care team can explain what your readings mean for you."
)


# --------------------------------------------------
# One patient's readings
# --------------------------------------------------


def get_patient_readings(bpreadings, pid):
    # same-day readings are averaged, same as the flagging
    preadings = bpreadings[bpreadings["patient_id"] == pid]
    daily = daily_readings(preadings)
    return daily.sort_values("date")


# --------------------------------------------------
# Latest reading and what it means
# --------------------------------------------------


def latest_summary(preadings):
    if len(preadings) == 0:
        return None

    # Last row is the most recent reading since it's sorted by date
    lastday = preadings.iloc[-1]

    return {
        "date": lastday["date"],
        "bp": f"{lastday['systolic']:.0f}/{lastday['diastolic']:.0f}",
        "stage": lastday["stage"],
        "meaning": stage_meanings[lastday["stage"]],
    }


# --------------------------------------------------
# Readings table, newest first
# --------------------------------------------------


def readings_table(preadings):
    newest = preadings.sort_values("date", ascending=False)

    bptext = []
    for sys_val, dia_val in zip(newest["systolic"], newest["diastolic"]):
        bptext.append(f"{sys_val:.0f}/{dia_val:.0f}")

    return pd.DataFrame(
        {
            "Date": newest["date"],
            "Reading (mmHg)": bptext,
            "Stage": newest["stage"],
        }
    )
