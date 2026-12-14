"""Zimbabwe DHS 2023 final report (ZIMSTAT, with ICF) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Zimbabwe/
zimbabwe_dhs_2023_final_report.pdf; provenance in the health descriptor), read in place through
`discover: shared_copy`. Period 2023, reference_period "2023-24".

DHS-8 tables built by _dhs8_edu (every background characteristic as printed):
  2.11.1 / 2.11.2  attainment of the household population (age 6 and over) + median years
  2.12             NAR / GAR by sex + GPIs, primary and secondary school
  2.13             participation in organised learning, children age [5] (adjusted NAR)
  3.2.1 / 3.2.2    attainment of women / men 15-49 (+ men 15-54 extension)
  3.3.1 / 3.3.2    literacy of women / men 15-49 (+ men 15-54 extension)
Zimbabwe's Table 2.12 footnote prints the school ages as an unfilled template ('(A-B years)', '(C-D years)') and Table 2.13 prints the age as '[5]': the attendance populations say so rather than supplying ages the report does not print.

NOT IN THIS ROUND: out-of-school, completion and learning outcomes (DHS-8 does
not tabulate them).
"""
from __future__ import annotations

from indicators.health.parsers.zimbabwe_dhs_2023 import HEADINGS, WRAPPED  # the round's own group headings

from ._dhs8_edu import (STD_ATT, STD_LIT, attendance, hh_attainment, literacy,
                        organised_learning, parse_dhs8, resp_attainment)

SURVEY = "Zimbabwe DHS 2023"
PERIOD = "2023"
REFERENCE_PERIOD = "2023-24"

_HHF = "De facto female household population age 6 and over"
_HHM = "De facto male household population age 6 and over"
_PRI = "De facto household population of primary school age (ages not printed: '(A-B years)')"
_SEC = "De facto household population of secondary school age (ages not printed: '(C-D years)')"
_ECE = 'Children age [5] at the beginning of the school year (1 year younger than the official primary school entry age)'
_LITW = STD_LIT
_LITM = STD_LIT
_ATTM = STD_ATT

SPECS = [
    hh_attainment("2.11.1", "female", _HHF, dk=True, age="6+"),
    hh_attainment("2.11.2", "male", _HHM, dk=True, age="6+"),
    *attendance("2.12", 'not printed', 'not printed', pri_pop=_PRI, sec_pop=_SEC),
    organised_learning("2.13", '[5]', pop=_ECE, title="Participation rate in organized learning"),
    resp_attainment("3.2.1", "female", "Women age 15-49"),
    resp_attainment("3.2.2", "male", "Men age 15-49", cats=_ATTM, median=True, ext_pop="Men age 15-54"),
    literacy("3.3.1", "female", "Women age 15-49", cats=_LITW),
    literacy("3.3.2", "male", "Men age 15-49", cats=_LITM, ext_pop="Men age 15-54"),
]


def parse(local_path: str):
    return parse_dhs8(local_path, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD,
                      men_tables=("3.2.2", "3.3.2"), ext_hi='54',
                      headings=HEADINGS, wrapped=WRAPPED)


PARSERS = {"zimbabwe_dhs_2023_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Zimbabwe/zimbabwe_dhs_2023_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 86.8,
    ("gross_attendance_ratio", "primary", _PRI): 99.9,
    ("net_attendance_ratio", "secondary", _SEC): 53.5,
    ("gross_attendance_ratio", "secondary", _SEC): 59.0,
    ("early_learning_participation", "pre_primary", _ECE): 78.7,
    ("median_years_schooling", "all", _HHF, "female"): 7.5,
    ("median_years_schooling", "all", _HHM, "male"): 7.7,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 0.8,
    ("attainment", "all", "Men age 15-49", "male", "No education"): 0.6,
    ("literacy_rate", "all", "Women age 15-49", "female"): 93.5,
    ("literacy_rate", "all", "Men age 15-49", "male"): 92.7,
    ("literacy_rate", "all", "Men age 15-54", "male"): 92.9,
}
