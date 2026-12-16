"""Combine all processed years into trend tables.

Usage:  python -m src.features.panel
Output: data/processed/panel.parquet            one row per school per year (same school code every year)
        data/processed/district_trends.csv      one row per district per year, plus a "Telangana" row per year
"""
from __future__ import annotations
from pathlib import Path
import pandas as pd
from .build import district_summary

P = Path("data/processed")
KEEP = ["school_name", "district", "mandal", "management_group", "is_government", "enrolment", "enrol_boys",
        "enrol_girls", "teachers", "is_single_teacher", "teacher_shortfall", "pupil_teacher_ratio",
        "infrastructure_score", "girls_without_toilet", "has_electricity", "has_ramp", "has_pucca_wall",
        "has_library", "is_small_school", "n_flags"] + [f"enrol_c{i}" for i in range(1, 13)]


def years() -> list[str]:
    return sorted(p.stem.removeprefix("school_scores_") for p in P.glob("school_scores_*.parquet"))


def with_risk(f: pd.DataFrame, s: pd.DataFrame) -> pd.DataFrame:
    return f.join(s[["risk_score", "risk_tier", "is_anomaly"]])


def district_rows(f: pd.DataFrame) -> pd.DataFrame:
    d = district_summary(f)
    gov = f[f.risk_tier.notna()]
    d["high_risk_schools"] = gov.groupby("district").risk_tier.apply(lambda x: (x == "High").sum())
    d["pct_high_risk"] = (100 * gov.groupby("district").risk_tier.apply(lambda x: (x == "High").mean())).round(1)
    d["avg_risk_score"] = gov.groupby("district").risk_score.mean().round(1)
    return d


def main():
    panel, trends = [], []
    for y in years():
        f = with_risk(pd.read_parquet(P / f"school_features_{y}.parquet"), pd.read_parquet(P / f"school_scores_{y}.parquet"))
        panel.append(f[KEEP + ["risk_score", "risk_tier", "is_anomaly"]].assign(year=y))
        d = district_rows(f)
        state = district_rows(f.assign(district="Telangana"))
        trends.append(pd.concat([d, state]).assign(year=y))
    pn = pd.concat(panel); pn.index.name = "school_code"
    pn.reset_index().to_parquet(P / "panel.parquet", index=False)
    t = pd.concat(trends); t.index.name = "district"
    t.reset_index().to_csv(P / "district_trends.csv", index=False)
    s = t.loc["Telangana"].set_index("year")
    print(f"panel: {len(pn):,} school-years over {len(years())} years")
    print(s[["schools", "students", "teachers", "pct_single_teacher", "avg_infrastructure_score",
             "pct_girls_without_toilet", "high_risk_schools", "pct_schools_flagged"]].to_string())


if __name__ == "__main__":
    main()
