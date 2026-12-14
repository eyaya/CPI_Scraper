"""Ethiopia DHS 2016 final report (CSA, with ICF) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Ethiopia/
ethiopia_dhs_2016_final_report.pdf, CSA's own file via a Wayback capture), read
in place through `discover: shared_copy`, with the health round's own page
reader (it marks the un-prefixed table notes). Fieldwork January-June 2016 ->
period 2016.

DHS-7 tables, every background characteristic as printed (age, residence, the
11 regions, wealth):
  2.12.1 / 2.12.2  attainment of the household population age 6+ (6 categories +
                   "Don't know/missing") + median years
  2.13             NAR / GAR by sex + GPIs, primary (7-14) and secondary (15-18)
  3.2.1 / 3.2.2    attainment of women / men 15-49 (+ men 15-59 extension) + median
  3.3.1 / 3.3.2    literacy of women / men 15-49 (+ men 15-59 extension)

NOT IN THIS ROUND: organised-learning participation (DHS-7 prints none),
out-of-school, completion and learning outcomes.
"""
from __future__ import annotations

from indicators.health.parsers import ethiopia_dhs_2016 as _health
from indicators.health.parsers.ethiopia_dhs_2016 import HEADINGS, WRAPPED

from . import _edu_east
from ._dhs8_edu import STD_LIT, attendance, hh_attainment, literacy, resp_attainment

SURVEY = "Ethiopia DHS 2016"
PERIOD = "2016"
REFERENCE_PERIOD = "2016"

_HHF = "De facto female household population age 6 and over"
_HHM = "De facto male household population age 6 and over"
_PRI = "De facto household population of primary school age (7-14 years)"
_SEC = "De facto household population of secondary school age (15-18 years)"
_LIT = ["More than a secondary education"] + STD_LIT[1:]

SPECS = [
    hh_attainment("2.12.1", "female", _HHF),
    hh_attainment("2.12.2", "male", _HHM),
    *attendance("2.13", "7-14", "15-18", pri_pop=_PRI, sec_pop=_SEC),
    resp_attainment("3.2.1", "female", "Women age 15-49"),
    resp_attainment("3.2.2", "male", "Men age 15-49", ext_pop="Men age 15-59"),
    literacy("3.3.1", "female", "Women age 15-49", cats=_LIT),
    literacy("3.3.2", "male", "Men age 15-49", cats=_LIT, ext_pop="Men age 15-59"),
]


def parse(local_path: str):
    pages = _edu_east.pages_from(_health, local_path)
    df = _edu_east.parse_pages(pages, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD,
                               men_tables=("3.2.2", "3.3.2"), ext_hi="59",
                               headings=HEADINGS, wrapped=WRAPPED)
    df.loc[df["category"] == "Don't know", "category"] = "Don't know/missing"
    return df


PARSERS = {"ethiopia_dhs_2016_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Ethiopia/ethiopia_dhs_2016_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 71.3,
    ("gross_attendance_ratio", "primary", _PRI): 91.3,
    ("net_attendance_ratio", "secondary", _SEC): 18.1,
    ("gross_attendance_ratio", "secondary", _SEC): 29.7,
    ("attainment", "all", _HHF, "female", "No education"): 49.1,
    ("attainment", "all", _HHM, "male", "No education"): 35.2,
    ("median_years_schooling", "all", _HHM, "male"): 1.1,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 47.8,
    ("median_years_schooling", "all", "Men age 15-49", "male"): 3.9,
    ("median_years_schooling", "all", "Men age 15-59", "male"): 3.6,
    ("literacy_rate", "all", "Women age 15-49", "female"): 42.0,
    ("literacy_rate", "all", "Men age 15-49", "male"): 68.8,
    ("literacy_rate", "all", "Men age 15-59", "male"): 67.4,
}
