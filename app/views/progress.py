import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))  # lets the page run on its own too
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from common import load, load_panel, years, FLAG_LABELS, POSSIBLY_REAL
from theme import inr, header, kpis, card, hbar, chart, num, BETTER, INK, INK_SOFT, RULE

FIXED_C, OPEN_C, GONE_C = BETTER, "#e3736a", "#cfc8fa"
ys = years()
header("Are problems getting fixed?", "Each year's data shows whether last year's problems were solved. This page tracks every government "
       "school's gaps from one year to the next, so anyone can see which problems are being fixed and where they are not.",
       sim_note=f"<b>{ys[0]} is real data; later years are simulated</b> from it to show how this tracking works once yearly data is available.")
st.write("")
if len(ys) < 2:
    st.info("Progress can be tracked once a second year of data has been loaded.")
    st.stop()

# problem -> (label, test on a school-year row). Government schools with students only: these are the government's to fix.
PROBLEMS = {
    "single_teacher": ("Only one teacher", lambda x: x.is_single_teacher),
    "short": ("Short of teachers (RTE norm)", lambda x: x.teacher_shortfall > 0),
    "girls_washroom": ("No girls' washroom", lambda x: x.girls_without_toilet),
    "electricity": ("No electricity", lambda x: ~x.has_electricity.astype(bool)),
    "ramp": ("No ramp", lambda x: ~x.has_ramp.astype(bool)),
    "wall": ("No pucca boundary wall", lambda x: ~x.has_pucca_wall.astype(bool)),
    "library": ("No library", lambda x: ~x.has_library.astype(bool)),
    "high_risk": ("High risk score", lambda x: x.risk_tier.eq("High")),
}

p = load_panel()
with card("Compare two years", "", "ruler"):
    c = st.columns([1, 1, 1.4])
    y0 = c[0].selectbox("From", ys[:-1], index=0)
    y1 = c[1].selectbox("To", [y for y in ys if y > y0], index=len([y for y in ys if y > y0]) - 1)
    dist = c[2].selectbox("District", ["All districts"] + sorted(p.district.unique()))


@st.cache_data(show_spinner=False)
def outcomes(y0: str, y1: str) -> pd.DataFrame:
    """One row per (government school, problem) that existed in y0: was it fixed by y1, still open, or is the school gone?"""
    a = p[(p.year == y0) & p.is_government & (p.enrolment > 0)].set_index("school_code")
    b = p[p.year == y1].set_index("school_code")
    rows = []
    for k, (lab, test) in PROBLEMS.items():
        had = a.index[test(a).fillna(False).to_numpy(bool)]
        still = b.index[test(b).fillna(False).to_numpy(bool)]
        status = pd.Series("Fixed", index=had)
        status[had.isin(still)] = "Still open"
        status[~had.isin(b.index)] = "School closed or not reported"
        # new cases: schools that did not have this problem in y0 but do in y1
        b_gov = b[b.is_government & (b.enrolment > 0)]
        new = b_gov.index[test(b_gov).fillna(False).to_numpy(bool) & ~b_gov.index.isin(had)]
        rows.append(pd.DataFrame({"school_code": had, "problem": k, "status": status.values, "district": a.loc[had, "district"].values}))
        rows.append(pd.DataFrame({"school_code": new, "problem": k, "status": "New", "district": b_gov.loc[new, "district"].values}))
    return pd.concat(rows, ignore_index=True)


o = outcomes(y0, y1)
x = o if dist == "All districts" else o[o.district == dist]
old, new = x[x.status != "New"], x[x.status == "New"]
fixed, still = (old.status == "Fixed").sum(), (old.status == "Still open").sum()
st.write("")
kpis([dict(label=f"Problems in {y0}", value=inr(len(old)), icon="database", tone="brand",
           sub=f"in {inr(old.school_code.nunique())} government schools"),
      dict(label=f"Fixed by {y1}", value=inr(fixed), icon="shield", tone="green", sub=f"{fixed / max(len(old), 1):.0%} of them"),
      dict(label="Still open", value=inr(still), icon="warn", tone="red", sub=f"{still / max(len(old), 1):.0%} of them"),
      dict(label=f"New problems in {y1}", value=inr(len(new)), icon="alert", tone="amber", sub="schools that did not have them before")])
