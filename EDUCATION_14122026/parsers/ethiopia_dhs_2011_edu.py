"""Ethiopia DHS 2011 final report (CSA, with ICF International) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Ethiopia/
ethiopia_dhs_2011_final_report.pdf, ESS's own file via a Wayback capture), read
in place through `discover: shared_copy` with the health round's page reader.
Fieldwork December 2010 - June 2011 -> period 2011 (as in health).

CSA layout: every table prints a WEIGHTED and an UNWEIGHTED count; `base_n`
carries the weighted one. Tables, every background characteristic as printed
(age, residence, the 11 regions, wealth):
  2.10.1 / 2.10.2  attainment of the household population age 6+ (6 categories +
                   "Don't know/missing") + median years ("na" cells are not emitted)
  2.11             NAR / GAR by sex + GPIs, primary (7-14) and secondary (15-18),
                   on the new grades 1-8 primary system
  3.2.1 / 3.2.2    attainment of women / men 15-49 (+ men 15-59 extension) + median
  3.3.1 / 3.3.2    literacy of women / men 15-49 (+ men 15-59), 7 categories incl.
                   "Missing"

PDF typography repaired (no figure changed): the household tables' notes print
without "Note:", and their footnotes print split around a superscript ("2 4th"
/ "Completed grade at the secondary level.").

NOT IN THIS ROUND: organised learning, out-of-school, completion, learning
outcomes.
"""
from __future__ import annotations

from indicators.health.parsers import ethiopia_dhs_2011 as _health
from indicators.health.parsers.ethiopia_dhs_2011 import HEADINGS, WRAPPED

from . import _edu_east
from ._dhs8_edu import STD_LIT, attendance

SURVEY = "Ethiopia DHS 2011"
PERIOD = "2011"
REFERENCE_PERIOD = "2011"

_HHF = "De facto female household population age 6 and over"
_HHM = "De facto male household population age 6 and over"
_PRI = "De facto household population of primary school age (7-14 years)"
_SEC = "De facto household population of secondary school age (15-18 years)"
_LIT = ["Secondary school or higher"] + STD_LIT[1:] + ["Missing"]
_EXT = "Men age 15-59"

SPECS = [
    _edu_east.wu_hh("2.10.1", "female", _HHF),
    _edu_east.wu_hh("2.10.2", "male", _HHM),
    *attendance("2.11", "7-14", "15-18", pri_pop=_PRI, sec_pop=_SEC),
    _edu_east.wu_resp("3.2.1", "female", "Women age 15-49"),
    _edu_east.wu_resp("3.2.2", "male", "Men age 15-49", ext_pop=_EXT),
    _edu_east.wu_lit("3.3.1", "female", "Women age 15-49", _LIT),
    _edu_east.wu_lit("3.3.2", "male", "Men age 15-49", _LIT, ext_pop=_EXT),
]


def parse(local_path: str):
    pages = _edu_east.pages_from(_health, local_path)
    return _edu_east.parse_pages(
        pages, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD,
        men_tables=("3.2.2", "3.3.2"), ext_hi="59",
        headings=HEADINGS, wrapped=WRAPPED | {"don't know/", "don’t know/"},
        subs=[(r"^(Total includes \d+ cases with missing)", r"Note: \1"),
              (r"^([12]) (\d+th)$", r"Note: \1 \2")])


PARSERS = {"ethiopia_dhs_2011_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Ethiopia/ethiopia_dhs_2011_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 64.5,
    ("gross_attendance_ratio", "primary", _PRI): 88.2,
    ("net_attendance_ratio", "secondary", _SEC): 13.7,
    ("gross_attendance_ratio", "secondary", _SEC): 22.3,
    ("attainment", "all", _HHF, "female", "No education"): 52.1,
    ("attainment", "all", _HHM, "male", "No education"): 38.3,
    ("median_years_schooling", "all", _HHM, "male"): 0.6,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 50.8,
    ("attainment", "all", "Men age 15-49", "male", "No education"): 29.5,
    ("median_years_schooling", "all", "Men age 15-49", "male"): 3.2,
    ("median_years_schooling", "all", _EXT, "male"): 2.8,
    ("literacy_rate", "all", "Women age 15-49", "female"): 38.4,
    ("literacy_rate", "all", "Men age 15-49", "male"): 66.5,
    ("literacy_rate", "all", _EXT, "male"): 65.0,
}
