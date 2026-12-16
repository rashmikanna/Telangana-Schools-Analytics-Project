"""Shared data loading and labels for the Streamlit app."""
from __future__ import annotations
import subprocess, sys
from pathlib import Path
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
BASE_YEAR = "2017-18"          # the real public data; later years are simulated from it (see src/simulate)
P = ROOT / "data" / "processed"

# district indicator -> (label, higher is worse? [None = neutral], number format)
INDICATORS = {
    "pct_high_risk": ("% of government schools at high risk", True, ".1f"),
    "pct_single_teacher": ("% single-teacher schools", True, ".1f"),
    "teacher_shortfall_govt": ("Teachers short of RTE norm (govt)", True, ",.0f"),
    "pupil_teacher_ratio": ("Pupil-teacher ratio", True, ".1f"),
    "pct_small_schools": ("% schools with 20 or fewer students", True, ".1f"),
    "avg_infrastructure_score": ("Infrastructure score (0-100)", False, ".1f"),
    "pct_girls_without_toilet": ("% schools with no girls' washroom", True, ".1f"),
    "pct_no_electricity": ("% schools without electricity", True, ".1f"),
    "pct_schools_flagged": ("% schools with data-quality flags", True, ".1f"),
    "pct_st": ("% ST students", None, ".1f"),
    "pct_sc": ("% SC students", None, ".1f"),
    "pct_girls": ("% girls", None, ".1f"),
    "pct_students_in_govt": ("% students in government schools", None, ".1f"),
    "students": ("Students", None, ",.0f"),
    "schools": ("Schools", None, ",.0f"),
}
LABELS = {k: v[0] for k, v in INDICATORS.items()} | {"teachers": "Teachers", "active_schools": "Schools with students",
          "pct_government_schools": "% government schools", "schools_zero_enrolment": "Schools with no students"}
DRIVER_LABELS = {
    "teacher_shortfall": "Teacher shortfall", "single_teacher": "Single teacher", "pupil_teacher": "High pupil-teacher ratio",
    "infrastructure": "Missing basic facilities", "girls_toilet": "No girls' washroom", "classroom_repair": "Classrooms need repair",
    "crowding": "Crowded classrooms", "learning": "Low learning results",
}
FLAG_LABELS = {   # plain-language names for rule-check problems
    "classroom_count_mismatch": "Classroom numbers don't add up",
    "ptr_over_100": "Over 100 students per teacher",
    "zero_enrolment": "No students recorded",
    "duplicate_name_in_village": "Same name as another school in the village",
    "exam_c5_inconsistent": "Class 5 exam: more passed than sat it",
    "exam_c8_inconsistent": "Class 8 exam: more passed than sat it",
    "cwsn_exceeds_enrolment": "More special-needs children than pupils in a class",
    "no_teacher": "Students recorded but no teachers",
    "enrolment_outside_class_range": "Students in classes the school doesn't teach",
    "invalid_establishment_year": "Impossible year founded",
    "invalid_non_teaching_days": "Impossible number of non-teaching days",
    "invalid_pincode": "Invalid pincode",
    # year-on-year checks (only possible from the second year on)
    "enrolment_jump": "Enrolment doubled or halved since last year",
    "teachers_jump": "Teacher count changed sharply since last year",
    "classrooms_jump": "Classrooms changed sharply since last year",
    "toilets_jump": "Washroom count changed sharply since last year",
    "established_year_changed": "Year founded differs from last year",
    "management_changed": "Switched between government and private",
    "unchanged_from_last_year": "Enrolment identical to last year (copied?)",
}
POSSIBLY_REAL = {   # flags where the record may well be right: shown as "Needs a look", not "Definite error"
    "zero_enrolment", "duplicate_name_in_village", "enrolment_jump", "teachers_jump", "classrooms_jump", "toilets_jump",
    "management_changed", "unchanged_from_last_year"}
ANOMALY_LABELS = {   # plain-language names for what the unusual-record model found most extreme
    "students_vs_teachers": "Unusual number of students for its teachers",
    "students_vs_classrooms": "Unusual number of students for its classrooms",
    "toilets_vs_students": "Unusual number of washrooms for its size",
    "computers_vs_students": "Unusual number of computers for its size",
    "books_vs_students": "Unusual number of library books for its size",
    "teachers_vs_classes": "Unusual number of teachers for its classes",
    "c1_vs_c5": "Class 1 and Class 5 sizes don't fit together",
}

def _run(*args):
    subprocess.run([sys.executable, "-m", *args], cwd=ROOT, check=True)

@st.cache_resource(show_spinner="Preparing the data for every year (first run only, about 2 minutes)…")
def ensure_built():
    """Build whatever is missing: the 2017-18 tables, then the simulated later years and the trend tables."""
    if not (P / f"school_scores_{BASE_YEAR}.parquet").exists():
        for module in ("src.pipeline.clean", "src.features.build", "src.models.run"):
            _run(module, "--year", BASE_YEAR)
    # scores built by an older version (tier was called "Elevated" before it became "Medium") are rebuilt
    scores = P / f"school_scores_{BASE_YEAR}.parquet"
    if "Medium" not in set(pd.read_parquet(scores, columns=["risk_tier"]).risk_tier.dropna().unique()):
        _run("src.models.run", "--year", BASE_YEAR)
    if not (P / "panel.parquet").exists():
        _run("src.pipeline.run_all", "--simulate")
    return True

def years() -> list[str]:
    ensure_built()
    return sorted(p.stem.removeprefix("school_scores_") for p in P.glob("school_scores_*.parquet"))

def selected_year() -> str:
    ys = years()
    y = st.session_state.get("year")
    return y if y in ys else (BASE_YEAR if BASE_YEAR in ys else ys[0])

def is_simulated(year: str) -> bool:
    return year != BASE_YEAR

@st.cache_data(show_spinner=False)
def _load(year: str):
    f = pd.read_parquet(P / f"school_features_{year}.parquet")
    s = pd.read_parquet(P / f"school_scores_{year}.parquet")
    f = f.join(s[[c for c in s.columns if c not in f.columns]])
    d = pd.read_csv(P / f"district_summary_{year}.csv", index_col=0)
    gov = f[f.risk_tier.notna()]
    d["pct_high_risk"] = (100 * gov.groupby("district").risk_tier.apply(lambda x: (x == "High").mean())).round(1)
    flags = pd.read_csv(P / f"flags_{year}.csv", dtype={"school_code": str})
    return f, d, flags

def load(year: str | None = None):
    """School table, district table and data-problem flags for one year (default: the year picked in the sidebar)."""
    ensure_built()
    return _load(year or selected_year())

@st.cache_data(show_spinner=False)
def load_panel() -> pd.DataFrame:
    ensure_built()
    return pd.read_parquet(P / "panel.parquet")

@st.cache_data(show_spinner=False)
def load_trends() -> pd.DataFrame:
    ensure_built()
    return pd.read_csv(P / "district_trends.csv")

@st.cache_data(show_spinner=False)
def load_changes(year: str) -> pd.DataFrame:
    p = P / f"changes_{year}.csv"
    return pd.read_csv(p, dtype={"school_code": str}) if p.exists() else pd.DataFrame()
