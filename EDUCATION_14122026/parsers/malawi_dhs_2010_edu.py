"""Malawi DHS 2010 final report (NSO, with ICF Macro) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Malawi/
malawi_dhs_2010_final_report.pdf; provenance in the health descriptor), read in
place through `discover: shared_copy`. Fieldwork Jun - Nov 2010 -> period 2010.

DHS-6 tables, built with the _dhs8_edu builders (layout unchanged since DHS-6
apart from category wording; every background characteristic as printed):
  2.3.1 / 2.3.2  attainment of the household population (age 6 and over), incl.
                 the printed "Don't know/missing" column, + median years
  2.4            NAR / GAR by sex + GPIs, primary (6-13) and secondary (14-17)
  3.2.1 / 3.2.2  attainment of women / men 15-49 + median years (men 15-54 extension)
  3.3.1 / 3.3.2  literacy of women / men 15-49 (men 15-54 extension). DHS-6
                 literacy categories: "Secondary school or higher" (assumed
                 literate) and a "Missing" column.
The men's tables print the extension total as "Total men 15-54"; it is read as
"Total 15-54" (wording only). The women's attainment table has a 15-24 age
row above 15-19 / 20-24, kept as its own band.

NOT IN THIS ROUND: organised learning, out-of-school, completion, learning
outcomes (not tabulated); Table 19.3 (attendance by orphanhood) is outside the
schema's breakdowns.
"""
from __future__ import annotations

from indicators.health.parsers.malawi_dhs_2010 import HEADINGS, WRAPPED

from ._dhs8_edu import STD_ATT, attendance, hh_attainment, literacy, parse_dhs8, resp_attainment

SURVEY = "Malawi DHS 2010"
PERIOD = "2010"
REFERENCE_PERIOD = "2010"

_HHF = "De facto female household population age 6 and over"
_HHM = "De facto male household population age 6 and over"
_PRI = "De facto household population of primary school age (6-13 years)"
_SEC = "De facto household population of secondary school age (14-17 years)"
_HH_CATS = STD_ATT + ["Don't know/missing"]
_LIT = ["Secondary school or higher", "Can read a whole sentence", "Can read part of a sentence",
        "Cannot read at all", "No card with required language", "Blind/visually impaired", "Missing"]

SPECS = [
    hh_attainment("2.3.1", "female", _HHF, cats=_HH_CATS, dk=False),
    hh_attainment("2.3.2", "male", _HHM, cats=_HH_CATS, dk=False),
    *attendance("2.4", "6-13", "14-17", pri_pop=_PRI, sec_pop=_SEC),
    resp_attainment("3.2.1", "female", "Women age 15-49"),
    resp_attainment("3.2.2", "male", "Men age 15-49", ext_pop="Men age 15-54"),
    literacy("3.3.1", "female", "Women age 15-49", cats=_LIT),
    literacy("3.3.2", "male", "Men age 15-49", cats=_LIT, ext_pop="Men age 15-54"),
]


def parse(local_path: str):
    return parse_dhs8(local_path, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD,
                      men_tables=("3.2.2", "3.3.2"), ext_hi="54",
                      subs=[(r"^Total men 15-54 ", "Total 15-54 ")],
                      headings=HEADINGS, wrapped=WRAPPED)


PARSERS = {"malawi_dhs_2010_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Malawi/malawi_dhs_2010_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 90.7,
    ("gross_attendance_ratio", "primary", _PRI): 151.9,
    ("net_attendance_ratio", "secondary", _SEC): 12.2,
    ("gross_attendance_ratio", "secondary", _SEC): 19.8,
    ("median_years_schooling", "all", _HHF, "female"): 2.5,
    ("median_years_schooling", "all", _HHM, "male"): 3.5,
    ("attainment", "all", _HHF, "female", "No education"): 18.9,
    ("attainment", "all", _HHM, "male", "No education"): 11.4,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 15.2,
    ("attainment", "all", "Men age 15-49", "male", "No education"): 6.2,
    ("median_years_schooling", "all", "Men age 15-54", "male"): 6.1,
    ("literacy_rate", "all", "Women age 15-49", "female"): 67.6,
    ("literacy_rate", "all", "Men age 15-49", "male"): 81.3,
    ("literacy_rate", "all", "Men age 15-54", "male"): 81.0,
}
