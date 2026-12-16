import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))  # lets the page run on its own too
import pandas as pd
import streamlit as st
from common import load, selected_year, years, is_simulated
from theme import inr, compact, header, card, key_findings, BETTER, INK_SOFT

# Every number, and which districts are named, is computed from the year picked in the sidebar.
# From the second year on, each finding also shows the change since the year before.
year = selected_year()
ys = years(); prev_year = ys[ys.index(year) - 1] if ys.index(year) > 0 else None


def facts(year):
    f, d, flags = load(year)
    a = f[f.enrolment > 0]; g = a[a.is_government]; one = g[g.is_single_teacher]
    fl = flags[~flags.flag.isin(["classroom_count_mismatch"])]
    if "check" in fl: fl = fl[fl.check == "single-year"]          # same rules every year, so years compare fairly
    st_in_one, st_all = one.enrol_st.sum(), g.enrol_st.sum()
    worst = d.pct_single_teacher.sort_values(ascending=False)
    return dict(
        f=f, d=d, a=a, g=g, one=one, fl=fl, worst=worst,
        single=g.is_single_teacher.sum(), single_children=one.enrolment.sum(), ptr_ok=g.pupil_teacher_ratio.le(30).mean(),
        shortfall=int(g.teacher_shortfall.sum()), short_schools=(g.teacher_shortfall > 0).sum(),
        worst1=worst.iloc[0], worst2=worst.iloc[1], state_single=100 * a.is_single_teacher.mean(),
        st_share_one=one.enrol_st.sum() / max(one.enrolment.sum(), 1), st_share_g=st_all / g.enrolment.sum(),
        st_ratio=(st_in_one / st_all) / ((one.enrolment.sum() - st_in_one) / (g.enrolment.sum() - st_all)),
        no_toilet=a.girls_without_toilet.sum(), no_toilet_girls=a[a.girls_without_toilet].enrol_girls.sum(),
        ramp=g.has_ramp.mean(), wall=g.has_pucca_wall.mean(), playground=g.has_playground.mean(), water=g.has_drinking_water.mean(),
        small=g.is_small_school.sum(), small_children=g[g.is_small_school].enrolment.sum(),
        bad_records=fl.school_code.nunique(), ptr100=(fl.flag == "ptr_over_100").sum(), zero=(fl.flag == "zero_enrolment").sum())


now = facts(year)
before = facts(prev_year) if prev_year else None


def change(key, lower_is_better=True, pct=False):
    """'▼ 312 since 2018-19' in green if better, coral if worse; nothing for the first year."""
    if before is None:
        return None
    d = now[key] - before[key]
    if abs(d) < (0.005 if pct else 0.5):
        return f"<span style='color:{INK_SOFT}'>no change since {prev_year}</span>"
    good = (d < 0) == lower_is_better
    colour = BETTER if good else "#d1493f"
    txt = f"{abs(d) * 100:.0f} pts" if pct else inr(abs(d))
    return f"<span style='color:{colour}'>{'▲' if d > 0 else '▼'} {txt} since {prev_year}</span>"


f, d, a, g, one = now["f"], now["d"], now["a"], now["g"], now["one"]
w1, w2 = now["worst"].index[0], now["worst"].index[1]
tribal = d.loc[[w1, w2], "pct_st"].min() > d.pct_st.median()
real = "real " if not is_simulated(year) else ""
header("Key findings", f"What the {real}{year} school data says, in plain terms. Every number, and which districts are named, is "
       f"worked out from the {inr(len(f))} school records" + (f", with the change since {prev_year}." if prev_year else "."))
st.write("")

with card("Teachers", "", "teacher", "red"):
    key_findings([
        dict(stat=inr(now["single"]), change=change("single"), tone="red", title="Government schools run by a single teacher",
             body=f"One teacher handles every class in these schools, for {inr(now['single_children'])} children in total. "
                  f"Yet {now['ptr_ok']:.0%} of government schools have enough teachers for their students.",
             why="The state is not short of teachers overall; they are posted unevenly. Moving teachers could fix much of this without new hiring."),
        dict(stat=inr(now["shortfall"]), change=change("shortfall"), tone="amber", title="More teachers needed to meet RTE norms",
             body=f"Spread across {inr(now['short_schools'])} short-staffed government schools, judged against the RTE limit of "
                  "30 students per teacher in primary and 35 in upper primary.",
             why="This is the size of the gap a redeployment plan would need to close."),
    ])
st.write("")
with card("Where the gaps are worst", "", "ruler", "amber"):
    key_findings([
        dict(stat=f"{now['worst1']:.0f}%", tone="amber", title=f"of schools in {w1} have one teacher, the highest of any district",
             body=f"{w2} follows at {now['worst2']:.0f}%. The state average is {now['state_single']:.0f}%.",
             why=("Both districts have a large share of ST (tribal) students; " if tribal else "") +
                 "the staffing gap is concentrated in a few districts, not spread evenly."),
        dict(stat=f"{now['st_share_one']:.0%}", tone="red", title="of children in single-teacher schools are ST",
             body=f"Across all government schools the share of ST children is {now['st_share_g']:.0%}.",
             why=f"An ST child in a government school is about {now['st_ratio']:.1f} times as likely as other children to be in a school with only one teacher."),
    ])
st.write("")
with card("Facilities", "", "school", "teal"):
    key_findings([
        dict(stat=inr(now["no_toilet"]), change=change("no_toilet"), tone="red", title="Schools where girls have no working washroom",
             body=f"{inr(now['no_toilet_girls'])} girls study in these schools.",
             why="Lack of a usable washroom is widely cited as a reason girls miss or leave school, and it is a relatively cheap gap to close."),
        dict(stat=f"{now['ramp']:.0%}", change=change("ramp", lower_is_better=False, pct=True), tone="teal", title="of government schools have a ramp",
             body=f"Only {now['wall']:.0%} have a pucca boundary wall and {now['playground']:.0%} a playground, "
                  f"while drinking water ({now['water']:.0%}) is almost everywhere.",
             why="Basic access for children with disabilities and school safety lag far behind other facilities."),
    ])
st.write("")
with card("Small schools and data quality", "", "database", "brand"):
    key_findings([
        dict(stat=inr(now["small"]), change=change("small"), tone="blue", title="Government schools with 20 or fewer students",
             body=f"Together they teach {inr(now['small_children'])} children.",
             why="Very small schools are costly to staff fully; they are candidates for clustering or extra support, not closure by default."),
        dict(stat=inr(now["bad_records"]), change=change("bad_records"), tone="brand", title="Schools whose records contradict themselves",
             body=f"For example {inr(now['ptr100'])} report over 100 students per teacher, and "
                  f"{inr(now['zero'])} report no students at all.",
             why="Decisions are only as good as the data. These records should be checked before funds or teachers are moved."),
    ])
