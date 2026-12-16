import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from common import load, footer, DRIVER_LABELS
from theme import page, tiles, legend, DRIVER_COLORS, TIER_COLORS, INDIGO, WARM
from src.models.risk import risk_index, DEFAULT_WEIGHTS, COMPONENTS

page("Risk prioritisation", "ప్రాధాన్యత జాబితా",
     "Rank the 28,878 government schools by need. Use the sliders on the left to decide what matters most; the ranking updates at once.")
f, _, _ = load()
gov = f[f.risk_tier.notna()]
with st.sidebar:
    st.markdown("### What should count most?")
    st.caption("Weights are rescaled to add up to 100%.")
    def reset():
        for k, v in DEFAULT_WEIGHTS.items(): st.session_state[f"w_{k}"] = float(v)
    w = {k: st.slider(DRIVER_LABELS[k], 0.0, 1.0, float(v), 0.05, help=COMPONENTS[k][3], key=f"w_{k}") for k, v in DEFAULT_WEIGHTS.items()}
    st.button("Reset to defaults", on_click=reset, width="stretch")
if sum(w.values()) == 0:
    st.warning("Set at least one weight above zero to rank schools."); st.stop()

r = risk_index(gov, w)
x = gov[["school_name", "district", "mandal", "school_type_cluster", "enrolment", "teachers", "teacher_shortfall", "infrastructure_score"]].join(
    r[["risk_score", "risk_tier", "top_risk_driver"]])
c = st.columns(3)
dist = c[0].multiselect("Districts", sorted(x.district.unique()), placeholder="All districts")
typ = c[1].multiselect("School group", sorted(x.school_type_cluster.unique()), placeholder="All groups")
tier = c[2].multiselect("Risk tier", ["High", "Elevated", "Low"], default=["High"], placeholder="All tiers")
all_tiers = x.copy()
if dist: x = x[x.district.isin(dist)]; all_tiers = all_tiers[all_tiers.district.isin(dist)]
if typ: x = x[x.school_type_cluster.isin(typ)]; all_tiers = all_tiers[all_tiers.school_type_cluster.isin(typ)]
if tier: x = x[x.risk_tier.isin(tier)]
tiles([(f"{len(x):,}", "schools in this list", INDIGO), (f"{x.enrolment.sum():,}", "students in them", INDIGO),
       (f"{int(x.teacher_shortfall.sum()):,}", "teachers needed to meet RTE norms", WARM[4]),
       (f"{int((x.teachers == 1).sum()):,}", "run by a single teacher", WARM[4])])

l, rr = st.columns([1, 1.25], gap="large")
with l:
    dr = x.top_risk_driver.value_counts().sort_values()
    fig = go.Figure(go.Bar(x=dr.values, y=[DRIVER_LABELS[k] for k in dr.index], orientation="h",
                           marker=dict(color=[DRIVER_COLORS[k] for k in dr.index], cornerradius=4), text=dr.values,
                           textposition="outside", cliponaxis=False, hovertemplate="<b>%{y}</b><br>%{x:,} schools<extra></extra>"))
    fig.update_layout(title="Biggest factor behind each school's score", height=400, xaxis_title="Schools", bargap=0.45,
                      yaxis=dict(gridcolor="rgba(0,0,0,0)"), margin=dict(r=40))
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
with rr:
    t = pd.crosstab(all_tiers.district, all_tiers.risk_tier, normalize="index").mul(100)
    t = t.reindex(columns=["High", "Elevated", "Low"], fill_value=0).sort_values(["High", "Elevated"]).tail(15)
    fig = go.Figure([go.Bar(y=t.index, x=t[k], name=k, orientation="h", marker=dict(color=TIER_COLORS[k], line=dict(color="white", width=1.5)),
                            text=[f"{v:.0f}%" if v >= 8 and k != "Low" else "" for v in t[k]], textposition="inside",
                            insidetextfont=dict(color="white" if k == "High" else "#1f2433"),
                            hovertemplate="<b>%{y}</b><br>" + k + ": %{x:.1f}%<extra></extra>") for k in ["High", "Elevated", "Low"]])
    fig.update_traces(insidetextfont_size=12)
    fig.update_layout(barmode="stack", title="Share of each district's government schools by tier (15 highest)", height=400, bargap=0.3,
                      legend=dict(orientation="h", y=-0.2, yanchor="top", x=0, traceorder="normal"),
                      xaxis=dict(title="% of government schools", range=[0, 100]), yaxis=dict(gridcolor="rgba(0,0,0,0)"), margin=dict(b=70))
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})

out = x.sort_values("risk_score", ascending=False).assign(top_risk_driver=lambda d: d.top_risk_driver.map(DRIVER_LABELS)).rename(columns={
    "school_name": "School", "district": "District", "mandal": "Mandal", "school_type_cluster": "Group", "enrolment": "Students",
    "teachers": "Teachers", "teacher_shortfall": "Teachers short", "infrastructure_score": "Infrastructure",
    "risk_score": "Risk score", "risk_tier": "Tier", "top_risk_driver": "Biggest factor"}).rename_axis("UDISE code")
st.dataframe(out, width="stretch", height=430, column_config={
    "Risk score": st.column_config.ProgressColumn(min_value=0, max_value=100, format="%.0f"),
    "Infrastructure": st.column_config.ProgressColumn(min_value=0, max_value=100, format="%.0f"),
    "Teachers short": st.column_config.NumberColumn(format="%d")})
st.download_button("Download this list (CSV)", out.to_csv().encode(), "priority_schools.csv", "text/csv")
with st.expander("How the score works"):
    st.markdown("Each factor is ranked against all active government schools (0 = best, 1 = worst). The score is the weighted sum, "
                "scaled to 0-100. **High** = top 10% of scores, **Elevated** = next 20%. Shifting every weight by up to ±50% keeps the "
                "ranking almost unchanged (rank correlation 0.98), so the list does not hinge on exact weights.")
footer()
