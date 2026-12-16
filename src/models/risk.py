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
    "girls_toilet":      ("girls_without_toilet", True, 0.10, "Girls enrolled but no working girls' washroom"),
    "classroom_repair":  ("share_classrooms_major_repair", True, 0.10, "Classrooms needing major repair"),
    "crowding":          ("students_per_classroom", True, 0.10, "Students per classroom"),
    "learning":          ("learning_above60", False, 0.10, "Few students scoring >60% (Class 5/8)"),
}
DEFAULT_WEIGHTS = {k: v[2] for k, v in COMPONENTS.items()}
TIERS = [(0.90, "High"), (0.70, "Medium"), (0.0, "Low")]   # percentile of composite score

def _prep(f: pd.DataFrame) -> pd.DataFrame:
    f = f.copy()
    f["shortfall_per_100_students"] = 100 * f.teacher_shortfall / f.enrolment.replace(0, np.nan)
    return f

def component_scores(f: pd.DataFrame, ref: pd.DataFrame | None = None) -> pd.DataFrame:
    """Percentile rank of each component (1 = worst). With `ref`, ranks are measured against the
    reference year's schools (a fixed yardstick), so scores can be compared across years."""
    f = _prep(f); r_df = _prep(ref) if ref is not None else None
    c = pd.DataFrame(index=f.index)
    for k, (col, worse_high, _, _) in COMPONENTS.items():
        x = f[col].astype(float)
        if r_df is None:
            r = x.rank(pct=True, method="average")
            r = r if worse_high else 1 - r + 1 / x.notna().sum()
        else:
            rv = np.sort(r_df[col].astype(float).dropna().to_numpy())
            v = x.to_numpy()
            below = (np.searchsorted(rv, v, "left") + np.searchsorted(rv, v, "right") + 1) / 2 / len(rv)
            r = pd.Series(np.where(np.isnan(v), np.nan, below if worse_high else 1 - below + 1 / len(rv)), index=f.index)
        # booleans: rank of True is the share above it; use the plain indicator instead
        if f[col].dtype == bool:
            r = x
        c[k] = r.fillna(0.5)          # missing (e.g. no exam data) -> neutral
    return c

def risk_index(f: pd.DataFrame, weights: dict[str, float] | None = None, ref: pd.DataFrame | None = None) -> pd.DataFrame:
    """f: active government schools from school_features. Returns score 0-100, tier and components.
    With `ref` (the base year's schools), scores and tier cut-offs use the base year as a fixed
    yardstick, so the number of high-risk schools can rise or fall over the years."""
    w = pd.Series(weights or DEFAULT_WEIGHTS, dtype=float)
    w = w / w.sum()
    c = component_scores(f, ref)
    out = c.mul(w, axis=1).add_prefix("contrib_")
    out["risk_score"] = (100 * out.sum(axis=1)).round(1)
    if ref is None:
        pct = out.risk_score.rank(pct=True)
        out["risk_tier"] = np.select([pct >= t for t, _ in TIERS], [n for _, n in TIERS], default="Low")
    else:
        base = risk_index(ref, weights).risk_score
        cuts = [base.quantile(t) for t, _ in TIERS[:-1]]
        out["risk_tier"] = np.select([out.risk_score >= q for q in cuts], [n for _, n in TIERS[:-1]], default="Low")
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
