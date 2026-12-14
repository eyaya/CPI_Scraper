"""Rwanda DHS 2019-20 final report (NISR, with the Ministry of Health and ICF) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Rwanda/
rwanda_dhs_2019_final_report.pdf; provenance in the health descriptor), read in
place through `discover: shared_copy`. Fieldwork November 2019 - July 2020 ->
period 2019, reference_period "2019-20".

DHS-7 tables, read with the _dhs8_edu builders (same column layout), every
background characteristic as printed:
  2.11.1 / 2.11.2  attainment of the de facto female / male household population
                   age 6+ (6 categories + "Don't know/missing") + median years
  2.12             NAR / GAR by sex + GPIs, PRIMARY SCHOOL (7-12) and SECONDARY
                   SCHOOL (13-18)
  3.2.1 / 3.2.2    attainment of women / men 15-49 (+ men 15-59 extension)
  3.3.1 / 3.3.2    literacy of women / men 15-49 (+ men 15-59 extension); the
                   top category is "Higher than primary schooling" (the reading
                   test was given to those with primary or less)
"Completed primary" covers the 6-grade and 8-grade systems and vocational
school (report footnote).

NOT IN THIS ROUND: participation in organised learning (not tabulated in
DHS-7), out-of-school, completion and learning outcomes.
"""
from __future__ import annotations

from indicators.health.parsers.rwanda_dhs_2019 import HEADINGS, WRAPPED

from indicators.education.parsers._dhs8_edu import (STD_ATT, attendance, hh_attainment, literacy,
                                                    parse_dhs8, resp_attainment)

SURVEY = "Rwanda DHS 2019"
PERIOD = "2019"
REFERENCE_PERIOD = "2019-20"

_HHF = "De facto female household population age 6 and over"
_HHM = "De facto male household population age 6 and over"
_PRI = "De facto household population of primary school age (7-12 years)"
_SEC = "De facto household population of secondary school age (13-18 years)"
_LIT = ["Higher than primary schooling", "Can read a whole sentence", "Can read part of a sentence",
        "Cannot read at all", "No card with required language", "Blind/visually impaired"]

# The household tables wrap the "Don't know/missing" age row over two lines.
_WRAPPED = set(WRAPPED) | {"don’t know/", "don't know/"}

SPECS = [
    hh_attainment("2.11.1", "female", _HHF, cats=STD_ATT, dk=True, age="6+"),
    hh_attainment("2.11.2", "male", _HHM, cats=STD_ATT, dk=True, age="6+"),
    *attendance("2.12", "7-12", "13-18", pri_pop=_PRI, sec_pop=_SEC),
    resp_attainment("3.2.1", "female", "Women age 15-49"),
    resp_attainment("3.2.2", "male", "Men age 15-49", ext_pop="Men age 15-59"),
    literacy("3.3.1", "female", "Women age 15-49", cats=_LIT),
    literacy("3.3.2", "male", "Men age 15-49", cats=_LIT, ext_pop="Men age 15-59"),
]


def parse(local_path: str):
    return parse_dhs8(local_path, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD,
                      men_tables=("3.2.2", "3.3.2"), ext_hi="59",
                      headings=HEADINGS, wrapped=_WRAPPED)


PARSERS = {"rwanda_dhs_2019_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Rwanda/rwanda_dhs_2019_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 91.7,
    ("gross_attendance_ratio", "primary", _PRI): 137.4,
    ("net_attendance_ratio", "secondary", _SEC): 36.6,
    ("gross_attendance_ratio", "secondary", _SEC): 48.5,
    ("median_years_schooling", "all", _HHF, "female"): 3.8,
    ("median_years_schooling", "all", _HHM, "male"): 3.7,
    ("attainment", "all", _HHF, "female", "No education"): 14.8,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 9.4,
    ("attainment", "all", "Men age 15-49", "male", "No education"): 7.2,
    ("median_years_schooling", "all", "Men age 15-59", "male"): 5.0,
    ("literacy_rate", "all", "Women age 15-49", "female"): 84.8,
    ("literacy_rate", "all", "Men age 15-49", "male"): 86.0,
    ("literacy_rate", "all", "Men age 15-59", "male"): 84.7,
}
