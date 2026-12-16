"""Derive school- and district-level indicators from the clean table.

Usage:  python -m src.features.build [--year 2017-18]
Input:  data/processed/schools_<year>.parquet
Output: data/processed/school_features_<year>.parquet, data/processed/district_summary_<year>.csv

Every indicator is a plain, explainable quantity tied to a norm where one exists:
- Pupil-teacher ratio norms from the RTE Act 2009 Schedule (primary 30:1, upper primary 35:1)
  and RMSA (secondary 30:1).
- "Basic facilities" follow the RTE Schedule list: drinking water, separate functional boys' and
  girls' toilets, electricity, barrier-free access (ramp), boundary wall, playground, library.
"""
from __future__ import annotations
import argparse
from pathlib import Path
import numpy as np, pandas as pd

PTR_NORM = {"primary": 30, "upper_primary": 35, "secondary": 30, "higher_secondary": 30}
FACILITIES = ["has_drinking_water", "boys_toilet_ok", "girls_toilet_ok", "has_electricity",
              "has_ramp", "has_pucca_wall", "has_playground", "has_library"]

def school_features(s: pd.DataFrame) -> pd.DataFrame:
    f = s.copy()
    active = f.enrolment > 0
    # --- staffing
    f["required_teachers"] = sum(np.ceil(f[f"enrol_{st}"] / n) for st, n in PTR_NORM.items())
    f["teacher_shortfall"] = (f.required_teachers - f.teachers).clip(lower=0)
    f["is_single_teacher"] = f.teachers.eq(1) & active
    f["ptr_band"] = pd.cut(f.pupil_teacher_ratio, [0, 30, 45, 60, np.inf],
                           labels=["Within norm (<=30)", "Above norm (30-45)", "High (45-60)", "Severe (>60)"])
    f["share_teachers_prof_qualified"] = (f.teachers_prof_qualified / f.teachers.replace(0, np.nan)).clip(upper=1)
    f["share_teachers_female"] = f.teachers_female / f.teachers.replace(0, np.nan)
    # --- size
    f["is_small_school"] = f.enrolment.between(1, 20)
    # --- infrastructure
    f["students_per_classroom"] = (f.enrolment / f.classrooms.replace(0, np.nan)).where(active).round(1)
    f["share_classrooms_major_repair"] = f.classrooms_major_repair / f.classrooms.replace(0, np.nan)
    f["boys_toilet_ok"] = f.toilets_boys_functional.gt(0) | f.enrol_boys.eq(0)
    f["girls_toilet_ok"] = f.toilets_girls_functional.gt(0) | f.enrol_girls.eq(0)
    f["girls_without_toilet"] = f.enrol_girls.gt(0) & f.toilets_girls_functional.eq(0)
    f["has_pucca_wall"] = f.boundary_wall.eq("Pucca")
    f["has_drinking_water"] = f.has_drinking_water.astype("boolean").fillna(False).astype(bool)
    f["facilities_present"] = f[FACILITIES].sum(axis=1)
    f["infrastructure_score"] = (100 * f.facilities_present / len(FACILITIES)).round(1)
    # --- equity / inclusion
    for g in ["girls", "sc", "st", "cwsn"]:
        f[f"share_{g}"] = (f[f"enrol_{g}"] / f.enrolment).where(active).round(3)
    # --- learning (Class 5/8 board-style results; only where reported & consistent)
    f["learning_above60"] = f[["c5_above60_rate", "c8_above60_rate"]].mean(axis=1)
    # --- transition proxy: Class 1 vs Class 5 cohort size (cross-section, so only indicative)
    f["c5_to_c1_ratio"] = (f.enrol_c5 / f.enrol_c1.replace(0, np.nan)).where(f.lowest_class.eq(1) & f.highest_class.ge(5)).round(2)
    return f

def district_summary(f: pd.DataFrame) -> pd.DataFrame:
    a = f[f.enrolment > 0]
    g = a.groupby("district")
    d = pd.DataFrame({
        "schools": f.groupby("district").size(),
        "active_schools": g.size(),
        "students": g.enrolment.sum(),
        "teachers": g.teachers.sum(),
        "pct_government_schools": 100 * g.is_government.mean(),
        "pct_students_in_govt": 100 * a.enrolment.where(a.is_government, 0).groupby(a.district).sum() / g.enrolment.sum(),
        "pupil_teacher_ratio": g.enrolment.sum() / g.teachers.sum(),
        "pct_single_teacher": 100 * g.is_single_teacher.mean(),
        "pct_small_schools": 100 * g.is_small_school.mean(),
        "teacher_shortfall_govt": a[a.is_government].groupby("district").teacher_shortfall.sum(),
        "avg_infrastructure_score": g.infrastructure_score.mean(),
        "pct_girls_without_toilet": 100 * g.girls_without_toilet.mean(),
        "pct_no_electricity": 100 * (1 - g.has_electricity.mean()),
        "pct_girls": 100 * g.enrol_girls.sum() / g.enrolment.sum(),
        "pct_st": 100 * g.enrol_st.sum() / g.enrolment.sum(),
        "pct_sc": 100 * g.enrol_sc.sum() / g.enrolment.sum(),
        "pct_schools_flagged": 100 * f.groupby("district").n_flags.apply(lambda x: (x > 0).mean()),
    })
    d["schools_zero_enrolment"] = d.schools - d.active_schools
    return d.round(1).sort_values("students", ascending=False)

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--year", default="2017-18"); ap.add_argument("--dir", default="data/processed")
    a = ap.parse_args(); p = Path(a.dir)
    f = school_features(pd.read_parquet(p / f"schools_{a.year}.parquet"))
    f.to_parquet(p / f"school_features_{a.year}.parquet")
    d = district_summary(f); d.to_csv(p / f"district_summary_{a.year}.csv")
    print(f"{len(f):,} schools x {f.shape[1]} columns; {len(d)} districts")
    print(d[["students", "pupil_teacher_ratio", "pct_single_teacher", "avg_infrastructure_score",
             "pct_girls_without_toilet", "teacher_shortfall_govt"]].to_string())

if __name__ == "__main__":
    main()
