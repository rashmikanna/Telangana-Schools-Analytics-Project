"""Year-on-year checks: compare each school's new record with its record from the year before.

A single year can only be checked against itself (e.g. more passed than appeared). With the same
school code every year, a new upload can also be checked against what the school reported last
year. These checks catch typing errors that look plausible on their own, such as an extra zero.

compare(prev, cur) -> (flags, changes)
    flags:   one row per school x problem, for schools in the current year
    changes: schools that disappeared (closed, merged or not reported) or appeared (new)
"""
from __future__ import annotations
import numpy as np, pandas as pd

CLASS_COLS = [f"enrol_c{i}" for i in range(1, 13)]
YOY_FLAGS = {   # flag -> (plain description, definite error?)
    "enrolment_jump": ("Enrolment more than doubled or halved since last year", False),
    "teachers_jump": ("Teacher count changed sharply since last year", False),
    "classrooms_jump": ("Classrooms changed sharply since last year", False),
    "toilets_jump": ("Washroom count changed sharply since last year", False),
    "established_year_changed": ("Year founded differs from last year", True),
    "management_changed": ("Management changed between government and private", False),
    "unchanged_from_last_year": ("Enrolment identical to last year in every class (copied?)", False),
}


def _ratio_jump(a: pd.Series, b: pd.Series, min_size: float, factor: float) -> pd.Series:
    """True where the value changed by more than `factor` times and the larger value is at least `min_size`."""
    lo, hi = np.minimum(a, b), np.maximum(a, b)
    return (hi >= min_size) & (hi > factor * lo.clip(lower=1)) & a.notna() & b.notna()


def compare(prev: pd.DataFrame, cur: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    both = cur.index.intersection(prev.index)
    p, c = prev.loc[both], cur.loc[both]
    checks = {
        "enrolment_jump": _ratio_jump(p.enrolment, c.enrolment, 60, 2.0),
        "teachers_jump": _ratio_jump(p.teachers, c.teachers, 6, 2.5),
        "classrooms_jump": _ratio_jump(p.classrooms, c.classrooms, 8, 2.0),
        "toilets_jump": _ratio_jump(p.toilets_girls_functional, c.toilets_girls_functional, 15, 3.0)
                        | _ratio_jump(p.toilets_boys_functional, c.toilets_boys_functional, 15, 3.0),
        "established_year_changed": p.established.notna() & c.established.notna() & p.established.ne(c.established),
        "management_changed": p.management_group.ne(c.management_group)
                              & (p.management_group.eq("Government") | c.management_group.eq("Government")),
        "unchanged_from_last_year": (p[CLASS_COLS].to_numpy() == c[CLASS_COLS].to_numpy()).all(1) & (c.enrolment >= 30).to_numpy(),
    }
    flags = pd.concat([pd.DataFrame({"school_code": both[np.asarray(m, bool)], "flag": k}) for k, m in checks.items()],
                      ignore_index=True)
    gone = prev.index.difference(cur.index); new = cur.index.difference(prev.index)
    changes = pd.concat([
        prev.loc[gone, ["school_name", "district", "mandal", "management_group", "enrolment"]].assign(change="Not in this year's data"),
        cur.loc[new, ["school_name", "district", "mandal", "management_group", "enrolment"]].assign(change="New school code"),
    ])
    changes.index.name = "school_code"
    return flags, changes
