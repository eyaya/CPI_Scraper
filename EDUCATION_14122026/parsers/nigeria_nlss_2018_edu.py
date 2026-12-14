"""Nigeria Living Standards Survey 2018/19 report (NBS, published 2020) ->
education rows. NBS's own survey: survey_type household_survey, period 2018,
reference_period 2018/19.

Read (chapter 2; NIGERIA, Urban / Rural and the states -- Borno, not
surveyed, prints no values and is skipped):
  Table 2.1  percentage reporting literacy in ANY language, population above
             5 years (male / female / all; the per-language columns are not a
             schema quantity);
  Table 2.5  net attendance by school level (primary, junior secondary, senior
             secondary, all) and sex;
  Table 2.6  gross enrolment rates by school level and sex.
NOT READ: Tables 2.2-2.4 -- the report prints their age-group headings as
spreadsheet dates ("05-Sep", "Oct-14", "May-14"), so the bands cannot be read
with confidence; Tables 2.7-2.8 (school type, distance -- not schema topics).
"""
from __future__ import annotations

import pdfplumber
import pandas as pd

from indicators.education.parsers import _ng_edu as N

SURVEY = "Nigeria NLSS 2018/19"
_LEVELS = (("primary", "primary school age"), ("lower_secondary", "junior secondary school age"),
           ("upper_secondary", "senior secondary school age"),
           ("all", "primary and secondary school age"))
_SEX3 = ("male", "female", "total")


def _r(*a, **k):
    return N.rec(SURVEY, "household_survey", "2018", "2018/19", *a, **k)


def parse(local_path: str) -> pd.DataFrame:
    with pdfplumber.open(local_path) as pdf:
        texts = [p.extract_text() or "" for p in pdf.pages[14:27]]
    out = []
    lit = N.rows(N.table_lines(texts, r"^Table 2\.1:", r"^(Table \d|Source|\d+$)"), 13)
    for lab, v in lit:
        if N.cut(lab) is None:
            continue
        for sex, val in (("male", v[10]), ("female", v[11]), ("total", v[12])):
            out.append(_r("literacy_rate", "all", "Population above 5 years of age, literate in any language",
                          sex, "5+", lab, "rate", val, "percent", "Table 2.1"))
    for tab, topic in (("2.5", "net_attendance_ratio"), ("2.6", "gross_enrolment_ratio")):
        got = N.rows(N.table_lines(texts, rf"^Table {tab}:", r"^(Table \d|Source|\d+$)"), 12)
        labs = [l for l, _ in got if N.cut(l) is not None]
        if labs[:3] != ["NIGERIA", "Urban", "Rural"] or len(labs) < 38:
            raise ValueError(f"Table {tab}: rows {labs[:5]}... ({len(labs)})")
        for lab, v in got:
            if N.cut(lab) is None:
                continue
            for j, (lvl, agepop) in enumerate(_LEVELS):
                for s, sex in enumerate(_SEX3):
                    out.append(_r(topic, lvl, f"Population of {agepop}", sex, "Total", lab, "rate",
                                  v[3 * j + s], "percent", f"Table {tab}"))
    return pd.DataFrame(out)


PARSERS = {"nigeria_nlss_2018_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Nigeria/nigeria_nlss_2018_19_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", "Population of primary school age", "total", "Total"): 65.8,
    ("gross_enrolment_ratio", "upper_secondary", "Population of senior secondary school age", "female", "Total"): 61.8,
    ("literacy_rate", "all", "Population above 5 years of age, literate in any language", "total", "Total"): 63.2,
}
