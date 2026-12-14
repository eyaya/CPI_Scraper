"""Zimbabwe DHS 2015 final report (ZIMSTAT, with ICF) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Zimbabwe/
zimbabwe_dhs_2015_final_report.pdf, ZIMSTAT's own file via Wayback;
provenance in the health descriptor), read in place through
`discover: shared_copy`. Fieldwork Jul - Dec 2015 -> period 2015.

DHS-7 tables (DHS-8 layout, built with _dhs8_edu; every background
characteristic as printed, provinces as `region`):
  2.13.1 / 2.13.2  attainment of the household population age 6+ (incl. the
                   printed "Don't know/missing" column) + median years
  2.14             NAR / GAR by sex + GPIs, primary (6-12) and secondary (13-18)
  3.2.1 / 3.2.2    attainment of women / men 15-49 + median years (men 15-54 extension)
  3.3.1 / 3.3.2    literacy of women / men 15-49 (men 15-54 extension)
The 15-24 age row above 15-19 / 20-24 is kept as its own band.

NOT IN THIS ROUND: organised learning, out-of-school, completion, learning
outcomes (not tabulated); 2.12 (attendance by parental survival: not a schema
breakdown).
"""
from __future__ import annotations

from indicators.health.parsers.zimbabwe_dhs_2015 import HEADINGS, WRAPPED

from ._dhs8_edu import STD_ATT, attendance, hh_attainment, literacy, parse_dhs8, resp_attainment

SURVEY = "Zimbabwe DHS 2015"
PERIOD = "2015"
REFERENCE_PERIOD = "2015"

_HHF = "De facto female household population age 6 and over"
_HHM = "De facto male household population age 6 and over"
_PRI = "De facto household population of primary school age (6-12 years)"
_SEC = "De facto household population of secondary school age (13-18 years)"
_HH_CATS = STD_ATT + ["Don't know/missing"]

SPECS = [
    hh_attainment("2.13.1", "female", _HHF, cats=_HH_CATS, dk=False),
    hh_attainment("2.13.2", "male", _HHM, cats=_HH_CATS, dk=False),
    *attendance("2.14", "6-12", "13-18", pri_pop=_PRI, sec_pop=_SEC),
    resp_attainment("3.2.1", "female", "Women age 15-49"),
    resp_attainment("3.2.2", "male", "Men age 15-49", ext_pop="Men age 15-54"),
    literacy("3.3.1", "female", "Women age 15-49"),
    literacy("3.3.2", "male", "Men age 15-49", ext_pop="Men age 15-54"),
]


def parse(local_path: str):
    return parse_dhs8(local_path, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD,
                      men_tables=("3.2.2", "3.3.2"), ext_hi="54",
                      headings=HEADINGS, wrapped=WRAPPED)


PARSERS = {"zimbabwe_dhs_2015_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Zimbabwe/zimbabwe_dhs_2015_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 91.0,
    ("gross_attendance_ratio", "primary", _PRI): 108.3,
    ("net_attendance_ratio", "secondary", _SEC): 50.4,
    ("gross_attendance_ratio", "secondary", _SEC): 58.0,
    ("median_years_schooling", "all", _HHF, "female"): 6.5,
    ("median_years_schooling", "all", _HHM, "male"): 6.7,
    ("attainment", "all", _HHF, "female", "No education"): 8.5,
    ("attainment", "all", _HHM, "male", "No education"): 5.8,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 1.3,
    ("attainment", "all", "Men age 15-49", "male", "No education"): 0.5,
    ("median_years_schooling", "all", "Women age 15-49", "female"): 9.1,
    ("median_years_schooling", "all", "Men age 15-54", "male"): 9.8,
    ("literacy_rate", "all", "Women age 15-49", "female"): 94.4,
    ("literacy_rate", "all", "Men age 15-49", "male"): 94.2,
    ("literacy_rate", "all", "Men age 15-54", "male"): 94.1,
}
