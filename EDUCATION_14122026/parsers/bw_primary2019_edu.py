"""Statistics Botswana, Primary School Stats Brief 2019 -> education rows
(same survey label as the Education Statistics 2014 trend tables, so the
years join one series; data_owner nso, survey_type admin).

Read:
  Table 2.9   primary GER / NER (6-12 and 7-13 bases): ONLY 2015-2019. The
              brief reprints 2010-2014 with small revisions (2013 NER 6-12
              93 vs 92.9 in the 2014 report); those years are already read
              from the 2014 report and are not read twice. 2016: no data.
  Table 2.6   primary enrolment by sex (Total column): 2017-2019 only. 2014 is
              in the 2014 report; 2015 is WITHHELD -- Table 2.6 prints
              176,246 / 168,355 / 344,601 while Table 2.16 prints 176,245 /
              168,373 / 344,618 for the same year.
  Table 2.16  pupil-teacher ratio (total teachers) and pupil-trained teacher
              ratio, 2014-2019 (no 2016).
Checks: male + female = both sexes in Table 2.6.
"""
from __future__ import annotations

import re

import pdfplumber
import pandas as pd

SURVEY = "Botswana Education Statistics (Statistics Botswana)"


def _rec(topic, pop, sex, year, measure, value, table):
    return {
        "survey": SURVEY, "survey_type": "admin", "data_owner": "nso",
        "topic": topic, "level": "primary", "category": "Total", "population": pop, "sex": sex,
        "age_group": "Total", "breakdown": "total", "breakdown_label": "Total",
        "characteristic": "Total", "geography": "Total country", "locality": "all",
        "period": year, "reference_period": year, "frequency": "annual", "measure": measure,
        "value": value, "unit": {"count": "persons", "ratio": "ratio"}.get(measure, "percent"),
        "base_n": "", "flag": "", "table_ref": f"Primary School Stats Brief 2019, {table}",
        "series_code": "",
    }


def _page(pdf, title):
    for pg in pdf.pages:
        t = pg.extract_text() or ""
        if re.search(rf"^{re.escape(title)}", t, re.M) and "...." not in t:   # skip contents pages
            return t
    raise ValueError(f"Botswana primary 2019: {title} not found")


def _n(s):
    s = s.replace(",", "")
    return float(s) if "." in s else int(s)


def parse(local_path: str) -> pd.DataFrame:
    out = []
    with pdfplumber.open(local_path) as pdf:
        t29 = _page(pdf, "Table 2.9: Primary School GER and NER")
        t26 = _page(pdf, "Table 2.6: Enrolment Trends")
        t216 = _page(pdf, "Table 2.16: Primary School Teachers")
    # Table 2.9
    seen = 0
    for m in re.finditer(r"^(20\d\d) ([\d.]+) ([\d.]+) ([\d.]+) ([\d.]+)\s*$", t29, re.M):
        year = m.group(1)
        seen += 1
        if int(year) < 2015:
            continue
        for k, (topic, ages) in enumerate((("gross_enrolment_ratio", "6-12"), ("net_enrolment_ratio", "6-12"),
                                           ("gross_enrolment_ratio", "7-13"), ("net_enrolment_ratio", "7-13"))):
            out.append(_rec(topic, f"Population aged {ages} years", "total", year, "rate",
                            _n(m.group(k + 2)), "Table 2.9"))
    if seen != 9:
        raise ValueError(f"Table 2.9: {seen} years")
    # Table 2.6: year on the Male line; Female / Both Sexes follow
    lines = t26.splitlines()
    for i, l in enumerate(lines):
        m = re.match(r"^(20\d\d) Male (.*)$", l)
        if not m:
            continue
        year = m.group(1)
        male = _n(m.group(2).split()[-1])
        fem = _n(lines[i + 1].split()[-1])
        both = _n(lines[i + 2].split()[-1])
        if not lines[i + 1].startswith("Female") or not lines[i + 2].startswith("Both Sexes") or male + fem != both:
            raise ValueError(f"Table 2.6 {year}: M + F != both")
        if year in ("2017", "2018", "2019"):
            for sex, v in (("male", male), ("female", fem), ("total", both)):
                out.append(_rec("enrolment", "Pupils enrolled in primary schools", sex, year, "count", v, "Table 2.6"))
    # Table 2.16
    years = re.search(r"^YEAR ((?:20\d\d ?)+)\s*$", t216, re.M).group(1).split()
    blk = t216[t216.index("Pupil-Teacher Ratio"):]
    tr = re.search(r"^Trained Teachers ((?:[\d.]+ ?)+)\s*$", blk, re.M).group(1).split()
    tt = re.search(r"^Total Teachers ((?:[\d.]+ ?)+)\s*$", blk, re.M).group(1).split()
    if not (len(years) == len(tr) == len(tt)):
        raise ValueError("Table 2.16: column count")
    for y, a, b in zip(years, tr, tt):
        out.append(_rec("pupil_trained_teacher_ratio", "Pupils per trained teacher, primary schools", "total",
                        y, "ratio", _n(a), "Table 2.16"))
        out.append(_rec("pupil_teacher_ratio", "Pupils per teacher, primary schools", "total",
                        y, "ratio", _n(b), "Table 2.16"))
    return pd.DataFrame(out)


PARSERS = {"bw_primary2019_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Botswana/botswana_primary_stats_brief_2019.pdf"
CHECKS = {
    ("net_enrolment_ratio", "primary", "Population aged 6-12 years", "total", "Total", "2019"): 94.9,
    ("gross_enrolment_ratio", "primary", "Population aged 7-13 years", "total", "Total", "2018"): 115.6,
    ("enrolment", "primary", "Pupils enrolled in primary schools", "total", "Total", "2019"): 371616,
    ("pupil_teacher_ratio", "primary", "Pupils per teacher, primary schools", "total", "Total", "2017"): 25.7,
}
