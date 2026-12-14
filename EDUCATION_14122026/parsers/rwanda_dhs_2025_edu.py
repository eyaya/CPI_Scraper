"""Rwanda DHS 2025 final report (NISR, with the Ministry of Health and ICF) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Rwanda/
rwanda_dhs_2025_final_report.pdf; provenance in the health descriptor), read in place through
`discover: shared_copy`. Period 2025, reference_period "2025".

DHS-8 tables built by _dhs8_edu (every background characteristic as printed):
  2.11.1 / 2.11.2  attainment of the household population (aged 6 years and above) + median years
  2.12             NAR / GAR by sex + GPIs, primary and secondary school
  2.13             participation in organised learning, children age 5 (adjusted NAR)
  3.2.1 / 3.2.2    attainment of women / men 15-49 (+ men 15-59 extension)
  3.3.1 / 3.3.2    literacy of women / men 15-49 (+ men 15-59 extension)
Rwanda prints the household tables for age 6 years and above; its literacy split is 'higher than PRIMARY schooling' (the men's table has no 'No card' column).

NOT IN THIS ROUND: out-of-school, completion and learning outcomes (DHS-8 does
not tabulate them).
"""
from __future__ import annotations

from indicators.health.parsers.rwanda_dhs_2025 import HEADINGS, WRAPPED  # the round's own group headings

from ._dhs8_edu import (STD_ATT, STD_LIT, attendance, hh_attainment, literacy,
                        organised_learning, parse_dhs8, resp_attainment)

SURVEY = "Rwanda DHS 2025"
PERIOD = "2025"
REFERENCE_PERIOD = "2025"

_HHF = "De facto female household population aged 6 years and above"
_HHM = "De facto male household population aged 6 years and above"
_PRI = 'De facto household population of primary school age (6-11 years)'
_SEC = 'De facto household population of secondary school age (12-17 years)'
_ECE = 'Children age 5 at the beginning of the school year (1 year younger than the official primary school entry age)'
_LITW = ["Higher than primary schooling", "Can read a whole sentence", "Can read part of a sentence", "Cannot read at all", "No card with required language", "Blind/visually impaired"]
_LITM = ["Higher than primary schooling", "Can read a whole sentence", "Can read part of a sentence", "Cannot read at all", "Blind/visually impaired"]
_ATTM = STD_ATT

SPECS = [
    hh_attainment("2.11.1", "female", _HHF, dk=True, age="6+"),
    hh_attainment("2.11.2", "male", _HHM, dk=True, age="6+"),
    *attendance("2.12", '6-11', '12-17', pri_pop=_PRI, sec_pop=_SEC),
    organised_learning("2.13", '5', pop=_ECE, title="Participation rate in organized learning"),
    resp_attainment("3.2.1", "female", "Women age 15-49"),
    resp_attainment("3.2.2", "male", "Men age 15-49", cats=_ATTM, median=True, ext_pop="Men age 15-59"),
    literacy("3.3.1", "female", "Women age 15-49", cats=_LITW),
    literacy("3.3.2", "male", "Men age 15-49", cats=_LITM, ext_pop="Men age 15-59"),
]


def parse(local_path: str):
    return parse_dhs8(local_path, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD,
                      men_tables=("3.2.2", "3.3.2"), ext_hi='59',
                      headings=HEADINGS, wrapped=WRAPPED)


PARSERS = {"rwanda_dhs_2025_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Rwanda/rwanda_dhs_2025_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 93.1,
    ("gross_attendance_ratio", "primary", _PRI): 136.6,
    ("net_attendance_ratio", "secondary", _SEC): 29.7,
    ("gross_attendance_ratio", "secondary", _SEC): 43.7,
    ("early_learning_participation", "pre_primary", _ECE): 91.9,
    ("median_years_schooling", "all", _HHF, "female"): 3.9,
    ("median_years_schooling", "all", _HHM, "male"): 3.7,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 6.5,
    ("attainment", "all", "Men age 15-49", "male", "No education"): 5.9,
    ("literacy_rate", "all", "Women age 15-49", "female"): 87.7,
    ("literacy_rate", "all", "Men age 15-49", "male"): 88.4,
    ("literacy_rate", "all", "Men age 15-59", "male"): 87.6,
}
