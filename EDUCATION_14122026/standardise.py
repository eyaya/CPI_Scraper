"""Standardised columns for EDUCATION, derived from the published ones.

Same contract as every other indicator (core/standardise_base.py): appended
after the published columns, recomputed on every write, derived only from the
row itself, and BLANK when the source does not support a confident answer.

The quantity is topic + level + category + population: a primary net
attendance ratio for "children of primary school age (6-11)" and one for
"(7-12)" are different quantities, so the population goes INTO series_id (as a
safe slug). Sex and age are coded into the ID too, because census cross-tabs
(attainment by sex by age by region) carry them outside the breakdown.

Breakdown codes reuse the health coder (indicators/health/standardise.py):
_T for total/region, URB/RUR/LOC_ for residence, Q1..Q5, SEX_M/F, AGE_<band>,
EDU_* (mother's/household head's education), GEO_<breakdown>_<place>.

Columns: level_code, category_code, breakdown_code, sex_code, age_code,
geography_level, unit_std, value_std, series_id, series_name, is_preferred.

is_preferred: one row per country x series_id x geography x period. Where a
census and a survey (or an NSO and a ministry series) give the same ID for one
year, the NSO-owned, census/DHS/MICS row is preferred over admin data.
"""
from __future__ import annotations

import re

import pandas as pd

from core.standardise_base import (age_code, age_name, drop_conflicts, drop_std, finish,
                                   geography_level, join_name, mark_preferred, norm, safe_id,
                                   sex_name, slug_name)
from indicators.health.standardise import _breakdown, _breakdown_name  # noqa: F401

STD_COLUMNS = ["level_code", "category_code", "breakdown_code", "sex_code", "age_code",
               "geography_level", "unit_std", "value_std", "series_id", "series_name",
               "is_preferred"]

_SEX = {"male": "M", "female": "F", "total": "_T"}

# ISCED 2011 where the level maps cleanly; national levels stay as their slug.
_ISCED = {"pre_primary": "ISCED0", "primary": "ISCED1", "lower_secondary": "ISCED2",
          "upper_secondary": "ISCED3", "post_secondary": "ISCED4", "tertiary": "ISCED5T8",
          "secondary": "ISCED2T3", "all": "_T", "basic": "BASIC", "tvet": "TVET",
          "other": "OTH"}

TOPIC_NAME = {
    "attainment": "highest level of education attained",
    "enrolment": "school enrolment",
    "age_specific_enrolment_rate": "age-specific school enrolment rate",
    "mean_years_schooling": "mean years of schooling",
    "school_life_expectancy": "school life expectancy",
    "illiteracy_rate": "illiteracy rate",
    "gross_intake_ratio_first_grade": "gross intake ratio to the first grade",
    "net_intake_rate_first_grade": "net intake rate to the first grade",
    "new_entrants_first_grade": "new entrants to the first grade",
    "school_readiness": "school readiness",
    "pupils_per_class": "pupils per class",
    "pupils_per_classroom": "pupils per classroom",
    "exam_pass_rate": "examination pass rate",
    "school_attendance": "school attendance status",
    "current_attendance": "current school attendance",
    "literacy_status": "literacy status",
    "net_attendance_ratio": "net attendance ratio",
    "gross_attendance_ratio": "gross attendance ratio",
    "adjusted_net_attendance_rate": "adjusted net attendance rate",
    "gross_enrolment_ratio": "gross enrolment ratio",
    "net_enrolment_ratio": "net enrolment ratio",
    "adjusted_net_enrolment_rate": "adjusted net enrolment rate",
    "out_of_school_rate": "out-of-school rate",
    "early_learning_participation": "participation in organised learning",
    "gender_parity_index": "gender parity index",
    "completion_rate": "completion rate",
    "gross_intake_ratio_last_grade": "gross intake ratio to the last grade",
    "transition_rate": "effective transition rate",
    "dropout_rate": "dropout rate", "repetition_rate": "repetition rate",
    "promotion_rate": "promotion rate", "survival_rate": "survival rate",
    "literacy_rate": "literacy rate",
    "foundational_reading": "foundational reading skills",
    "foundational_numeracy": "foundational numeracy skills",
    "median_years_schooling": "median years of schooling",
    "no_education_share": "share with no education",
    "pupil_teacher_ratio": "pupil-teacher ratio",
    "pupil_trained_teacher_ratio": "pupil-trained teacher ratio",
    "tvet_participation": "participation in technical and vocational education",
    "neet_rate": "youth not in education, employment or training",
    "formal_nonformal_participation": "participation in formal and non-formal education",
    "ict_skills": "ICT skills",
}


