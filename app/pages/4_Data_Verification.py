import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from common import load, footer, FLAG_LABELS, ANOMALY_LABELS
from theme import page, tiles, legend, district_map, CATEGORICAL, INDIGO, WARM

page("Data verification queue", "సమాచార ధృవీకరణ",
     "Records that contradict themselves or look implausible. Send these to mandal education officers to confirm or correct.")
f, d, flags = load()
RULE_C, MODEL_C = CATEGORICAL[0], CATEGORICAL[1]
rule = flags.assign(issue=flags.flag.map(FLAG_LABELS), source="Rule check")[["school_code", "issue", "source"]]
an = f[f.is_anomaly == True]
model = pd.DataFrame({"school_code": an.index, "issue": an.anomaly_reason.map(ANOMALY_LABELS).values, "source": "Unusual-record model"})
q = pd.concat([rule, model]).join(f[["school_name", "district", "mandal", "management_group", "enrolment", "teachers"]], on="school_code")

c = st.columns([1, 1.4, 1])
dist = c[0].selectbox("District", ["All districts"] + sorted(q.district.dropna().unique()))
src = c[1].segmented_control("Found by", ["Rule check", "Unusual-record model"], selection_mode="multi", default=["Rule check", "Unusual-record model"])
hide = c[2].toggle("Hide classroom-count mismatches", value=True, help="The most common flag (38% of schools), usually a form-filling slip rather than an urgent error.")
x = q[q.source.isin(src or [])]
if dist != "All districts": x = x[x.district == dist]
if hide: x = x[x.issue != FLAG_LABELS["classroom_count_mismatch"]]
tiles([(f"{len(x):,}", "issues to check", INDIGO), (f"{x.school_code.nunique():,}", "schools affected", WARM[4]),
       (f"{x.drop_duplicates('school_code').enrolment.sum():,}", "students in those schools", INDIGO)])

l, r = st.columns([1.4, 1], gap="large")
with l:
    cnt = x.groupby(["issue", "source"]).size().reset_index(name="n").sort_values("n")
    fig = go.Figure(go.Bar(x=cnt.n, y=cnt.issue, orientation="h", marker=dict(color=[RULE_C if s == "Rule check" else MODEL_C for s in cnt.source], cornerradius=4),
                           text=cnt.n, textposition="outside", cliponaxis=False, customdata=cnt.source,
                           hovertemplate="<b>%{y}</b><br>%{x:,} records · %{customdata}<extra></extra>"))
    fig.update_layout(title="Issues by type", height=max(300, 30 * len(cnt) + 80), xaxis_title="Records", yaxis=dict(gridcolor="rgba(0,0,0,0)"), margin=dict(r=50))
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
    legend([("Rule check: values contradict each other", RULE_C), ("Model: statistically implausible combination", MODEL_C)])
with r:
    st.plotly_chart(district_map(d.pct_schools_flagged, "% schools flagged", True, ".0f", height=440), width="stretch", config={"displayModeBar": False})
    st.caption("Share of each district's schools with at least one rule-check flag (all flag types).")

out = x.rename(columns={"school_code": "UDISE code", "issue": "Issue", "source": "Found by", "school_name": "School", "district": "District",
                        "mandal": "Mandal", "management_group": "Management", "enrolment": "Students", "teachers": "Teachers"})
st.dataframe(out, width="stretch", height=420, hide_index=True)
st.download_button("Download the queue (CSV)", out.to_csv(index=False).encode(), "verification_queue.csv", "text/csv")
with st.expander("How this queue is built"):
    st.markdown("- **Rule checks** catch values that contradict each other, such as more students passing than sat the exam. Something is definitely wrong.\n"
                "- **The unusual-record model** (Isolation Forest) finds rare combinations, such as 1,000+ students with 1 teacher. These may be errors "
                "or genuinely unusual schools, so a person must check.\n- Nothing is changed automatically: contradictory values are treated as missing until verified.")
footer()
