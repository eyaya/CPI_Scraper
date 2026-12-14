"""Rwanda DHS 2014-15 final report (NISR, with the Ministry of Health and ICF International) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Rwanda/
rwanda_dhs_2014_final_report.pdf; provenance in the health descriptor), read in
place through `discover: shared_copy`. Fieldwork November 2014 - April 2015 ->
period 2014, reference_period "2014-15".

DHS-6/7 tables, read with the _dhs8_edu builders (same column layout), every
background characteristic as printed:
  2.3.1 / 2.3.2    attainment of the de facto female / male household population
                   age 6+ (6 categories + "Don't know/missing") + median years
  2.4              NAR / GAR by sex + GPIs, PRIMARY SCHOOL (7-12) and SECONDARY
                   SCHOOL (13-18)
  3.2.1 / 3.2.2    attainment of women / men 15-49 (+ men 15-59 extension)
  3.3.1 / 3.3.2    literacy of women / men 15-49 (+ men 15-59 extension); top
                   category "Secondary school or higher", plus a "Missing" column

NOT IN THIS ROUND: participation in organised learning (not tabulated),
out-of-school, completion and learning outcomes. Table 2.13 (attendance by
survivorship of parents) is not an education-schema topic.
"""
from __future__ import annotations

from indicators.health.parsers.rwanda_dhs_2014 import HEADINGS, WRAPPED

from indicators.education.parsers._dhs8_edu import (STD_ATT, attendance, hh_attainment, literacy,
                                                    parse_dhs8, resp_attainment)

SURVEY = "Rwanda DHS 2014"
PERIOD = "2014"
REFERENCE_PERIOD = "2014-15"

_HHF = "De facto female household population age 6 and over"
_HHM = "De facto male household population age 6 and over"
_PRI = "De facto household population of primary school age (7-12 years)"
_SEC = "De facto household population of secondary school age (13-18 years)"
_LIT = ["Secondary school or higher", "Can read a whole sentence", "Can read part of a sentence",
        "Cannot read at all", "No card with required language", "Blind/visually impaired",
        "Missing"]

# The household tables may wrap the "Don't know/missing" age row over two lines.
_WRAPPED = set(WRAPPED) | {"don’t know/", "don't know/"}

SPECS = [
    hh_attainment("2.3.1", "female", _HHF, cats=STD_ATT, dk=True, age="6+"),
    hh_attainment("2.3.2", "male", _HHM, cats=STD_ATT, dk=True, age="6+"),
    *attendance("2.4", "7-12", "13-18", pri_pop=_PRI, sec_pop=_SEC),
    resp_attainment("3.2.1", "female", "Women age 15-49"),
    resp_attainment("3.2.2", "male", "Men age 15-49", ext_pop="Men age 15-59"),
    literacy("3.3.1", "female", "Women age 15-49", cats=_LIT),
    literacy("3.3.2", "male", "Men age 15-49", cats=_LIT, ext_pop="Men age 15-59"),
]


def parse(local_path: str):
    return parse_dhs8(local_path, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD,
                      men_tables=("3.2.2", "3.3.2"), ext_hi="59",
                      headings=HEADINGS, wrapped=_WRAPPED)


PARSERS = {"rwanda_dhs_2014_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Rwanda/rwanda_dhs_2014_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 91.8,
    ("gross_attendance_ratio", "primary", _PRI): 136.3,
    ("net_attendance_ratio", "secondary", _SEC): 29.0,
    ("gross_attendance_ratio", "secondary", _SEC): 40.0,
    ("median_years_schooling", "all", _HHF, "female"): 2.9,
    ("median_years_schooling", "all", _HHM, "male"): 3.0,
    ("attainment", "all", _HHF, "female", "No education"): 19.0,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 12.3,
    ("attainment", "all", "Men age 15-49", "male", "No education"): 8.9,
    ("median_years_schooling", "all", "Men age 15-59", "male"): 4.6,
    ("literacy_rate", "all", "Women age 15-49", "female"): 80.2,
    ("literacy_rate", "all", "Men age 15-49", "male"): 84.1,
    ("literacy_rate", "all", "Men age 15-59", "male"): 82.4,
}
