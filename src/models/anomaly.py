"""Find statistically unusual school records with an Isolation Forest.

Rule-based flags (src/pipeline/clean.py) catch *known* contradictions. This model looks for
records whose *combination* of values is rare, e.g. 400 students with 2 classrooms and
10 toilets. Its output is a review queue, not a verdict.
"""
from __future__ import annotations
import numpy as np, pandas as pd
from sklearn.ensemble import IsolationForest

def ratio(a, b): return np.log1p(a) - np.log1p(b)

def anomaly_features(f: pd.DataFrame) -> pd.DataFrame:
    x = pd.DataFrame(index=f.index)
    x["log_enrolment"] = np.log1p(f.enrolment)
    x["students_vs_teachers"] = ratio(f.enrolment, f.teachers)
    x["students_vs_classrooms"] = ratio(f.enrolment, f.classrooms)
    x["toilets_vs_students"] = ratio(f.toilets_boys_functional + f.toilets_girls_functional, f.enrolment)
    x["computers_vs_students"] = ratio(f.computers, f.enrolment)
    x["books_vs_students"] = ratio(f.library_books, f.enrolment)
    x["teachers_vs_classes"] = ratio(f.teachers, (f.highest_class - f.lowest_class + 1).clip(lower=1))
    x["c1_vs_c5"] = ratio(f.enrol_c1, f.enrol_c5)
    return x.fillna(0)

def detect(f: pd.DataFrame, contamination: float = 0.02, seed: int = 0) -> pd.DataFrame:
    X = anomaly_features(f)
    m = IsolationForest(n_estimators=300, contamination=contamination, random_state=seed).fit(X)
    out = pd.DataFrame(index=f.index)
    out["anomaly_score"] = (-m.score_samples(X)).round(3)          # higher = more unusual
    out["is_anomaly"] = m.predict(X) == -1
    # which feature is most extreme for this school (|z|), to explain the flag
    z = (X - X.median()) / (X.quantile(.75) - X.quantile(.25)).replace(0, 1)
    out["anomaly_reason"] = z.abs().idxmax(axis=1).where(out.is_anomaly)
    return out
