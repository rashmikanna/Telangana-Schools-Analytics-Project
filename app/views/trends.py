import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))  # lets the page run on its own too
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from common import load_trends, load_panel, years, BASE_YEAR
from theme import (inr, compact, num, header, kpis, card, legend, chart, BRAND, INK, INK_SOFT, RULE, BETTER, MID, CRITICAL,
                   CATEGORICAL, BELOW_NEUTRAL)

WORSE_C, BETTER_C, STATE_C, SIM_BAND = "#e3736a", BETTER, "#9a93c4", "rgba(139,124,240,.07)"
ys = years(); first, last = ys[0], ys[-1]
t = load_trends()
p = load_panel()
header("Trends", f"How schools changed from {first} to {last}. Look at the whole state or compare districts. "
       "For one school's history, open it in School search.",
       pill=f"{len(ys)} years", pill_tone="brand", pill_icon="trend",
       sim_note=f"<b>{first} is real data; " + (f"{ys[1]} to {last} are" if len(ys) > 2 else f"{last} is") + " simulated</b> from it, "
                "school by school, to show what yearly updates make possible. The trends show how the platform works, not what actually "
                "happened in Telangana.")
st.write("")

# measure -> (label, higher is worse? [None = neutral], format, unit). The same formulas are used for the state, districts and mandals.
AREA_MEASURES = {
    "pct_single_teacher": ("Single-teacher schools (%)", True, ".1f", "%"),
    "teacher_shortfall_govt": ("Teachers short of RTE norm (govt)", True, ",.0f", ""),
    "pct_high_risk": ("Government schools at high risk (%)", True, ".1f", "%"),
    "avg_risk_score": ("Average School Risk Index (govt, 0-100)", True, ".1f", ""),
    "avg_infrastructure_score": ("Infrastructure score (0-100)", False, ".1f", ""),
    "pct_girls_without_toilet": ("Schools with no girls' washroom (%)", True, ".1f", "%"),
    "pct_no_electricity": ("Schools without electricity (%)", True, ".1f", "%"),
    "pupil_teacher_ratio": ("Pupil-teacher ratio", True, ".1f", ""),
    "students": ("Students", None, ",.0f", ""),
    "teachers": ("Teachers", False, ",.0f", ""),
    "pct_students_in_govt": ("Students in government schools (%)", None, ".1f", "%"),
    "pct_schools_flagged": ("Schools with data problems (%)", True, ".1f", "%"),
}


@st.cache_data(show_spinner=False)
def summarise(keys: tuple) -> pd.DataFrame:
    """Area measures per year for any grouping of schools (state, district or mandal), from the school-year table."""
    q = p.assign(active=p.enrolment > 0, gov_active=p.is_government & (p.enrolment > 0), flagged=p.n_flags > 0,
                 high=p.risk_tier.eq("High"), rated=p.risk_tier.notna())
    a = q[q.active]
    ga = a[a.is_government]
    by = list(keys) + ["year"]
    out = pd.DataFrame({
        "students": a.groupby(by).enrolment.sum(), "teachers": a.groupby(by).teachers.sum(),
        "pct_single_teacher": 100 * a.groupby(by).is_single_teacher.mean(),
        "teacher_shortfall_govt": ga.groupby(by).teacher_shortfall.sum(),
        "pct_high_risk": 100 * ga.groupby(by).high.mean(), "avg_risk_score": ga.groupby(by).risk_score.mean(),
        "avg_infrastructure_score": a.groupby(by).infrastructure_score.mean(),
        "pct_girls_without_toilet": 100 * a.groupby(by).girls_without_toilet.mean(),
        "pct_no_electricity": 100 * (1 - a.groupby(by).has_electricity.mean()),
        "pct_students_in_govt": 100 * ga.groupby(by).enrolment.sum() / a.groupby(by).enrolment.sum(),
        "pct_schools_flagged": 100 * q.groupby(by).flagged.mean(),
    })
    out["pupil_teacher_ratio"] = out.students / out.teachers
    return out.reset_index()


state = summarise(()).set_index("year").loc[ys]