st.write("")

with card("Progress on each problem", f"What happened by {y1} to the government schools that had each problem in {y0}", "trend", "green"):
    t = old.groupby(["problem", "status"]).size().unstack(fill_value=0).reindex(columns=["Fixed", "Still open", "School closed or not reported"],
                                                                                    fill_value=0)
    t = t.loc[[k for k in PROBLEMS if k in t.index]]
    share = t.div(t.sum(1), axis=0).mul(100)
    share = share.sort_values("Fixed")
    labels = [PROBLEMS[k][0] for k in share.index]
    fig = go.Figure()
    for col, colr in [("Fixed", FIXED_C), ("Still open", OPEN_C), ("School closed or not reported", GONE_C)]:
        fig.add_bar(y=labels, x=share[col], orientation="h", name=col, marker=dict(color=colr, line=dict(color="white", width=2)),
                    text=[f"{v:.0f}%" if v >= 7 else "" for v in share[col]], textposition="inside", insidetextanchor="middle",
                    textfont=dict(color="white" if col != "School closed or not reported" else INK, size=12),
                    customdata=t.loc[share.index, col], hovertemplate="<b>%{y}</b><br>" + col + ": %{customdata:,} schools (%{x:.0f}%)<extra></extra>")
    news = new.groupby("problem").size().reindex(share.index, fill_value=0)
    for lab, n_, tot in zip(labels, news, t.loc[share.index].sum(1)):
        fig.add_annotation(x=100, y=lab, text=f"{inr(tot)} schools · <span style='color:#b45309'>+{inr(n_)} new</span>", showarrow=False,
                           xanchor="left", xshift=10, font=dict(size=12, color=INK_SOFT))
    fig.update_layout(barmode="stack", height=60 + 46 * len(labels), bargap=0.32, showlegend=False,
                      margin=dict(l=210, r=200, t=6, b=6), xaxis=dict(visible=False, range=[0, 100]),
                      yaxis=dict(automargin=False, tickfont=dict(size=13, color=INK), gridcolor="rgba(0,0,0,0)"))
    chart(fig)
    st.markdown(f"<div class='explain'>Each bar is every government school that had that problem in {y0}. "
                f"<i style='background:{FIXED_C}'></i><b>Green</b> = fixed by {y1}, <i style='background:{OPEN_C}'></i><b>coral</b> = still there, "
                f"<i style='background:{GONE_C}'></i><b>lavender</b> = the school closed or did not report. On the right: how many schools had the "
                f"problem, and how many <b>new</b> schools have it in {y1}. Problems at the top are being fixed fastest.</div>", unsafe_allow_html=True)

st.write("")
l, r = st.columns([1, 1.1], gap="medium")
with l:
    with card("Which districts fix problems fastest", f"% of {y0} problems in each district's government schools that were fixed by {y1}",
              "ruler", "teal"):
        od = o[o.status != "New"]
        rate = (100 * od.status.eq("Fixed").groupby(od.district).mean()).round(1)
        state = 100 * od.status.eq("Fixed").mean()
        rate = rate.sort_values(ascending=False)                       # fastest at the top
        chart(hbar(rate, "% fixed", [BETTER if v >= state else "#e3736a" for v in rate], ".0f", height=25 * len(rate) + 50, suffix="%",
                   reference=round(state, 1), ref_label="Telangana"))
        st.markdown(f"<div class='explain'><i style='background:{BETTER}'></i><b>Green</b> districts fix problems faster than the Telangana "
                    f"average ({state:.0f}%), <i style='background:#e3736a'></i><b>coral</b> ones slower. All 8 problems above are counted together.</div>",
                    unsafe_allow_html=True)
