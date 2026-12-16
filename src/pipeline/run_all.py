"""Yearly pipeline: process every year's upload in order, the same way each time.

Usage:  python -m src.pipeline.run_all [--simulate]

Each year's submission sits in its own folder with the same 11 UDISE files:
    data/raw/                 2017-18 (real public data)
    data/uploads/<year>/      later years (one folder per year)

For every year, in order:
  1. clean     the same rules as always (src/pipeline/clean.py)
  2. compare   with the same schools' records from the year before (src/pipeline/yoy.py)
  3. features  indicators and district summary (src/features/build.py)
  4. score     risk index against the base year, typology, unusual-record model (src/models/run.py)
Then the years are combined into trend tables (src/features/panel.py).

--simulate first generates data/uploads/ from the 2017-18 files (src/simulate/make_years.py),
because school-level open data stops at 2017-18. It then also measures how many of the planted
errors the checks catch (reports/pipeline_check.md).
"""
from __future__ import annotations
import argparse, subprocess, sys, time
from pathlib import Path
import pandas as pd
from .clean import clean
from .yoy import compare
from ..features.build import school_features, district_summary
from ..models.run import score_year, BASE_YEAR

RAW, UPLOADS, OUT = Path("data/raw"), Path("data/uploads"), Path("data/processed")


def year_folders() -> dict[str, Path]:
    years = {BASE_YEAR: RAW}
    if UPLOADS.exists():
        years |= {d.name: d for d in sorted(UPLOADS.iterdir()) if (d / "basic.csv").exists()}
    return years


def process(year: str, folder: Path, prev: pd.DataFrame | None) -> pd.DataFrame:
    t = time.time()
    s, fl = clean(folder, year)
    fl["check"] = "single-year"
    if prev is not None:
        yf, changes = compare(prev, s)
        fl = pd.concat([fl, yf.assign(check="year-on-year")], ignore_index=True)
        changes.to_csv(OUT / f"changes_{year}.csv")
        s["n_flags"] = fl.school_code.value_counts().reindex(s.index, fill_value=0)
    s.to_parquet(OUT / f"schools_{year}.parquet"); fl.to_csv(OUT / f"flags_{year}.csv", index=False)
    f = school_features(s)
    f.to_parquet(OUT / f"school_features_{year}.parquet")
    district_summary(f).to_csv(OUT / f"district_summary_{year}.csv")
    score_year(year, report=(year == BASE_YEAR), p=OUT)
    print(f"{year}: {len(s):,} schools, {len(fl):,} flags "
          f"({(fl.check == 'year-on-year').sum():,} year-on-year) [{time.time() - t:.0f}s]")
    return s


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--simulate", action="store_true"); a = ap.parse_args()
    if a.simulate:
        subprocess.run([sys.executable, "-m", "src.simulate.make_years"], check=True)
    OUT.mkdir(parents=True, exist_ok=True)
    keep = set(year_folders())
    for old in OUT.glob("*_20??-??.*"):    # outputs of years whose upload folder is gone
        if old.stem[-7:] not in keep:
            old.unlink()
    prev = None
    for year, folder in year_folders().items():
        prev = process(year, folder, prev)
    subprocess.run([sys.executable, "-m", "src.features.panel"], check=True)
    if any((d / "_planted_errors.csv").exists() for d in year_folders().values()):
        subprocess.run([sys.executable, "-m", "src.simulate.evaluate"], check=True)


if __name__ == "__main__":
    main()
