"""Day 2: clean and merge the 11 raw DISE files into one school-level table.

Usage:  python -m src.pipeline.clean [--raw data/raw] [--out data/processed] [--year 2017-18]

Output: data/processed/schools_<year>.parquet  (one row per school, readable column names)
        data/processed/flags_<year>.csv         (one row per school x data-quality flag)
Raw files are never modified.
"""
from __future__ import annotations
import argparse, re
from pathlib import Path
import numpy as np, pandas as pd
from .codebook import SCHMGT, MGMT_GROUP, SCHCAT, RURURB, SCHTYPE, MEDIUM, BLDSTATUS, BNDRYWALL, RESITYPE, WATER
from .districts import DISTRICT_2017, current_district

FILES = ["basic","facilities","teachers","enrolment_total","enrolment_general","enrolment_obc",
         "enrolment_sc","enrolment_st","enrolment_cwsn","enrolment_rte","repeaters"]
CLASSES = range(1, 13)
STAGES = {"primary":range(1,6),"upper_primary":range(6,9),"secondary":range(9,11),"higher_secondary":range(11,13)}

def load(raw: Path, name: str) -> pd.DataFrame:
    df = pd.read_csv(raw/f"{name}.csv", encoding="utf-8-sig", dtype=str, keep_default_na=False)
    key = "SCHOOL_CODE" if name == "basic" else "SCHCD"
    df.index = df.pop(key).str.strip(); df.index.name = "school_code"
    df = df.drop(columns="AC_YEAR")
    if name != "basic":
        df = df.apply(lambda c: pd.to_numeric(c.str.strip().replace("", np.nan), errors="coerce"))
    return df

def tidy(s: pd.Series) -> pd.Series:
    """Collapse whitespace, title-case, keep common school-name acronyms upper-case."""
    s = s.str.replace(r"\s+", " ", regex=True).str.strip().str.title()
    acr = r"\b(Zphs|Mpps|Mpups|Ups|Ps|Ghs|Tw|Twps|Kgbv|Tsrjc|Tswr|Tswrs|Tsms|Ghs|Hs|Ua|Cbse|Icse|Ii|Iii|Up)\b"
    return s.str.replace(acr, lambda m: m.group(0).upper(), regex=True)

def by_class(df, fmt):            # -> (n_schools x 12) array
    return df[[fmt.format(i) for i in CLASSES]].to_numpy(dtype=float)

