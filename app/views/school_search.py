import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))  # lets the page run on its own too
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from common import load, load_panel, selected_year, years, DRIVER_LABELS, FLAG_LABELS, ANOMALY_LABELS
from theme import inr, compact, header, kpis, card, hbar, tier_badge, chart, DRIVER_COLORS, COOL, INK, INK_SOFT, RULE, BRAND, CATEGORICAL

year = selected_year()
f, _, flags = load(year)

@st.dialog("School profile", width="large")
def profile(code):
    s = f.loc[code]
    fl = flags[flags.school_code == code].flag.map(FLAG_LABELS).tolist()
    if s.is_anomaly is True: fl.append("Unusual record: " + ANOMALY_LABELS.get(s.anomaly_reason, s.anomaly_reason))
    checks = ("".join(f"<span class='chipx no'>⚠ {x}</span>" for x in fl) if fl else "<span class='chipx ok'>✓ No data problems found</span>")
    with st.container(key="card_profilehead"):
        st.markdown(f"<div class='pagehead'><div><h1>{s.school_name}</h1><p>UDISE {code} · {s.village}, {s.mandal} mandal, {s.district} district · "
                    f"{s.management} · {s.category} · {s.medium or 'medium not reported'} medium · {s.area}</p>"
                    f"<div style='margin-top:10px'>{checks}</div></div>"
                    f"{tier_badge(s.risk_tier) if isinstance(s.risk_tier, str) else ''}</div>", unsafe_allow_html=True)
    short = int(s.teacher_shortfall)
    kpis([dict(label="Students", value=f"{inr(s.enrolment)}", icon="users", tone="blue", sub=f"{s.share_girls:.0%} girls" if pd.notna(s.share_girls) else ""),
          dict(label="Teachers", value=f"{int(s.teachers)}", icon="teacher", tone="red" if short else "green",
               sub=f"{short} short of RTE norm" if short else "Meets RTE norm"),
          dict(label="Students per teacher", value="–" if pd.isna(s.pupil_teacher_ratio) else f"{s.pupil_teacher_ratio:.0f}", icon="ruler", tone="brand"),
          dict(label="Infrastructure score", value=f"{s.infrastructure_score:.0f}/100", icon="school", tone="teal",
               sub=f"{int(s.facilities_present)} of 8 basic facilities")])
    st.write("")
    c1, c2, c3 = st.columns([1, 1, 1.15], gap="medium")
    with c1:
        with card("Facilities", f"{int(s.classrooms)} classrooms, {int(s.classrooms_major_repair)} need major repair", "school", "teal"):
            fac = {"Drinking water": s.has_drinking_water, "Boys' washroom": s.boys_toilet_ok, "Girls' washroom": s.girls_toilet_ok,
                   "Electricity": s.has_electricity, "Ramp": s.has_ramp, "Pucca boundary wall": s.has_pucca_wall,
                   "Playground": s.has_playground, "Library": s.has_library}
            st.markdown("".join(f"<span class='chipx {'ok' if v else 'no'}'>{'✓' if v else '✗'} {k}</span>" for k, v in fac.items()), unsafe_allow_html=True)
    with c2:
        with card("Students by class", f"{inr(s.enrol_boys)} boys · {inr(s.enrol_girls)} girls", "users", "blue"):
            e = pd.Series({f"Class {i}": s[f"enrol_c{i}"] for i in range(1, 13)}); e = e[e > 0]
            if len(e):
                fig = go.Figure(go.Bar(x=[k.replace("Class ", "Class ") for k in e.index], y=e.values, marker=dict(color=COOL[3], cornerradius=5),
                                       text=e.values, textposition="outside", cliponaxis=False, hovertemplate="%{x}: %{y} students<extra></extra>"))
                fig.update_layout(height=230, xaxis=dict(type="category", tickfont=dict(size=12, color="#344054")),
                                  yaxis=dict(showticklabels=False, gridcolor="rgba(0,0,0,0)"), margin=dict(t=20, b=30, l=4, r=4))
                chart(fig)
            else:
                st.markdown("<span class='muted'>No students enrolled.</span>", unsafe_allow_html=True)
    with c3:
        if isinstance(s.risk_tier, str):
            with card(f"School Risk Index: {s.risk_score:.0f} / 100", f"Biggest reason: {DRIVER_LABELS[s.top_risk_driver].lower()}", "trend", "amber"):
                contrib = s.filter(like="contrib_").astype(float).mul(100).rename(lambda k: k.removeprefix("contrib_")).sort_values(ascending=False)
                chart(hbar(pd.Series(contrib.values, index=[DRIVER_LABELS[k] for k in contrib.index]), "Points",
                           [DRIVER_COLORS[k] for k in contrib.index], ".1f", height=250, suffix=" pts"))
        else:
            with card("School Risk Index", "Not rated", "trend", "amber"):
                st.markdown("<span class='muted'>The School Risk Index is calculated for government schools only.</span>", unsafe_allow_html=True)
    timeline(code)

