"""South Sudan National Baseline Household Survey 2009 (SSCCSE, now NBS South
Sudan), statistical tables chapter 3 Education -> education rows (round
"South Sudan NBHS 2009", period 2009, household survey).

Same PDF the poverty indicator retains (indicators/poverty/source_data/
South_Sudan/National_Baseline_Household_Survey_2009.pdf), read in place.
  3.1  literacy rate, population 6+, 10+, 15+, 15-24
  3.2  gross attendance rate, 6-13 in primary, 14-16 in secondary
  3.3  net attendance rate, same ages
  3.7  gross and net intake rate in primary (main text table; added
       2026-12-12), by residence, sex and state
Cuts: national, place of residence, sex, age group (literacy), consumption
quintile, state. "Poverty status" rows are not read.
In 3.1 an age row outside a column's population is printed as "0" (e.g. the
6-9 row under "10 years and above") -- such cells are NOT figures and are
skipped by applicability, never emitted as 0. In 3.2 the quintile labels are
printed BELOW their numbers; rows are paired accordingly.
Population labels equal the 2008 census round's, so the series join.
"""
from __future__ import annotations

import re

import pdfplumber
import pandas as pd

from indicators.education.parsers import _eaf_edu as E

SURVEY, PERIOD = "South Sudan NBHS 2009", "2009"
_STATES = ("Upper Nile", "Jonglei", "Unity", "Warrap", "Warap", "Northern Bahr Al Ghazal",
           "Western Bahr Al Ghazal", "Lakes", "Western Equatoria", "Central Equatoria",
           "Eastern Equatoria")
_QUINT = ("Poorest 20%", "Second 20%", "Middle 20%", "Fourth 20%", "Richest 20%")
_LIT = (("Population aged 6 and above", "6+", 6), ("Population aged 10 and above", "10+", 10),
        ("Population aged 15 and above", "15+", 15), ("Population aged 15-24", "15-24", None))
_INT_POP = "Children of official primary school entry age (6)"
_ATT = (("primary", "Children aged 6-13 (primary)", "6-13"),
        ("secondary", "Children aged 14-16 (secondary)", "14-16"))


def _applies(col, age):
    lo = int(re.match(r"\d+", age).group())
    hi = int(re.findall(r"\d+", age)[-1]) if "-" in age else 200
    pop, _, mn = _LIT[col]
    if mn is None:
        return lo >= 15 and hi <= 24
    return lo >= mn


def _body(texts, title):
    joined = "\n".join(texts)
    m = re.search(title, joined, re.M)
    rest = joined[m.end():]
    end = re.search(r"^(3\.\d+ |National Baseline Household Survey 2009)", rest, re.M)
    return [l.strip() for l in rest[:end.start() if end else None].splitlines()]


def _rows(lines, k):
    out, mode, pend = [], None, None
    for i, l in enumerate(lines):
        l2 = l.replace("- ", "-")
        if l in ("Place of residence", "Sex", "Age group", "Consumption quintiles", "State"):
            mode = l
            continue
        if l.lower().startswith("poverty status"):
            mode = "skip"
            continue
        lab, v = E.split(l2)
        if len(v) == k and not lab and mode == "Consumption quintiles":
            pend = v                      # label follows on the next line
            continue
        if pend is not None and l in _QUINT:
            out.append(("consumption_quintile", l, pend))
            pend = None
            continue
        if len(v) != k or not lab:
            continue
        if lab in ("South Sudan", "Southern Sudan"):
            out.append(("total", "Total", v))
        elif mode == "skip":
            continue
        elif lab in ("Urban", "Rural"):
            out.append(("residence", lab, v))
        elif lab in ("Male", "Female"):
            out.append(("sex", lab, v))
        elif lab in _QUINT:
            out.append(("consumption_quintile", lab, v))
        elif lab in _STATES:
            out.append(("region", lab, v))
        elif mode == "Age group" and re.fullmatch(r"\d{1,2}-\d{1,2}|\d{2}\+", lab):
            out.append(("age", lab, v))
    return out


