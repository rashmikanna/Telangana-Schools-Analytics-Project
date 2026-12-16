import numpy as np, pandas as pd
from src.pipeline.yoy import compare, CLASS_COLS
from src.models.risk import risk_index


def school(**kw):
    base = dict(school_name="A", district="D", mandal="M", management_group="Government", enrolment=100,
                teachers=4, classrooms=5, toilets_girls_functional=1, toilets_boys_functional=1, established=1990.0)
    base |= {c: 0 for c in CLASS_COLS}
    base |= kw
    return base


def frame(rows):
    return pd.DataFrame.from_dict(rows, orient="index")


def test_yoy_flags_and_changes():
    prev = frame({"s1": school(enrol_c1=50), "s2": school(enrol_c1=40), "s3": school(enrol_c1=40), "gone": school()})
    cur = frame({"s1": school(enrol_c1=50),                               # copied from last year
                 "s2": school(enrol_c1=30, established=1970.0),           # founding year changed
                 "s3": school(enrol_c1=30, enrolment=1000),               # extra zero
                 "new": school()})
    flags, changes = compare(prev, cur)
    got = set(map(tuple, flags[["school_code", "flag"]].to_numpy()))
    assert ("s1", "unchanged_from_last_year") in got
    assert ("s2", "established_year_changed") in got
    assert ("s3", "enrolment_jump") in got
    assert set(changes.change) == {"Not in this year's data", "New school code"}


def test_fixed_yardstick_matches_base_year():
    rng = np.random.default_rng(0)
    n = 300
    f = pd.DataFrame({"teacher_shortfall": rng.integers(0, 4, n), "enrolment": rng.integers(10, 300, n),
                      "is_single_teacher": rng.random(n) < 0.1, "pupil_teacher_ratio": rng.uniform(10, 60, n),
                      "infrastructure_score": rng.uniform(20, 100, n), "girls_without_toilet": rng.random(n) < 0.05,
                      "share_classrooms_major_repair": rng.random(n), "students_per_classroom": rng.uniform(5, 60, n),
                      "learning_above60": rng.random(n)})
    own, fixed = risk_index(f), risk_index(f, ref=f)
    assert own.risk_score.corr(fixed.risk_score) > 0.99
    better = f.assign(infrastructure_score=100.0)          # every school gets all facilities
    assert risk_index(better, ref=f).risk_score.mean() < fixed.risk_score.mean()
