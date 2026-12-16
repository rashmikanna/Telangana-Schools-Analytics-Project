"""Simulate later yearly UDISE uploads from the real 2017-18 files.

Usage:  python -m src.simulate.make_years [--years 2] [--seed 7]
Output: data/uploads/<year>/*.csv   (same 11 files, same columns as the real 2017-18 upload)
        data/uploads/<year>/_planted_errors.csv   (answer key; the pipeline never reads it)

Why: school-level open data stops at 2017-18. To build and test the yearly pipeline, each
later year is generated from the year before it, school by school (same school codes):

- children move up one class; each class keeps most of its pupils, with intake trends that
  differ between government and private schools;
- some very small government schools close and their pupils move to a school in the same
  cluster; a few new private schools open;
- teachers are recruited or transferred (a larger recruitment round happens in the 2nd year);
- missing facilities are gradually added, and occasionally something stops working;
- some of last year's data errors are corrected (the correction loop);
- about 1% of records get a known error planted, so we can measure what the checks catch.

Districts improve at different speeds, so trends differ between districts.
Everything is seeded, so the same command always produces the same files.
"""
from __future__ import annotations
import argparse, shutil
from pathlib import Path
import numpy as np, pandas as pd

FILES = ["basic", "facilities", "teachers", "enrolment_total", "enrolment_general", "enrolment_obc",
         "enrolment_sc", "enrolment_st", "enrolment_cwsn", "enrolment_rte", "repeaters"]
GOVT = {1, 2, 3, 6, 90, 91}
C = range(1, 13)
CLASS_COLS = {   # file -> class -> (boys column, girls column)
    "enrolment_total": {i: ((f"C{i}_TOTB", f"C{i}_TOTG") if i <= 8 else (f"C{i}_B", f"C{i}_G")) for i in C},
    "enrolment_sc": {i: (f"C{i}_CB", f"C{i}_CG") for i in C},
    "enrolment_st": {i: (f"C{i}_TB", f"C{i}_TG") for i in C},
    "enrolment_obc": {i: (f"C{i}_OB", f"C{i}_OG") for i in C},
    "enrolment_cwsn": {i: (f"C{i}_DIS_B", f"C{i}_DIS_G") for i in C},
    "repeaters": {i: (f"FAIL{i}B", f"FAIL{i}G") for i in C},
}
SUBGROUPS = ["enrolment_sc", "enrolment_st", "enrolment_obc", "enrolment_cwsn", "repeaters"]
PLANTED = {   # error type -> plain description (also used in the detection report)
    "enrolment_extra_zero": "A class's enrolment typed with an extra zero (x10)",
    "teachers_missing": "Teacher numbers left blank (0) though students are enrolled",
    "exam_pass_gt_appeared": "More students passed the Class 5/8 exam than appeared",
    "classroom_typo": "Classroom total typed wrongly (+10)",
    "established_year_changed": "Year founded differs from last year's record",
    "management_changed": "Management type switched between government and private",
    "toilet_typo": "Girls' washrooms typed as 99",
    "copied_last_year": "Last year's enrolment copied unchanged",
}
NEW_NAMES = ["Sri Saraswathi Vidyalayam", "Vivekananda High School", "Little Flower School", "Sri Chaitanya School",
             "Bright Future School", "Gowtham Model School", "Krishnaveni Talent School", "Sunrise English Medium School"]


def next_year(y: str) -> str:
    a = int(y[:4]) + 1
    return f"{a}-{str(a + 1)[-2:]}"


def load(folder: Path) -> dict[str, pd.DataFrame]:
    D = {}
    for n in FILES:
        df = pd.read_csv(folder / f"{n}.csv", encoding="utf-8-sig", dtype=str, keep_default_na=False)
        key = "SCHOOL_CODE" if n == "basic" else "SCHCD"
        df.index = df[key].str.strip()
        D[n] = df
    idx = D["basic"].index
    return {n: d.reindex(idx) for n, d in D.items()}


def num(df: pd.DataFrame, col: str) -> np.ndarray:
    return pd.to_numeric(df[col].str.strip(), errors="coerce").fillna(0).to_numpy(float)


