"""Seychelles Population and Housing Census 2010 report (National Bureau of
Statistics), Chapter 3 "Education" -> education rows. NSO's own file.
Census 2010 -> "Seychelles PHC 2010", period 2010.

Read:
  Table 3.1   population 5+ by school attendance (Yes / No / Not stated / Total,
              counts) and the printed "% attending", by age group (5-9 ... 65+)
  Table 3.2   % of the population 5-29 NOT attending school, by age group and
              sex (Female | Male | Both sexes as printed)
  Table 3.3a  population 10+ by highest educational attainment: counts and %
              by sex
  Table 3.3b  the same for Seychellois nationals (own population label)
Checks: Yes + No + Not stated = Total on every 3.1 row; female + male = total
and categories sum to the Total in 3.3a/b; every both-sexes value of 3.2 lies
between the female and male values. The "sex differential" column is a
difference of printed shares and is not emitted.
NOT READ: Tables D18a-c (education by disability status).
"""
from __future__ import annotations

import re

import fitz
import pdfplumber
import pandas as pd

SURVEY = "Seychelles PHC 2010"
_N = r"\d{1,3}(?:,\d{3})*|\d+"
_P5 = "Population aged 5 years and over"
_P529 = "Population aged 5-29 years"
_P10 = "Population aged 10 years and over"
_P10N = "Seychellois nationals aged 10 years and over"


def _i(s):
    return int(s.replace(",", ""))


def _rec(topic, cat, pop, sex, age, measure, value, unit, table):
    tot = age in ("Total", "5+", "5-29", "10+")
    return {
        "survey": SURVEY, "survey_type": "census", "data_owner": "nso",
        "topic": topic, "level": "all", "category": cat, "population": pop,
        "sex": sex, "age_group": age, "breakdown": "total" if tot else "age",
        "breakdown_label": "Total" if tot else "Age group",
        "characteristic": "Total" if tot else age, "geography": "Total country", "locality": "all",
        "period": "2010", "reference_period": "2010", "frequency": "ad_hoc",
        "measure": measure, "value": value, "unit": unit,
        "base_n": "", "flag": "", "table_ref": table, "series_code": "",
    }


def _lines(texts, title, stop):
    for t in texts:
        L = t.splitlines()
        for i, l in enumerate(L):
            if l.startswith(title):
                out = []
                for x in L[i + 1:]:
                    if x.startswith(stop):
                        break
                    out.append(x.strip())
                return out
    raise ValueError(f"{title} not found")


def parse(local_path: str) -> pd.DataFrame:
    fitz.TOOLS.mupdf_display_errors(False)
    idx = [i for i, p in enumerate(fitz.open(local_path)) if "Table 3.1:" in p.get_text() or "Table 3.3a:" in p.get_text()]
    idx = [i for i in idx if i > 20]
    with pdfplumber.open(local_path) as pdf:
        texts = [pdf.pages[i].extract_text() or "" for i in idx]
    rows = []

    # Table 3.1 (the page interleaves sidebar text: rows are "age y n ns total pct", maybe followed by text)
    n31 = 0
    for l in _lines(texts, "Table 3.1:", "Table 3.2:"):
        m = re.match(rf"^(\d\d?-\d\d?|65\+|Total)\s+({_N})\s+({_N})\s+({_N})\s+({_N})\s+(\d+\.\d)\b", l)
        if not m:
            continue
        age = m.group(1)
        y, n, ns, tot = (_i(m.group(k)) for k in range(2, 6))
        if y + n + ns != tot:
            raise ValueError(f"3.1 {age}: {y}+{n}+{ns} != {tot}")
        a = "5+" if age == "Total" else age
        for cat, v in (("Attending school", y), ("Not attending school", n), ("Not stated", ns), ("Total", tot)):
            rows.append(_rec("current_attendance", cat, _P5, "total", a, "count", v, "persons", "Table 3.1"))
        rows.append(_rec("current_attendance", "Attending school", _P5, "total", a, "share",
                         float(m.group(6)), "percent", "Table 3.1"))
        n31 += 1
    if n31 != 14:
        raise ValueError(f"Table 3.1: {n31} rows")

    # Table 3.2: age | Female Male Both sexes
    n32 = 0
    for l in _lines(texts, "Table 3.2:", "A higher proportion"):
        m = re.match(r"^(\d\d?-\d\d?)\s+(\d+\.\d)\s+(\d+\.\d)\s+(\d+\.\d)\b", l)
        if not m:
            continue
        f, mm, b = (float(m.group(k)) for k in (2, 3, 4))
        if not min(f, mm) - 0.15 <= b <= max(f, mm) + 0.15:
            raise ValueError(f"3.2 {m.group(1)}: both sexes {b} outside {f} / {mm}")
        age = m.group(1)
        for sex, v in (("female", f), ("male", mm), ("total", b)):
            rows.append(_rec("current_attendance", "Not attending school", _P529, sex, age,
                             "share", v, "percent", "Table 3.2"))
        n32 += 1
    if n32 != 6:
        raise ValueError(f"Table 3.2: {n32} rows")

    # Tables 3.3a / 3.3b: label | F M T counts | F M T % | differential
    for tid, stop, pop in (("Table 3.3a:", "Table 3.3b:", _P10), ("Table 3.3b:", "40", _P10N)):
        got = []
        for l in _lines(texts, tid, stop):
            m = re.match(rf"^(.+?)\s+({_N})\s+({_N})\s+({_N})\s+(\d+(?:\.\d)?)\s+(\d+(?:\.\d)?)\s+(\d+(?:\.\d)?)(?:\s+-?\d+\.\d)?$", l)
            if m:
                got.append((m.group(1), [_i(m.group(k)) for k in (2, 3, 4)], [float(m.group(k)) for k in (5, 6, 7)]))
        if not got or got[-1][0] != "Total":
            raise ValueError(f"{tid}: no Total row")
        for lab, (f, mm, t), _ in got:
            if f + mm != t:
                raise ValueError(f"{tid} {lab}: {f}+{mm} != {t}")
        for k in range(3):
            if sum(c[k] for _, c, _ in got[:-1]) != got[-1][1][k]:
                raise ValueError(f"{tid}: categories do not sum to Total (column {k})")
            if abs(sum(p[k] for _, _, p in got[:-1]) - 100) > 0.6:
                raise ValueError(f"{tid}: % do not sum to 100 (column {k})")
        tab = tid.rstrip(":")
        for lab, counts, pcts in got:
            for sex, c, p in zip(("female", "male", "total"), counts, pcts):
                rows.append(_rec("attainment", lab, pop, sex, "10+", "count", c, "persons", tab))
                rows.append(_rec("attainment", lab, pop, sex, "10+", "share", p, "percent", tab))
    return pd.DataFrame(rows)


PARSERS = {"seychelles_phc_2010_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Seychelles/seychelles_phc_2010_report.pdf"
# CHECKS keys carry no measure: only categories printed once (a count with no
# percent beside it) are checked here; Tables 3.3a/b are checked inside parse()
# (female + male = total, categories = Total, percentages = 100).
CHECKS = {
    ("current_attendance", "all", _P5, "total", "Total"): 84026,
    ("current_attendance", "all", _P5, "total", "Not attending school"): 64275,
    ("current_attendance", "all", _P5, "total", "Not stated"): 1772,
    ("current_attendance", "all", _P529, "male", "Not attending school"): 50.3,
    ("current_attendance", "all", _P529, "female", "Not attending school"): 44.7,
}
