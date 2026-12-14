"""Zambia DHS 2018 final report (ZamStats, Ministry of Health, UTH Virology Laboratory, with ICF) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Zambia/
zambia_dhs_2018_final_report.pdf; provenance in the health descriptor), read in
place through `discover: shared_copy`. Fieldwork July 2018 - January 2019 ->
period 2018, reference_period "2018".

DHS-7 tables, read with the _dhs8_edu builders (identical column layout), every
background characteristic as printed:
  2.12.1 / 2.12.2  attainment of the de facto female / male household population
                   age 6+ (6 categories, top one 'Higher', + "Don't know/missing")
                   + median years completed
  2.13             NAR / GAR by sex + GPIs, PRIMARY SCHOOL (7-13) and SECONDARY
                   SCHOOL (14-18)
  3.2.1 / 3.2.2    attainment of women / men 15-49 (+ men 15-59 extension)
  3.3.1 / 3.3.2    literacy of women / men 15-49 (+ men 15-59 extension)

NOT IN THIS ROUND: participation in organised learning (not tabulated in
DHS-7), out-of-school, completion and learning outcomes.
"""
from __future__ import annotations

from indicators.health.parsers.zambia_dhs_2018 import HEADINGS, WRAPPED

from indicators.education.parsers._dhs8_edu import (STD_LIT, attendance, hh_attainment, literacy,
                                                    parse_dhs8, resp_attainment)

SURVEY = "Zambia DHS 2018"
PERIOD = "2018"
REFERENCE_PERIOD = "2018"

_HHF = "De facto female household population age 6 and over"
_HHM = "De facto male household population age 6 and over"
_PRI = "De facto household population of primary school age (7-13 years)"
_SEC = "De facto household population of secondary school age (14-18 years)"
_ATT = ["No education", "Some primary", "Completed primary", "Some secondary",
        "Completed secondary", "Higher"]

SPECS = [
    hh_attainment("2.12.1", "female", _HHF, cats=_ATT, dk=True, age="6+"),
    hh_attainment("2.12.2", "male", _HHM, cats=_ATT, dk=True, age="6+"),
    *attendance("2.13", "7-13", "14-18", pri_pop=_PRI, sec_pop=_SEC),
    resp_attainment("3.2.1", "female", "Women age 15-49", cats=_ATT),
    resp_attainment("3.2.2", "male", "Men age 15-49", cats=_ATT, ext_pop="Men age 15-59"),
    literacy("3.3.1", "female", "Women age 15-49", cats=STD_LIT),
    literacy("3.3.2", "male", "Men age 15-49", cats=STD_LIT, ext_pop="Men age 15-59"),
]


def parse(local_path: str):
    return parse_dhs8(local_path, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD,
                      men_tables=("3.2.2", "3.3.2"), ext_hi="59",
                      headings=HEADINGS, wrapped=WRAPPED)


PARSERS = {"zambia_dhs_2018_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Zambia/zambia_dhs_2018_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 78.8,
    ("gross_attendance_ratio", "primary", _PRI): 97.7,
    ("net_attendance_ratio", "secondary", _SEC): 40.0,
    ("gross_attendance_ratio", "secondary", _SEC): 57.2,
    ("median_years_schooling", "all", _HHF, "female"): 4.6,
    ("attainment", "all", _HHF, "female", "No education"): 15.7,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 7.7,
    ("attainment", "all", "Men age 15-49", "male", "No education"): 4.0,
    ("median_years_schooling", "all", "Men age 15-59", "male"): 6.8,
    ("literacy_rate", "all", "Women age 15-49", "female"): 66.4,
    ("literacy_rate", "all", "Men age 15-49", "male"): 81.8,
    ("literacy_rate", "all", "Men age 15-59", "male"): 81.9,
}