def put(df: pd.DataFrame, col: str, values) -> None:
    df[col] = pd.Series(np.round(np.asarray(values, float)).astype(int), index=df.index).astype(str)


def class_matrix(df, cols, g):   # g: 0 boys, 1 girls -> (n x 12)
    return np.column_stack([num(df, cols[i][g]) for i in C])


def advance(D: dict[str, pd.DataFrame], year: str, step: int, rng: np.random.Generator,
            speed: dict[str, float]) -> tuple[dict[str, pd.DataFrame], set]:
    """One year later, school by school. Returns the true state and the codes of new schools."""
    D = {n: d.copy() for n, d in D.items()}
    B, G, T, F, E = D["basic"], D["enrolment_general"], D["teachers"], D["facilities"], D["enrolment_total"]
    n = len(B)
    gov = np.isin(num(G, "SCHMGT"), list(GOVT))
    ds = B.DISTNAME.str.strip().map(speed).fillna(1.0).to_numpy()       # district improvement speed
    lo, hi = num(G, "LOWCLASS"), num(G, "HIGHCLASS")
    cls = np.arange(1, 13)
    in_range = (cls >= lo[:, None]) & (cls <= hi[:, None])
    entry = cls == lo[:, None]

    # ---- 1. children move up one class
    tot_cols = CLASS_COLS["enrolment_total"]
    old = {g: class_matrix(E, tot_cols, g) for g in (0, 1)}
    keep = np.clip(rng.normal(np.where(gov, 0.955, 0.975) + 0.01 * (ds - 1), 0.03, n), 0.75, 1.0)
    intake = np.clip(rng.normal(np.where(gov, 0.96, 1.03), 0.08, n), 0.5, 1.5)
    new, ratio = {}, {}
    for g in (0, 1):
        o = old[g]
        moved = np.zeros_like(o)
        moved[:, 1:] = np.round(o[:, :-1] * keep[:, None])
        moved = np.where(entry, np.round(o * intake[:, None]), moved)
        moved = np.where(in_range, moved, o)            # out-of-range entries stay as reported
        src = np.zeros_like(o); src[:, 1:] = o[:, :-1]; src = np.where(entry, o, src); src = np.where(in_range, src, o)
        ratio[g] = np.divide(moved, src, out=np.zeros_like(moved), where=src > 0)
        new[g] = moved
    for g in (0, 1):
        for i in C:
            put(E, tot_cols[i][g], new[g][:, i - 1])
    for fn in SUBGROUPS:          # subgroups follow the same path, never exceeding the total
        cols = CLASS_COLS[fn]
        for g in (0, 1):
            o = class_matrix(D[fn], cols, g)
            src = np.zeros_like(o); src[:, 1:] = o[:, :-1]; src = np.where(entry, o, src); src = np.where(in_range, src, o)
            v = np.floor(src * ratio[g])
            if fn == "repeaters":
                v = np.floor(new[g] * np.clip(rng.normal(0.02, 0.01, (n, 1)), 0, 0.08))
            for i in C:
                put(D[fn], cols[i][g], v[:, i - 1])

    # Class 5 / 8 exam columns follow the new class sizes, keeping each school's pass rates
    for c in (5, 8):
        for g, s in ((0, "B"), (1, "G")):
            app_old, pas_old, p60_old = num(E, f"APPR{s}{c}"), num(E, f"PASS{s}{c}"), num(E, f"P60{s}{c}")
            app = new[g][:, c - 1]
            r_pass = np.divide(pas_old, app_old, out=np.full(n, 0.95), where=app_old > 0)
            r_60 = np.divide(p60_old, app_old, out=np.full(n, 0.5), where=app_old > 0)
            r_60 = np.clip(r_60 + rng.normal(0.01 * (ds - 1), 0.03, n), 0, None)
            fixed = (r_pass > 1) & (rng.random(n) < 0.4 * ds)      # correction loop
            r_pass = np.where(fixed, 0.95, r_pass); r_60 = np.where(fixed, np.minimum(r_60, 0.9), r_60)
            r_60 = np.where(r_pass <= 1, np.minimum(r_60, r_pass), r_60)
            for col, v in ((f"SENR{s}{c}", app), (f"APPR{s}{c}", app), (f"PASS{s}{c}", app * r_pass), (f"P60{s}{c}", app * r_60)):
                put(E, col, v)

    # ---- 2. teachers: recruitment, transfers, corrections
    male, female = num(T, "TCH_MALE"), num(T, "TCH_FEMALE")
    tch = male + female
    enrol = new[0].sum(1) + new[1].sum(1)
    req = np.ceil(np.where(hi <= 5, enrol / 30, enrol / 32))
    recruit = 2.0 if step == 2 else 1.0                      # a larger recruitment round in year 2
    add = gov & (enrol > 0) & (
        ((tch == 1) & (rng.random(n) < 0.12 * ds * recruit)) |
        ((tch < req) & (rng.random(n) < 0.10 * ds * recruit)) |
        ((tch == 0) & (rng.random(n) < 0.35)))
    leave = (tch >= 3) & (rng.random(n) < np.where(gov, 0.04, 0.08))
    joins_f = rng.random(n) < 0.55
    female = female + (add & joins_f) - (leave & (female > 0) & ~joins_f)
    male = male + (add & ~joins_f) - (leave & ~((female > 0) & ~joins_f) & (male > 0))
    delta = (male + female) - tch
    put(T, "TCH_MALE", male); put(T, "TCH_FEMALE", female)
    put(T, "TCHWITHPROF", np.clip(num(T, "TCHWITHPROF") + delta, 0, male + female))
    put(T, "GRADABOVE", np.clip(num(T, "GRADABOVE") + delta, 0, male + female))

    # ---- 3. facilities: gradual additions, occasional breakdowns, corrections
    def improve(col, missing, p, value, base_gov=True):
        m = missing & (rng.random(n) < p * ds * np.where(gov, 1.0, 0.4))
        v = num(F, col); v[m] = value if np.isscalar(value) else value[m]; put(F, col, v)
        return m
    girls_now = new[1].sum(1)
    tg = num(F, "TOILETG_FUNC")
    got = improve("TOILETG_FUNC", (tg == 0) & (girls_now > 0), 0.18, 1)
    put(F, "TOILET_G", np.maximum(num(F, "TOILET_G"), got.astype(int)))
    tg = num(F, "TOILETG_FUNC"); broke = (tg > 0) & (rng.random(n) < 0.004); tg[broke] = 0; put(F, "TOILETG_FUNC", tg)
    improve("TOILETB_FUNC", (num(F, "TOILETB_FUNC") == 0) & (new[0].sum(1) > 0), 0.14, 1)
    improve("ELECTRIC_YN", num(F, "ELECTRIC_YN") != 1, 0.12, 1)
    el = num(F, "ELECTRIC_YN"); off = (el == 1) & (rng.random(n) < 0.01); el[off] = 3; put(F, "ELECTRIC_YN", el)
    improve("RAMPS_YN", num(F, "RAMPS_YN") != 1, 0.10, 1)
    improve("BNDRYWALL", num(F, "BNDRYWALL") != 1, 0.05, 1)
    improve("LIBRARY_YN", num(F, "LIBRARY_YN") != 1, 0.06, 1)
    improve("PGROUND_YN", num(F, "PGROUND_YN") != 1, 0.03, 1)
    improve("WATER", num(F, "WATER") == 5, 0.15, 3)
    good, minor, major, rooms = (num(F, c) for c in ("CLGOOD", "CLMINOR", "CLMAJOR", "CLROOMS"))
    repaired = (major > 0) & (rng.random(n) < 0.15 * ds)
    good = good + np.where(repaired, major, 0); major = np.where(repaired, 0, major)
    mismatch = rooms != good + minor + major
    rooms = np.where(~mismatch | (rng.random(n) < 0.35 * ds), good + minor + major, rooms)   # correction loop
    for col, v in (("CLGOOD", good), ("CLMAJOR", major), ("CLROOMS", rooms)):
        put(F, col, v)
    # invalid pincodes corrected to the most common valid pincode in the same cluster
    pin = B.PINCODE.str.strip(); valid = pin.str.fullmatch(r"50\d{4}")
    common = pin[valid].groupby(B.CLUSTER_NAME[valid]).agg(lambda x: x.mode().iat[0])
    fix = ~valid & (rng.random(n) < 0.3) & B.CLUSTER_NAME.isin(common.index)
    B.loc[fix, "PINCODE"] = B.CLUSTER_NAME[fix].map(common)

    # ---- 4. closures and mergers of very small government schools
    enrol = new[0].sum(1) + new[1].sum(1)
    close = gov & (((enrol > 0) & (enrol <= 12) & (rng.random(n) < 0.06)) | ((enrol == 0) & (rng.random(n) < 0.15)))
    codes = B.index.to_numpy()
    receivers = pd.Series(codes[gov & ~close & (enrol > 30)], dtype=str)
    rec_cluster = B.CLUSTER_NAME.reindex(receivers).to_numpy()
    by_cluster = pd.Series(receivers.to_numpy()).groupby(rec_cluster).first()
    for code in codes[close & (enrol > 0)]:
        tgt = by_cluster.get(B.at[code, "CLUSTER_NAME"])
        if tgt is None:
            continue
        for fn in ["enrolment_total", "enrolment_sc", "enrolment_st", "enrolment_obc", "enrolment_cwsn"]:
            for i in C:
                for col in CLASS_COLS[fn][i]:
                    a, b = D[fn].at[tgt, col], D[fn].at[code, col]
                    D[fn].at[tgt, col] = str(int(float(a or 0)) + int(float(b or 0)))
    keep_rows = ~close
    D = {k: d[keep_rows] for k, d in D.items()}

    # ---- 5. a few new private schools
    B = D["basic"]
    priv = B.index[~np.isin(num(D["enrolment_general"], "SCHMGT"), list(GOVT))]
    k = int(0.004 * len(B))
    seeds = rng.choice(priv, k, replace=False)
    taken = set(B.index)
    rows = {fn: [] for fn in FILES}
    for j, sd in enumerate(seeds):
        while True:
            code = sd[:-2] + f"{rng.integers(10, 100)}"
            if code not in taken:
                break
        taken.add(code)
        for fn in FILES:
            r = D[fn].loc[sd].copy()
            r.name = code
            r["SCHOOL_CODE" if fn == "basic" else "SCHCD"] = code
            rows[fn].append(r)
        rows["basic"][-1]["SCHOOL_NAME"] = NEW_NAMES[j % len(NEW_NAMES)].upper()
        rows["enrolment_general"][-1]["ESTDYEAR"] = year[:4]
        for fn in ["enrolment_total", "enrolment_sc", "enrolment_st", "enrolment_obc", "enrolment_cwsn", "repeaters"]:
            for i in C:
                for col in CLASS_COLS[fn][i]:
                    v = float(rows[fn][-1][col] or 0)
                    rows[fn][-1][col] = str(int(v * 0.4))
    D = {fn: pd.concat([D[fn], pd.DataFrame(rows[fn])]) for fn in FILES}
    return D, {r.name for r in rows["basic"]}


