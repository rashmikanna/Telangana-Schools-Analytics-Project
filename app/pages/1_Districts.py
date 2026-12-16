import streamlit as st
from common import load, footer, INDICATORS, LABELS
from theme import page, district_map, ranked_bar, legend, WARM, COOL, NEUTRAL_BAR, INDIGO

page("District comparison", "జిల్లాల వారీగా పోలిక",
     "Pick an indicator to see how the 33 districts compare, then open a district to compare its mandals.")
f, d, _ = load()
a = f[f.enrolment > 0]; g = a[a.is_government]
state = {"pct_high_risk": 10.0, "pct_single_teacher": 100 * a.is_single_teacher.mean(), "pupil_teacher_ratio": a.enrolment.sum() / a.teachers.sum(),
         "pct_small_schools": 100 * a.is_small_school.mean(), "avg_infrastructure_score": a.infrastructure_score.mean(),
         "pct_girls_without_toilet": 100 * a.girls_without_toilet.mean(), "pct_no_electricity": 100 * (1 - a.has_electricity.mean()),
         "pct_schools_flagged": 100 * (f.n_flags > 0).mean(), "pct_st": 100 * a.enrol_st.sum() / a.enrolment.sum(),
         "pct_sc": 100 * a.enrol_sc.sum() / a.enrolment.sum(), "pct_girls": 100 * a.enrol_girls.sum() / a.enrolment.sum(),
         "pct_students_in_govt": 100 * g.enrolment.sum() / a.enrolment.sum()}
ind = st.selectbox("Indicator", [k for k in INDICATORS if k not in ("students", "schools")], format_func=lambda k: INDICATORS[k][0])
lab, worse, fmt = INDICATORS[ind]
m, b = st.columns([1.1, 1], gap="large")
with m:
    st.plotly_chart(district_map(d[ind], lab, worse is not False, fmt, height=600), width="stretch", config={"displayModeBar": False})
with b:
    ref = state.get(ind)
    st.plotly_chart(ranked_bar(d[ind], lab, worse is not False, reference=ref, fmt=fmt, height=600), width="stretch",
                    config={"displayModeBar": False})
if worse is None:
    legend([("Above state level", WARM[4]), ("At or below", NEUTRAL_BAR)])
    st.caption("This is a context indicator: higher is neither better nor worse.")
else:
    legend([("Worse than state level" if ref is not None else "Value", WARM[4] if worse else COOL[3]), ("Better than state level", NEUTRAL_BAR)])

st.markdown("### All districts")
show = d[[k for k in INDICATORS]].sort_values("pct_high_risk", ascending=False).rename(columns=LABELS)
cfg = {LABELS[k]: st.column_config.ProgressColumn(LABELS[k], min_value=0, max_value=float(d[k].max()), format="%.1f")
       for k in ["pct_high_risk", "pct_single_teacher", "avg_infrastructure_score", "pct_girls_without_toilet"]}
st.dataframe(show, width="stretch", height=430, column_config=cfg)

st.markdown("### Mandals in a district")
dist = st.selectbox("District", sorted(d.index), index=sorted(d.index).index("Kumuram Bheem Asifabad"))
x = f[(f.district == dist) & (f.enrolment > 0)]
mm = x.groupby("mandal").agg(Schools=("enrolment", "size"), Students=("enrolment", "sum"), Teachers=("teachers", "sum"),
                             **{"Single-teacher schools": ("is_single_teacher", "sum"), "Schools ≤20 students": ("is_small_school", "sum"),
                                "Infrastructure score": ("infrastructure_score", "mean"), "Girls, no toilet": ("girls_without_toilet", "sum"),
                                "High-risk govt schools": ("risk_tier", lambda t: (t == "High").sum())})
mm["Pupil-teacher ratio"] = (mm.Students / mm.Teachers).round(1)
mm = mm.sort_values("High-risk govt schools", ascending=False)
st.dataframe(mm, width="stretch", column_config={
    "High-risk govt schools": st.column_config.ProgressColumn(min_value=0, max_value=int(mm["High-risk govt schools"].max() or 1), format="%d"),
    "Single-teacher schools": st.column_config.ProgressColumn(min_value=0, max_value=int(mm["Single-teacher schools"].max() or 1), format="%d"),
    "Infrastructure score": st.column_config.ProgressColumn(min_value=0, max_value=100, format="%.0f")})
footer()