# ---- headline: the state, first year vs latest
def delta(k, fmt, unit):
    v0, v1 = state[k].iloc[0], state[k].iloc[-1]
    worse = AREA_MEASURES[k][1]
    d = v1 - v0
    good = None if worse is None or round(d, 6) == 0 else ((d < 0) if worse else (d > 0))
    colour = INK_SOFT if good is None else (BETTER_C if good else WORSE_C)
    word = "" if good is None else (" better" if good else " worse")
    return (f"<span style='color:{colour};font-weight:700'>{'▲' if d > 0 else '▼'} {num(abs(d), fmt)}{unit}{word}</span> since {first}",
            "blue" if good is None else ("green" if good else "red"))

items = []
for k, lab, ico, fmt, unit, val in [
    ("students", "Students", "users", ",.0f", "", compact),
    ("teachers", "Teachers", "teacher", ",.0f", "", inr),
    ("pct_high_risk", "Government schools at high risk", "alert", ".1f", " pts", lambda v: f"{v:.1f}%"),
    ("pct_single_teacher", "Single-teacher schools", "user-x", ".1f", " pts", lambda v: f"{v:.1f}%"),
    ("pct_girls_without_toilet", "Schools with no girls' washroom", "warn", ".1f", " pts", lambda v: f"{v:.1f}%"),
    ("avg_infrastructure_score", "Infrastructure score", "school", ".1f", " pts", lambda v: f"{v:.1f}/100")]:
    sub, tone = delta(k, fmt, unit)
    items.append(dict(label=lab, value=val(state[k].iloc[-1]), icon=ico, sub=sub, tone=tone))
st.markdown(f"<div class='minihead' style='margin:0 0 10px'>Telangana in {last}, compared with {first}</div>", unsafe_allow_html=True)
kpis(items, cols=3)
st.write("")


# ---- the explorer
GREENS = ["#2f9e6f", "#58b48f", "#8fcfae", "#1f7a55", "#a9dcc1", "#46a77f"]     # improved lines, distinct shades
CORALS = ["#d1493f", "#e3736a", "#f0a39c", "#b23a31", "#f5bdb7", "#e88d85"]     # worse lines
BLUES = ["#3f6fd1", "#5b8def", "#9cbcf6", "#2f55a8", "#c3d6fb", "#7aa3ef"]      # neutral measures


def verdict(v: pd.Series, worse):
    """+1 improved, -1 worse, 0 unchanged / neutral measure."""
    d = v.dropna()
    if worse is None or len(d) < 2 or round(d.iloc[-1] - d.iloc[0], 6) == 0:
        return 0
    return 1 if (d.iloc[-1] < d.iloc[0]) == worse else -1


def hex_rgba(h, a):
    return f"rgba({int(h[1:3], 16)},{int(h[3:5], 16)},{int(h[5:7], 16)},{a})"


