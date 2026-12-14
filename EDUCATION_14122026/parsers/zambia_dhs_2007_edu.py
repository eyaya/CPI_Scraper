"""Zambia DHS 2007 final report (CSO, now ZamStats; Ministry of Health; TDRC; UNZA; with Macro International) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Zambia/
zambia_dhs_2007_final_report.pdf; provenance in the health descriptor), read in
place through `discover: shared_copy`. Fieldwork April - October 2007 -> period
2007, reference_period "2007".

DHS-5 tables, read with the _dhs8_edu builders (same column layout), every
background characteristic as printed:
  2.3.1 / 2.3.2    attainment of the de facto female / male household population
                   age 6+ (6 categories + "Don't know/missing") + median years
  2.4              NAR / GAR by sex + GPIs, PRIMARY SCHOOL (7-13) and SECONDARY
                   SCHOOL (14-18)
  3.2.1 / 3.2.2    attainment of women / men 15-49 (+ men 15-59 extension)
  3.3.1 / 3.3.2    literacy of women / men 15-49 (+ men 15-59 extension); top
                   category "Secondary school or higher", plus a "Missing" column

Typography (SUBS, no figure changed): the men's tables print "Total men 15-59";
it is read as "Total 15-59" so the extension rows land under "Men age 15-59".

NOT IN THIS ROUND: participation in organised learning (not tabulated),
out-of-school, completion and learning outcomes. Table 18.3 (attendance by
orphanhood / OVC status) is not an education-schema topic.
"""
from __future__ import annotations

from indicators.health.parsers.zambia_dhs_2007 import HEADINGS, WRAPPED

from indicators.education.parsers._dhs8_edu import (STD_ATT, attendance, hh_attainment, literacy,
                                                    parse_dhs8, resp_attainment)

SURVEY = "Zambia DHS 2007"
PERIOD = "2007"
REFERENCE_PERIOD = "2007"

_HHF = "De facto female household population age 6 and over"
_HHM = "De facto male household population age 6 and over"
_PRI = "De facto household population of primary school age (7-13 years)"
_SEC = "De facto household population of secondary school age (14-18 years)"
_LIT = ["Secondary school or higher", "Can read a whole sentence", "Can read part of a sentence",
        "Cannot read at all", "No card with required language", "Blind/visually impaired",
        "Missing"]

SPECS = [
    hh_attainment("2.3.1", "female", _HHF, cats=STD_ATT, dk=True, age="6+"),
    hh_attainment("2.3.2", "male", _HHM, cats=STD_ATT, dk=True, age="6+"),
    *attendance("2.4", "7-13", "14-18", pri_pop=_PRI, sec_pop=_SEC),
    resp_attainment("3.2.1", "female", "Women age 15-49"),
    resp_attainment("3.2.2", "male", "Men age 15-49", ext_pop="Men age 15-59"),
    literacy("3.3.1", "female", "Women age 15-49", cats=_LIT),
    literacy("3.3.2", "male", "Men age 15-49", cats=_LIT, ext_pop="Men age 15-59"),
]

SUBS = [(r"^Total men 15[^\d\s]59 ", "Total 15-59 ")]


def parse(local_path: str):
    return parse_dhs8(local_path, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD,
                      men_tables=("3.2.2", "3.3.2"), ext_hi="59", subs=SUBS,
                      headings=HEADINGS, wrapped=WRAPPED)


PARSERS = {"zambia_dhs_2007_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Zambia/zambia_dhs_2007_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 80.0,
    ("gross_attendance_ratio", "primary", _PRI): 104.7,
    ("net_attendance_ratio", "secondary", _SEC): 36.8,
    ("gross_attendance_ratio", "secondary", _SEC): 52.4,
    ("median_years_schooling", "all", _HHF, "female"): 3.7,
    ("attainment", "all", _HHF, "female", "No education"): 20.1,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 10.4,
    ("median_years_schooling", "all", "Women age 15-49", "female"): 6.2,
    ("attainment", "all", "Men age 15-49", "male", "No education"): 4.5,
    ("median_years_schooling", "all", "Men age 15-59", "male"): 6.9,
    ("literacy_rate", "all", "Women age 15-49", "female"): 63.7,
    ("literacy_rate", "all", "Men age 15-49", "male"): 81.5,
    ("literacy_rate", "all", "Men age 15-59", "male"): 81.9,
}
