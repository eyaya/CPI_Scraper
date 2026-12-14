"""Tanzania DHS 2022 final report (NBS and OCGS Zanzibar, with ICF) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Tanzania/
tanzania_dhs_mis_2022_final_report.pdf; provenance in the health descriptor), read in place through
`discover: shared_copy`. Period 2022, reference_period "2022".

DHS-8 tables built by _dhs8_edu (every background characteristic as printed):
  2.13.1 / 2.13.2  attainment of the household population (age 6 and over) + median years
  2.14             NAR / GAR by sex + GPIs, primary and secondary school
  2.15             participation in organised learning, children age 6 (adjusted NAR)
  3.2.1 / 3.2.2    attainment of women / men 15-49
  3.3.1 / 3.3.2    literacy of women / men 15-49
Tanzania numbers the household-population education tables 2.13.x-2.15; its literacy split is at 'Secondary A level or higher' and the men's literacy table has no 'No card' column. The men's tables print only 'Total 15-49' (no extension rows).

NOT IN THIS ROUND: out-of-school, completion and learning outcomes (DHS-8 does
not tabulate them).
"""
from __future__ import annotations

from indicators.health.parsers.tanzania_dhs_2022 import HEADINGS, WRAPPED  # the round's own group headings

from ._dhs8_edu import (STD_ATT, STD_LIT, attendance, hh_attainment, literacy,
                        organised_learning, parse_dhs8, resp_attainment)

SURVEY = "Tanzania DHS 2022"
PERIOD = "2022"
REFERENCE_PERIOD = "2022"

_HHF = "De facto female household population age 6 and over"
_HHM = "De facto male household population age 6 and over"
_PRI = 'De facto household population of primary school age (7-13 years)'
_SEC = 'De facto household population of secondary school age (14-17 years)'
_ECE = 'Children age 6 at the beginning of the school year (1 year younger than the official primary school entry age)'
_LITW = ["Secondary A level or higher", "Can read a whole sentence", "Can read part of a sentence", "Cannot read at all", "No card with required language", "Blind/visually impaired"]
_LITM = ["Secondary A level or higher", "Can read a whole sentence", "Can read part of a sentence", "Cannot read at all", "Blind/visually impaired"]
_ATTM = STD_ATT

SPECS = [
    hh_attainment("2.13.1", "female", _HHF, dk=True, age="6+"),
    hh_attainment("2.13.2", "male", _HHM, dk=True, age="6+"),
    *attendance("2.14", '7-13', '14-17', pri_pop=_PRI, sec_pop=_SEC),
    organised_learning("2.15", '6', pop=_ECE, title="Participation rate in organised learning"),
    resp_attainment("3.2.1", "female", "Women age 15-49"),
    resp_attainment("3.2.2", "male", "Men age 15-49", cats=_ATTM, median=True),
    literacy("3.3.1", "female", "Women age 15-49", cats=_LITW),
    literacy("3.3.2", "male", "Men age 15-49", cats=_LITM),
]


def parse(local_path: str):
    return parse_dhs8(local_path, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD,
                      men_tables=("3.2.2", "3.3.2"), ext_hi=None,
                      headings=HEADINGS, wrapped=WRAPPED)


PARSERS = {"tanzania_dhs_2022_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Tanzania/tanzania_dhs_mis_2022_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 79.2,
    ("gross_attendance_ratio", "primary", _PRI): 98.1,
    ("early_learning_participation", "pre_primary", _ECE): 72.0,
    ("median_years_schooling", "all", _HHF, "female"): 5.5,
    ("median_years_schooling", "all", _HHM, "male"): 5.8,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 16.1,
    ("attainment", "all", "Men age 15-49", "male", "No education"): 10.0,
    ("literacy_rate", "all", "Women age 15-49", "female"): 79.8,
    ("literacy_rate", "all", "Men age 15-49", "male"): 87.2,
}
