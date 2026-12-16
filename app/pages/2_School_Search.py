import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from common import load, footer, DRIVER_LABELS, FLAG_LABELS, ANOMALY_LABELS
from theme import page, tiles, tier_badge, DRIVER_COLORS, INDIGO, WARM, COOL, GOOD, INK_SOFT

page("School search", "పాఠశాల శోధన", "Find any school by name or 11-digit UDISE code, then select it to see its full profile.")
f, _, flags = load()
c = st.columns([2, 1, 1])
q = c[0].text_input("School name or UDISE code", placeholder="e.g. ZPHS Pasnur or 36300100702")
dist = c[1].selectbox("District", ["All"] + sorted(f.district.unique()))
man = c[2].selectbox("Mandal", ["All"] + (sorted(f[f.district == dist].mandal.unique()) if dist != "All" else []))
x = f
if dist != "All": x = x[x.district == dist]
if man != "All": x = x[x.mandal == man]
if q:
    x = x[x.index.str.startswith(q.strip())] if q.strip().isdigit() else x[x.school_name.str.contains(q.strip(), case=False, regex=False)]
show = x[["school_name", "district", "mandal", "management_group", "category", "enrolment", "teachers", "risk_tier"]].head(500).rename(columns={
    "school_name": "School", "district": "District", "mandal": "Mandal", "management_group": "Management", "category": "Classes",
    "enrolment": "Students", "teachers": "Teachers", "risk_tier": "Risk tier"}).rename_axis("UDISE code")
st.caption(f"{len(x):,} schools match" + (" · showing the first 500" if len(x) > 500 else "") + " · select a row to open the profile")
sel = st.dataframe(show, width="stretch", height=280, on_select="rerun", selection_mode="single-row")
if not sel.selection.rows:
    footer(); st.stop()

code = show.index[sel.selection.rows[0]]; s = f.loc[code]
st.divider()
badge = tier_badge(s.risk_tier) + " risk" if isinstance(s.risk_tier, str) else "<span style='color:#5d6375'>Risk not scored (not a government school)</span>"
st.markdown(f"<h2 style='margin-bottom:0'>{s.school_name}</h2><p style='color:{INK_SOFT};margin:.2rem 0 .6rem'>"
            f"UDISE {code} · {s.village}, {s.mandal} mandal, {s.district} district<br>{s.management} · {s.category} · "
            f"{s.medium or 'medium not reported'} medium · {s.area}</p><p>{badge}</p>", unsafe_allow_html=True)
short = int(s.teacher_shortfall)
tiles([(f"{s.enrolment:,}", f"students ({s.share_girls:.0%} girls)" if pd.notna(s.share_girls) else "students", INDIGO),
       (f"{int(s.teachers)}", f"teachers · {short} short of RTE norm" if short else "teachers · meets RTE norm", WARM[4] if short else GOOD),
       ("–" if pd.isna(s.pupil_teacher_ratio) else f"{s.pupil_teacher_ratio:.0f}", "students per teacher", INDIGO),
       (f"{s.infrastructure_score:.0f}/100", "infrastructure score", COOL[3])])

l, r = st.columns(2, gap="large")
with l:
    st.markdown("### Facilities")
    fac = {"Drinking water": s.has_drinking_water, "Working boys' toilet": s.boys_toilet_ok, "Working girls' toilet": s.girls_toilet_ok,
           "Electricity": s.has_electricity, "Ramp": s.has_ramp, "Pucca boundary wall": s.has_pucca_wall,
           "Playground": s.has_playground, "Library": s.has_library}
    st.markdown("".join(f"<span class='chip {'ok' if v else 'no'}'>{'✓' if v else '✗'} {k}</span>" for k, v in fac.items()), unsafe_allow_html=True)
    spc = "–" if pd.isna(s.students_per_classroom) else f"{s.students_per_classroom:.0f}"
    st.caption(f"{int(s.classrooms)} classrooms, {int(s.classrooms_major_repair)} needing major repair · {spc} students per classroom")
    e = pd.Series({f"Class {i}": s[f"enrol_c{i}"] for i in range(1, 13)}); e = e[e > 0]
    if len(e):
        fig = go.Figure(go.Bar(x=e.index, y=e.values, marker=dict(color=COOL[3], cornerradius=4), text=e.values, textposition="outside",
                               cliponaxis=False, hovertemplate="%{x}: %{y} students<extra></extra>"))
        fig.update_layout(title="Students by class", height=280, yaxis=dict(showticklabels=False, gridcolor="rgba(0,0,0,0)"))
        st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
with r:
    if isinstance(s.risk_tier, str):
        st.markdown(f"### Why this score: {s.risk_score:.0f} / 100")
        contrib = s.filter(like="contrib_").astype(float).mul(100).rename(lambda k: k.removeprefix("contrib_")).sort_values()
        fig = go.Figure(go.Bar(x=contrib.values, y=[DRIVER_LABELS[k] for k in contrib.index], orientation="h",
                               marker=dict(color=[DRIVER_COLORS[k] for k in contrib.index], cornerradius=4),
                               text=[f"{v:.1f}" for v in contrib.values], textposition="outside", cliponaxis=False,
                               hovertemplate="<b>%{y}</b><br>%{x:.1f} points<extra></extra>"))
        fig.update_layout(height=300, xaxis_title="Points added to the risk score", yaxis=dict(gridcolor="rgba(0,0,0,0)"), margin=dict(t=10, r=40))
        st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
        st.caption(f"Biggest factor: **{DRIVER_LABELS[s.top_risk_driver]}**. Group: {s.school_type_cluster}.")
    st.markdown("### Data checks")
    fl = flags[flags.school_code == code].flag.map(FLAG_LABELS).tolist()
    if s.is_anomaly is True: fl.append("Unusual record: " + ANOMALY_LABELS.get(s.anomaly_reason, s.anomaly_reason))
    st.markdown("".join(f"<span class='chip no'>⚠ {x}</span>" for x in fl) if fl else "<span class='chip ok'>✓ No data problems found</span>",
                unsafe_allow_html=True)
footer()
