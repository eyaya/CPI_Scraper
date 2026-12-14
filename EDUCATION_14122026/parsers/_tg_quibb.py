"""Shared reader for Togo QUIBB reports (helper, not a round).

QUIBB (Questionnaire Unifié des Indicateurs de Base du Bien-être) is the
household survey of the NSO (DGSCN, later INSEED). Its education annex table
"Indicateurs d'éducation et d'alphabétisation par lieu de résidence, groupe
socio-économique et sexe" prints per row: literacy rate (15+) | primary access
| primary net attendance | primary satisfaction | secondary access | secondary
net attendance | secondary satisfaction. Read: literacy and the two NET
ATTENDANCE rates (definitions in the report: primary = children 6-11 attending
primary school, secondary = 12-18 attending secondary school, both at the time
of the survey). Access (< 30 minutes from a school) and satisfaction are not
schema topics. Rows read: Ensemble, Urbain / Rural, regions when printed,
Masculin / Féminin (Homme / Femme). The socio-economic group of the household
head is NOT read: QUIBB 2015 prints 0 / 100 for groups with no sample
(e.g. "Salarié du public" secondary attendance 0), which cannot be taken as
published rates.
"""
from __future__ import annotations

import re

import fitz

POP = {
    "literacy_rate": ("all", "Population aged 15 and over", "15+"),
    "nar_primary": ("primary", "Children aged 6-11 attending primary school", "6-11"),
    "nar_secondary": ("secondary", "Children aged 12-18 attending secondary school", "12-18"),
}
_NUM = re.compile(r"^\d{1,3}(?:,\d+)?$")


def tokens(path):
    fitz.TOOLS.mupdf_display_errors(False)
    doc = fitz.open(path)
    return doc, [[l.strip() for l in p.get_text().splitlines() if l.strip()] for p in doc]


def page_with(pages, pattern, min_page=0):
    for i, cells in enumerate(pages):
        if i >= min_page and any(re.search(pattern, c) for c in cells):
            return cells
    raise ValueError(f"QUIBB: page with {pattern!r} not found")


def row_values(cells, label, n, start=0):
    """The n numbers that follow `label` (exact cell) after position start."""
    i = cells.index(label, start)
    vals = []
    j = i + 1
    while len(vals) < n:
        c = cells[j]
        if not _NUM.match(c):
            raise ValueError(f"QUIBB row {label!r}: unexpected {c!r}")
        vals.append(float(c.replace(",", ".")))
        j += 1
    return vals, j


def rec(survey, period, topic_key, sex, br, char, value, table):
    level, pop, age = POP[topic_key]
    topic = "literacy_rate" if topic_key == "literacy_rate" else "net_attendance_ratio"
    loc = {"Urbain": "urban", "Rural": "rural"}.get(char, "all") if br == "residence" else "all"
    geo = char if br == "region" else "Total country"
    return {
        "survey": survey, "survey_type": "household_survey", "data_owner": "nso",
        "topic": topic, "level": level, "category": "Total", "population": pop,
        "sex": sex, "age_group": age, "breakdown": br,
        "breakdown_label": {"total": "Total", "residence": "Milieu de résidence",
                            "region": "Région"}[br],
        "characteristic": char, "geography": geo, "locality": loc,
        "period": period, "reference_period": period, "frequency": "ad_hoc",
        "measure": "rate", "value": value, "unit": "percent",
        "base_n": "", "flag": "", "table_ref": table, "series_code": "",
    }
