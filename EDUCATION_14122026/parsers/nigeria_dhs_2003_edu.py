"""Nigeria DHS 2003 final report (NPC, with ORC Macro) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Nigeria/
nigeria_dhs_2003_final_report.pdf -- NPC's own copy via a Wayback capture of
population.gov.ng, as the health round), read in place through
`discover: shared_copy`. Fieldwork Mar-Aug 2003 -> period 2003. NPC is the
source of record for Nigeria's DHS rounds (user decision 2026-11-27).

Pages come from the health round's own reader (indicators.health.parsers.
nigeria_dhs_2003._pages), which drops the DHS-4 box-rule lines.

Tables (DHS-4 layout; women and men, female and male, are SECTIONS of one table):
  2.3   attainment of the de facto household population age 6+, FEMALE and MALE
        sections: 7-category distribution (incl. "Don't know/missing") + median
        years
  2.4   NAR and GAR by sex for the DE JURE household population, PRIMARY SCHOOL
        (age 6-11) and SECONDARY SCHOOL (age 12-17) sections; the gender parity
        index is printed for the GAR only
  2.5   repetition and dropout rates by primary grade (1-6), REPETITION RATE and
        DROPOUT RATE sections: one row per printed grade column, the grade in
        `category` ("Grade 1".."Grade 6"), population "De jure household
        population age 5-24 who attended primary school in the previous school
        year"
  3.2   attainment of WOMEN (15-49) and MEN (15-59; the 2003 men's sample runs to
        59) sections: 6-category distribution + median years
  3.3   literacy of WOMEN and MEN sections: 6-category distribution (incl.
        "Missing"; this round has no "blind/visually impaired" column) +
        % literate

GEOGRAPHY: the report prints the six geopolitical zones under the heading
"Region" -> breakdown `zone` (as the health round); no state estimates.

NOT IN THIS ROUND: organised learning, out-of-school, completion.
"""
from __future__ import annotations

import pandas as pd

from indicators.education.parsers._survey_edu import (OMITTED_A, TableSpec, _apply_subs,
                                                      _records, _relabel, ecol, to_education)
from indicators.health.parsers.nigeria_dhs_2003 import _pages as _health_pages

SURVEY = "Nigeria DHS 2003"
PERIOD = "2003"
REFERENCE_PERIOD = "2003"

HEADINGS = {"region": "zone"}

_HH_CATS = ["No education", "Some primary", "Completed primary", "Some secondary",
            "Completed secondary", "More than secondary", "Don't know/missing"]
_ATT_CATS = _HH_CATS[:6]
_LIT_CATS = ["Secondary school or higher", "Can read a whole sentence",
             "Can read part of a sentence", "Cannot read at all",
             "No card with required language", "Missing"]

_PRI = "De jure household population of primary school age (6-11 years)"
_SEC = "De jure household population of secondary school age (12-17 years)"
_GPI = "Ratio of female to male GAR, {lvl} school-age population ({ages} years)"
_HH_F = "De facto female household population age 6 and over"
_HH_M = "De facto male household population age 6 and over"
_FLOW = "De jure household population age 5-24 who attended primary school in the previous school year"
_W, _M = "Women age 15-49", "Men age 15-59"


def _hh_attainment(section, skip, sex, pop):
    # 7 categories, Total, Number, Median
    cols = [ecol(i, "attainment", category=c, base=8) for i, c in enumerate(_HH_CATS)]
    cols.append(ecol(9, "median_years_schooling", base=8))
    return TableSpec("2.3", "Educational attainment of household population", 10, cols,
                     sections={section: pop}, skip_sections=(skip,), sex=sex, age_group="6+")