def _rec(topic, level, pop, age, cut, lab, value, table):
    kw, sex = {}, "total"
    if cut == "residence":
        kw = dict(breakdown="residence", blabel="Place of residence", char=lab, locality=lab.lower())
    elif cut == "region":
        kw = dict(geo=lab, blabel="State")
    elif cut == "sex":
        sex = lab.lower()
    elif cut == "age":
        kw = dict(breakdown="age", blabel="Age group", char=lab)
        age = lab
    elif cut == "consumption_quintile":
        kw = dict(breakdown="consumption_quintile", blabel="Consumption quintiles", char=lab)
    return E.rec(SURVEY, topic, level, pop, sex, PERIOD, PERIOD, "rate", value, "percent", table,
                 survey_type="household_survey", age=age, frequency="ad_hoc", **kw)


def parse(local_path: str) -> pd.DataFrame:
    with pdfplumber.open(local_path) as pdf:
        tx = [pdf.pages[i].extract_text() or "" for i in range(92, 99)]
    rows = []
    for cut, lab, v in _rows(_body(tx, r"^3\.1 Literacy rates according to background"), 4):
        for c, ((pop, age, _), x) in enumerate(zip(_LIT, v)):
            if cut == "age" and not _applies(c, lab):
                if x != 0:
                    raise ValueError(f"3.1 age {lab} col {c}: expected 0 placeholder, got {x}")
                continue
            rows.append(_rec("literacy_rate", "all", pop, age, cut, lab, x, "Table 3.1"))
    for title, topic, tab in ((r"^3\.2 Gross attendance rates according", "gross_attendance_ratio", "Table 3.2"),
                              (r"^3\.3 Net attendance rates according", "net_attendance_ratio", "Table 3.3")):
        got = _rows(_body(tx, title), 2)
        if sum(1 for c, _, _ in got if c == "consumption_quintile") != 5 or \
                sum(1 for c, _, _ in got if c == "region") != 10:
            raise ValueError(f"{tab}: rows {[(c, l) for c, l, _ in got]}")
        for cut, lab, v in got:
            for (level, pop, age), x in zip(_ATT, v):
                rows.append(_rec(topic, level, pop, age, cut, lab, x, tab))
    # 3.7 (main text, page 29), added 2026-12-12: gross and net intake rates in
    # primary (P1 entrants per six-year-olds), by residence, sex and state
    with pdfplumber.open(local_path) as pdf:
        tx37 = [pdf.pages[i].extract_text() or "" for i in range(28, 33)]
    got = _rows(_body(tx37, r"^3\.7 Gross and net intake rates in primary school"), 2)
    if sum(1 for c, _, _ in got if c == "region") != 10 or not any(c == "total" for c, _, _ in got):
        raise ValueError(f"3.7: rows {[(c, l) for c, l, _ in got]}")
    for cut, lab, v in got:
        for topic, x in zip(("gross_intake_ratio_first_grade", "net_intake_rate_first_grade"), v):
            rows.append(_rec(topic, "primary", _INT_POP, "6", cut, lab, x, "Table 3.7"))
    return pd.DataFrame(rows)


PARSERS = {"south_sudan_nbhs_2009_edu": parse}
SOURCE_FILE = "indicators/poverty/source_data/South_Sudan/National_Baseline_Household_Survey_2009.pdf"
CHECKS = {
    ("literacy_rate", "all", "Population aged 15 and above"): 27,
    ("literacy_rate", "all", "Population aged 15-24", "female"): 28,
    ("gross_attendance_ratio", "primary", "Children aged 6-13 (primary)"): 65,
    ("net_attendance_ratio", "secondary", "Children aged 14-16 (secondary)"): 3,
    ("gross_intake_ratio_first_grade", "primary", _INT_POP): 66,
    ("net_intake_rate_first_grade", "primary", _INT_POP, "female"): 15,
}
