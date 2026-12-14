"""Transparent school risk index for government schools.

Each component is converted to a 0-1 percentile rank among active government schools
(1 = worst), then combined with user-adjustable weights. No hidden model: every school's
score can be decomposed into its components.
"""
from __future__ import annotations
import numpy as np, pandas as pd

# component -> (column, higher_is_worse, default weight, plain-English label)
COMPONENTS = {
    "teacher_shortfall": ("shortfall_per_100_students", True, 0.20, "Teachers short of RTE norm (per 100 students)"),
    "single_teacher":    ("is_single_teacher", True, 0.15, "Only one teacher"),
    "pupil_teacher":     ("pupil_teacher_ratio", True, 0.10, "Pupil-teacher ratio"),
    "infrastructure":    ("infrastructure_score", False, 0.15, "Basic facilities missing (RTE list)"),
    "girls_toilet":      ("girls_without_toilet", True, 0.10, "Girls enrolled, no working girls' toilet"),
    "classroom_repair":  ("share_classrooms_major_repair", True, 0.10, "Classrooms needing major repair"),
    "crowding":          ("students_per_classroom", True, 0.10, "Students per classroom"),
    "learning":          ("learning_above60", False, 0.10, "Few students scoring >60% (Class 5/8)"),
}
DEFAULT_WEIGHTS = {k: v[2] for k, v in COMPONENTS.items()}
TIERS = [(0.90, "High"), (0.70, "Elevated"), (0.0, "Low")]   # percentile of composite score

def component_scores(f: pd.DataFrame) -> pd.DataFrame:
    f = f.copy()
    f["shortfall_per_100_students"] = 100 * f.teacher_shortfall / f.enrolment.replace(0, np.nan)
    c = pd.DataFrame(index=f.index)
    for k, (col, worse_high, _, _) in COMPONENTS.items():
        x = f[col].astype(float)
        r = x.rank(pct=True, method="average")
        r = r if worse_high else 1 - r + 1 / x.notna().sum()
        # booleans: rank of True is the share above it; use the plain indicator instead
        if f[col].dtype == bool:
            r = x
        c[k] = r.fillna(0.5)          # missing (e.g. no exam data) -> neutral
    return c

def risk_index(f: pd.DataFrame, weights: dict[str, float] | None = None) -> pd.DataFrame:
    """f: active government schools from school_features. Returns score 0-100, tier and components."""
    w = pd.Series(weights or DEFAULT_WEIGHTS, dtype=float)
    w = w / w.sum()
    c = component_scores(f)
    out = c.mul(w, axis=1).add_prefix("contrib_")
    out["risk_score"] = (100 * out.sum(axis=1)).round(1)
    pct = out.risk_score.rank(pct=True)
    out["risk_tier"] = np.select([pct >= t for t, _ in TIERS], [n for _, n in TIERS], default="Low")
    out["top_risk_driver"] = out.filter(like="contrib_").idxmax(axis=1).str.removeprefix("contrib_")
    return out

def weight_sensitivity(f: pd.DataFrame, n: int = 200, noise: float = 0.5, seed: int = 0) -> dict:
    """Perturb each weight by up to +/-50% at random; report how stable the ranking and High tier are."""
    rng = np.random.default_rng(seed)
    base = risk_index(f); base_high = set(base.index[base.risk_tier == "High"])
    rhos, overlaps = [], []
    for _ in range(n):
        w = {k: v * rng.uniform(1 - noise, 1 + noise) for k, v in DEFAULT_WEIGHTS.items()}
        r = risk_index(f, w)
        rhos.append(base.risk_score.corr(r.risk_score, method="spearman"))
        overlaps.append(len(base_high & set(r.index[r.risk_tier == "High"])) / len(base_high))
    return {"spearman_median": float(np.median(rhos)), "spearman_min": float(np.min(rhos)),
            "high_tier_overlap_median": float(np.median(overlaps)), "high_tier_overlap_min": float(np.min(overlaps))}
