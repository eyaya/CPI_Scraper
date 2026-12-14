"""Tanzania DHS 2004-05 final report (NBS and OCGS Zanzibar, with ORC Macro) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Tanzania/
tanzania_dhs_2004_05_final_report.pdf -- OCGS's own file via a Wayback capture;
provenance in the health descriptor), read in place through `discover:
shared_copy`, with the health round's page reader (_pages). Fieldwork October
2004 - February 2005 -> period 2004, reference_period "2004-05".

DHS-4/5 layout, every background characteristic as printed:
  2.4.1 / 2.4.2  attainment of the de facto female / male household population
                 age 6+: No education/preprimary, Some primary, Completed primary
                 (Standard 7 or 8), Secondary+, Don't know/missing + median years
  2.5.1          PRIMARY school NAR / GAR by sex for the DE JURE household
                 population (7-13), ONE gender parity index, of the GAR
  2.5.2          SECONDARY school, the same (14-19)
  3.2.1 / 3.2.2  attainment of women / men 15-49 (4 categories; Number before
                 Median) + median years
  3.3.1          literacy of women 15-49: Post-primary, secondary school or
                 higher; Can read a whole sentence; Can read part of a sentence;
                 Cannot read at all; No card with required language/blind; Missing
  3.3.2          literacy of men 15-49: the same without Missing
GEOGRAPHY as printed: residence; the Mainland/Zanzibar block (Mainland, its
"Total urban" / "Dar es Salaam city" / "Other urban" / "Total rural" sub-rows,
Zanzibar, Unguja, Pemba -> `mainland_zanzibar`); zones; regions.

NOT IN THIS ROUND: organised learning, out-of-school, completion and learning
outcomes.
"""
from __future__ import annotations

import re

from indicators.health.parsers.tanzania_dhs_2004 import HEADINGS, WRAPPED, _pages

from indicators.education.parsers._dhs8_edu import hh_attainment
from indicators.education.parsers._survey_edu import (OMITTED_A, TableSpec, _records, _relabel,
                                                      ecol, to_education)

SURVEY = "Tanzania DHS 2004"
PERIOD = "2004"
REFERENCE_PERIOD = "2004-05"

_HHF = "De facto female household population age 6 and over"
_HHM = "De facto male household population age 6 and over"
_PRI = "De jure household population of primary school age (7-13 years)"
_SEC = "De jure household population of secondary school age (14-19 years)"
_W = "Women age 15-49"
_M = "Men age 15-49"
_HH = ["No education/preprimary", "Some primary", "Completed primary", "Secondary+"]
_RESP = ["No education", "Some primary", "Completed primary", "Secondary+"]
_LITW = ["Post-primary, secondary school or higher", "Can read a whole sentence",
         "Can read part of a sentence", "Cannot read at all",
         "No card with required language/blind", "Missing"]
_LITM = _LITW[:-1]


def _att(table, title, pop, lvl, ages):
    cols = [ecol(0, "net_attendance_ratio", lvl, sex="male"),
            ecol(1, "net_attendance_ratio", lvl, sex="female"),
            ecol(2, "net_attendance_ratio", lvl),
            ecol(3, "gross_attendance_ratio", lvl, sex="male"),
            ecol(4, "gross_attendance_ratio", lvl, sex="female"),
            ecol(5, "gross_attendance_ratio", lvl),
            ecol(6, "gender_parity_index", lvl,
                 population=f"Ratio of female to male GAR, {lvl} school-age population ({ages} years)")]
    return TableSpec(table, title, 7, cols, population=pop, age_group=ages)


def _resp(table, sex, pop):
    # 4 categories, Total, Number, Median
    cols = [ecol(i, "attainment", category=c, base=5) for i, c in enumerate(_RESP)]
    cols.append(ecol(6, "median_years_schooling", base=5))
    who = "women" if sex == "female" else "men"
    return TableSpec(table, f"Educational attainment by background characteristics: {who}", 7,
                     cols, population=pop, sex=sex, age_group="15-49")


def _lit(table, sex, pop, cats):
    # categories, Total, Number, Percent literate
    n = len(cats)
    cols = [ecol(i, "literacy_status", category=c, base=n + 1) for i, c in enumerate(cats)]
    cols.append(ecol(n + 2, "literacy_rate", base=n + 1))
    who = "women" if sex == "female" else "men"
    return TableSpec(table, f"Literacy: {who}", n + 3, cols, population=pop, sex=sex,
                     age_group="15-49")


SPECS = [
    hh_attainment("2.4.1", "female", _HHF, cats=_HH, dk=True, age="6+",
                  title="Educational attainment of household population: female"),
    hh_attainment("2.4.2", "male", _HHM, cats=_HH, dk=True, age="6+",
                  title="Educational attainment of household population: male"),
    _att("2.5.1", "School attendance ratios: primary school", _PRI, "primary", "7-13"),
    _att("2.5.2", "School attendance ratios: secondary school", _SEC, "secondary", "14-19"),
    _resp("3.2.1", "female", _W),
    _resp("3.2.2", "male", _M),
    _lit("3.3.1", "female", _W, _LITW),
    _lit("3.3.2", "male", _M, _LITM),
]


def parse(local_path: str):
    rx_a = re.compile(OMITTED_A[0])
    pages = [[rx_a.sub(OMITTED_A[1], l) for l in pg] for pg in _pages(local_path)]
    recs = _relabel(_records(pages, SPECS, "dhs", HEADINGS, WRAPPED, None, None), None)
    df = to_education(recs, SURVEY, PERIOD, REFERENCE_PERIOD, "dhs")
    # The household tables label their "don't know" column "Don't know/missing".
    df.loc[df["category"] == "Don't know", "category"] = "Don't know/missing"
    return df


PARSERS = {"tanzania_dhs_2004_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Tanzania/tanzania_dhs_2004_05_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 73.1,
    ("gross_attendance_ratio", "primary", _PRI): 102.3,
    ("net_attendance_ratio", "secondary", _SEC): 7.1,
    ("gross_attendance_ratio", "secondary", _SEC): 9.2,
    ("median_years_schooling", "all", _HHF, "female"): 2.4,
    ("median_years_schooling", "all", _HHM, "male"): 3.2,
    ("attainment", "all", _HHF, "female", "No education/preprimary"): 33.3,
    ("attainment", "all", _W, "female", "No education"): 24.2,
    ("median_years_schooling", "all", _W, "female"): 6.2,
    ("attainment", "all", _M, "male", "No education"): 11.8,
    ("median_years_schooling", "all", _M, "male"): 6.3,
    ("literacy_rate", "all", _W, "female"): 67.3,
    ("literacy_rate", "all", _M, "male"): 80.0,
}
