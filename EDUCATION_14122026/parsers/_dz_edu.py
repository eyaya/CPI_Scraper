"""Shared reader for Algeria ONS education series (helper, not a round).

The Office National des Statistiques (ONS) publishes the education series it
compiles from the Ministry of National Education (MEN) and the Ministry of
Higher Education (MESRS): data_owner nso, survey_type admin, one survey label
for every ONS file so the years join into one series ("Algeria Education
Statistics (ONS)"). Where two ONS files print the same school year the figures
are identical (checked for 2015/16: yearbook n. 32 = Donnees statistiques
n. 871), so the overlapping key simply merges.

Populations (level wording changes in 2003/04, when the "enseignement
fondamental" 1st-2nd / 3rd cycles became "primaire" / "moyen"; a file printing
the old wording keeps it, so the two never silently chain):
"""
from __future__ import annotations

import re

SURVEY = "Algeria Education Statistics (ONS)"

POP = {
    "pre_primary": "Pupils enrolled in preparatory (pre-school) education",
    "primary": "Pupils enrolled in primary education",
    "lower_secondary": "Pupils enrolled in middle education (enseignement moyen)",
    "upper_secondary": "Pupils enrolled in secondary education",
    "fond12": "Pupils enrolled in basic education, 1st and 2nd cycles (enseignement fondamental)",
    "fond3": "Pupils enrolled in basic education, 3rd cycle (enseignement fondamental)",
    "fond_all": "Pupils enrolled in basic education, all cycles (enseignement fondamental)",
    "prim_moy": "Pupils enrolled in primary and middle education",
    "tertiary": "Students enrolled in graduation programmes (MESRS institutions)",
    "postgrad": "Students enrolled in post-graduation programmes (MESRS institutions)",
    "new1": "New entrants to the first year of primary education",
}
LEVEL = {"new1": "primary", "fond12": "primary", "fond3": "lower_secondary", "fond_all": "basic",
         "prim_moy": "basic", "postgrad": "tertiary"}

_INT = re.compile(r"^\d{1,3}(?:[ . ]\d{3})*$")
_PCT = re.compile(r"^\d{1,3},\d+$")


def level_of(key: str) -> str:
    return LEVEL.get(key, key)


def to_int(s: str) -> int:
    return int(re.sub(r"[ . ]", "", s))


def year_of(ay: str) -> str:
    return ay.replace(" ", "")[:4]


def rec(key, sex, geo, ay, measure, value, table, wilaya=False, topic="enrolment"):
    """One row. `ay` is the academic year as printed ("2015/16")."""
    nat = geo == "Total country"
    return {
        "survey": SURVEY, "survey_type": "admin", "data_owner": "nso",
        "topic": topic, "level": level_of(key), "category": "Total",
        "population": POP[key] if measure == "count" else POP[key] + " (girls as % of all pupils)",
        "sex": sex, "age_group": "Total",
        "breakdown": "total" if nat else "region",
        "breakdown_label": "Total" if nat else "Wilaya",
        "characteristic": "Total" if nat else geo,
        "geography": geo, "locality": "all",
        "period": year_of(ay), "reference_period": ay.replace(" ", ""), "frequency": "annual",
        "measure": measure, "value": value,
        "unit": "persons" if measure == "count" else "percent",
        "base_n": "", "flag": "", "table_ref": table, "series_code": "",
    }


def series(tokens, start, n):
    """From tokens[start:], the next n counts, then (after an optional
    '- Dont : filles en %' token) n girls' percentages if printed."""
    i, counts = start, []
    while len(counts) < n and i < len(tokens):
        if _INT.match(tokens[i]):
            counts.append(to_int(tokens[i]))
        elif counts:
            raise ValueError(f"series broken at {tokens[i]!r}")
        i += 1
    if i < len(tokens) and tokens[i].startswith("- Dont"):
        i += 1
    pcts = []
    while len(pcts) < n and i < len(tokens) and _PCT.match(tokens[i]):
        pcts.append(float(tokens[i].replace(",", ".")))
        i += 1
    return counts, (pcts if len(pcts) == n else [])
