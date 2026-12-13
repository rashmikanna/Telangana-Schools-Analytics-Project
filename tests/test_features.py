"""Validation tests for derived indicators. Run: pytest -q"""
from pathlib import Path
import pandas as pd, pytest
from src.pipeline.clean import clean
from src.features.build import school_features, district_summary, FACILITIES

@pytest.fixture(scope="module")
def feats():
    s, _ = clean(Path("data/raw"), "2017-18")
    f = school_features(s)
    return f, district_summary(f)

def test_scores_and_shares_in_range(feats):
    f, _ = feats
    assert f.infrastructure_score.between(0, 100).all()
    for c in ["share_girls", "share_sc", "share_st", "share_cwsn", "share_teachers_prof_qualified"]:
        assert f[c].dropna().between(0, 1).all(), c

def test_infrastructure_score_is_share_of_facilities(feats):
    f, _ = feats
    assert ((f[FACILITIES].sum(axis=1) / len(FACILITIES) * 100).round(1) == f.infrastructure_score).all()

def test_shortfall_is_non_negative_and_zero_when_staffed_to_norm(feats):
    f, _ = feats
    assert (f.teacher_shortfall >= 0).all()
    assert (f.loc[f.teachers >= f.required_teachers, "teacher_shortfall"] == 0).all()

def test_district_totals_reconcile_with_schools(feats):
    f, d = feats
    assert len(d) == 33
    assert d.students.sum() == f.enrolment.sum()
    assert d.schools.sum() == len(f)
