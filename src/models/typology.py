"""Cluster government schools into interpretable types (K-Means on standardised indicators)."""
from __future__ import annotations
import numpy as np, pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler

FEATURES = ["log_enrolment", "pupil_teacher_ratio", "infrastructure_score", "share_st", "share_sc",
            "is_urban", "is_single_teacher", "students_per_classroom", "highest_class"]

def prepare(f: pd.DataFrame) -> pd.DataFrame:
    x = pd.DataFrame(index=f.index)
    x["log_enrolment"] = np.log1p(f.enrolment)
    x["is_urban"] = f.area.eq("Urban").astype(float)
    for c in FEATURES:
        if c not in x: x[c] = f[c].astype(float)
    x["pupil_teacher_ratio"] = x.pupil_teacher_ratio.clip(upper=100)          # cap extreme values
    x["students_per_classroom"] = x.students_per_classroom.clip(upper=150)
    return x[FEATURES].fillna(x[FEATURES].median())

def choose_k(X, ks=range(3, 9), seed=0, sample=8000):
    rng = np.random.default_rng(seed); idx = rng.choice(len(X), min(sample, len(X)), replace=False)
    scores = {k: silhouette_score(X[idx], KMeans(k, n_init=10, random_state=seed).fit_predict(X)[idx]) for k in ks}
    return max(scores, key=scores.get), scores

def name_cluster(p: pd.Series, overall: pd.Series) -> str:
    """Rule-based name from the cluster profile (medians) relative to the state."""
    if p.is_single_teacher > 0.5: return "Single-teacher small schools"
    if p.share_st > 0.5: return "Tribal-area primaries"
    if p.is_urban > 0.5: return "Urban schools"
    if p.highest_class >= 10: return "Rural high schools"
    if p.enrolment <= 25: return "Tiny rural primaries"
    return "Rural primary / upper-primary"

def fit_typology(f: pd.DataFrame, k: int | None = None, seed: int = 0):
    X = StandardScaler().fit_transform(prepare(f))
    k_best, sil = choose_k(X, seed=seed)
    k = k or k_best
    labels = KMeans(k, n_init=20, random_state=seed).fit_predict(X)
    prof = f.assign(cluster=labels, is_urban=f.area.eq("Urban")).groupby("cluster").agg(
        schools=("enrolment", "size"), enrolment=("enrolment", "median"), pupil_teacher_ratio=("pupil_teacher_ratio", "median"),
        infrastructure_score=("infrastructure_score", "mean"), share_st=("share_st", "mean"), share_sc=("share_sc", "mean"),
        is_urban=("is_urban", "mean"), is_single_teacher=("is_single_teacher", "mean"), highest_class=("highest_class", "median"))
    names = {c: name_cluster(prof.loc[c], prof.mean()) for c in prof.index}
    # disambiguate duplicate names by size
    seen = {}
    for c in prof.sort_values("schools", ascending=False).index:
        n = names[c]; seen[n] = seen.get(n, 0) + 1
        if seen[n] > 1: names[c] = f"{n} ({seen[n]})"
    prof.insert(0, "type", prof.index.map(names))
    return pd.Series(labels, index=f.index).map(names).rename("school_type_cluster"), prof, sil
