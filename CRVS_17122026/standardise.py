"""Standardised columns for CRVS, derived from the published ones (contract:
core/standardise_base.py -- recomputed on every write, blank when unsure).

series_id = CRVS + topic + measure + category + population + breakdown + sex +
age + time basis. The time basis is in the ID because births by year of
registration and by year of occurrence are different series; so is a
multi-year average. Breakdown codes reuse the health coder.

is_preferred: one row per country x series_id x geography x locality x period,
rows flagged as a misprint last, then NSO-owned rows first.
"""
from __future__ import annotations

import re
import unicodedata

import pandas as pd

from core.standardise_base import (age_code, age_name, drop_conflicts, drop_std, finish,
                                   geography_level, join_name, mark_preferred, norm, safe_id,
                                   sex_name, slug_name)
from indicators.health.standardise import _breakdown, _breakdown_name

STD_COLUMNS = ["category_code", "breakdown_code", "sex_code", "age_code", "geography_level",
               "unit_std", "value_std", "series_id", "series_name", "is_preferred"]

_SEX = {"male": "M", "female": "F", "total": "_T"}
_BASIS = {"registration": ("BY_REG", "by year of registration"),
          "occurrence": ("BY_OCC", "by year of occurrence"),
          "not_stated": ("", ""), "survey": ("", "")}
TOPIC_NAME = {
    "birth_registration_rate": "children whose birth is registered",
    "birth_certificate_rate": "children whose birth is registered and who have a birth certificate",
    "registered_no_certificate_rate": "children whose birth is registered without a birth certificate",
    "registered_births": "registered live births",
    "registered_deaths": "registered deaths",
    "registered_infant_deaths": "registered infant deaths",
    "registered_still_births": "registered still births",
    "registered_marriages": "registered marriages",
    "registered_divorces": "registered divorces",
    "deaths_by_cause": "registered deaths by cause",
    "birth_registration_completeness": "completeness of birth registration",
    "death_registration_completeness": "completeness of death registration",
}


_MONTHS = {m: i % 12 + 1 for i, m in enumerate((
    "january february march april may june july august september october november december "
    "janvier fevrier mars avril mai juin juillet aout septembre octobre novembre decembre").split())}


def _age(a: str) -> str:
    """age_code, plus the bands in days the registers print for infants: "7-27 days" -> D7T27."""
    s = norm(a)
    if s == "28 days-11 months":
        return "D28T364"
    m = re.fullmatch(r"(\d{1,3})(?:\s*-\s*(\d{1,3}))? days?", s)
    return (f"D{int(m[1])}T{int(m[2])}" if m[2] else f"D{int(m[1])}") if m else age_code(a)


def _age_name(c: str) -> str:
    m = re.fullmatch(r"D(\d+)(?:T(\d+))?", c)
    return (f"aged {m[1]} to {m[2]} days" if m[2] else f"aged {m[1]} days") if m else age_name(c)


def _population(pop: str) -> str:
    """DHS tables say "de jure children under age 5", others "children under age 5": one series."""
    return re.sub(r"^de jure ", "", norm(pop))


def _code(b: str, char: str, level: str) -> str:
    if b == "month":
        m = _MONTHS.get("".join(c for c in unicodedata.normalize("NFD", char.lower()) if c.isalpha()))
        return f"MONTH_{m:02d}" if m else ""
    return _breakdown(b, char, level) or _published(b, char)


_DIFFICULTY = (("NO_INFO", r"^(no information|aucune information|pas d'information|sem informacao)"),
               ("WITHOUT", r"^(has no |no |n'a aucune|pas de |nao tem)"),
               ("WITH", r"^(has |a |functional|tem )"))
_WEALTH = {"pauvres": "Q2", "riches": "Q4", "deuxieme": "Q2", "cuarto": "Q4", "inferior": "Q1", "superior": "Q5"}
_PUB = {"education": "EDU_PUB", "household_head_education": "HH_EDU_PUB", "ethnicity": "ETHNICITY", "religion": "RELIGION",
        "language": "LANGUAGE", "parental_survival": "PARENTS", "birth_order": "BIRTH_ORDER"}


