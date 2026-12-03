"""Standardised columns for HEALTH, derived from the published ones.

Same contract as every other indicator (core/standardise_base.py): appended
after the published columns, recomputed on every write, derived only from the
row itself, and BLANK when the source does not support a confident answer.

The quantity is `topic` + `population`: "live births in the 2 years preceding
the survey" and "live births in the 5 years preceding the survey" give
different skilled-birth-attendance rates, so the population goes INTO
series_id (as a safe slug), never beside it.

Breakdowns get a code only where the category is standard:
  total / region      -> _T   (a region's figure is carried by `geography`)
  residence           -> URB / RUR, or LOC_<label> for a city or sub-stratum
  wealth_quintile     -> Q1..Q5 (lowest/poorest ... highest/richest, in EN/FR/PT)
  sex                 -> SEX_M / SEX_F
  age                 -> AGE_<SDMX band>   (age of the woman / child)
  mother_age          -> MAGE_<SDMX band>
  education           -> EDU_NONE / EDU_PRI / EDU_SEC / EDU_HIGHER, only for the
                         four plain levels; "Primary incomplete", "Secondary+" etc.
                         stay blank (national category sets)
  district, zone, former_province, ... (places printed as a breakdown)
                      -> GEO_<breakdown>_<place>
  anything else (birth order, birth interval, religion, ...) -> blank

Columns: breakdown_code, sex_code, age_code, geography_level, unit_std,
value_std, series_id, series_name, is_preferred.

Units are already standard (percent, per 1,000 / per 100,000 live births), so
unit_std = unit and value_std = value.

is_preferred: one row per country x series_id x geography x period. A survey
round prints some national totals in more than one table (HIV total in the
women's and the men's table); identical values are not a conflict and one is
kept. Different values for one ID inside one table clear the ID (drop_conflicts).
"""
from __future__ import annotations

import re

import pandas as pd

from core.standardise_base import (age_code, age_name, drop_conflicts, drop_std, finish,
                                   geography_level, join_name, locality_name, locality_token,
                                   mark_preferred, norm, safe_id, sex_name, slug_name)

STD_COLUMNS = ["breakdown_code", "sex_code", "age_code", "geography_level", "unit_std",
               "value_std", "series_id", "series_name", "is_preferred"]

_SEX = {"male": "M", "female": "F", "total": "_T"}

_GEO = {"district", "zone", "former_province", "natural_region", "special_area",
        "mainland_zanzibar", "malaria_endemicity_zone", "health_district", "directorate",
        "region_urban"}

_QUINTILE = {
    # "Pauvre" / "Riche" are the 2nd and 4th of the five-step French scale
    # (Très pauvre, Pauvre, Moyen, Riche, Très riche).
    1: r"(?:lowest|poorest|first|le plus (?:bas|pauvre)|plus pauvres?|tres pauvre|(?:o )?mais (?:baixo|pobre)|primeiro|muito baixo|quintile le plus (?:faible|bas)|le plus ?bas|q1)",
    2: r"(?:second|seconde?|segundo|secundo|poorer|baixo|pauvre|lower middle|second quintile|q2)",
    3: r"(?:middle|moyen(?:ne)?|medio|intermedio|terceiro|third|quintile moyen|q3)",
    4: r"(?:fourth|quatrieme|quarto|quatro|richer|alto|riche|upper middle|quatrieme quintile|q4)",
    5: r"(?:highest|richest|fifth|le plus (?:eleve|riche)|plus riches?|tres riche|(?:o )?mais (?:alto|elevado|rico)|quinto|muito alto|quintile le plus eleve|q5)",
}
_EDU = {
    "EDU_NONE": r"(?:no education|none|aucun(?:e)?|aucune instruction|pas d'?instruction|sans (?:instruction|niveau)|"
                r"nenhum(?:a)?|nenhum nivel|sem (?:escolaridade|nivel))",
    "EDU_PRI": r"(?:primary|primaire|primario|ensino primario)",
    "EDU_SEC": r"(?:secondary|secondaire|secundario|ensino secundario)",
    "EDU_SEC_HIGHER": r"(?:secondary ?\+|secondary or higher|secondary and higher|secondary or more|"
                      r"secondaire (?:ou|et) (?:plus|\+)|secondaire ou superieur|secundario/superior|"
                      r"secundario ou (?:mais|superior)|secundario e (?:mais|superior))",
    "EDU_HIGHER": r"(?:more than secondary|higher|superieur|superior|ensino superior|post-secondary|"
                  r"pos-secundario|plus que (?:le )?secondaire)",
}

