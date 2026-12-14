"""KNBS Statistical Abstract 2018, chapter 15 Education -> education rows.

Same PDF the GDP indicator retains (indicators/gdp/source_data/Kenya/
KNBS_Statistical_Abstract_2018.pdf), read in place. KNBS publishes the tables
(source line: Ministry of Education / Commission for University Education):
data_owner nso, survey_type admin, enrolment as at January -> period = year;
university academic years "2011/12" -> period 2011.

Read:
  15.16  primary and secondary enrolment, teacher trainees, TIVET students,
         2009-2017
  15.18  primary enrolment by county (47), 2011-2017
  15.19  secondary enrolment by sex (Form totals), 2013-2017
  15.20  secondary enrolment by county, 2012-2017
  15.31a / b  public and private university enrolment (Total rows),
         2011/12-2017/18
SELF-CONTRADICTIONS WITHHELD: the abstract prints different totals for the
same quantity -- primary 2016 / 2017 (15.16: 10,285,388 / 10,403,700 vs 15.18
county totals 10,062,030 / 10,177,774), secondary 2016 (15.20 county total
2,656,374 vs 2,723,688) and 2017 (2,830,800 vs 2,830,938 vs 2,760,839). Those
national figures and the county / sex rows of those years are not emitted.
Both county tables omit Uasin Gishu (46 counties printed, TOTAL includes it):
the 46 are emitted as printed and the TOTAL is checked to exceed their sum by a
small positive residual in every kept year.
"""
from __future__ import annotations

import re

import pdfplumber
import pandas as pd

from indicators.education.parsers import _eaf_edu as E

SURVEY = "Kenya Education Statistics (KNBS Statistical Abstract)"
POP = {
    "pri": "Pupils enrolled in primary schools",
    "sec": "Students enrolled in secondary schools",
    "ttc": "Teacher trainees enrolled in teacher training colleges",
    "tivet": "Students enrolled in TIVET institutions",
    "pub": "Students enrolled in public universities",
    "pvt": "Students enrolled in private universities",
}
_LEVEL = {"pri": "primary", "sec": "secondary", "ttc": "post_secondary", "tivet": "tvet",
          "pub": "tertiary", "pvt": "tertiary"}
_Y9 = list(range(2009, 2018))
_WITHHOLD = {("pri", 2016), ("pri", 2017), ("sec", 2016), ("sec", 2017)}


def _county(lines, years, keep):
    """county -> [values], total -> [values]. Both county tables OMIT Uasin
    Gishu (46 counties printed; the TOTAL includes it), so the check is that
    the TOTAL exceeds the printed counties by a positive residual in every
    kept year (Uasin Gishu's enrolment), not equality."""
    out, total = {}, None
    for l in lines:
        lab, v = E.split(l)
        lab = lab.rstrip(". ").strip()
        if len(v) != len(years) or not lab or lab.upper() == "COUNTY":
            continue
        if lab.upper() == "TOTAL":
            total = v
        else:
            out[lab] = v
    if total is None or len(out) != 46 or any("Uasin" in c for c in out):
        raise ValueError(f"county table: {len(out)} counties, total {total}")
    for j, y in enumerate(years):
        if y in keep:
            gap = total[j] - sum(v[j] for v in out.values())
            if not 0 < gap < 0.05 * total[j]:
                raise ValueError(f"county column {y}: residual {gap} implausible")
    return out, total


