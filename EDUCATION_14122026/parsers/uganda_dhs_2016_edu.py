"""Uganda DHS 2016 final report (UBOS, with ICF) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Uganda/
uganda_dhs_2016_final_report.pdf, UBOS's own file), read in place through
`discover: shared_copy`. Fieldwork June-December 2016 -> period 2016.

DHS-7 tables (same shapes as the DHS-8 helper), every background
characteristic as printed (age, residence, 15 regions, special area, wealth):
  2.12.1 / 2.12.2  attainment of the household population age 6+ (6 categories +
                   "Don't know/missing") + median years
  2.13             NAR / GAR by sex + GPIs, primary (6-12) and secondary (13-18)
  3.2.1 / 3.2.2    attainment of women / men 15-49 (+ men 15-54 extension) + median
  3.3.1 / 3.3.2    literacy of women / men 15-49 (+ men 15-54 extension)

NOT IN THIS ROUND: organised-learning participation (DHS-7 prints none),
out-of-school, completion and learning outcomes.
"""
from __future__ import annotations

from indicators.health.parsers import uganda_dhs_2016 as _health
from indicators.health.parsers.uganda_dhs_2016 import HEADINGS, WRAPPED

from . import _edu_east
from ._dhs8_edu import attendance, hh_attainment, literacy, resp_attainment

SURVEY = "Uganda DHS 2016"
PERIOD = "2016"
REFERENCE_PERIOD = "2016"

_HHF = "De facto female household population age 6 and over"
_HHM = "De facto male household population age 6 and over"
_PRI = "De facto household population of primary school age (6-12 years)"
_SEC = "De facto household population of secondary school age (13-18 years)"

SPECS = [
    hh_attainment("2.12.1", "female", _HHF),
    hh_attainment("2.12.2", "male", _HHM),
    *attendance("2.13", "6-12", "13-18", pri_pop=_PRI, sec_pop=_SEC),
    resp_attainment("3.2.1", "female", "Women age 15-49"),
    resp_attainment("3.2.2", "male", "Men age 15-49", ext_pop="Men age 15-54"),
    literacy("3.3.1", "female", "Women age 15-49"),
    literacy("3.3.2", "male", "Men age 15-49", ext_pop="Men age 15-54"),
]


def parse(local_path: str):
    # the health round's own page reader (marks the un-prefixed table notes)
    pages = _edu_east.pages_from(_health, local_path)
    df = _edu_east.parse_pages(pages, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD,
                               men_tables=("3.2.2", "3.3.2"), ext_hi="54",
                               headings=HEADINGS,
                               wrapped=WRAPPED | {"don't know/", "don’t know/"})
    # UBOS heads the household tables' extra column "Don't know/missing"
    df.loc[df["category"] == "Don't know", "category"] = "Don't know/missing"
    return df


PARSERS = {"uganda_dhs_2016_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Uganda/uganda_dhs_2016_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 83.7,
    ("gross_attendance_ratio", "primary", _PRI): 117.0,
    ("net_attendance_ratio", "secondary", _SEC): 19.7,
    ("gross_attendance_ratio", "secondary", _SEC): 25.6,
    ("median_years_schooling", "all", _HHF, "female"): 3.4,
    ("attainment", "all", _HHF, "female", "No education"): 18.9,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 9.6,
    ("median_years_schooling", "all", "Women age 15-49", "female"): 5.7,
    ("attainment", "all", "Men age 15-49", "male", "No education"): 3.8,
    ("median_years_schooling", "all", "Men age 15-54", "male"): 6.3,
    ("literacy_rate", "all", "Women age 15-49", "female"): 67.9,
}