TOPIC_NAME = {
    "maternal_mortality_ratio": "maternal mortality ratio",
    "skilled_birth_attendance": "births attended by a skilled provider",
    "anc_skilled_provider": "antenatal care from a skilled provider",
    "anc_4plus_visits": "4 or more antenatal care visits",
    "anc_8plus_visits": "8 or more antenatal care visits",
    "facility_delivery": "births delivered in a health facility",
    "postnatal_check_mother_2days": "postnatal check of the mother within 2 days",
    "postnatal_check_newborn_2days": "postnatal check of the newborn within 2 days",
    "contraceptive_prevalence_any": "contraceptive prevalence, any method",
    "contraceptive_prevalence_modern": "contraceptive prevalence, modern methods",
    "fp_demand_satisfied_modern": "demand for family planning satisfied by modern methods",
    "neonatal_mortality_rate": "neonatal mortality rate",
    "vaccination_dtp3": "DTP3 vaccination",
    "vaccination_mcv1": "measles (MCV1) vaccination",
    "fully_vaccinated_basic": "all basic vaccinations",
    "fully_vaccinated_national": "all vaccinations in the national schedule",
    "diarrhoea_ors": "diarrhoea treated with ORS",
    "diarrhoea_zinc": "diarrhoea treated with zinc",
    "diarrhoea_ors_zinc": "diarrhoea treated with ORS and zinc",
    "ari_care_sought": "care sought for ARI symptoms",
    "low_birth_weight": "low birth weight",
    "stunting": "stunting", "wasting": "wasting", "overweight": "overweight",
    "underweight": "underweight",
    "exclusive_breastfeeding": "exclusive breastfeeding",
    "anaemia_children": "anaemia in children", "anaemia_women": "anaemia in women",
    "hiv_prevalence": "HIV prevalence",
    "itn_household_ownership": "households owning an ITN",
    "itn_use_children": "children who slept under an ITN",
    "health_insurance_coverage": "health insurance coverage",
    "illness_reported": "illness reported", "illness_consulted": "illness consulted",
    "disability_prevalence": "disability prevalence",
    "catastrophic_health_spending": "catastrophic health spending",
}


def _slug(text: str, n: int = 40) -> str:
    return safe_id(norm(text))[:n].rstrip("_")


def _match(table: dict, label: str):
    s = re.sub(r"[^a-z0-9+ /-]", "", norm(label)).strip()
    for code, rx in table.items():
        if re.fullmatch(rx, s):
            return code
    return None


def _month_code(label: str) -> str:
    """'12-23 months' / '12-23 mois' -> M12T23, '<6 months' -> M_LT6; else ''."""
    s = norm(label)
    m = re.fullmatch(r"(\d{1,2})\s*-\s*(\d{1,2})\s*(?:months?|mois|meses)", s)
    if m and int(m.group(1)) < int(m.group(2)):
        return f"M{int(m.group(1))}T{int(m.group(2))}"
    m = re.fullmatch(r"(?:<|under|less than|moins de|menos de)\s*(\d{1,2})\s*(?:months?|mois|meses)", s)
    return f"M_LT{int(m.group(1))}" if m else ""