def trend_chart(series: dict[str, pd.Series], fmt: str, unit: str, worse, reference: pd.Series | None, height=440):
    """Green lines improved since the first year, coral lines got worse; blue for measures that are neither good nor bad."""
    fig = go.Figure()
    fig.add_vrect(x0=0.5, x1=len(ys) - 0.5, fillcolor=SIM_BAND, line_width=0, layer="below")
    fig.add_annotation(x=(len(ys) - 1) / 2 + 0.5, y=1, yref="paper", text="simulated years", showarrow=False, yanchor="top",
                       font=dict(size=11, color="#8b7cf0"))
    single = len(series) == 1
    allv = pd.concat([*(s_ for s_ in series.values()), *([reference] if reference is not None else [])])
    lo, hi = float(np.nanmin(allv)), float(np.nanmax(allv))
    span = (hi - lo) or abs(hi) * 0.2 or 1
    labels = []
    if reference is not None:
        fig.add_scatter(x=ys, y=reference.values, mode="lines", name="Telangana", line=dict(color=STATE_C, width=2.5, dash="dot", shape="spline"),
                        hovertemplate="Telangana: %{y:" + fmt + "}" + unit + "<extra></extra>")
        labels.append(("Telangana", reference.iloc[-1], INK_SOFT, ""))
    used = {1: 0, -1: 0, 0: 0}
    for name, v in series.items():
        vd = verdict(v, worse)
        palette = GREENS if vd == 1 else (CORALS if vd == -1 else BLUES)
        colr = palette[used[vd] % len(palette)]; used[vd] += 1
        fig.add_scatter(x=ys, y=v.values, mode="lines+markers" + ("+text" if single else ""), name=name, connectgaps=False,
                        line=dict(color=colr, width=4 if single else 3.5, shape="spline"),
                        marker=dict(size=13 if single else 10, color=colr, line=dict(color="white", width=2.5)),
                        text=[f"<b>{num(x, fmt)}{unit}</b>" for x in v.values] if single else None, textposition="top center",
                        textfont=dict(size=14, color=INK), cliponaxis=False,
                        fill="tozeroy" if single else None, fillcolor=hex_rgba(colr, 0.10),
                        hovertemplate=name + ": <b>%{y:" + fmt + "}" + unit + "</b><extra></extra>")
        d = v.dropna()
        if len(d) >= 2 and not single:
            ch = d.iloc[-1] - d.iloc[0]
            arrow = "▲" if ch > 0 else "▼"
            labels.append((name, d.iloc[-1], colr, f"  {arrow} {num(abs(ch), fmt)}{' pts' if unit == '%' else ''}"))
    if not single:                                   # labels at the right end, nudged apart so they do not overlap
        gap, placed = span * 0.08, []
        for name, v, colr, ch in sorted(labels, key=lambda x: x[1]):
            y = v if not placed or v - placed[-1] >= gap else placed[-1] + gap
            placed.append(y)
            short = name if len(name) <= 22 else name[:21] + "…"
            fig.add_annotation(x=ys[-1], y=y, text=f"<b>{short}</b> {num(v, fmt)}{unit}<span style='font-size:11px'>{ch}</span>",
                               showarrow=False, xanchor="left", xshift=14, font=dict(size=12.5, color=colr))
        top = max(placed + [hi]) + span * 0.15
    else:
        top = hi + span * 0.35
    base = 0 if single and lo >= 0 and lo < span * 2 else lo - span * 0.15
    tick = ".1f" if span < 6 and "," not in fmt else (",.0f" if "," in fmt else ".0f")
    fig.update_layout(height=height, showlegend=False, hovermode="x unified", margin=dict(l=8, r=30 if single else 250, t=24, b=40),
                      xaxis=dict(type="category", showgrid=False, tickfont=dict(size=13, color=INK)),
                      yaxis=dict(range=[base, top], gridcolor=RULE, nticks=6, tickformat=tick, tickfont=dict(size=11, color=INK_SOFT), zeroline=False))
    return fig


def change_chips(series: dict[str, pd.Series], fmt: str, unit: str, worse):
    """One coloured chip per line: first year -> latest, and whether that is better or worse."""
    html = ""
    for name, v in series.items():
        d = v.dropna()
        if len(d) < 2:
            continue
        vd = verdict(v, worse)
        fg, bg = {1: ("#15803d", "#e7f6ec"), -1: ("#b42318", "#fdecec"), 0: ("#1d4ed8", "#e8f0fe")}[vd]
        word = {1: "better", -1: "worse", 0: "change"}[vd]
        ch = d.iloc[-1] - d.iloc[0]
        html += (f"<div class='tchip' style='background:{bg};border-color:{fg}33'><b>{name}</b>"
                 f"<span>{num(d.iloc[0], fmt)}{unit} → <b>{num(d.iloc[-1], fmt)}{unit}</b></span>"
                 f"<em style='color:{fg}'>{'▲' if ch > 0 else '▼'} {num(abs(ch), fmt)}{' pts' if unit == '%' else ''} {word}</em></div>")
    if html:
        st.markdown(f"<div class='tchips'>{html}</div>", unsafe_allow_html=True)