def plant(D: dict[str, pd.DataFrame], year: str, rng: np.random.Generator, new_codes: set) -> tuple[dict, pd.DataFrame]:
    """Copy the true state and plant known errors in about 1% of records (the submitted upload)."""
    D = {n: d.copy() for n, d in D.items()}
    tot_cols = CLASS_COLS["enrolment_total"]
    B, G, T, F, E = D["basic"], D["enrolment_general"], D["teachers"], D["facilities"], D["enrolment_total"]
    tot = np.column_stack([num(E, c) for i in C for c in tot_cols[i]])
    enrol = pd.Series(tot.sum(1), index=E.index)
    candidates = enrol.index[(enrol > 20).to_numpy() & ~E.index.isin(list(new_codes))]
    picks = rng.choice(candidates, int(0.01 * len(B)), replace=False)
    types = list(PLANTED)
    planted = []
    for code, typ in zip(picks, rng.choice(types, len(picks))):
        if typ == "enrolment_extra_zero":
            vals = {c: float(E.at[code, c] or 0) for i in C for c in tot_cols[i]}
            col = max(vals, key=vals.get); E.at[code, col] = str(int(vals[col] * 10))
        elif typ == "teachers_missing":
            T.at[code, "TCH_MALE"] = T.at[code, "TCH_FEMALE"] = "0"
        elif typ == "exam_pass_gt_appeared":
            c = 5 if float(E.at[code, "APPRB5"] or 0) > 0 else 8
            if float(E.at[code, f"APPRB{c}"] or 0) == 0:
                typ = "teachers_missing"; T.at[code, "TCH_MALE"] = T.at[code, "TCH_FEMALE"] = "0"
            else:
                E.at[code, f"PASSB{c}"] = str(int(float(E.at[code, f"APPRB{c}"])) + 1 + int(rng.integers(1, 10)))
        elif typ == "classroom_typo":
            F.at[code, "CLROOMS"] = str(int(float(F.at[code, "CLROOMS"] or 0)) + 10)
        elif typ == "established_year_changed":
            y0 = int(float(G.at[code, "ESTDYEAR"] or 1990))
            G.at[code, "ESTDYEAR"] = str(min(y0 + int(rng.choice([-20, -10, 10, 20])), int(year[:4])))
            if G.at[code, "ESTDYEAR"] == str(y0):
                G.at[code, "ESTDYEAR"] = str(y0 - 15)
        elif typ == "management_changed":
            G.at[code, "SCHMGT"] = "5" if int(float(G.at[code, "SCHMGT"])) in GOVT else "1"
        elif typ == "toilet_typo":
            F.at[code, "TOILETG_FUNC"] = "99"
        elif typ == "copied_last_year":
            planted.append((code, typ)); continue      # applied below from the previous year's values
        planted.append((code, typ))
    return D, pd.DataFrame(planted, columns=["school_code", "error_type"])


