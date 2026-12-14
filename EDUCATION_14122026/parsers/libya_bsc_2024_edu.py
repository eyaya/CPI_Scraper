"""Libya Bureau of Statistics and Census (BSC), Statistical Book 2024 (bilingual
Arabic / English, published May 2026), education chapter -> education rows.

The BSC publishes the tables; their source line is the Ministry of Education
(general education) and the Ministry of Higher Education and Scientific
Research (universities). NSO-published official statistics: data_owner nso,
survey_type admin, academic year 2023-2024 -> period 2023.

Read (pdfplumber text: the figures line comes first, then the English label):
  "Number of Classes, Pupils and Students in General Education by Educational
   Stage" -- kindergarten / pre-primary, basic (first part = grades 1-6),
   basic (second part = grades 7-9), secondary, religious, adult education
   and total; columns class density | total | female | male | classes;
  "Number of Classes and Pupils by Region in Basic Education" and "... Students
   by Region in Secondary Education" -- six regions + total, total | female |
   male | classes;
  "Number of Students in Libyan Public Universities and Academies" -- the
   Total row only (the rows are institutions, not areas).
The stage table's "Class density" column is emitted as pupils_per_class
(2026-12-12). Checks: female + male = total on every row; regions sum to the total; the
basic-education regional total = basic first + second part. Classes (counts)
are not a schema topic. The 2023 Statistical Book prints the same
academic year (2023-2024) and is not read a second time.
"""
from __future__ import annotations

import re

import pdfplumber
import pandas as pd

SURVEY = "Libya Education Statistics (BSC Statistical Book)"
PERIOD, REF = "2023", "2023-2024"
_STAGES = {
    "Kindergarten / Pre-primary": ("pre_primary", "Children enrolled in kindergarten / pre-primary"),
    "Basic (first part)": ("primary", "Pupils enrolled in basic education, first part (grades 1-6)"),
    "Basic (second part)": ("lower_secondary", "Pupils enrolled in basic education, second part (grades 7-9)"),
    "Secondary": ("upper_secondary", "Students enrolled in secondary education"),
    "Religious": ("other", "Pupils and students enrolled in religious education"),
    "Adult Education": ("other", "Pupils and students enrolled in adult education"),
    "Total": ("all", "Pupils and students enrolled in general education"),
}
_BASIC = ("basic", "Pupils enrolled in basic education (grades 1-9)")
_REGIONS = ("Western mountain", "Western plain", "Greater tripoli", "Middle", "Eastern", "Southern")
_UNI = ("tertiary", "Students enrolled in public universities and academies")


def _rec(level, pop, sex, geo, value, table):
    nat = geo == "Total country"
    return {
        "survey": SURVEY, "survey_type": "admin", "data_owner": "nso",
        "topic": "enrolment", "level": level, "category": "Total", "population": pop,
        "sex": sex, "age_group": "Total", "breakdown": "total" if nat else "region",
        "breakdown_label": "Total" if nat else "Region", "characteristic": "Total" if nat else geo,
        "geography": geo, "locality": "all", "period": PERIOD, "reference_period": REF,
        "frequency": "annual", "measure": "count", "value": value, "unit": "persons",
        "base_n": "", "flag": "", "table_ref": table, "series_code": "",
    }


def _pairs(text, k):
    """(english label, [k ints]) where a line of k integers is followed by its label."""
    lines = [l.strip() for l in text.splitlines()]
    out = []
    for i, l in enumerate(lines[:-1]):
        if re.fullmatch(r"(?:\d+\s+){%d}\d+" % (k - 1), l):
            out.append((lines[i + 1], [int(x) for x in l.split()]))
    return out


def _page(texts, title):
    for t in texts:
        if title in t and re.search(r"\d{4,}", t) and "Source" in t:
            return t
    raise ValueError(f"Libya BSC 2024: table {title!r} not found")


def parse(local_path: str) -> pd.DataFrame:
    with pdfplumber.open(local_path) as pdf:
        texts = [p.extract_text() or "" for p in pdf.pages[40:75]]
    rows = []
    # by stage (national)
    t = _page(texts, "Number of Classes, Pupils and Students in General Education by Educational Stage")
    stage = {}
    for lab, (dens, tot, fem, male, cls) in _pairs(t, 5):
        if lab not in _STAGES:
            continue
        if fem + male != tot:
            raise ValueError(f"stage {lab}: {fem}+{male} != {tot}")
        stage[lab] = tot
        level, pop = _STAGES[lab]
        for sex, v in (("total", tot), ("female", fem), ("male", male)):
            rows.append(_rec(level, pop, sex, "Total country", v, "General education by stage"))
        # "Class density" as printed (pupils per class) -> pupils_per_class
        r = _rec(level, f"Pupils per class, {lab}", "total", "Total country", dens, "General education by stage")
        r.update(topic="pupils_per_class", measure="ratio", unit="ratio")
        rows.append(r)
    if set(stage) != set(_STAGES):
        raise ValueError(f"stages read: {sorted(stage)}")
    # by region
    for title, (level, pop), expect in (
            ("Number of Classes and Pupils by Region in Basic Education", _BASIC,
             stage["Basic (first part)"] + stage["Basic (second part)"]),
            ("Number of Classes and Students by Region in Secondary Education",
             _STAGES["Secondary"], stage["Secondary"])):
        got = dict(_pairs(_page(texts, title), 4))
        if set(_REGIONS) - set(got) or "Total" not in got:
            raise ValueError(f"{title}: rows {sorted(got)}")
        for lab in _REGIONS + ("Total",):
            tot, fem, male, _cls = got[lab]
            if fem + male != tot:
                raise ValueError(f"{title} {lab}: {fem}+{male} != {tot}")
        if sum(got[r][0] for r in _REGIONS) != got["Total"][0] or got["Total"][0] != expect:
            raise ValueError(f"{title}: regions / total do not agree")
        for lab in _REGIONS + ("Total",):
            tot, fem, male, _ = got[lab]
            geo = "Total country" if lab == "Total" else lab
            if lab == "Total" and level == "upper_secondary":
                continue      # already emitted from the stage table
            for sex, v in (("total", tot), ("female", fem), ("male", male)):
                rows.append(_rec(level, pop, sex, geo, v, title))
    # universities: Total row only
    t = _page(texts, "Number of Students in Libyan Public Universities and Academies")
    m = re.search(r"^Total (\d+)", t, re.M)
    if not m:
        raise ValueError("universities: Total row not found")
    rows.append(_rec(*_UNI, "total", "Total country", int(m.group(1)),
                     "Students in public universities and academies"))
    return pd.DataFrame(rows)


PARSERS = {"libya_bsc_2024_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Libya/libya_bsc_statistical_book_2024.pdf"
CHECKS = {
    ("enrolment", "all", "Pupils and students enrolled in general education", "total", "Total", "2023"): 1887466,
    ("enrolment", "primary", "Pupils enrolled in basic education, first part (grades 1-6)",
     "female", "Total", "2023"): 541373,
    ("enrolment", "upper_secondary", "Students enrolled in secondary education", "male", "Total", "2023"): 110260,
    ("enrolment", "basic", "Pupils enrolled in basic education (grades 1-9)", "total", "Total", "2023"): 1566542,
    ("enrolment", "tertiary", "Students enrolled in public universities and academies", "total", "Total", "2023"): 404970,
    ("pupils_per_class", "all", "Pupils per class, Total", "total", "Total", "2023"): 26,
    ("pupils_per_class", "upper_secondary", "Pupils per class, Secondary", "total", "Total", "2023"): 27,
}