with card("Explore a trend", "Choose what to look at and what to compare. Every line is one area.", "trend", "brand"):
    c = st.columns([1.3, 1.6])
    level = c[0].segmented_control("Compare", ["State", "Districts"], default="Districts", key="tr_level")
    level = level or "Districts"
    measures = AREA_MEASURES
    k = c[1].selectbox("Measure", list(measures), format_func=lambda m: measures[m][0], key="tr_measure")
    lab, worse, fmt, unit = measures[k]
    series, ref = {}, None
    districts = sorted(p.district.unique())

    if level == "State":
        series = {"Telangana": state[k]}
    elif level == "Districts":
        d = summarise(("district",)).pivot(index="year", columns="district", values=k).loc[ys]
        default = (d.loc[first].sort_values(ascending=not worse if worse is not None else False).index[:3].tolist())
        pick = st.multiselect("Districts (up to 6)", districts, default=default, max_selections=6, key="tr_d")
        series = {x: d[x] for x in pick}
        ref = state[k] if "," not in fmt else None      # a state total is not comparable with district totals

    if not series:
        st.markdown("<span class='muted'>Pick at least one to draw the chart.</span>", unsafe_allow_html=True)
    else:
        chart(trend_chart(series, fmt, unit, worse, ref))
        change_chips(series, fmt, unit, worse)
        better = "" if worse is None else (" Lower is better." if worse else " Higher is better.")
        refline = "The dotted line is the Telangana average." if level == "Districts" and ref is not None else ""
        how = ("Each line is one district; the label on the right gives its " + last + " value and the change since " + first + "."
               if level == "Districts" else "The line shows the whole state; each point is labelled with its value.")
        st.markdown(f"<div class='explain'>{how}{better} {refline} "
                    f"<i style='background:{BETTER_C}'></i><b>Green</b> = better than in {first}, <i style='background:{WORSE_C}'></i><b>coral</b> = worse"
                    + (", blue = a measure that is neither good nor bad" if worse is None else "") + ". The shaded part is simulated.</div>", unsafe_allow_html=True)
        tbl = pd.DataFrame(series).T[ys]
        tbl[f"Change since {first}"] = tbl[last] - tbl[first]
        with st.expander("See the numbers"):
            st.dataframe(tbl.round(1), width="stretch")
st.write("")

with card("District-wise performance comparison", f"Every district in {first} and in {last}, sorted from most improved to least", "ruler", "teal"):
    opts = [k for k in AREA_MEASURES if AREA_MEASURES[k][1] is not None]
    k = st.selectbox("Measure", opts, format_func=lambda k: AREA_MEASURES[k][0], key="dumbbell")
    lab, worse, fmt, unit = AREA_MEASURES[k]
    w = summarise(("district",)).pivot(index="district", columns="year", values=k)[[first, last]].dropna()
    w["d"] = w[last] - w[first]
    w["gain"] = -w.d if worse else w.d                     # positive = improved
    w = w.sort_values("gain")                              # most improved at the top of the chart
    cols = [BETTER_C if g > 0 else (WORSE_C if g < 0 else STATE_C) for g in w.gain]
    fig = go.Figure()
    for i, (dname, r) in enumerate(w.iterrows()):
        fig.add_shape(type="line", x0=r[first], x1=r[last], y0=dname, y1=dname, line=dict(color=cols[i], width=4), layer="below")
    fig.add_scatter(x=w[first], y=w.index, mode="markers", name=first, marker=dict(size=11, color="white", line=dict(color="#8b93a7", width=2)),
                    hovertemplate="<b>%{y}</b><br>" + first + ": %{x:" + fmt + "}" + unit + "<extra></extra>")
    fig.add_scatter(x=w[last], y=w.index, mode="markers", name=last, marker=dict(size=12, color=cols, line=dict(color="white", width=1.5)),
                    hovertemplate="<b>%{y}</b><br>" + last + ": %{x:" + fmt + "}" + unit + "<extra></extra>")
    fig.add_scatter(x=np.maximum(w[first], w[last]), y=w.index, mode="text", text=[f"{'+' if d > 0 else '−'}{num(abs(d), fmt)}{' pts' if unit == '%' else unit}" for d in w.d],
                    textposition="middle right", textfont=dict(size=11.5, color=INK_SOFT), hoverinfo="skip", cliponaxis=False)
    lo, hi = w[[first, last]].min().min(), w[[first, last]].max().max()
    fig.update_layout(height=28 * len(w) + 60, showlegend=False, margin=dict(l=180, r=60, t=10, b=30),
                      xaxis=dict(gridcolor=RULE, range=[lo - (hi - lo) * 0.05, hi + (hi - lo) * 0.18], tickfont=dict(size=11, color=INK_SOFT),
                                 title=dict(text=lab, font=dict(size=12, color=INK_SOFT))),
                      yaxis=dict(automargin=False, tickfont=dict(size=12.5), gridcolor="rgba(0,0,0,0)"))
    chart(fig)
    best, worst = w.index[-1], w.index[0]
    st.markdown(f"<div class='explain'>Each row is a district: the <b>hollow dot</b> is {first}, the <b>filled dot</b> is {last}, and the "
                f"number is the change. <i style='background:{BETTER_C}'></i><b>Green</b> rows improved, "
                f"<i style='background:{WORSE_C}'></i><b>coral</b> rows got worse. Most improved: <b>{best}</b>; least: <b>{worst}</b>.</div>",
                unsafe_allow_html=True)
