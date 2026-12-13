"""Validation tests for the cleaned school table. Run: pytest -q"""
from pathlib import Path
import pandas as pd, pytest
from src.pipeline.clean import clean

@pytest.fixture(scope="module")
def out():
    return clean(Path("data/raw"), "2017-18")

def test_one_row_per_school(out):
    s, _ = out
    assert s.index.is_unique and len(s) == 42_834

def test_33_current_districts_and_no_missing_geography(out):
    s, _ = out
    assert s.district.nunique() == 33 and s.district_2017.nunique() == 31
    assert s[["district", "mandal", "school_name"]].notna().all().all()

def test_enrolment_matches_raw_total(out):
    s, _ = out
    raw = pd.read_csv("data/raw/enrolment_total.csv", encoding="utf-8-sig")
    cols = [f"C{i}_TOTB" for i in range(1, 9)] + [f"C{i}_TOTG" for i in range(1, 9)] + \
           [f"C{i}_{g}" for i in range(9, 13) for g in "BG"]
    assert s.enrolment.sum() == raw[cols].to_numpy().sum()

def test_stage_totals_add_up(out):
    s, _ = out
    stages = s[["enrol_primary", "enrol_upper_primary", "enrol_secondary", "enrol_higher_secondary"]].sum(1)
    assert (stages == s.enrolment).all() and (s.enrol_boys + s.enrol_girls == s.enrolment).all()

def test_social_groups_never_exceed_enrolment(out):
    s, _ = out
    assert (s.enrol_sc + s.enrol_st + s.enrol_obc <= s.enrolment).all()
    assert (s.enrol_cwsn <= s.enrolment).all()

def test_rates_are_valid(out):
    s, _ = out
    for c in ["c5_pass_rate", "c8_pass_rate", "c5_above60_rate", "c8_above60_rate"]:
        assert s[c].dropna().between(0, 1).all()
    assert (s.pupil_teacher_ratio.dropna() > 0).all()

def test_every_flag_points_to_a_real_school(out):
    s, fl = out
    assert fl.school_code.isin(s.index).all()
    assert (s.n_flags == fl.school_code.value_counts().reindex(s.index, fill_value=0)).all()
