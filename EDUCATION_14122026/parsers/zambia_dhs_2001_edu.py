"""Zambia DHS 2001-02 final report (CSO, now ZamStats; Central Board of Health; with ORC Macro) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Zambia/
zambia_dhs_2001_final_report.pdf; provenance in the health descriptor), read in
place through `discover: shared_copy`, with the health round's own page reader
(_clip_pages + _prep: rule lines dropped, spaced footnote markers removed).
Fieldwork November 2001 - May 2002 -> period 2001, reference_period "2001-02".

DHS-4 layout: sex is a SECTION (MALE / FEMALE, WOMEN / MEN) inside one table, so
each section is read with its own spec (the other section skipped). Every
background characteristic as printed:
  2.4   attainment of the de facto male / female household population age 6+
        (6 categories + "Don't know/missing") + median years
  2.5   NAR / GAR by sex, PRIMARY SCHOOL (7-13) and SECONDARY SCHOOL (14-18), for
        the DE JURE household population; ONE gender parity index, of the GAR
  3.2   attainment of women 15-49 / men 15-59 (top category "Higher") + median years
  3.3   literacy of women 15-49 / men 15-59 (top category "Secondary school or
        higher", plus "Don't know/missing") + percent literate
Men's tables cover the whole men's sample (15-59): no 15-49 subtotal is printed.

NOT IN THIS ROUND: participation in organised learning, out-of-school,
completion and learning outcomes; no wealth quintile is tabulated.
"""
from __future__ import annotations

from indicators.health.parsers import dhs_report as _dhs
from indicators.health.parsers.zambia_dhs_2001 import HEADINGS, WRAPPED, _clip_pages, _prep

from indicators.education.parsers._survey_edu import (TableSpec, _records, _relabel, ecol,
                                                      to_education)

SURVEY = "Zambia DHS 2001"
PERIOD = "2001"
REFERENCE_PERIOD = "2001-02"

_HHF = "De facto female household population age 6 and over"
_HHM = "De facto male household population age 6 and over"
_PRI = "De jure household population of primary school age (7-13 years)"
_SEC = "De jure household population of secondary school age (14-18 years)"
_W = "Women age 15-49"
_M = "Men age 15-59"
_ATT_HH = ["No education", "Some primary", "Completed primary", "Some secondary",
           "Completed secondary", "More than secondary", "Don't know/missing"]
_ATT_R = ["No education", "Some primary", "Completed primary", "Some secondary",
          "Completed secondary", "Higher"]
_LIT = ["Secondary school or higher", "Can read a whole sentence", "Can read part of a sentence",
        "Cannot read at all", "No card with required language", "Don't know/missing"]


def _hh(section, skip, sex, pop):
    # 7 categories, Total, Number, Median
    cols = [ecol(i, "attainment", category=c, base=8) for i, c in enumerate(_ATT_HH)]
    cols.append(ecol(9, "median_years_schooling", base=8))
    return TableSpec("2.4", "Educational attainment of household population", 10, cols,
                     sections={section: pop}, skip_sections=(skip,), sex=sex, age_group="6+")


def _att(section, skip, pop, lvl, ages):
    cols = [ecol(0, "net_attendance_ratio", lvl, sex="male"),
            ecol(1, "net_attendance_ratio", lvl, sex="female"),
            ecol(2, "net_attendance_ratio", lvl),
            ecol(3, "gross_attendance_ratio", lvl, sex="male"),
            ecol(4, "gross_attendance_ratio", lvl, sex="female"),
            ecol(5, "gross_attendance_ratio", lvl),
            ecol(6, "gender_parity_index", lvl,
                 population=f"Ratio of female to male GAR, {lvl} school-age population ({ages} years)")]
    return TableSpec("2.5", "School attendance ratios", 7, cols, sections={section: pop},
                     skip_sections=(skip,), age_group=ages)


def _resp(section, skip, sex, pop, age):
    # 6 categories, Total, Number, Median
    cols = [ecol(i, "attainment", category=c, base=7) for i, c in enumerate(_ATT_R)]
    cols.append(ecol(8, "median_years_schooling", base=7))
    return TableSpec("3.2", "Educational attainment by background characteristics", 9, cols,
                     sections={section: pop}, skip_sections=(skip,), sex=sex, age_group=age)


def _lit(section, skip, sex, pop, age):
    # 6 categories, Total, Number, Percent literate
    cols = [ecol(i, "literacy_status", category=c, base=7) for i, c in enumerate(_LIT)]
    cols.append(ecol(8, "literacy_rate", base=7))
    return TableSpec("3.3", "Literacy", 9, cols, sections={section: pop}, skip_sections=(skip,),
                     sex=sex, age_group=age)


SPECS = [
    _hh("MALE", "FEMALE", "male", _HHM),
    _hh("FEMALE", "MALE", "female", _HHF),
    _att("PRIMARY SCHOOL", "SECONDARY SCHOOL", _PRI, "primary", "7-13"),
    _att("SECONDARY SCHOOL", "PRIMARY SCHOOL", _SEC, "secondary", "14-18"),
    _resp("WOMEN", "MEN", "female", _W, "15-49"),
    _resp("MEN", "WOMEN", "male", _M, "15-59"),
    _lit("WOMEN", "MEN", "female", _W, "15-49"),
    _lit("MEN", "WOMEN", "male", _M, "15-59"),
]


def parse(local_path: str):
    pages = _prep(_clip_pages(local_path, _dhs.read_pdf_lines(local_path)))
    recs = _relabel(_records(pages, SPECS, "dhs", HEADINGS, WRAPPED, None, None), None)
    return to_education(recs, SURVEY, PERIOD, REFERENCE_PERIOD, "dhs")


PARSERS = {"zambia_dhs_2001_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Zambia/zambia_dhs_2001_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 67.1,
    ("gross_attendance_ratio", "primary", _PRI): 91.2,
    ("gender_parity_index", "primary",
     "Ratio of female to male GAR, primary school-age population (7-13 years)"): 0.87,
    ("net_attendance_ratio", "secondary", _SEC): 21.5,
    ("gross_attendance_ratio", "secondary", _SEC): 33.3,
    ("median_years_schooling", "all", _HHM, "male"): 4.5,
    ("median_years_schooling", "all", _HHF, "female"): 3.2,
    ("attainment", "all", _HHF, "female", "No education"): 24.7,
    ("attainment", "all", _W, "female", "No education"): 12.1,
    ("median_years_schooling", "all", _M, "male"): 6.7,
    ("literacy_rate", "all", _W, "female"): 60.6,
    ("literacy_rate", "all", _M, "male"): 81.6,
}