with r:
    with card("Data errors corrected", f"Definite errors in {y0} records: were they corrected in the {y1} upload?", "shield", "brand"):
        f0 = load(y0)[2]; f1 = load(y1)[2]
        def definite(fl):
            if "check" in fl: fl = fl[fl.check == "single-year"]          # same rules as every other year
            return fl[~fl.flag.isin(POSSIBLY_REAL)]
        d0, d1 = definite(f0), definite(f1)
        sc0 = load(y0)[0]
        d0 = d0.join(sc0.district, on="school_code")
        if dist != "All districts": d0 = d0[d0.district == dist]
        alive = set(load(y1)[0].index)
        pairs1 = set(zip(d1.school_code, d1.flag))
        d0 = d0[d0.school_code.isin(alive)]
        d0["fixed"] = [(s_, f_) not in pairs1 for s_, f_ in zip(d0.school_code, d0.flag)]
        e = d0.groupby("flag").fixed.agg(["size", "mean"]).sort_values("size", ascending=False)
        e = e[e["size"] >= 5]
        fig = go.Figure()
        labs = [FLAG_LABELS.get(k, k) for k in e.index][::-1]
        fig.add_bar(y=labs, x=(100 * e["mean"])[::-1], orientation="h", marker=dict(color=FIXED_C, cornerradius=5),
                    customdata=e["size"][::-1], hovertemplate="<b>%{y}</b><br>%{x:.0f}% of %{customdata:,} corrected<extra></extra>")
        fig.add_bar(y=labs, x=(100 - 100 * e["mean"])[::-1], orientation="h", marker=dict(color="#f3f4f8"), hoverinfo="skip")
        for lab_, v_ in zip(labs, (100 * e["mean"])[::-1]):
            fig.add_annotation(x=100, y=lab_, text=f"<b>{v_:.0f}%</b>", showarrow=False, xanchor="left", xshift=8, font=dict(size=12.5, color=INK))
        fig.update_layout(barmode="stack", height=46 * len(e) + 40, bargap=0.35, showlegend=False, margin=dict(l=300, r=50, t=6, b=6),
                          xaxis=dict(visible=False, range=[0, 100]), yaxis=dict(automargin=False, tickfont=dict(size=12.5), gridcolor="rgba(0,0,0,0)"))
        chart(fig)
        st.markdown(f"<div class='explain'>Of <b>{inr(len(d0))}</b> definite errors in {y0}, <b>{d0.fixed.mean():.0%}</b> were gone in the {y1} "
                    "upload. The rest were submitted again with the same mistake, which shows where the correction step is not reaching schools.</div>",
                    unsafe_allow_html=True)

st.write("")
with card("Problems that never get fixed", f"Government schools that have had the same problem in every year from {ys[0]} to {ys[-1]}", "alert", "red"):
    every = p[p.is_government & (p.enrolment > 0)]
    if dist != "All districts": every = every[every.district == dist]
    out = []
    for k, (lab, test) in PROBLEMS.items():
        if k == "high_risk":
            continue
        hit = every[test(every).fillna(False).to_numpy(bool)].groupby("school_code").year.nunique()
        codes = hit.index[hit == len(ys)]
        out.append(pd.DataFrame({"school_code": codes, "Problem": lab}))
    out = pd.concat(out).join(p[p.year == ys[-1]].set_index("school_code")[["school_name", "district", "mandal", "enrolment"]], on="school_code")
    kinds = st.multiselect("Problems", [v[0] for k, v in PROBLEMS.items() if k != "high_risk"],
                           default=["No girls' washroom", "Only one teacher", "No electricity"], key="never_kinds")
    show = out[out.Problem.isin(kinds)].rename(columns={"school_code": "UDISE code", "school_name": "School", "district": "District",
                                                         "mandal": "Mandal", "enrolment": "Students"})
    show = show[["UDISE code", "School", "District", "Mandal", "Problem", "Students"]].sort_values(["District", "Mandal", "School"])
    st.markdown(f"<div class='explain'><b>{inr(show['UDISE code'].nunique())}</b> government schools still have at least one of these problems "
                f"after {len(ys)} years. Each row has been reported every year and not acted on, so these are the first cases a district "
                "officer should be asked about.</div>", unsafe_allow_html=True)
    st.dataframe(show.set_index("UDISE code"), width="stretch", height=380)
    st.download_button("Download list (CSV)", show.to_csv(index=False).encode(), "problems_never_fixed.csv", "text/csv",
                       icon=":material/download:")
