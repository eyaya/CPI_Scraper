"""Sudan National Baseline Household Survey 2009 (CBS Sudan), annex 1 tables
C1-C2 -> education rows (round "Sudan NBHS 2009", period 2009, household
survey). Coverage: the 15 northern states (today's Sudan) -- "Northern 15
States" is the national row.

Same PDF the poverty indicator retains (indicators/poverty/source_data/Sudan/
CBS_NBHS_2009_National_Baseline.pdf), read in place.
  C1  literacy rate, population 10+ and 15+, total / male / female
  C2  "net enrolment rate" in primary (persons 6-13) and secondary (14-16),
      total / male / female -- a household-survey measure of current
      attendance, emitted under the attendance topic (as for the census and
      other household surveys)
Cuts: national, place of residence, age group (C1), per-capita expenditure
quintile, state (the leading state code is dropped from the label). C2's
"Poverty" rows are mis-set in the PDF ("P 77 ...", "N") and are not read; C1's
poverty rows are not read either (not a standard cut).
In C1 the 10-14 age row prints only the 10+ columns.
"""
from __future__ import annotations

import re

import pdfplumber
import pandas as pd

from indicators.education.parsers import _eaf_edu as E

SURVEY, PERIOD = "Sudan NBHS 2009", "2009"
_POPS = {"lit10": "Population aged 10 and above (15 northern states)",
         "lit15": "Population aged 15 and above (15 northern states)",
         "nar_pri": "Children aged 6-13 (primary, 15 northern states)",
         "nar_sec": "Children aged 14-16 (secondary, 15 northern states)"}
_STATES = ("Northern", "River Nile", "Red Sea", "Kassala", "Al Gadarif", "Khartoum", "Al Gezira",
           "White Nile", "Sinnar", "Blue Nile", "Northern Kordufan", "Southern Kordufan",
           "Northern Darfur", "Western Darfur", "Southern Darfur")
_Q = {"1st (low)": "1st (low)", "2nd": "2nd", "3rd": "3rd", "4th": "4th", "5th (high)": "5th (high)"}


def _classify(lab):
    lab = lab[6:] if lab.startswith("State ") else lab
    if lab.startswith("Northern 15 States"):
        return "total", "Total"
    m = re.match(r"^(\d{2}) (.+)$", lab)
    if m and m.group(2) in _STATES:
        return "region", m.group(2)
    for r in ("Urban", "Rural"):
        if lab.endswith(r):
            return "residence", r
    for q in _Q:
        if lab.endswith(q):
            return "consumption_quintile", q
    m = re.search(r"(\d{2}-\d{2}|\d{2}\+)$", lab)
    if m:
        return "age", m.group(1)
    return None, None


def _rec(key, sex, cut, lab, value, table, topic, level, age):
    kw = {}
    if cut == "residence":
        kw = dict(breakdown="residence", blabel="Place of residence", char=lab, locality=lab.lower())
    elif cut == "region":
        kw = dict(geo=lab, blabel="State")
    elif cut == "consumption_quintile":
        kw = dict(breakdown="consumption_quintile", blabel="Per capita total expenditure quintile", char=lab)
    elif cut == "age":
        kw = dict(breakdown="age", blabel="Age group", char=lab)
        age = lab
    return E.rec(SURVEY, topic, level, _POPS[key], sex, PERIOD, PERIOD, "rate", value, "percent", table,
                 survey_type="household_survey", age=age, frequency="ad_hoc", **kw)


def parse(local_path: str) -> pd.DataFrame:
    with pdfplumber.open(local_path) as pdf:
        tx = [pdf.pages[i].extract_text() or "" for i in range(40, 45)]
    rows = []
    sexes = ("total", "male", "female")
    for title, keys, tab in (
            (r"^C1\. Literacy rates", (("lit10", "literacy_rate", "all", "10+"),
                                       ("lit15", "literacy_rate", "all", "15+")), "Annex C1"),
            (r"^C2\. Net enrolment rates", (("nar_pri", "net_attendance_ratio", "primary", "6-13"),
                                            ("nar_sec", "net_attendance_ratio", "secondary", "14-16")), "Annex C2")):
        lines = E.table(tx, title, stop=r"^Note:")
        seen = set()
        for l in lines:
            lab, v = E.split(l)
            cut, name = _classify(lab)
            if cut is None or lab.startswith("Poverty"):
                continue
            if len(v) == 6:
                parts = ((keys[0], v[:3]), (keys[1], v[3:]))
            elif len(v) == 3 and cut == "age" and tab == "Annex C1":
                parts = ((keys[0], v),)
            else:
                continue
            seen.add((cut, name))
            for (key, topic, level, age), vals in parts:
                for sex, x in zip(sexes, vals):
                    rows.append(_rec(key, sex, cut, name, x, tab, topic, level, age))
        if sum(1 for c, _ in seen if c == "region") != 15 or ("total", "Total") not in seen:
            raise ValueError(f"{tab}: cuts read {sorted(seen)}")
    return pd.DataFrame(rows)


PARSERS = {"sudan_nbhs_2009_edu": parse}
SOURCE_FILE = "indicators/poverty/source_data/Sudan/CBS_NBHS_2009_National_Baseline.pdf"
CHECKS = {
    ("literacy_rate", "all", _POPS["lit15"]): 62,
    ("literacy_rate", "all", _POPS["lit10"], "female"): 56,
    ("net_attendance_ratio", "primary", _POPS["nar_pri"]): 67,
    ("net_attendance_ratio", "secondary", _POPS["nar_sec"], "female"): 23,
}
