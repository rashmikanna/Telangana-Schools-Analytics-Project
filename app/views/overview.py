import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))  # lets the page run on its own too
import pandas as pd
import streamlit as st
from common import load, selected_year, is_simulated, BASE_YEAR, INDICATORS, DRIVER_LABELS
from src.models.risk import risk_index, DEFAULT_WEIGHTS
from theme import (inr, compact, header, kpis, card, findings, legend, district_map, ranked, donut, hbar, chart,
                   DRIVER_COLORS, NEUTRAL_BAR, GOOD, CRITICAL, WARM, MID)

year = selected_year()
f, d, flags = load(year)
a = f[f.enrolment > 0]; g = a[a.is_government]; high = g[g.risk_tier == "High"]

@st.cache_data
def equal_weight_district_score(year):
    f, _, _ = load(year); g = f[f.risk_tier.notna()]
    ref = None if not is_simulated(year) else (lambda b: b[b.risk_tier.notna()])(load(BASE_YEAR)[0])
    r = risk_index(g, {k: 1.0 for k in DEFAULT_WEIGHTS}, ref=ref)
    return r.risk_score.groupby(g.district).mean().round(1)
district_score = equal_weight_district_score(year)
state_high = 100 * (g.risk_tier == "High").mean()
header("Statewide overview", "",
       pill=f"{inr(len(high))} high-risk schools", pill_tone="red", pill_icon="alert")

kpis([dict(label="Schools", value=f"{inr(len(f))}", icon="school", tone="brand", sub=f"{inr(len(g))} government schools with students"),
      dict(label="Students", value=compact(a.enrolment.sum()), icon="users", tone="blue",
           sub=f"{compact(a.enrol_boys.sum())} boys · {compact(a.enrol_girls.sum())} girls"),
      dict(label="Teachers", value=f"{inr(a.teachers.sum())}", icon="teacher", tone="teal", sub=f"{a.enrolment.sum()/a.teachers.sum():.0f} students per teacher"),
      dict(label="High-risk government schools", value=f"{inr(len(high))}", icon="alert", tone="red", sub=f"{inr(high.enrolment.sum())} students"),
      dict(label="Single-teacher government schools", value=f"{inr(g.is_single_teacher.sum())}", icon="user-x", tone="amber",
           sub=f"{100*g.is_single_teacher.mean():.0f}% of government schools"),
      dict(label="Teachers needed (RTE norms)", value=f"{inr(int(g.teacher_shortfall.sum()))}", icon="trend", tone="red",
           sub=f"across {inr((g.teacher_shortfall > 0).sum())} short-staffed schools")])
st.write("")

l, r = st.columns([1.15, 1], gap="medium")
with l:
    with card("Overall risk by district", "Average School Risk Index of government schools, all 8 factors counting equally. Darker = higher risk.", "ruler"):
        chart(district_map(district_score, "Average School Risk Index (0-100)", True, ".1f", height=540))
        st.markdown("<span class='muted'>Want a different indicator? Open <b>District reports</b> to colour the map by any measure.</span>",
                    unsafe_allow_html=True)
with r:
    with card("Where high-risk schools are", "% of each district's government schools that are high risk "
              "(School Risk Index in the worst 10% of 2017-18 schools). The line is the Telangana average.", "alert", "red"):
        chart(ranked(d.pct_high_risk, "% of government schools", True, reference=round(state_high, 1), top=14, height=560, suffix="%",
                     colour="#e3736a", ref_label="Average"))

l, r = st.columns([1, 1], gap="medium")
with l:
    with card("What drives risk", "How much each factor adds, on average, to the School Risk Index of a high-risk school", "trend", "amber"):
        contrib = (100 * high[[c for c in high.columns if c.startswith("contrib_")]].mean()).sort_values(ascending=False)
        keys = [c.removeprefix("contrib_") for c in contrib.index]
        chart(hbar(pd.Series(contrib.values, index=[DRIVER_LABELS[k] for k in keys]), "Points", [DRIVER_COLORS[k] for k in keys], ".1f", height=330,
                   suffix=" pts"))
        st.markdown(f"<span class='muted'>A high-risk school scores {high.risk_score.mean():.0f} out of 100 on average. "
                    "Staffing factors add the most.</span>", unsafe_allow_html=True)
with r:
    with card("Basic facilities in government schools", "Share of schools that have each item on the RTE list", "school", "teal"):
        names = {"has_drinking_water": "Drinking water", "girls_toilet_ok": "Girls' washroom", "has_library": "Library",
                 "boys_toilet_ok": "Boys' washroom", "has_electricity": "Electricity", "has_playground": "Playground",
                 "has_ramp": "Ramp", "has_pucca_wall": "Pucca boundary wall"}
        cov = (100 * g[list(names)].mean()).rename(names).sort_values(ascending=False)
        chart(hbar(cov, "% of government schools", [GOOD if v >= 90 else (CRITICAL if v < 60 else MID) for v in cov],
                             ".0f", height=300, suffix="%"))
        legend([("90% or more", GOOD), ("60–90%", MID), ("Below 60%", CRITICAL)])

