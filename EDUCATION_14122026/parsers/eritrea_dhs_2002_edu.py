"""Eritrea DHS 2002 final report (NSEO, with ORC Macro) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Eritrea/
eritrea_dhs_2002_final_report.pdf -- the DHS Program copy, labelled as the
fallback: no .gov.er host resolves and the Internet Archive holds none), read
in place through `discover: shared_copy`. Fieldwork Mar-Jun 2002 -> period 2002.

Pages: the health round's column-clipping reader (indicators.health.parsers.
eritrea_dhs_2002._clip_pages, for tables set in the right-hand text column),
then only the DHS-4 box-rule lines and the stray replacement character are
dropped. (The health round's own _prep also ends every table at its Total row,
which would cut Table 2.4 off after its MALE section, so it is not used.)

Tables (DHS-4 layout, all background characteristics as printed: residence as
"Total urban" with its two strata "Asmara" and "Other towns", and "Rural";
the six zobas as `region`; wealth quintiles):
  2.4     attainment of the de facto household population age 6+, MALE and
          FEMALE sections: 7-category distribution (incl. "Don't know/missing")
          + median years + % literate
  2.5.1   primary school (age 7-11) NAR and GAR by sex, GPI (GAR only), de jure
  2.5.2   middle school (age 12-13): the same, filed as lower_secondary with
          the printed level name in the population
  2.5.3   secondary school (age 14-17): the same, filed as upper_secondary
  3.5     attainment of women 15-49 (8 categories: the middle-school level is
          its own pair of categories) + median years + % literate. This round
          prints no men's education table.

NOT IN THIS ROUND: Table 3.6 (reasons for leaving school, no schema topic);
organised learning, out-of-school, completion.
"""
from __future__ import annotations

import re

import pandas as pd

from indicators.education.parsers._survey_edu import (OMITTED_A, TableSpec, _apply_subs,
                                                      _records, _relabel, ecol, to_education)
from indicators.health.parsers import eritrea_dhs_2002 as _h
from indicators.health.parsers.dhs_report import read_pdf_lines

SURVEY = "Eritrea DHS 2002"
PERIOD = "2002"
REFERENCE_PERIOD = "2002"

HEADINGS = {**_h.HEADINGS, "zoba": "region", "wealth index": "wealth_quintile"}

_HH_CATS = ["No education", "Some primary", "Completed primary", "Some secondary",
            "Completed secondary", "More than secondary", "Don't know/missing"]
_W_CATS = ["No education", "Some primary", "Completed primary", "Some middle",
           "Completed middle", "Some secondary", "Completed secondary", "More than secondary"]

_HH_F = "De facto female household population age 6 and over"
_HH_M = "De facto male household population age 6 and over"
_W = "Women age 15-49"
_ATT = "De jure household population of {name} school age ({ages} years)"
_GPI = "Ratio of female to male GAR, {name} school-age population ({ages} years)"


def _hh(section, skip, sex, pop):
    # 7 categories, Total, Number, Median, % literate
    cols = [ecol(i, "attainment", category=c, base=8) for i, c in enumerate(_HH_CATS)]
    cols += [ecol(9, "median_years_schooling", base=8), ecol(10, "literacy_rate", base=8)]
    return TableSpec("2.4", "Educational attainment of the household population", 11, cols,
                     sections={section: pop}, skip_sections=(skip,), sex=sex, age_group="6+")


def _att(table, title, name, lvl, ages):
    pop = _ATT.format(name=name, ages=ages)
    cols = [ecol(0, "net_attendance_ratio", lvl, sex="male"),
            ecol(1, "net_attendance_ratio", lvl, sex="female"),
            ecol(2, "net_attendance_ratio", lvl),
            ecol(3, "gross_attendance_ratio", lvl, sex="male"),
            ecol(4, "gross_attendance_ratio", lvl, sex="female"),
            ecol(5, "gross_attendance_ratio", lvl),
            ecol(6, "gender_parity_index", lvl, population=_GPI.format(name=name, ages=ages))]
    return TableSpec(table, title, 7, cols, population=pop, age_group=ages)


SPECS = [
    _hh("MALE", "FEMALE", "male", _HH_M),
    _hh("FEMALE", "MALE", "female", _HH_F),
    _att("2.5.1", "Primary school attendance ratios", "primary", "primary", "7-11"),
    _att("2.5.2", "Middle school attendance ratios", "middle", "lower_secondary", "12-13"),
    _att("2.5.3", "Secondary school attendance ratios", "secondary", "upper_secondary", "14-17"),
    # 8 categories, Total, Number, Median, % literate
    TableSpec("3.5", "Educational attainment by background characteristics", 12,
              [ecol(i, "attainment", category=c, base=9) for i, c in enumerate(_W_CATS)]
              + [ecol(10, "median_years_schooling", base=9), ecol(11, "literacy_rate", base=9)],
              population=_W, sex="female", age_group="15-49"),
]

_RULE = re.compile(r"^[–—\-\s�]+$")
SUBS = [OMITTED_A]


def _pages(path: str) -> list[list[str]]:
    pages = _h._clip_pages(path, read_pdf_lines(path))
    out = []
    for p in pages:
        new = []
        for s in p:
            if _RULE.match(s):
                continue
            s = s.replace("�", "").strip()
            if s:
                new.append(s)
        out.append(new)
    return out


def parse(local_path: str) -> pd.DataFrame:
    pages = _apply_subs(_pages(local_path), SUBS)
    recs = _relabel(_records(pages, SPECS, "dhs", HEADINGS, _h.WRAPPED, None, None), None)
    return to_education(recs, SURVEY, PERIOD, REFERENCE_PERIOD, "dhs", "nso")


PARSERS = {"eritrea_dhs_2002_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Eritrea/eritrea_dhs_2002_final_report.pdf"
CHECKS = {
    ("attainment", "all", _HH_M, "male", "No education"): 39.1,
    ("attainment", "all", _HH_F, "female", "No education"): 52.4,
    ("median_years_schooling", "all", _HH_M, "male"): 0.7,
    ("literacy_rate", "all", _HH_M, "male"): 59.4,
    ("literacy_rate", "all", _HH_F, "female"): 43.5,
    ("net_attendance_ratio", "primary", _ATT.format(name="primary", ages="7-11")): 61.2,
    ("gross_attendance_ratio", "primary", _ATT.format(name="primary", ages="7-11")): 100.5,
    ("gender_parity_index", "primary", _GPI.format(name="primary", ages="7-11")): 0.89,
    ("attainment", "all", _W, "female", "No education"): 50.1,
    ("literacy_rate", "all", _W, "female"): 49.1,
}
