"""Ethiopia DHS 2000 final report (CSA, with ORC Macro) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Ethiopia/
ethiopia_dhs_2000_final_report.pdf, ESS's own file via a Wayback capture), read
in place through `discover: shared_copy` with the health round's page reader.
Fieldwork February-May 2000 -> period 2000.

DHS-4 layout: the household and respondent tables carry both sexes in
sections, so each is read as two specs. No median years and no gender parity
index are printed. Every background characteristic as printed (age, residence,
the 11 regions):
  2.4  attainment of the household population age 6+, MALE and FEMALE sections
       (6 categories + "Don't know/missing", Total, Number)
  2.5  NAR and GAR (male, female, total) for the DE JURE population, primary
       (7-12) and secondary (13-18)
  3.3  attainment of women 15-49 (WOMEN) and men 15-59 (MEN), Total, Number
  3.4  literacy of women 15-49 and men 15-59 (5 categories, Total, Number,
       % literate)

NOT IN THIS ROUND: median years of schooling and gender parity indices (not
printed), organised learning, out-of-school, completion, learning outcomes.
"""
from __future__ import annotations

from indicators.health.parsers import ethiopia_dhs_2000 as _health
from indicators.health.parsers.ethiopia_dhs_2000 import HEADINGS, WRAPPED

from . import _edu_east
from ._dhs8_edu import STD_ATT
from ._survey_edu import TableSpec, ecol

SURVEY = "Ethiopia DHS 2000"
PERIOD = "2000"
REFERENCE_PERIOD = "2000"

_HHF = "De facto female household population age 6 and over"
_HHM = "De facto male household population age 6 and over"
_PRI = "De jure household population of primary school age (7-12 years)"
_SEC = "De jure household population of secondary school age (13-18 years)"
_W, _M = "Women age 15-49", "Men age 15-59"
_LIT = ["Secondary school or higher", "Can read a whole sentence", "Can read part of a sentence",
        "Cannot read at all", "No card with required language"]


def _hh(section, other, sex, pop):
    cats = STD_ATT + ["Don't know/missing"]
    cols = [ecol(i, "attainment", category=c, base=8) for i, c in enumerate(cats)]
    return TableSpec("2.4", "Educational attainment of household population", 9, cols,
                     sections={section: pop}, skip_sections=(other,), sex=sex, age_group="6+")


def _att(section, other, lvl, pop, ages):
    cols = [ecol(0, "net_attendance_ratio", lvl, sex="male"),
            ecol(1, "net_attendance_ratio", lvl, sex="female"),
            ecol(2, "net_attendance_ratio", lvl),
            ecol(3, "gross_attendance_ratio", lvl, sex="male"),
            ecol(4, "gross_attendance_ratio", lvl, sex="female"),
            ecol(5, "gross_attendance_ratio", lvl)]
    return TableSpec("2.5", "School attendance ratios", 6, cols, sections={section: pop},
                     skip_sections=(other,), age_group=ages)


def _resp(section, other, sex, pop, age):
    cols = [ecol(i, "attainment", category=c, base=7) for i, c in enumerate(STD_ATT)]
    return TableSpec("3.3", "Educational attainment by background characteristics", 8, cols,
                     sections={section: pop}, skip_sections=(other,), sex=sex, age_group=age)


def _lit(section, other, sex, pop, age):
    n = len(_LIT)
    cols = [ecol(i, "literacy_status", category=c, base=n + 1) for i, c in enumerate(_LIT)]
    cols.append(ecol(n + 2, "literacy_rate", base=n + 1))
    return TableSpec("3.4", "Literacy", n + 3, cols, sections={section: pop},
                     skip_sections=(other,), sex=sex, age_group=age)


SPECS = [
    _hh("MALE", "FEMALE", "male", _HHM),
    _hh("FEMALE", "MALE", "female", _HHF),
    _att("PRIMARY SCHOOL", "SECONDARY SCHOOL", "primary", _PRI, "7-12"),
    _att("SECONDARY SCHOOL", "PRIMARY SCHOOL", "secondary", _SEC, "13-18"),
    _resp("WOMEN", "MEN", "female", _W, "15-49"),
    _resp("MEN", "WOMEN", "male", _M, "15-59"),
    _lit("WOMEN", "MEN", "female", _W, "15-49"),
    _lit("MEN", "WOMEN", "male", _M, "15-59"),
]


def parse(local_path: str):
    pages = _edu_east.pages_from(_health, local_path)
    return _edu_east.parse_pages(pages, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD,
                                 headings=HEADINGS,
                                 wrapped=WRAPPED | {"don't know/", "don’t know/"})


PARSERS = {"ethiopia_dhs_2000_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Ethiopia/ethiopia_dhs_2000_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 30.2,
    ("gross_attendance_ratio", "primary", _PRI): 59.5,
    ("net_attendance_ratio", "secondary", _SEC): 11.5,
    ("gross_attendance_ratio", "secondary", _SEC): 17.3,
    ("attainment", "all", _HHM, "male", "No education"): 61.5,
    ("attainment", "all", _HHF, "female", "No education"): 76.7,
    ("attainment", "all", _W, "female", "No education"): 75.2,
    ("attainment", "all", _M, "male", "No education"): 52.1,
    ("literacy_rate", "all", _W, "female"): 18.5,
    ("literacy_rate", "all", _M, "male"): 39.6,
}
