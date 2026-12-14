"""South Sudan (then Southern Sudan) 2008 census -- "Southern Sudan Census
Tables" analytical tables from the 5th Sudan Population and Housing Census,
2008 (SSCCSE, now NBS South Sudan) -> education rows. Census 2008 -> period
2008, survey_type census, NSO's own file.

Same PDF the labour indicator retains (indicators/labour/source_data/
South_Sudan/South_Sudan_Census_Tables_2008.pdf), read in place. Chapter 4:
  Table 4-1  literacy rate, population 6+, 10+, 15+ and 15-24 ("--" = not
             applicable for that age row, skipped)
  Table 4-2  gross attendance ratio, 6-13 in primary, 14-16 in secondary
  Table 4-3  net attendance ratio, same ages
Cuts read: Southern Sudan (national), urban/rural, state (10), sex, age group
(literacy), educational attainment of the household head. The sex-of-head and
occupation-of-head rows are not read (no standard cut; "Sex of household
head" Male / Female would otherwise be mistaken for the sex cut).
"""
from __future__ import annotations

import re

import pdfplumber
import pandas as pd

from indicators.education.parsers import _eaf_edu as E

SURVEY, PERIOD = "South Sudan Census 2008", "2008"
_STATES = ("Upper Nile", "Jonglei", "Unity", "Warrap", "Northern Bahr El Ghazal",
           "Western Bahr El Ghazal", "Lakes", "Western Equatoria", "Central Equatoria",
           "Eastern Equatoria")
_HHEDU = ("Never attended school", "No qualifications", "No qualification", "Primary",
          "Secondary or higher")
_LIT = (("Population aged 6 and above", "6+"), ("Population aged 10 and above", "10+"),
        ("Population aged 15 and above", "15+"), ("Population aged 15-24", "15-24"))
_ATT = (("primary", "Children aged 6-13 (primary)", "6-13"),
        ("secondary", "Children aged 14-16 (secondary)", "14-16"))


def _classify(lines, k):
    """[(cut, label, values)] for one table body."""
    out, mode = [], None
    for raw in lines:
        l = raw.replace("--", "-").strip()
        if l.startswith("Sex of household head") or l.startswith("Occupational status") or \
                l.startswith("hold head") or l.startswith("Source"):
            mode = "skip"
        elif l.startswith("Sex "):
            mode = "sex"
        elif l.startswith("Educational attainment of"):
            mode = "hhedu"
        elif l.startswith("Age group"):
            mode = "age"
        elif l.startswith(("Urban/rural", "Urban/Rural", "State")):
            mode = None
        lab, v = E.split(l)
        if len(v) != k:
            continue
        lab = re.sub(r"^(Urban/[Rr]ural|State|Age group|Sex|Educational attainment of household head)\s+",
                     "", lab).strip()
        if lab == "Southern Sudan":
            out.append(("total", "Total", v))
        elif lab in ("Urban", "Rural"):
            out.append(("residence", lab, v))
        elif lab in _STATES:
            out.append(("region", lab, v))
        elif mode == "sex" and lab in ("Male", "Female"):
            out.append(("sex", lab, v))
        elif mode == "age" or re.fullmatch(r"\d{1,2}-\d{1,2}|\d{2}\+", lab):
            if mode != "skip":
                out.append(("age", lab, v))
        elif mode == "hhedu" and lab in _HHEDU:
            out.append(("hhedu", lab, v))
    return out


def _rec(topic, level, pop, age, cut, lab, value, table):
    kw, sex = {}, "total"
    if cut == "residence":
        kw = dict(breakdown="residence", blabel="Urban/rural", char=lab, locality=lab.lower())
    elif cut == "region":
        kw = dict(geo=lab, blabel="State")
    elif cut == "sex":
        sex = lab.lower()
    elif cut == "age":
        kw = dict(breakdown="age", blabel="Age group", char=lab)
        age = lab
    elif cut == "hhedu":
        kw = dict(breakdown="household_head_education", blabel="Educational attainment of household head",
                  char=lab)
    return E.rec(SURVEY, topic, level, pop, sex, PERIOD, PERIOD, "rate", value, "percent", table,
                 survey_type="census", age=age, frequency="ad_hoc", **kw)


def parse(local_path: str) -> pd.DataFrame:
    with pdfplumber.open(local_path) as pdf:
        tx = [pdf.pages[i].extract_text() or "" for i in range(86, 93)]
    rows = []
    t = E.table(tx, r"^Table 4-1:")
    got = _classify(t, 4)
    for cut, lab, v in got:
        for (pop, age), x in zip(_LIT, v):
            if x is not None:
                rows.append(_rec("literacy_rate", "all", pop, age, cut, lab, x, "Table 4-1"))
    for title, topic, tab in ((r"^Table 4-2:", "gross_attendance_ratio", "Table 4-2"),
                              (r"^Table 4-3:", "net_attendance_ratio", "Table 4-3")):
        joined = "\n".join(tx)
        i = joined.index(re.search(title, joined, re.M).group(0))
        body = joined[i:].split("Source:")[0].splitlines()[1:]
        for cut, lab, v in _classify(body, 2):
            for (level, pop, age), x in zip(_ATT, v):
                rows.append(_rec(topic, level, pop, age, cut, lab, x, tab))
    df = pd.DataFrame(rows)
    nat = df[(df["breakdown"] == "total") & (df["sex"] == "total")]
    if len(nat) != 8:
        raise ValueError(f"expected 8 national rows, got {len(nat)}")
    if df["geography"].nunique() != 11:
        raise ValueError("not all 10 states read")
    return df


PARSERS = {"south_sudan_census_2008_edu": parse}
SOURCE_FILE = "indicators/labour/source_data/South_Sudan/South_Sudan_Census_Tables_2008.pdf"
CHECKS = {
    ("literacy_rate", "all", "Population aged 15 and above"): 26.8,
    ("literacy_rate", "all", "Population aged 15-24", "female"): 29.6,
    ("gross_attendance_ratio", "primary", "Children aged 6-13 (primary)"): 52.5,
    ("net_attendance_ratio", "secondary", "Children aged 14-16 (secondary)"): 3.2,
    ("net_attendance_ratio", "primary", "Children aged 6-13 (primary)", "male"): 32.7,
}
