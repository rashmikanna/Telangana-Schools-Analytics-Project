import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))  # lets the page run on its own too
import pandas as pd
import streamlit as st
from common import load, selected_year, is_simulated, load_changes, FLAG_LABELS, ANOMALY_LABELS, POSSIBLY_REAL
from theme import inr, header, kpis, card, hbar, district_map, chart, icon, TONES

ERROR, LOOK = "Definite error", "Needs a look"
ERROR_C, LOOK_C = "#e3736a", "#e5a93c"          # status colours: red = definitely wrong, amber = worth checking

year = selected_year()
f, d, flags = load(year)
header("Data verification", "Some school records contain mistakes. This page lists them so mandal education officers can check and "
       "correct them before the numbers are used for decisions.")
st.write("")

# what the two kinds of problem mean
st.markdown(f"""<div class='kf'>
<div class='item' style='--bg:#fdecec;--fg:#b42318'><h4 style='display:flex;gap:10px;align-items:center;font-size:1.15rem!important'>{icon('warn', '#b42318', 22)}{ERROR}</h4>
<p>Two values in the record contradict each other, so at least one of them must be wrong. For example, more children passed an exam
than sat it, or students are recorded but no teachers.</p></div>
<div class='item' style='--bg:#fff4e0;--fg:#b45309'><h4 style='display:flex;gap:10px;align-items:center;font-size:1.15rem!important'>{icon('alert', '#b45309', 22)}{LOOK}</h4>
<p>The record may be right, but it looks odd: no students at all, a big jump since last year, a record identical to last year's, or something
a model found very unusual compared with every other school (such as 1,000 students with one teacher). Someone who knows the school should check.</p></div></div>""", unsafe_allow_html=True)
st.write("")

if "check" not in flags: flags = flags.assign(check="single-year")
CHECK_NAMES = {"single-year": "This year's record", "year-on-year": "Compared with last year", "model": "Unusual-record model"}
rule = flags.assign(issue=flags.flag.map(FLAG_LABELS), source=flags.flag.map(lambda k: LOOK if k in POSSIBLY_REAL else ERROR))[
    ["school_code", "flag", "issue", "source", "check"]]
an = f[f.is_anomaly == True]
model = pd.DataFrame({"school_code": an.index, "flag": "model", "issue": an.anomaly_reason.map(ANOMALY_LABELS).values, "source": LOOK,
                      "check": "model"})
q = pd.concat([rule, model]).join(f[["school_name", "district", "mandal", "management_group", "enrolment", "teachers"]], on="school_code")

with card("Filters", "", "ruler"):
    c = st.columns([1, 1.3, 1])
    dist = c[0].selectbox("District", ["All districts"] + sorted(q.district.dropna().unique()))
    src = c[1].multiselect("Show", [ERROR, LOOK], default=[ERROR, LOOK])
    c[2].write("")
    hide = c[2].toggle("Hide classroom-count slips", value=True,
                       help="The most common problem (38% of schools). It is usually a slip when filling in the form, not an urgent error.")
base = q[q.source.isin(src)]
if hide: base = base[base.flag != "classroom_count_mismatch"]
x = base[base.district == dist] if dist != "All districts" else base
st.write("")
kpis([dict(label="Problems to check", value=inr(len(x)), icon="database", tone="brand"),
      dict(label="Schools affected", value=inr(x.school_code.nunique()), icon="warn", tone="amber"),
      dict(label="Students in those schools", value=inr(x.drop_duplicates("school_code").enrolment.sum()), icon="users", tone="blue")])
st.write("")

l, r = st.columns([1.35, 1], gap="medium")
with l:
    with card("What kinds of problems were found", "Number of records with each problem", "database", "brand"):
        cnt = x.groupby(["issue", "source"]).size().reset_index(name="n").sort_values("n", ascending=False)
        if cnt.empty:
            st.markdown("<span class='muted'>No problems match these filters.</span>", unsafe_allow_html=True)
        else:
            chart(hbar(cnt.set_index("issue").n, "Records", [ERROR_C if s == ERROR else LOOK_C for s in cnt.source], ",.0f"))
        st.markdown(f"<div class='explain'>Each bar is one kind of problem; the longer the bar, the more school records have it. "
                    f"<i style='background:{ERROR_C}'></i><b>Red</b> = definite error, <i style='background:{LOOK_C}'></i><b>amber</b> = "
                    "needs a look.</div>", unsafe_allow_html=True)
with r:
    with card("Where the problems are", "Share of each district's schools with at least one problem shown here", "warn", "amber"):
        share = (100 * base.groupby("district").school_code.nunique() / f.groupby("district").size()).reindex(d.index).fillna(0)
        chart(district_map(share, "% of schools with a problem", True, ".0f", height=470))
        st.markdown("<div class='explain'>Darker districts have a larger share of schools whose records need checking. "
                    "The map follows the filters above (except the district choice).</div>", unsafe_allow_html=True)

with card("List of records to check", "Send this to mandal officers. Nothing is changed automatically: a wrong value is left out of the analysis until it is corrected.",
          "shield", "green"):
    order = x.assign(_o=x.source.ne(ERROR)).sort_values(["_o", "district", "mandal"])
    out = order[["school_name", "district", "mandal", "issue", "source", "check", "enrolment", "teachers"]].assign(
        check=lambda d: d.check.map(CHECK_NAMES)).rename(columns={
        "school_name": "School", "district": "District", "mandal": "Mandal", "issue": "Problem", "source": "Type", "check": "Found by",
        "enrolment": "Students", "teachers": "Teachers"})
    out.index = order.school_code.values; out.index.name = "UDISE code"
    st.dataframe(out, width="stretch", height=420)
    st.download_button("Download list (CSV)", out.to_csv().encode(), "records_to_check.csv", "text/csv", icon=":material/download:")

ch = load_changes(year)
if not ch.empty:
    gone, new = ch[ch.change == "Not in this year's data"], ch[ch.change != "Not in this year's data"]
    if dist != "All districts":
        gone, new = gone[gone.district == dist], new[new.district == dist]
    with card("Schools that appeared or disappeared", f"Compared with last year: {inr(len(gone))} school codes are missing this year and "
              f"{inr(len(new))} are new", "school", "brand"):
        st.markdown("<div class='explain'>A missing code usually means the school closed or merged with another, but it can also mean the school "
                    "did not submit its data. Mandal officers should confirm which. New codes should be real new schools.</div>", unsafe_allow_html=True)
        show = ch[ch.school_code.isin(set(gone.school_code) | set(new.school_code))].rename(columns={
            "school_code": "UDISE code", "school_name": "School", "district": "District", "mandal": "Mandal", "management_group": "Management",
            "enrolment": "Students (last record)", "change": "Change"}).set_index("UDISE code")
        st.dataframe(show, width="stretch", height=320)