def timeline(code):
    """Small charts of how this school changed over the years (same school code every year)."""
    h = load_panel()
    h = h[h.school_code == code].set_index("year").reindex(years())
    if h.enrolment.notna().sum() < 2:
        return
    st.write("")
    missing = [y for y in h.index if pd.isna(h.at[y, "enrolment"])]
    note = f" · no record in {', '.join(missing)}" if missing else ""
    with card("Over the years", f"Same school code every year; {years()[0]} is real data, later years simulated{note}", "trend", "brand"):
        cols = st.columns(4, gap="medium")
        for col, (k, lab, colr, fmt) in zip(cols, [("enrolment", "Students", CATEGORICAL[0], ",.0f"), ("teachers", "Teachers", CATEGORICAL[2], ",.0f"),
                                                   ("risk_score", "School Risk Index (0-100)", CATEGORICAL[1], ".0f"),
                                                   ("infrastructure_score", "Infrastructure score", CATEGORICAL[6], ".0f")]):
            v = h[k]
            with col:
                st.markdown(f"<div class='minihead'>{lab}</div>", unsafe_allow_html=True)
                if v.notna().sum() == 0:
                    st.markdown("<span class='muted'>Not rated (private or aided school)</span>", unsafe_allow_html=True); continue
                fig = go.Figure(go.Scatter(x=list(v.index), y=v.values, mode="lines+markers", line=dict(color=colr, width=3),
                                           marker=dict(size=[12 if y == year else 7 for y in v.index], color=colr, line=dict(color="white", width=2)),
                                           hovertemplate="%{x}: <b>%{y:" + fmt + "}</b><extra></extra>", connectgaps=False))
                last = v.last_valid_index()
                fig.add_annotation(x=last, y=v[last], text=f"<b>{v[last]:{fmt}}</b>", showarrow=False, yshift=15, font=dict(size=12, color=INK))
                lo, hi = v.min(), v.max(); pad = (hi - lo) * 0.4 or max(abs(hi) * 0.2, 1)
                fig.update_layout(height=180, margin=dict(l=4, r=4, t=8, b=26), showlegend=False,
                                  xaxis=dict(type="category", showgrid=False, tickfont=dict(size=10, color=INK_SOFT),
                                             tickvals=[v.index[0], v.index[-1]]),
                                  yaxis=dict(range=[max(lo - pad, 0), hi + pad], gridcolor=RULE, tickfont=dict(size=10, color=INK_SOFT), nticks=3))
                chart(fig)

header("School search", "Find any school by name or 11-digit UDISE code, then click it to see its full profile in a pop-up.")
st.write("")
with card("Find a school", "", "school"):
    c = st.columns([2, 1, 1])
    q = c[0].text_input("School name or UDISE code", placeholder="e.g. ZPHS Pasnur or 36300100702")
    dist = c[1].selectbox("District", ["All districts"] + sorted(f.district.unique()))
    man = c[2].selectbox("Mandal", ["All mandals"] + (sorted(f[f.district == dist].mandal.unique()) if dist != "All districts" else []))
    x = f
    if dist != "All districts": x = x[x.district == dist]
    if man != "All mandals": x = x[x.mandal == man]
    if q:
        x = x[x.index.str.startswith(q.strip())] if q.strip().isdigit() else x[x.school_name.str.contains(q.strip(), case=False, regex=False)]
    st.markdown("<div class='notice'><b>Risk levels are shown for government schools only.</b> The School Risk Index is built on RTE norms "
                "(teacher ratios, basic facilities) that the government is responsible for, so private and aided schools are listed without one.</div>",
                unsafe_allow_html=True)

    PER_PAGE = 15
    pages = max(1, -(-len(x) // PER_PAGE))
    key = (q, dist, man)                                    # reset to page 1 when the search changes
    if st.session_state.get("search_key") != key:
        st.session_state.search_key, st.session_state.page = key, 1
    page = min(st.session_state.get("page", 1), pages)
    rows = x.iloc[(page - 1) * PER_PAGE: page * PER_PAGE]
    st.markdown(f"<span class='muted'>{inr(len(x))} schools match · click any school to see its profile</span>", unsafe_allow_html=True)

    st.markdown("<div class='srow shead'><span>School</span><span>District / mandal</span><span>Management</span><span>Classes</span>"
                "<span class='r'>Students</span><span class='r'>Teachers</span><span>Risk</span></div>", unsafe_allow_html=True)
    if rows.empty:
        st.markdown("<div class='srow'><span>No schools match. Try a shorter name or clear the district filter.</span></div>", unsafe_allow_html=True)
    for code, r in rows.iterrows():
        sel_cls = " sel" if st.session_state.get("school") == code else ""
        risk = tier_badge(r.risk_tier) if isinstance(r.risk_tier, str) else "<span class='na'>—</span>"
        with st.container(key=f"row_{code}"):
            st.markdown(f"<div class='srow{sel_cls}'><span><b>{r.school_name}</b><small>{code}</small></span><span>{r.district}<small>{r.mandal}</small></span>"
                        f"<span>{r.management_group}</span><span>{r.category or '—'}</span><span class='r'>{inr(r.enrolment)}</span>"
                        f"<span class='r'>{int(r.teachers)}</span><span>{risk}</span></div>", unsafe_allow_html=True)
            if st.button(f"Open {r.school_name}", key=f"open_{code}"):
                st.session_state.school = code
                profile(code)
    if pages > 1:
        pc = st.columns([1, 2, 1])
        if pc[0].button("Previous", disabled=page <= 1, icon=":material/chevron_left:", width="stretch"):
            st.session_state.page = page - 1; st.rerun()
        pc[1].markdown(f"<div style='text-align:center;padding-top:8px' class='muted'>Page {page} of {inr(pages)}</div>", unsafe_allow_html=True)
        if pc[2].button("Next", disabled=page >= pages, icon=":material/chevron_right:", width="stretch"):
            st.session_state.page = page + 1; st.rerun()


