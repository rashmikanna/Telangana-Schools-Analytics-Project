import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))  # lets the page run on its own too
import streamlit as st
from common import load, INDICATORS, LABELS
from theme import num, header, card, legend, district_map, ranked, chart, WARM, COOL, BETTER, BELOW_NEUTRAL

f, d, _ = load()
a = f[f.enrolment > 0]; g = a[a.is_government]
header("District reports", "Compare the 33 districts on any indicator, then open a district to compare its mandals.")
state = {"pct_high_risk": 100 * (g.risk_tier == "High").mean(), "pct_single_teacher": 100 * a.is_single_teacher.mean(), "pupil_teacher_ratio": a.enrolment.sum() / a.teachers.sum(),
         "pct_small_schools": 100 * a.is_small_school.mean(), "avg_infrastructure_score": a.infrastructure_score.mean(),
         "pct_girls_without_toilet": 100 * a.girls_without_toilet.mean(), "pct_no_electricity": 100 * (1 - a.has_electricity.mean()),
         "pct_schools_flagged": 100 * (f.n_flags > 0).mean(), "pct_st": 100 * a.enrol_st.sum() / a.enrolment.sum(),
         "pct_sc": 100 * a.enrol_sc.sum() / a.enrolment.sum(), "pct_girls": 100 * a.enrol_girls.sum() / a.enrolment.sum(),
         "pct_students_in_govt": 100 * g.enrolment.sum() / a.enrolment.sum()}
st.write("")
with card("Compare districts", "Pick a measure to see how every district compares with the Telangana average", "ruler"):
    ind = st.selectbox("Indicator", [k for k in INDICATORS if k not in ("students", "schools")], format_func=lambda k: INDICATORS[k][0])
    lab, worse, fmt = INDICATORS[ind]
    ref = state.get(ind)
    # colour meaning: coral = worse than the state average; green = better. Neutral measures: lavender = above average.
    emph = "#e3736a" if worse is not None else "#8b7cf0"
    m, b = st.columns([1, 1.05], gap="large")
    with m: chart(district_map(d[ind], lab, worse is not False, fmt, height=640))
    other = BELOW_NEUTRAL if worse is None else BETTER
    with b: chart(ranked(d[ind], lab, worse is not False, reference=ref, fmt=fmt, height=640, colour=emph, ref_label="Telangana average", other=other))
    avg = num(ref, fmt) if ref is not None else ""
    if worse is None:
        explain = (f"The vertical line is the <b>Telangana average ({avg})</b>. "
                   f"<i style='background:{emph}'></i><b>Purple</b> bars are above the average, <i style='background:{other}'></i><b>light purple</b> bars below it. "
                   "This measure describes the district; higher is not better or worse.")
    else:
        direction = "higher" if worse else "lower"
        explain = (f"The vertical line is the <b>Telangana average ({avg})</b>. "
                   f"<i style='background:{emph}'></i><b>Coral</b> bars are districts doing <b>worse</b> than the average (a {direction} value), "
                   f"<i style='background:{other}'></i><b>green</b> bars are doing better. On the map, darker means worse.")
    st.markdown(f"<div class='explain'>{explain}</div>", unsafe_allow_html=True)

with card("All districts", "Sorted by share of high-risk government schools", "database"):
    show = d[list(INDICATORS)].sort_values("pct_high_risk", ascending=False).rename(columns=LABELS).rename_axis("District")
    cfg = {LABELS[k]: st.column_config.ProgressColumn(LABELS[k], min_value=0, max_value=float(d[k].max()), format="%.1f")
           for k in ["pct_high_risk", "pct_single_teacher", "avg_infrastructure_score", "pct_girls_without_toilet"]}
    st.dataframe(show, width="stretch", height=420, column_config=cfg)

with card("Mandals in a district", "Mandals with the most high-risk schools first", "school", "teal"):
    dist = st.selectbox("District", sorted(d.index), index=sorted(d.index).index("Kumuram Bheem Asifabad"))
    x = f[(f.district == dist) & (f.enrolment > 0)]
    mm = x.groupby("mandal").agg(Schools=("enrolment", "size"), Students=("enrolment", "sum"), Teachers=("teachers", "sum"),
                                 **{"High-risk govt schools": ("risk_tier", lambda t: (t == "High").sum()),
                                    "Single-teacher schools": ("is_single_teacher", "sum"), "Schools ≤20 students": ("is_small_school", "sum"),
                                    "Infrastructure score": ("infrastructure_score", "mean"), "No girls' washroom": ("girls_without_toilet", "sum")})
    mm["Pupil-teacher ratio"] = (mm.Students / mm.Teachers).round(1)
    mm = mm.sort_values("High-risk govt schools", ascending=False).rename_axis("Mandal")
    st.dataframe(mm, width="stretch", column_config={
        "High-risk govt schools": st.column_config.ProgressColumn(min_value=0, max_value=int(mm["High-risk govt schools"].max() or 1), format="%d"),
        "Single-teacher schools": st.column_config.ProgressColumn(min_value=0, max_value=int(mm["Single-teacher schools"].max() or 1), format="%d"),
        "Infrastructure score": st.column_config.ProgressColumn(min_value=0, max_value=100, format="%.0f")})
