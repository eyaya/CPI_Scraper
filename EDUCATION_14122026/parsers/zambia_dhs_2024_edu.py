"""Zambia DHS 2024 final report (ZamStats, Ministry of Health, UTH Virology Laboratory, with ICF) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Zambia/
zambia_dhs_2024_final_report.pdf; provenance in the health descriptor), read in place through
`discover: shared_copy`. Period 2024, reference_period "2024".

DHS-8 tables built by _dhs8_edu (every background characteristic as printed):
  2.11.1 / 2.11.2  attainment of the household population (age 6 and over) + median years
  2.12             NAR / GAR by sex + GPIs, primary and secondary school
  2.13             participation in organised learning, children age 6 (adjusted NAR)
  3.2.1 / 3.2.2    attainment of women / men 15-49 (+ men 15-59 extension)
  3.3.1 / 3.3.2    literacy of women / men 15-49 (+ men 15-59 extension)
Zambia's men's attainment table labels the top category 'Higher'.

NOT IN THIS ROUND: out-of-school, completion and learning outcomes (DHS-8 does
not tabulate them).
"""
from __future__ import annotations

from indicators.health.parsers.zambia_dhs_2024 import HEADINGS, WRAPPED  # the round's own group headings

from ._dhs8_edu import (STD_ATT, STD_LIT, attendance, hh_attainment, literacy,
                        organised_learning, parse_dhs8, resp_attainment)

SURVEY = "Zambia DHS 2024"
PERIOD = "2024"
REFERENCE_PERIOD = "2024"

_HHF = "De facto female household population age 6 and over"
_HHM = "De facto male household population age 6 and over"
_PRI = 'De facto household population of primary school age (7-13 years)'
_SEC = 'De facto household population of secondary school age (14-18 years)'
_ECE = 'Children age 6 at the beginning of the school year (1 year younger than the official primary school entry age)'
_LITW = STD_LIT
_LITM = STD_LIT
_ATTM = ["No education", "Some primary", "Completed primary", "Some secondary", "Completed secondary", "Higher"]

SPECS = [
    hh_attainment("2.11.1", "female", _HHF, dk=True, age="6+"),
    hh_attainment("2.11.2", "male", _HHM, dk=True, age="6+"),
    *attendance("2.12", '7-13', '14-18', pri_pop=_PRI, sec_pop=_SEC),
    organised_learning("2.13", '6', pop=_ECE, title="Participation rate in organised learning"),
    resp_attainment("3.2.1", "female", "Women age 15-49"),
    resp_attainment("3.2.2", "male", "Men age 15-49", cats=_ATTM, median=True, ext_pop="Men age 15-59"),
    literacy("3.3.1", "female", "Women age 15-49", cats=_LITW),
    literacy("3.3.2", "male", "Men age 15-49", cats=_LITM, ext_pop="Men age 15-59"),
]


def parse(local_path: str):
    return parse_dhs8(local_path, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD,
                      men_tables=("3.2.2", "3.3.2"), ext_hi='59',
                      headings=HEADINGS, wrapped=WRAPPED)


PARSERS = {"zambia_dhs_2024_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Zambia/zambia_dhs_2024_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 77.8,
    ("gross_attendance_ratio", "primary", _PRI): 102.3,
    ("net_attendance_ratio", "secondary", _SEC): 39.5,
    ("gross_attendance_ratio", "secondary", _SEC): 55.4,
    ("early_learning_participation", "pre_primary", _ECE): 63.1,
    ("median_years_schooling", "all", _HHF, "female"): 5.6,
    ("median_years_schooling", "all", _HHM, "male"): 5.9,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 6.5,
    ("attainment", "all", "Men age 15-49", "male", "No education"): 4.1,
    ("literacy_rate", "all", "Women age 15-49", "female"): 69.7,
    ("literacy_rate", "all", "Men age 15-49", "male"): 80.6,
    ("literacy_rate", "all", "Men age 15-59", "male"): 80.7,
}
