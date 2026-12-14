"""Tests for the risk index, typology and anomaly detection. Run: pytest -q"""
from pathlib import Path
import numpy as np, pytest
from src.pipeline.clean import clean
from src.features.build import school_features
from src.models.risk import risk_index, DEFAULT_WEIGHTS
from src.models.anomaly import detect

@pytest.fixture(scope="module")
def gov():
    f = school_features(clean(Path("data/raw"), "2017-18")[0])
    return f[f.is_government & f.enrolment.gt(0)]

def test_risk_score_is_sum_of_contributions(gov):
    r = risk_index(gov)
    assert r.risk_score.between(0, 100).all()
    assert np.allclose(100 * r.filter(like="contrib_").sum(axis=1), r.risk_score, atol=0.06)

def test_tiers_follow_percentiles(gov):
    share = risk_index(gov).risk_tier.value_counts(normalize=True)
    assert abs(share["High"] - 0.10) < 0.01 and abs(share["Elevated"] - 0.20) < 0.01

def test_weights_change_ranking_in_expected_direction(gov):
    only_infra = {k: (1.0 if k == "infrastructure" else 0.0) for k in DEFAULT_WEIGHTS}
    r = risk_index(gov, only_infra)
    # with all weight on infrastructure, the riskiest schools must have the lowest infrastructure scores
    top = r.risk_score.nlargest(100).index
    assert gov.loc[top, "infrastructure_score"].mean() < gov.infrastructure_score.mean()

def test_anomaly_rate_matches_contamination(gov):
    a = detect(gov, contamination=0.02)
    assert abs(a.is_anomaly.mean() - 0.02) < 0.005
    assert a.loc[a.is_anomaly, "anomaly_reason"].notna().all()
