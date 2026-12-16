import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))  # lets the page run on its own too
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from common import load, selected_year, is_simulated, BASE_YEAR, DRIVER_LABELS
from theme import inr, compact, header, kpis, card, legend, hbar, chart, DRIVER_COLORS, TIER_COLORS
from src.models.risk import risk_index, DEFAULT_WEIGHTS, COMPONENTS

year = selected_year()
f, _, _ = load(year)
gov = f[f.risk_tier.notna()]
ref = (lambda b: b[b.risk_tier.notna()])(load(BASE_YEAR)[0]) if is_simulated(year) else None
header("At-risk schools", f"Rank the {len(gov):,} government schools by their School Risk Index. Decide what counts most with the weights; everything on this page updates at once.")
st.write("")
DEFAULT_PCT = {k: int(round(v * 100)) for k, v in DEFAULT_WEIGHTS.items()}
for k, v in DEFAULT_PCT.items():
    st.session_state.setdefault(f"w_{k}", v)

def reset():
    for k, v in DEFAULT_PCT.items(): st.session_state[f"w_{k}"] = v

left, right = st.columns([1, 2.35], gap="medium")
with left:
    with card("Filters", "Narrow the list", "ruler", key="filters"):
        dist = st.multiselect("District", sorted(gov.district.unique()), placeholder="All districts")
        typ = st.multiselect("School group", sorted(gov.school_type_cluster.unique()), placeholder="All groups")
        tier = st.multiselect("Risk level", ["High", "Medium", "Low"], default=["High"], placeholder="All levels")
    st.write("")
    with card("Risk weights", "Decide how much each factor counts", "trend", "brand", key="weights"):
        st.markdown("<div class='explain' style='margin-bottom:6px'>Each school gets a <b>School Risk Index (0–100)</b> from these 8 factors. "
                    "Drag a slider right to make it count more.<br>High risk = a score in the worst 10% of 2017-18 schools · next 20% = Medium. "
                    "Later years use the same 2017-18 yardstick, so the number of high-risk schools can go up or down.</div>", unsafe_allow_html=True)
        total = sum(st.session_state[f"w_{k}"] for k in DEFAULT_PCT) or 1
        w = {}
        for k in DEFAULT_PCT:
            share = 100 * st.session_state[f"w_{k}"] / total
            st.markdown(f"<div class='wrow'><b>{DRIVER_LABELS[k]}</b><span>{share:.0f}%</span></div>", unsafe_allow_html=True)
            w[k] = st.slider(DRIVER_LABELS[k], 0, 100, step=5, key=f"w_{k}", help=COMPONENTS[k][3], label_visibility="collapsed")
        st.button("Reset to defaults", on_click=reset, width="stretch", icon=":material/restart_alt:")
if sum(w.values()) == 0:
    with right: st.warning("Set at least one weight above zero to rank schools.")
    st.stop()

r = risk_index(gov, {k: v / 100 for k, v in w.items()}, ref=ref)
x = gov[["school_name", "district", "mandal", "school_type_cluster", "enrolment", "teachers", "teacher_shortfall", "infrastructure_score"]].join(
    r[["risk_score", "risk_tier", "top_risk_driver"]])
