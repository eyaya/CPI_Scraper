"""Kenya DHS 2008-09 final report (KNBS, with ICF Macro) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Kenya/
kenya_dhs_2008_09_final_report.pdf, KNBS's own file), read in place through
`discover: shared_copy`, with the health round's page cleaner. Fieldwork
November 2008 - February 2009 -> period 2008, reference_period "2008-09".

DHS-5 tables, every background characteristic as printed (age, residence, the
8 provinces, wealth):
  2.3.1 / 2.3.2  attainment of the household population age 6+ (6 categories +
                 "Don't know/missing") + median years
  2.4            NAR / GAR by sex + GPIs, primary (6-13) and secondary (14-17)
  3.2.1 / 3.2.2  attainment of women / men 15-49 + median years, and the men's
                 50-54 row and 15-54 total
  3.3.1 / 3.3.2  literacy of women / men 15-49 (7 categories incl. "Missing"),
                 and the men's 50-54 row (no 15-54 total is printed)

The men's extension prints as "Men age 50-54 ..." and "Total men" / "15-54 ...";
those lines are rewritten into the extension section the specs read (label
typography only, no figure changed). The 8 provinces are printed under
"Province" and kept as `region` (Kenya had no counties before 2010).

NOT IN THIS ROUND: organised learning, out-of-school, completion, learning
outcomes.
"""
from __future__ import annotations

from indicators.health.parsers import kenya_dhs_2008 as _health

from . import _edu_east
from ._dhs8_edu import EXT, STD_LIT, attendance, hh_attainment, literacy, resp_attainment

SURVEY = "Kenya DHS 2008-09"
PERIOD = "2008"
REFERENCE_PERIOD = "2008-09"

_HHF = "De facto female household population age 6 and over"
_HHM = "De facto male household population age 6 and over"
_PRI = "De facto household population of primary school age (6-13 years)"
_SEC = "De facto household population of secondary school age (14-17 years)"
_LIT = ["Secondary school or higher"] + STD_LIT[1:] + ["Missing"]
_EXT = "Men age 15-54"

SPECS = [
    hh_attainment("2.3.1", "female", _HHF),
    hh_attainment("2.3.2", "male", _HHM),
    *attendance("2.4", "6-13", "14-17", pri_pop=_PRI, sec_pop=_SEC),
    resp_attainment("3.2.1", "female", "Women age 15-49"),
    resp_attainment("3.2.2", "male", "Men age 15-49", ext_pop=_EXT),
    literacy("3.3.1", "female", "Women age 15-49", cats=_LIT),
    literacy("3.3.2", "male", "Men age 15-49", cats=_LIT, ext_pop=_EXT),
]

_SUBS = [
    (r"^Men age 50-54 (?=[\d.])", f"{EXT}\nAge\n50-54 "),
    (r"^Total men$", "Age"),
    (r"^15-54 (?=[\d.]+ [\d.]+ [\d.]+ [\d.]+ [\d.]+ [\d.]+ 100\.0 )", "Total "),
]


def parse(local_path: str):
    pages = _edu_east.pages_from(_health, local_path)
    headings = {**_health.HEADINGS} if hasattr(_health, "HEADINGS") else {}
    df = _edu_east.parse_pages(pages, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD, ext_hi="54",
                               headings=headings, wrapped=getattr(_health, "WRAPPED", None),
                               subs=_SUBS)
    df.loc[df["category"] == "Don't know", "category"] = "Don't know/missing"
    return df


PARSERS = {"kenya_dhs_2008_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Kenya/kenya_dhs_2008_09_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 78.8,
    ("gross_attendance_ratio", "primary", _PRI): 111.5,
    ("net_attendance_ratio", "secondary", _SEC): 17.7,
    ("gross_attendance_ratio", "secondary", _SEC): 44.6,
    ("attainment", "all", _HHF, "female", "No education"): 19.3,
    ("median_years_schooling", "all", _HHF, "female"): 5.2,
    ("median_years_schooling", "all", _HHM, "male"): 6.0,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 8.9,
    ("median_years_schooling", "all", "Women age 15-49", "female"): 7.3,
    ("attainment", "all", "Men age 15-49", "male", "No education"): 3.4,
    ("median_years_schooling", "all", _EXT, "male"): 7.7,
    ("literacy_rate", "all", "Women age 15-49", "female"): 84.9,
    ("literacy_rate", "all", "Men age 15-49", "male"): 91.5,
}