def _breakdown(b: str, char: str, geo_level: str) -> str:
    if b in ("total", "region"):
        return "_T"
    if b == "residence":
        loc = norm(char)
        tok = locality_token("urban" if loc in ("urban", "urbain", "urbana", "urbano", "ensemble urbain")
                             else "rural" if loc in ("rural", "rurale") else "other", char)
        return tok
    if b == "wealth_quintile":
        q = _match(_QUINTILE, char)
        return f"Q{q}" if q else ""
    if b == "sex":
        s = norm(char)
        if re.fullmatch(r"(?:male|masculin|masculino|homme|hommes|homem|homens|garcons?|rapaz(?:es)?|menino?s?)", s):
            return "SEX_M"
        if re.fullmatch(r"(?:female|feminin|feminino|femme|femmes|feninin|mulher|mulheres|filles?|raparigas?|meninas?)", s):
            return "SEX_F"
        return ""
    if b in ("age", "mother_age"):
        a = age_code(char)
        if not a.startswith("Y") and b == "age":
            a = _month_code(char)
        return (("AGE_" if b == "age" else "MAGE_") + a) if a[:1] in ("Y", "M") else ""
    if b == "education":
        return _match(_EDU, char) or ""
    if b in _GEO:
        return safe_id("GEO", b, _slug(char, 30))
    return ""


def _breakdown_name(code: str, b: str, char: str) -> str:
    if code == "_T":
        return ""
    if code in ("URB", "RUR") or code.startswith("LOC_"):
        return locality_name(code)
    if code.startswith("Q") and code[1:].isdigit():
        return f"wealth quintile {code[1:]}" + {"1": " (lowest)", "5": " (highest)"}.get(code[1:], "")
    if code.startswith("SEX_"):
        return sex_name(code[4:])
    if code.startswith("AGE_M"):
        m = re.fullmatch(r"M(\d+)T(\d+)|M_LT(\d+)", code[4:])
        if m:
            return (f"aged {m.group(1)}-{m.group(2)} months" if m.group(1)
                    else f"aged under {m.group(3)} months")
    if code.startswith("AGE_"):
        return age_name(code[4:])
    if code.startswith("MAGE_"):
        return "mother " + age_name(code[5:])
    edu = {"EDU_NONE": "no education", "EDU_PRI": "primary education",
           "EDU_SEC": "secondary education", "EDU_SEC_HIGHER": "secondary or higher education",
           "EDU_HIGHER": "more than secondary education"}
    if code in edu:
        return edu[code]
    if code.startswith("GEO_"):
        return f"{slug_name(b)} {char}"
    return ""


def standardise(df: pd.DataFrame) -> pd.DataFrame:
    out = drop_std(df, STD_COLUMNS)
    s = out.fillna("").astype(str)
    out["geography_level"] = s["geography"].map(geography_level)
    keys = list(zip(s["breakdown"], s["characteristic"], out["geography_level"]))
    cache = {k: _breakdown(*k) for k in set(keys)}
    out["breakdown_code"] = [cache[k] for k in keys]
    out["sex_code"] = s["sex"].map(_SEX).fillna("")
    out["age_code"] = s["age_group"].map(age_code)
    out["unit_std"] = s["unit"]
    out["value_std"] = pd.to_numeric(out["value"], errors="coerce")
    # Sex and age are part of the POPULATION ("Women age 15-49 tested for
    # anaemia"), which is already in the ID; they are coded into it only when
    # they are the breakdown itself (SEX_x / AGE_x).
    sid, names = [], []
    for t, pop, b, code, sx, ag, br, ch in zip(
            s["topic"], s["population"], s["breakdown"], out["breakdown_code"],
            out["sex_code"], out["age_code"], s["breakdown"], s["characteristic"]):
        if not (t and pop and code):
            sid.append(""); names.append(""); continue
        sx_part = ag_part = ""
        sid.append(safe_id("HEALTH", t, _slug(pop, 60), "" if code == "_T" else code))
        names.append(join_name(TOPIC_NAME.get(t, t.replace("_", " ")), pop.lower(),
                               _breakdown_name(code, br, ch),
                               sex_name(sx_part) if sx_part else "",
                               age_name(ag_part) if ag_part else ""))
    out["series_id"] = sid
    out["series_name"] = names
    drop_conflicts(out, ["country", "series_id", "geography", "period"], ["survey", "table_ref"])
    out["is_preferred"] = mark_preferred(
        out.assign(_c=s["country"], _g=s["geography"], _p=s["period"],
                   _r=(s["survey_type"] == "dhs").astype(int)),
        ["_c", "series_id", "_g", "_p"], ["_r"])
    return finish(out, STD_COLUMNS)