def _attendance(section, skip, pop, lvl, ages):
    # NAR M F T, GAR M F T, GPI (GAR)
    cols = [ecol(0, "net_attendance_ratio", lvl, sex="male"),
            ecol(1, "net_attendance_ratio", lvl, sex="female"),
            ecol(2, "net_attendance_ratio", lvl),
            ecol(3, "gross_attendance_ratio", lvl, sex="male"),
            ecol(4, "gross_attendance_ratio", lvl, sex="female"),
            ecol(5, "gross_attendance_ratio", lvl),
            ecol(6, "gender_parity_index", lvl, population=_GPI.format(lvl=lvl, ages=ages))]
    return TableSpec("2.4", "School attendance ratios", 7, cols, sections={section: pop},
                     skip_sections=(skip,), age_group=ages)


def _flow(section, skip, topic):
    cols = [ecol(g - 1, topic, "primary", f"Grade {g}") for g in range(1, 7)]
    return TableSpec("2.5", "Grade repetition and dropout rates", 6, cols,
                     sections={section: _FLOW}, skip_sections=(skip,), age_group="5-24")


def _resp_attainment(section, skip, sex, pop, ages):
    # 6 categories, Total, Number, Median
    cols = [ecol(i, "attainment", category=c, base=7) for i, c in enumerate(_ATT_CATS)]
    cols.append(ecol(8, "median_years_schooling", base=7))
    return TableSpec("3.2", "Educational attainment by background characteristics", 9, cols,
                     sections={section: pop}, skip_sections=(skip,), sex=sex, age_group=ages)


def _literacy(section, skip, sex, pop, ages):
    # 6 categories, Total, Number, % literate
    cols = [ecol(i, "literacy_status", category=c, base=7) for i, c in enumerate(_LIT_CATS)]
    cols.append(ecol(8, "literacy_rate", base=7))
    return TableSpec("3.3", "Literacy", 9, cols, sections={section: pop}, skip_sections=(skip,),
                     sex=sex, age_group=ages)


SPECS = [
    _hh_attainment("FEMALE", "MALE", "female", _HH_F),
    _hh_attainment("MALE", "FEMALE", "male", _HH_M),
    _attendance("PRIMARY SCHOOL", "SECONDARY SCHOOL", _PRI, "primary", "6-11"),
    _attendance("SECONDARY SCHOOL", "PRIMARY SCHOOL", _SEC, "secondary", "12-17"),
    _flow("REPETITION RATE", "DROPOUT RATE", "repetition_rate"),
    _flow("DROPOUT RATE", "REPETITION RATE", "dropout_rate"),
    _resp_attainment("WOMEN", "MEN", "female", _W, "15-49"),
    _resp_attainment("MEN", "WOMEN", "male", _M, "15-59"),
    _literacy("WOMEN", "MEN", "female", _W, "15-49"),
    _literacy("MEN", "WOMEN", "male", _M, "15-59"),
]

SUBS = [OMITTED_A]


def parse(local_path: str) -> pd.DataFrame:
    pages = _apply_subs(_health_pages(local_path), SUBS)
    recs = _relabel(_records(pages, SPECS, "dhs", HEADINGS, None, None, None), None)
    return to_education(recs, SURVEY, PERIOD, REFERENCE_PERIOD, "dhs", "nso")


PARSERS = {"nigeria_dhs_2003_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Nigeria/nigeria_dhs_2003_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 60.1,
    ("gross_attendance_ratio", "primary", _PRI): 88.0,
    ("net_attendance_ratio", "secondary", _SEC): 35.1,
    ("gross_attendance_ratio", "secondary", _SEC): 61.2,
    ("gender_parity_index", "primary", _GPI.format(lvl="primary", ages="6-11")): 0.86,
    ("repetition_rate", "primary", _FLOW, "total", "Grade 1"): 3.9,
    ("dropout_rate", "primary", _FLOW, "total", "Grade 6"): 16.9,
    ("median_years_schooling", "all", _HH_F, "female"): 0.2,
    ("median_years_schooling", "all", _HH_M, "male"): 3.6,
    ("attainment", "all", _HH_F, "female", "No education"): 46.1,
    ("attainment", "all", _W, "female", "No education"): 41.6,
    ("attainment", "all", _M, "male", "No education"): 21.6,
    ("literacy_rate", "all", _W, "female"): 48.2,
    ("literacy_rate", "all", _M, "male"): 72.5,
}
