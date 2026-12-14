"""Rwanda DHS 2010 final report (NISR, with the Ministry of Health and ICF International) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Rwanda/
rwanda_dhs_2010_final_report.pdf; provenance in the health descriptor), read in
place through `discover: shared_copy`. Fieldwork September 2010 - March 2011 ->
period 2010, reference_period "2010-11".

DHS-6 tables, read with the _dhs8_edu builders (same column layout), every
background characteristic as printed:
  2.3.1 / 2.3.2    attainment of the de facto female / male household population
                   age 6+ (6 categories + "Don't know/missing") + median years
  2.4              NAR / GAR by sex + GPIs, PRIMARY SCHOOL (7-12) and SECONDARY
                   SCHOOL (13-18)
  3.2.1 / 3.2.2    attainment of women / men 15-49 (+ men 15-59 extension)
  3.3.1 / 3.3.2    literacy of women / men 15-49 (+ men 15-59 extension); top
                   category "Secondary school or higher", plus a "Missing" column

Typography (SUBS, no figure changed): the 15-19 / 20-24 sub-rows of the
respondent tables are printed with leader characters ("...15-19", ",,.15-19");
the leaders are dropped so the label reads "15-19". The attainment footnotes
are split over two lines ("1 6th" / "Completed grade at the primary level"):
the marker line is read as a Note so the table ends at it.

NOT IN THIS ROUND: participation in organised learning (not tabulated),
out-of-school, completion and learning outcomes. Table 2.13 (attendance by
survivorship of parents) is not an education-schema topic.
"""
from __future__ import annotations

from indicators.health.parsers.rwanda_dhs_2010 import HEADINGS, WRAPPED

from indicators.education.parsers._dhs8_edu import (STD_ATT, attendance, hh_attainment, literacy,
                                                    parse_dhs8, resp_attainment)

SURVEY = "Rwanda DHS 2010"
PERIOD = "2010"
REFERENCE_PERIOD = "2010-11"

_HHF = "De facto female household population age 6 and over"
_HHM = "De facto male household population age 6 and over"
_PRI = "De facto household population of primary school age (7-12 years)"
_SEC = "De facto household population of secondary school age (13-18 years)"
_LIT = ["Secondary school or higher", "Can read a whole sentence", "Can read part of a sentence",
        "Cannot read at all", "No card with required language", "Blind/visually impaired",
        "Missing"]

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

SUBS = [(r"^(?:…|,,\.)(?=(?:15|20)[^\d\s]\d\d )", ""),
        # footnotes "1 6th / Completed grade at the primary level" print split
        # over two lines; the marker line becomes a Note so the table ends there
        (r"^([12]) 6th$", r"Note: \1 Completed 6th grade"),
        # the women's literacy footnote marker "1" stands on its own line
        (r"^1$", "Note: 1")]


def parse(local_path: str):
    return parse_dhs8(local_path, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD,
                      men_tables=("3.2.2", "3.3.2"), ext_hi="59", subs=SUBS,
                      headings=HEADINGS, wrapped=_WRAPPED)


PARSERS = {"rwanda_dhs_2010_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Rwanda/rwanda_dhs_2010_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 87.3,
    ("gross_attendance_ratio", "primary", _PRI): 143.2,
    ("net_attendance_ratio", "secondary", _SEC): 15.1,
    ("gross_attendance_ratio", "secondary", _SEC): 26.5,
    ("median_years_schooling", "all", _HHF, "female"): 2.3,
    ("median_years_schooling", "all", _HHM, "male"): 2.6,
    ("attainment", "all", _HHF, "female", "No education"): 22.0,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 15.5,
    ("attainment", "all", "Men age 15-49", "male", "No education"): 10.3,
    ("median_years_schooling", "all", "Men age 15-59", "male"): 4.0,
    ("literacy_rate", "all", "Women age 15-49", "female"): 76.9,
    ("literacy_rate", "all", "Men age 15-49", "male"): 81.9,
    ("literacy_rate", "all", "Men age 15-59", "male"): 80.4,
}
