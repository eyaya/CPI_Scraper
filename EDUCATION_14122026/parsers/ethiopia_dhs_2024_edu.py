"""Ethiopia DHS 2024-25 final report (ESS, with ICF) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Ethiopia/
ethiopia_dhs_2024_25_final_report.pdf -- the DHS Program's copy, used as the
labelled fallback because ess.gov.et is unreachable; see the health
descriptor), read in place through `discover: shared_copy`. Fieldwork 2024-25
-> period 2024, reference_period "2024-25".

DHS-8 tables (built by _dhs8_edu, every background characteristic as printed):
  2.11.1 / 2.11.2  attainment of the household population age 7+ (7 categories
                   incl. Don't know) + median years
  2.12             NAR / GAR by sex + GPIs, primary (7-14) and secondary (15-18)
  2.13             organised learning, children age 6 (adjusted NAR)
  3.2.1 / 3.2.2    attainment of women / men 15-49 (+ men 15-59 extension)
  3.3.1 / 3.3.2    literacy of women / men 15-49 (+ men 15-59 extension)
Ethiopia's household tables cover age 7 and over (primary entry age 7).

NOT IN THIS ROUND: out-of-school, completion and learning outcomes (DHS-8 does
not tabulate them).
"""
from __future__ import annotations

from ._dhs8_edu import (STD_ATT, attendance, hh_attainment, literacy, organised_learning,
                        parse_dhs8, resp_attainment)

SURVEY = "Ethiopia DHS 2024"
PERIOD = "2024"
REFERENCE_PERIOD = "2024-25"

_HHF = "De facto female household population age 7 and over"
_HHM = "De facto male household population age 7 and over"
_PRI = "De facto household population of primary school age (7-14 years)"
_SEC = "De facto household population of secondary school age (15-18 years)"
_ECE = ("Children age 6 at the beginning of the school year "
        "(1 year younger than the official primary school entry age)")

SPECS = [
    hh_attainment("2.11.1", "female", _HHF, age="7+"),
    hh_attainment("2.11.2", "male", _HHM, age="7+"),
    *attendance("2.12", "7-14", "15-18"),
    organised_learning("2.13", 6),
    resp_attainment("3.2.1", "female", "Women age 15-49"),
    resp_attainment("3.2.2", "male", "Men age 15-49", ext_pop="Men age 15-59"),
    literacy("3.3.1", "female", "Women age 15-49"),
    literacy("3.3.2", "male", "Men age 15-49", ext_pop="Men age 15-59"),
]


def parse(local_path: str):
    return parse_dhs8(local_path, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD,
                      men_tables=("3.2.2", "3.3.2"), ext_hi="59")


PARSERS = {"ethiopia_dhs_2024_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Ethiopia/ethiopia_dhs_2024_25_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 63.2,
    ("gross_attendance_ratio", "primary", _PRI): 82.2,
    ("net_attendance_ratio", "secondary", _SEC): 19.3,
    ("gross_attendance_ratio", "secondary", _SEC): 33.3,
    ("early_learning_participation", "pre_primary", _ECE): 41.9,
    ("median_years_schooling", "all", _HHF, "female"): 1.6,
    ("median_years_schooling", "all", _HHM, "male"): 3.0,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 32.5,
    ("attainment", "all", "Men age 15-49", "male", "No education"): 16.7,
    ("literacy_rate", "all", "Women age 15-49", "female"): 56.7,
    ("literacy_rate", "all", "Men age 15-49", "male"): 75.9,
    ("literacy_rate", "all", "Men age 15-59", "male"): 74.1,
}