def parse(local_path: str) -> pd.DataFrame:
    with pdfplumber.open(local_path) as pdf:
        texts = [pdf.pages[i].extract_text() or "" for i in range(279, 294)]
    rows = []

    def add(key, sex, y, v, tab, geo="Total country", ref=None):
        rows.append(E.rec(SURVEY, "enrolment", _LEVEL[key], POP[key], sex, y, ref or y, "count", v,
                          "persons", tab, geo=geo, blabel="County"))

    t = E.table(texts, r"^Table 15\.16: Primary and Secondary Schools Enrolment")
    nat = {}
    for key, lab in (("pri", "Primary Schools"), ("sec", "Secondary Schools"),
                     ("ttc", "Teacher Training1?"), ("tivet", "TIVET institutions")):
        v = E.row(t, lab)
        if len(v) != 9:
            raise ValueError(f"15.16 {lab}: {v}")
        nat[key] = dict(zip(_Y9, v))
        for y, x in zip(_Y9, v):
            if (key, y) not in _WITHHOLD:
                add(key, "total", y, x, "Table 15.16")

    yrs = list(range(2011, 2018))
    cty, tot = _county(E.table(texts, r"^Table 15\.18: Primary School Enrolment by County"), yrs,
                       [y for y in yrs if ("pri", y) not in _WITHHOLD])
    for j, y in enumerate(yrs):
        if ("pri", y) in _WITHHOLD:
            continue
        if tot[j] != nat["pri"][y]:
            raise ValueError(f"15.18 total {y} != 15.16")
        for c, v in cty.items():
            add("pri", "total", y, v[j], "Table 15.18", geo=c)

    yrs = list(range(2012, 2018))
    cty, tot = _county(E.table(texts, r"^Table 15\.20: Secondary Schools Enrolment by County"), yrs,
                       [y for y in yrs if ("sec", y) not in _WITHHOLD])
    for j, y in enumerate(yrs):
        if ("sec", y) in _WITHHOLD:
            continue
        if tot[j] != nat["sec"][y]:
            raise ValueError(f"15.20 total {y} != 15.16")
        for c, v in cty.items():
            add("sec", "total", y, v[j], "Table 15.20", geo=c)

    # 15.19: two blocks (2013-2015, 2016-2017), Total row = Male Female Total per year
    t = E.table(texts, r"^Table 15\.19: Secondary School Students Enrolled by Form", stop=r"^Source")
    tot_lines = [E.split(l)[1] for l in t if l.startswith("Total ")]
    if len(tot_lines) != 2:
        raise ValueError(f"15.19: {len(tot_lines)} Total rows")
    blocks = [((2013, 2014, 2015), tot_lines[0]), ((2016, 2017), tot_lines[1])]
    for years, v in blocks:
        for j, y in enumerate(years):
            m, f, tt = v[3 * j:3 * j + 3]
            if m + f != tt:
                raise ValueError(f"15.19 {y}: {m}+{f} != {tt}")
            if ("sec", y) in _WITHHOLD:
                continue
            if tt != nat["sec"][y]:
                raise ValueError(f"15.19 {y} total != 15.16")
            add("sec", "male", y, m, "Table 15.19")
            add("sec", "female", y, f, "Table 15.19")

    for key, title, lab in (("pub", r"^Table 15\.31a: Student Enrolment in Public Universities", "Total"),
                            ("pvt", r"^Table 15\.31b: Student Enrolment in Private Universities", "TOTAL")):
        t = E.table(texts, title)
        hdr = next(l for l in t if re.search(r"\d{4}/\d{2}", l))
        ays = re.findall(r"(\d{4})/(\d{2})", hdr)
        v = E.row(t, lab)
        if len(v) != len(ays):
            raise ValueError(f"{title}: {v}")
        for (y, yy), x in zip(ays, v):
            add(key, "total", int(y), x, title[7:20].strip(), ref=f"{y}/{yy}")
    return pd.DataFrame(rows)


PARSERS = {"kenya_abstract_2018_edu": parse}
SOURCE_FILE = "indicators/gdp/source_data/Kenya/KNBS_Statistical_Abstract_2018.pdf"
CHECKS = {
    ("enrolment", "primary", POP["pri"], "total", "Total", "2009"): 8986400,
    ("enrolment", "primary", POP["pri"], "total", "Total", "2015"): 10090759,
    ("enrolment", "secondary", POP["sec"], "female", "Total", "2015"): 1210533,
    ("enrolment", "tvet", POP["tivet"], "total", "Total", "2017"): 275139,
    ("enrolment", "tertiary", POP["pub"], "total", "Total", "2017"): 494896,
    ("enrolment", "tertiary", POP["pvt"], "total", "Total", "2011"): 60712,
}