contrib_cols = [c for c in r.columns if c.startswith("contrib_")]
scope = x
if dist: scope = scope[scope.district.isin(dist)]
if typ: scope = scope[scope.school_type_cluster.isin(typ)]
x = scope[scope.risk_tier.isin(tier)] if tier else scope
with right:
    kpis([dict(label="Schools in this list", value=f"{inr(len(x))}", icon="school", tone="brand"),
          dict(label="Students in them", value=f"{inr(x.enrolment.sum())}", icon="users", tone="blue"),
          dict(label="Teachers needed", value=f"{inr(int(x.teacher_shortfall.sum()))}", icon="trend", tone="red", sub="to meet RTE norms"),
          dict(label="Single-teacher", value=f"{inr(int((x.teachers == 1).sum()))}", icon="user-x", tone="amber", sub="schools in this list")], cols=2)
    st.write("")
    with card("Why these schools are at risk", "What makes up the School Risk Index of the schools in this list", "trend", "amber"):
        avg = (100 * r.loc[x.index, contrib_cols].mean()).sort_values(ascending=False) if len(x) else pd.Series(0.0, index=contrib_cols)
        keys = [c.removeprefix("contrib_") for c in avg.index]
        chart(hbar(pd.Series(avg.values, index=[DRIVER_LABELS[k] for k in keys]), "Points", [DRIVER_COLORS[k] for k in keys], ".1f",
                   height=300, suffix=" pts"))
        top = DRIVER_LABELS[keys[0]].lower()
        st.markdown(f"<div class='explain'>Their average School Risk Index is <b>{x.risk_score.mean():.0f} out of 100</b>. Each bar shows how many of "
                    f"those points come from one factor: the longer the bar, the bigger that reason. Here the biggest reason is <b>{top}</b>. "
                    "A factor set to 0% in the weights adds nothing.</div>", unsafe_allow_html=True)
    st.write("")
    with card("How many of each district's schools are at risk", "The 15 districts with the largest share of high-risk government schools", "alert", "red"):
        t = pd.crosstab(scope.district, scope.risk_tier, normalize="index").mul(100)
        t = t.reindex(columns=["High", "Medium", "Low"], fill_value=0).sort_values(["High", "Medium"]).tail(15)
        fig = go.Figure([go.Bar(y=t.index, x=t[k], name=k, orientation="h", marker=dict(color=TIER_COLORS[k], line=dict(color="white", width=1.5)),
                                text=[f"{v:.0f}%" if v >= 9 and k != "Low" else "" for v in t[k]], textposition="inside",
                                insidetextfont=dict(color="white" if k == "High" else "#1f2433", size=12),
                                hovertemplate="<b>%{y}</b><br>" + k + ": %{x:.1f}%<extra></extra>") for k in ["High", "Medium", "Low"]])
        fig.update_layout(barmode="stack", height=400, bargap=0.22, showlegend=False, xaxis=dict(visible=False, range=[0, 100]),
                          yaxis=dict(gridcolor="rgba(0,0,0,0)", automargin=False, tickfont=dict(size=13), ticklabelstandoff=10),
                          margin=dict(l=int(max(map(len, t.index)) * 7.2) + 24, r=6, t=4, b=4), uniformtext=dict(minsize=11, mode="hide"))
        chart(fig)
        st.markdown(f"<div class='explain'>Each bar is <b>all of one district's government schools</b>, split by risk level: "
                    f"<i style='background:{TIER_COLORS['High']}'></i><b>High</b>, <i style='background:{TIER_COLORS['Medium']}'></i><b>Medium</b>, "
                    f"<i style='background:{TIER_COLORS['Low']}'></i><b>Low</b>. The longer the dark part, the more of that district's schools "
                    f"need attention. Statewide, {100 * (r.risk_tier == 'High').mean():.0f}% of schools are High risk.</div>", unsafe_allow_html=True)

with card("At-risk school list", "Highest risk first. Download it to share with district officers.", "alert", "red"):
    out = x.sort_values("risk_score", ascending=False).assign(top_risk_driver=lambda d: d.top_risk_driver.map(DRIVER_LABELS)).rename(columns={
        "school_name": "School", "district": "District", "mandal": "Mandal", "school_type_cluster": "Group", "enrolment": "Students",
        "teachers": "Teachers", "teacher_shortfall": "Teachers short", "infrastructure_score": "Infrastructure",
        "risk_score": "Score", "risk_tier": "Risk level", "top_risk_driver": "Biggest factor"}).rename_axis("UDISE code")
    st.dataframe(out, width="stretch", height=420, column_config={
        "Score": st.column_config.ProgressColumn(min_value=0, max_value=100, format="%.0f"),
        "Infrastructure": st.column_config.ProgressColumn(min_value=0, max_value=100, format="%.0f"),
        "Teachers short": st.column_config.NumberColumn(format="%d")})
    st.download_button("Download list (CSV)", out.to_csv().encode(), "at_risk_schools.csv", "text/csv", icon=":material/download:")
    with st.expander("How the score works"):
        st.markdown("Each factor is ranked against all active government schools (0 = best, 1 = worst). The score is the weighted sum, scaled "
                    "to 0-100. **High** = a score in the worst 10% of 2017-18 schools, **Medium** = the next 20%. Later years are measured "
                    "against the same 2017-18 schools, so improvement shows up as fewer high-risk schools. Shifting every weight by up to ±50% keeps the ranking "
                    "almost unchanged (rank correlation 0.98), so the list does not hinge on the exact weights.")