def write(D: dict[str, pd.DataFrame], prev: dict[str, pd.DataFrame], planted: pd.DataFrame,
          folder: Path, year: str) -> None:
    # "copied last year": the school re-submitted last year's class-wise enrolment unchanged
    E, PE = D["enrolment_total"], prev["enrolment_total"]
    for code in planted.school_code[planted.error_type == "copied_last_year"]:
        if code in PE.index:
            for i in C:
                for col in CLASS_COLS["enrolment_total"][i]:
                    E.at[code, col] = PE.at[code, col]
    folder.mkdir(parents=True, exist_ok=True)
    for fn, d in D.items():
        d = d.copy(); d["AC_YEAR"] = year
        d.to_csv(folder / f"{fn}.csv", index=False, encoding="utf-8-sig")
    planted.to_csv(folder / "_planted_errors.csv", index=False)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="data/raw"); ap.add_argument("--base-year", default="2017-18")
    ap.add_argument("--out", default="data/uploads"); ap.add_argument("--years", type=int, default=2)
    ap.add_argument("--seed", type=int, default=7)
    a = ap.parse_args()
    rng = np.random.default_rng(a.seed)
    D = load(Path(a.base))
    districts = sorted(D["basic"].DISTNAME.str.strip().unique())
    speed = dict(zip(districts, np.clip(rng.normal(1.0, 0.3, len(districts)), 0.4, 1.7)))
    out = Path(a.out)
    if out.exists():                       # replace earlier simulated years (only folders this script made)
        for old in out.iterdir():
            if (old / "_planted_errors.csv").exists():
                shutil.rmtree(old)
    year = a.base_year
    for step in range(1, a.years + 1):
        year = next_year(year)
        true, new_codes = advance(D, year, step, rng, speed)
        upload, planted = plant(true, year, rng, new_codes)
        write(upload, D, planted, Path(a.out) / year, year)
        print(f"{year}: {len(upload['basic']):,} schools, {len(planted)} planted errors -> {a.out}/{year}/")
        D = true            # next year grows from the true state, not from the errors


if __name__ == "__main__":
    main()