def _published(b: str, char: str) -> str:
    """Codes the health coder has none for. A heading with no common scale across countries (ethnic
    group, religion, a national education cycle) is coded from the PUBLISHED label: it identifies the
    row within its country and language and claims no equivalence with another country's label."""
    s = norm(char)
    if b == "age":
        m = re.fullmatch(r"(\d{1,2})\s*-\s*(\d{1,2}) (?:months?|mois|meses)", s)
        if m:
            return f"AGE_M{int(m[1])}T{int(m[2])}"
        m = re.fullmatch(r"(?:moins de|under|<) ?(\d{1,2}) (?:months?|mois|meses)", s)
        return f"AGE_M_LT{int(m[1])}" if m else ""
    if b in ("functional_difficulty", "mother_functional_difficulty"):
        who = "MOTHER_" if b.startswith("mother") else ""
        return next((f"{who}DIFFICULTY_{c}" for c, rx in _DIFFICULTY if re.match(rx, s)), "")
    if b == "sex":
        return {"hombre": "SEX_M", "mujer": "SEX_F"}.get(s, "")
    if b == "wealth_quintile":
        return _WEALTH.get(s, "")
    if b == "birth_order" and re.search(r"\+|plus|more", s):
        return f"BIRTH_ORDER_GE{re.match(r'[0-9]+', s)[0]}"
    if b == "province":
        return safe_id("GEO_PROVINCE", s)
    return safe_id(_PUB[b], s)[:60].rstrip("_") if b in _PUB and s else ""


def _name(code: str, b: str, char: str) -> str:
    if code.startswith("MONTH_"):
        return f"in {list(_MONTHS)[int(code[6:]) - 1]}"
    if "DIFFICULTY_" in code:
        return (("mother " if code.startswith("MOTHER_") else "child ")
                + {"WITH": "with functional difficulty", "WITHOUT": "without functional difficulty",
                   "NO_INFO": "with no information on functional difficulty"}[code.split("DIFFICULTY_")[1]])
    if code.startswith("BIRTH_ORDER_GE"):
        return f"birth order {code[14:]} and over"
    tail = next((code[len(p) + 1:] for p in (*_PUB.values(), f"GEO_{b.upper()}") if code.startswith(p + "_")), None)
    if tail:                                  # from the code, so that "North-Central" and "North Central" read alike
        return f"{slug_name(b)} {tail.replace('_', ' ').title()}"
    return _breakdown_name(code, b, char)


def standardise(df: pd.DataFrame) -> pd.DataFrame:
    out = drop_std(df, STD_COLUMNS)
    s = out.fillna("").astype(str)
    out["category_code"] = ["_T" if norm(c) == "total" else safe_id(norm(c))[:60].rstrip("_")
                            for c in s["category"]]
    out["geography_level"] = s["geography"].map(geography_level)
    keys = list(zip(s["breakdown"], s["characteristic"], out["geography_level"]))
    cache = {k: _code(*k) for k in set(keys)}
    out["breakdown_code"] = [cache[k] for k in keys]
    out["sex_code"] = s["sex"].map(_SEX).fillna("")
    # bands in months ("12-23 months") are read by the breakdown coder, not by age_code
    out["age_code"] = [a or (c[4:] if c.startswith("AGE_") else "")
                       for a, c in zip(s["age_group"].map(_age), out["breakdown_code"])]
    out["unit_std"] = s["unit"]
    out["value_std"] = pd.to_numeric(out["value"], errors="coerce")

    sid, names = [], []
    for t, ms, cat, cc, pop, code, br, ch, sx, ag, tb, fq in zip(
            s["topic"], s["measure"], s["category"], out["category_code"], s["population"],
            out["breakdown_code"], s["breakdown"], s["characteristic"], out["sex_code"],
            out["age_code"], s["time_basis"], s["frequency"]):
        if not (t and cc and code and sx and ag):
            sid.append("")
            names.append("")
            continue
        sx_part = "" if code.startswith("SEX_") or sx == "_T" else sx
        ag_part = "" if code.startswith("AGE_") or ag == "_T" else ag
        avg = fq == "multi_year_average"
        sid.append(safe_id("CRVS", t, ms, "" if cc == "_T" else cc, safe_id(_population(pop))[:90],
                           "" if code == "_T" else code, sx_part, ag_part, _BASIS[tb][0],
                           "MULTIYEAR_AVG" if avg else ""))
        names.append(join_name(
            TOPIC_NAME.get(t, t.replace("_", " ")), "" if cc == "_T" else cat, _population(pop),
            _name(code, br, ch), sex_name(sx_part) if sx_part else "",
            _age_name(ag_part) if ag_part else "", _BASIS[tb][1],
            "multi-year average" if avg else "",
            {"count": "number", "share": "percent"}.get(ms, "")))
    out["series_id"], out["series_name"] = sid, names
    drop_conflicts(out, ["country", "series_id", "geography", "locality", "period"],
                   ["survey", "table_ref", "source_file"])
    out["is_preferred"] = mark_preferred(
        out.assign(_c=s["country"], _g=s["geography"], _l=s["locality"], _p=s["period"],
                   _q=(~s["flag"].str.contains("misprint")).astype(int),
                   _r=s["data_owner"].eq("nso").astype(int)),
        ["_c", "series_id", "_g", "_l", "_p"], ["_q", "_r"])
    return finish(out, STD_COLUMNS)