def clean(raw: Path, year: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    D = {n: load(raw, n) for n in FILES}
    idx = D["basic"].index
    assert all(D[n].index.equals(idx) or set(D[n].index) == set(idx) for n in FILES), "school codes differ across files"
    D = {n: d.reindex(idx) for n, d in D.items()}
    B, F, T, E, G, RT = (D[k] for k in ["basic","facilities","teachers","enrolment_total","enrolment_general","enrolment_rte"])
    flags: list[tuple[str,str]] = []
    def flag(mask, name):
        flags.extend((c, name) for c in idx[np.asarray(mask, dtype=bool)])

    s = pd.DataFrame(index=idx)
    s["academic_year"] = year
    # ---- identity & geography
    s["school_name"] = tidy(B.SCHOOL_NAME)
    s["district_2017"] = B.DISTNAME.str.strip().map(DISTRICT_2017)
    assert s.district_2017.notna().all(), "unmapped district"
    s["district"] = [current_district(d, b) for d, b in zip(s.district_2017, B.BLOCK_NAME.str.strip())]
    s["mandal"] = tidy(B.BLOCK_NAME); s["cluster"] = tidy(B.CLUSTER_NAME); s["village"] = tidy(B.VILLAGE_NAME)
    s["pincode"] = B.PINCODE.where(B.PINCODE.str.fullmatch(r"50\d{4}"))
    flag(s.pincode.isna(), "invalid_pincode")
    flag(B.duplicated(["SCHOOL_NAME","VILLAGE_NAME","DISTNAME"], keep=False), "duplicate_name_in_village")
    # ---- profile
    s["area"] = G.RURURB.map(RURURB)
    s["management"] = G.SCHMGT.map(SCHMGT); s["management_group"] = G.SCHMGT.map(MGMT_GROUP).fillna("Other")
    s["is_government"] = s.management_group.eq("Government")
    s["category"] = G.SCHCAT.map(SCHCAT); s["school_type"] = G.SCHTYPE.map(SCHTYPE)
    s["lowest_class"] = G.LOWCLASS; s["highest_class"] = G.HIGHCLASS
    s["medium"] = G.MEDINSTR1.map(MEDIUM)
    s["english_medium"] = (G[["MEDINSTR1","MEDINSTR2","MEDINSTR3","MEDINSTR4"]] == 19).any(axis=1)
    s["established"] = G.ESTDYEAR.where(G.ESTDYEAR.between(1850, int(year[:4])))
    flag(G.ESTDYEAR.notna() & s.established.isna(), "invalid_establishment_year")
    s["residential"] = G.RESITYPE.map(RESITYPE); s["is_residential"] = G.RESITYPE.ne(5)
    s["has_pre_primary"] = G.PPSEC_YN.eq(1)
    s["school_grant_received"] = G.SCHMNTCGRANT_R; s["school_grant_spent"] = G.SCHMNTCGRANT_E
    # ---- enrolment
    # Classes 1-8 are named C{i}_TOTB/G, classes 9-12 C{i}_B/G in the raw file
    boys = E[[f"C{i}_TOTB" if i <= 8 else f"C{i}_B" for i in CLASSES]].to_numpy(float)
    girls = E[[f"C{i}_TOTG" if i <= 8 else f"C{i}_G" for i in CLASSES]].to_numpy(float)
    enr = boys + girls
    for i in CLASSES: s[f"enrol_c{i}"] = enr[:, i-1].astype(int)
    s["enrol_boys"] = boys.sum(1).astype(int); s["enrol_girls"] = girls.sum(1).astype(int)
    s["enrolment"] = s.enrol_boys + s.enrol_girls
    for st, r in STAGES.items(): s[f"enrol_{st}"] = enr[:, [i-1 for i in r]].sum(1).astype(int)
    flag(s.enrolment.eq(0), "zero_enrolment")
    cl = np.arange(1, 13); lo, hi = G.LOWCLASS.to_numpy(), G.HIGHCLASS.to_numpy()
    flag((enr * ((cl < lo[:, None]) | (cl > hi[:, None]))).sum(1) > 0, "enrolment_outside_class_range")
    for grp, d, b, g in [("sc","enrolment_sc","C{}_CB","C{}_CG"),("st","enrolment_st","C{}_TB","C{}_TG"),("obc","enrolment_obc","C{}_OB","C{}_OG")]:
        s[f"enrol_{grp}"] = (by_class(D[d], b) + by_class(D[d], g)).sum(1).astype(int)
    cwb, cwg = by_class(D["enrolment_cwsn"], "C{}_DIS_B"), by_class(D["enrolment_cwsn"], "C{}_DIS_G")
    flag(((cwb > boys) | (cwg > girls)).any(1), "cwsn_exceeds_enrolment")
    s["enrol_cwsn"] = (np.minimum(cwb, boys) + np.minimum(cwg, girls)).sum(1).astype(int)   # capped
    s["repeaters"] = (by_class(D["repeaters"], "FAIL{}B") + by_class(D["repeaters"], "FAIL{}G")).sum(1).astype(int)
    # ---- teachers
    s["teachers"] = (T.TCH_MALE + T.TCH_FEMALE).astype(int); s["teachers_female"] = T.TCH_FEMALE.astype(int)
    s["teachers_prof_qualified"] = T.TCHWITHPROF; s["teachers_graduate"] = T.GRADABOVE
    s["has_head_teacher"] = T.HEADTCH.eq(1)
    s["teacher_days_non_teaching"] = T.DAYSINVLD.where(T.DAYSINVLD <= 250)
    flag(T.DAYSINVLD > 250, "invalid_non_teaching_days")
    flag(s.teachers.eq(0) & s.enrolment.gt(0), "no_teacher")
    s["pupil_teacher_ratio"] = (s.enrolment / s.teachers.replace(0, np.nan)).where(s.enrolment > 0).round(1)
    flag(s.pupil_teacher_ratio > 100, "ptr_over_100")
    # ---- infrastructure
    cond = F.CLGOOD + F.CLMINOR + F.CLMAJOR
    s["classrooms"] = np.maximum(F.CLROOMS, cond)
    flag(F.CLROOMS != cond, "classroom_count_mismatch")
    s["classrooms_good"] = F.CLGOOD; s["classrooms_minor_repair"] = F.CLMINOR; s["classrooms_major_repair"] = F.CLMAJOR
    s["building"] = F.BLDSTATUS.map(BLDSTATUS); s["boundary_wall"] = F.BNDRYWALL.map(BNDRYWALL)
    s["drinking_water"] = F.WATER.map(WATER)
    s["has_drinking_water"] = F.WATER.isin([1,2,3,4]).where(F.WATER.ne(9))
    s["toilets_boys_functional"] = F.TOILETB_FUNC; s["toilets_girls_functional"] = F.TOILETG_FUNC
    s["has_electricity"] = F.ELECTRIC_YN.eq(1)        # 3 = connected but not functional -> False
    for col, src in [("has_library","LIBRARY_YN"),("has_playground","PGROUND_YN"),("has_ramp","RAMPS_YN"),
                     ("has_medical_checkup","MEDCHK_YN"),("has_headmaster_room","HMROOM_YN"),("has_computer_lab","CAL_YN")]:
        s[col] = F[src].eq(1)
    s["computers"] = F.COMPUTER; s["library_books"] = F.BOOKINLIB
    s["has_smc"] = RT.SMC_YN.eq(1); s["smc_meetings"] = RT.SMCMEETINGS
    # ---- Class 5 / 8 results (only where internally consistent)
    for c in (5, 8):
        app = E[f"APPRB{c}"] + E[f"APPRG{c}"]; pas = E[f"PASSB{c}"] + E[f"PASSG{c}"]; p60 = E[f"P60B{c}"] + E[f"P60G{c}"]
        bad = (pas > app) | (p60 > pas)
        flag(bad, f"exam_c{c}_inconsistent")
        ok = ~bad & app.gt(0)
        s[f"c{c}_appeared"] = app.where(~bad); s[f"c{c}_pass_rate"] = (pas / app).where(ok).round(3)
        s[f"c{c}_above60_rate"] = (p60 / app).where(ok).round(3)
    fl = pd.DataFrame(flags, columns=["school_code","flag"])
    s["n_flags"] = fl.school_code.value_counts().reindex(idx, fill_value=0)
    return s, fl

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", default="data/raw"); ap.add_argument("--out", default="data/processed")
    ap.add_argument("--year", default="2017-18"); a = ap.parse_args()
    s, fl = clean(Path(a.raw), a.year)
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    s.to_parquet(out/f"schools_{a.year}.parquet"); fl.to_csv(out/f"flags_{a.year}.csv", index=False)
    print(f"{len(s):,} schools, {s.shape[1]} columns -> {out}/schools_{a.year}.parquet")
    print(f"{len(fl):,} flags on {fl.school_code.nunique():,} schools:\n{fl.flag.value_counts().to_string()}")
    print("\nSchools by current district:", s.district.nunique()); print(s.district.value_counts().tail(5).to_string())

if __name__ == "__main__":
    main()
