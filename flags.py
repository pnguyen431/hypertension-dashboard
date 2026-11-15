from datetime import timedelta

import pandas as pd


# --------------------------------------------------
# Flagging thresholds
# --------------------------------------------------

# How many high days it takes to flag someone
min_high_days = 2

# Only readings from the last 2 years before a patient's latest reading count
prev_2_years = 730


# --------------------------------------------------
# Blood pressure staging
# --------------------------------------------------

def get_stage(systolic, diastolic):
    if systolic >= 180 or diastolic >= 120:
        return "Severe"
    if systolic >= 140 or diastolic >= 90:
        return "Stage 2"
    if systolic >= 130 or diastolic >= 80:
        return "Stage 1"
    if systolic >= 120:
        return "Elevated"
    return "Normal"


def daily_readings(bpreadings):
    #averages readings that are on the same day
    daily = bpreadings.groupby(["patient_id", "date"], as_index=False)[["systolic", "diastolic"]].mean()
    daily["stage"] = [get_stage(s, d) for s, d in zip(daily["systolic"], daily["diastolic"])]
    return daily


# --------------------------------------------------
# Per-patient reading summary
# --------------------------------------------------

def summarize_readings(bpreadings):
    daily = daily_readings(bpreadings)

    summaryrows = []

    # Goes through one patient at a time, pdays is just that patient's days
    for pid, pdays in daily.groupby("patient_id"):
        pdays = pdays.sort_values("date")

        # Only keeps the last 2 years before the patient's most recent reading
        cutoff = pdays["date"].max() - timedelta(days=prev_2_years)
        pdays = pdays[pdays["date"] >= cutoff]
        stages = list(pdays["stage"])

        # Last row is the most recent reading since it's sorted by date
        lastday = pdays.iloc[-1]

        # Counts the days at each level
        highdays = len([s for s in stages if s in ["Stage 1", "Stage 2", "Severe"]])
        stage2days = len([s for s in stages if s in ["Stage 2", "Severe"]])
        severedays = stages.count("Severe")

        summaryrows.append({
            "patient_id": pid,
            "high_days": highdays,
            "stage2_days": stage2days,
            "severe_days": severedays,
            # Enough high days, or even 1 severe day since that needs a follow up right away
            "high_bp": highdays >= min_high_days or severedays >= 1,
            "last_reading_date": lastday["date"],
            "last_systolic": lastday["systolic"],
            "last_diastolic": lastday["diastolic"],
        })
    return pd.DataFrame(summaryrows)


# --------------------------------------------------
# Blood pressure medication check (Week 3, Nov 8 - Nov 10)
# --------------------------------------------------

def summarize_meds(medications):
    bpmeds = medications[medications["is_bp_med"]]

    medsummary = []
    for pid, pmeds in bpmeds.groupby("patient_id"):
        medsummary.append({
            "patient_id": pid,
            "on_bp_med": True,
            "strong_bp_med": not all(pmeds["other_uses"]),
            "bp_meds": ", ".join(sorted(set(pmeds["name"]))),
        })
    return pd.DataFrame(medsummary)


# --------------------------------------------------
# Patient priority scoring
#    Low = 0-29, Medium = 30-59, High = 60+
#
#    Readings:
#    2+ days at Stage 2 or higher: +40 pts
#    otherwise 2+ days at Stage 1 or higher: +20 pts
#
#    Bonus pts:
#    Any Severe day (180/120+): +60 pts
#    Extra days past 2: +5 pts, up to 15
#    On a BP medication: +30 pts if primarily for BP, +10 pts if mainly for something else
#    Age: 45+: +5 pts, 65+: +10 pts
# --------------------------------------------------

def get_score(row):
    score = 0

    if row["stage2_days"] >= min_high_days:
        score += 40
    elif row["high_days"] >= min_high_days:
        score += 20

    if row["severe_days"] >= 1:
        score += 60

    extradays = row["high_days"] - min_high_days
    if extradays > 0:
        score += min(extradays * 5, 15)

    if row["on_bp_med"]:
        if row["strong_bp_med"]:
            score += 30
        else:
            score += 10

    if row["age"] >= 65:
        score += 10
    elif row["age"] >= 45:
        score += 5
    return score


def get_tier(score):
    if score >= 60:
        return "High"
    if score >= 30:
        return "Medium"
    return "Low"


# --------------------------------------------------
# Flag reasons and worklist
# --------------------------------------------------

def get_reasons(row):
    reasons = []
    if row["severe_days"] >= 1:
        reasons.append(f"{row['severe_days']} severe reading day(s) (180/120 or higher)")
    if row["stage2_days"] >= min_high_days:
        reasons.append(f"{row['stage2_days']} days at Stage 2 or higher")
    elif row["high_days"] >= min_high_days:
        reasons.append(f"{row['high_days']} days at Stage 1 or higher")
    if row["on_bp_med"]:
        if row["strong_bp_med"]:
            reasons.append(f"On BP medication: {row['bp_meds']}")
        else:
            reasons.append(f"On BP medication (also used for other conditions): {row['bp_meds']}")
    return "; ".join(reasons)


def build_worklist(tables):
    worklist = tables["patients"].copy()
    worklist = worklist.merge(summarize_readings(tables["bp_readings"]), on="patient_id", how="left")
    worklist = worklist.merge(summarize_meds(tables["medications"]), on="patient_id", how="left")

    for col in ["high_days", "stage2_days", "severe_days"]:
        worklist[col] = worklist[col].fillna(0).astype(int)
    for col in ["high_bp", "on_bp_med", "strong_bp_med"]:
        worklist[col] = worklist[col].fillna(False).astype(bool)
    worklist["bp_meds"] = worklist["bp_meds"].fillna("")

    conditions = tables["conditions"]
    diagnosedids = set(conditions[conditions["is_hypertension"]]["patient_id"])
    worklist["diagnosed"] = worklist["patient_id"].isin(diagnosedids)

    worklist["flagged"] = ~worklist["deceased"] & ~worklist["diagnosed"] & (worklist["high_bp"] | worklist["on_bp_med"])

    scores, tiers, reasons = [], [], []
    for i, row in worklist.iterrows():
        if row["flagged"]:
            scores.append(get_score(row))
            tiers.append(get_tier(get_score(row)))
            reasons.append(get_reasons(row))
        else:
            scores.append(0)
            tiers.append(None)
            reasons.append("")
    worklist["priority_score"] = scores
    worklist["priority_tier"] = tiers
    worklist["reasons"] = reasons

    worklist = worklist.sort_values(["flagged", "priority_score", "name"], ascending=[False, False, True])
    return worklist.reset_index(drop=True)