# Wealth-quintile labels the health coder does not recognise. Spanish DHS
# (Equatorial Guinea) prints Inferior/Segundo/Intermedio/Cuarto/Superior; the
# Portuguese 5-step scale prints Mais pobre/Pobre/Medio/Rico/Mais rico; French
# DHS-8 prints "Deuxieme". Checked only after the health coder returns nothing.
_QUINTILE_EXTRA = {
    "Q1": r"(?:inferior|mas bajo|mas pobre)",
    "Q2": r"(?:deuxieme|deuxieme quintile|segundo|pobre|pauvres)",
    "Q3": r"(?:intermedio|medio|mediano|milieu)",
    "Q4": r"(?:cuarto|rico|riches)",
    "Q5": r"(?:superior|mas alto|mas rico)",
}


def _code_breakdown(b: str, char: str, geo_level: str) -> str:
    code = _breakdown(b, char, geo_level)
    if code or b != "wealth_quintile":
        return code
    n = re.sub(r"[^a-z ]", "", norm(char)).strip()
    for q, rx in _QUINTILE_EXTRA.items():
        if re.fullmatch(rx, n):
            return q
    return ""


def _slug(text: str, n: int = 40) -> str:
    return safe_id(norm(text))[:n].rstrip("_")


def _category(c: str) -> str:
    n = norm(c)
    if n in ("total", "all", "ensemble", ""):
        return "_T"
    if n in ("not stated", "not reported", "unknown", "nd", "dont know"):
        return "_U"
    return _slug(c, 40)


def standardise(df: pd.DataFrame) -> pd.DataFrame:
    out = drop_std(df, STD_COLUMNS)
    s = out.fillna("").astype(str)
    out["geography_level"] = s["geography"].map(geography_level)
    out["level_code"] = s["level"].map(_ISCED).fillna("")
    out["category_code"] = s["category"].map(_category)
    keys = list(zip(s["breakdown"], s["characteristic"], out["geography_level"]))
    cache = {k: _code_breakdown(*k) for k in set(keys)}
    out["breakdown_code"] = [cache[k] for k in keys]
    out["sex_code"] = s["sex"].map(_SEX).fillna("")
    out["age_code"] = s["age_group"].map(age_code)
    unit = s["unit"]
    out["unit_std"] = unit
    out["value_std"] = pd.to_numeric(out["value"], errors="coerce")

    sid, names = [], []
    for t, lv, cat, ccat, pop, code, br, ch, sx, ag, ms in zip(
            s["topic"], out["level_code"], s["category"], out["category_code"],
            s["population"], out["breakdown_code"], s["breakdown"], s["characteristic"],
            out["sex_code"], out["age_code"], s["measure"]):
        if not (t and lv and ccat and pop and code and sx):
            sid.append(""); names.append(""); continue
        # Sex/age go into the ID unless the breakdown already is sex/age.
        sx_part = "" if code.startswith("SEX_") or sx == "_T" else sx
        ag_part = "" if code.startswith("AGE_") or ag in ("", "_T") else ag
        # The MEASURE is in the ID: a table that prints both a weighted count
        # and a percent per category (Botswana BAIS III) gives two series, not
        # one conflicting pair. The population slug is long enough (90) to keep
        # "Simple transition ..." and "Effective transition ..." apart.
        sid.append(safe_id("EDU", t, ms, lv, ccat, _slug(pop, 90),
                           "" if code == "_T" else code, sx_part, ag_part))
        names.append(join_name(
            TOPIC_NAME.get(t, t.replace("_", " ")),
            "" if lv == "_T" else slug_name(s_level(lv)),
            "" if ccat == "_T" else cat,
            pop.lower(), _breakdown_name(code, br, ch),
            {"count": "number", "share": "percent distribution", "mean": "years"}.get(ms, ""),
            sex_name(sx_part) if sx_part else "", age_name(ag_part) if ag_part else ""))
    out["series_id"] = sid
    out["series_name"] = names
    drop_conflicts(out, ["country", "series_id", "geography", "locality", "period"],
                   ["survey", "table_ref", "source_file"])
    rank = (s["data_owner"].eq("nso").astype(int) * 2
            + s["survey_type"].isin(["census", "dhs", "mics"]).astype(int))
    out["is_preferred"] = mark_preferred(
        out.assign(_c=s["country"], _g=s["geography"], _l=s["locality"], _p=s["period"], _r=rank),
        ["_c", "series_id", "_g", "_l", "_p"], ["_r"])
    return finish(out, STD_COLUMNS)


_LEVEL_NAME = {v: k for k, v in _ISCED.items()}


def s_level(code: str) -> str:
    return _LEVEL_NAME.get(code, code).replace("_", " ")
