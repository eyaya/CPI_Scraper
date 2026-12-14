"""Malawi DHS 2015-16 final report (NSO, with ICF) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Malawi/
malawi_dhs_2015_final_report.pdf; provenance in the health descriptor), read in
place through `discover: shared_copy`. Fieldwork Oct 2015 - Feb 2016 -> period
2015, reference_period "2015/16".

DHS-7 tables (same layout as DHS-8, so built by _dhs8_edu; every background
characteristic as printed):
  2.12.1 / 2.12.2  attainment of the household population (age 6 and over) + median years
  2.13             NAR / GAR by sex + GPIs, primary (6-13) and secondary (14-17)
  3.2.1 / 3.2.2    attainment of women / men 15-49 + median years (men 15-54 extension)
  3.3.1 / 3.3.2    literacy of women / men 15-49 (men 15-54 extension)
The age-15-24 row printed above 15-19 / 20-24 is kept as its own age band.

NOT IN THIS ROUND: organised learning (DHS-7 does not tabulate it),
out-of-school, completion and learning outcomes.
"""
from __future__ import annotations

from indicators.health.parsers.malawi_dhs_2015 import HEADINGS, WRAPPED

from ._dhs8_edu import (attendance, hh_attainment, literacy, parse_dhs8, resp_attainment)

SURVEY = "Malawi DHS 2015"
PERIOD = "2015"
REFERENCE_PERIOD = "2015/16"

_HHF = "De facto female household population age 6 and over"
_HHM = "De facto male household population age 6 and over"
_PRI = "De facto household population of primary school age (6-13 years)"
_SEC = "De facto household population of secondary school age (14-17 years)"

SPECS = [
    hh_attainment("2.12.1", "female", _HHF),
    hh_attainment("2.12.2", "male", _HHM),
    *attendance("2.13", "6-13", "14-17", pri_pop=_PRI, sec_pop=_SEC),
    resp_attainment("3.2.1", "female", "Women age 15-49"),
    resp_attainment("3.2.2", "male", "Men age 15-49", ext_pop="Men age 15-54"),
    literacy("3.3.1", "female", "Women age 15-49"),
    literacy("3.3.2", "male", "Men age 15-49", ext_pop="Men age 15-54"),
]


def parse(local_path: str):
    return parse_dhs8(local_path, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD,
                      men_tables=("3.2.2", "3.3.2"), ext_hi="54",
                      headings=HEADINGS, wrapped=WRAPPED)


PARSERS = {"malawi_dhs_2015_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Malawi/malawi_dhs_2015_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 93.9,
    ("gross_attendance_ratio", "primary", _PRI): 126.9,
    ("net_attendance_ratio", "secondary", _SEC): 17.4,
    ("gross_attendance_ratio", "secondary", _SEC): 36.9,
    ("median_years_schooling", "all", _HHF, "female"): 3.1,
    ("median_years_schooling", "all", _HHM, "male"): 3.9,
    ("attainment", "all", _HHF, "female", "No education"): 13.9,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 12.1,
    ("attainment", "all", "Men age 15-49", "male", "No education"): 5.3,
    ("median_years_schooling", "all", "Men age 15-54", "male"): 6.5,
    ("literacy_rate", "all", "Women age 15-49", "female"): 72.1,
    ("literacy_rate", "all", "Men age 15-49", "male"): 82.9,
    ("literacy_rate", "all", "Men age 15-54", "male"): 82.4,
}
