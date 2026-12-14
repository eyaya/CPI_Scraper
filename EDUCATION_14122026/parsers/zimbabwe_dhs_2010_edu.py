"""Zimbabwe DHS 2010-11 final report (ZIMSTAT, with ICF International) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Zimbabwe/
zimbabwe_dhs_2010_final_report.pdf, ZIMSTAT's own file via Wayback;
provenance in the health descriptor), read in place through
`discover: shared_copy`. Fieldwork Sep 2010 - Mar 2011 -> period 2010,
reference_period "2010/11". Pages are read with the health round's own reader
(zimbabwe_dhs_2010.read_pages: rotated pages re-read, page clipping).

DHS-6 tables (DHS-8 layout, built with the _dhs8_edu builders; every
background characteristic as printed, provinces as `region`):
  2.12.1 / 2.12.2  attainment of the household population age 6+ (incl. the
                   printed "Don't know/missing" column) + median years
  2.13             NAR / GAR by sex + GPIs, primary (6-12) and secondary (13-18)
  3.2.1 / 3.2.2    attainment of women / men 15-49 + median years (men 15-54 extension)
  3.3.1 / 3.3.2    literacy of women / men 15-49 (men 15-54 extension); DHS-6
                   category "Secondary school or higher" (assumed literate)
The 15-24 age row above 15-19 / 20-24 is kept as its own band.

NOT IN THIS ROUND: organised learning, out-of-school, completion, learning
outcomes (not tabulated); 2.11 (attendance by parental survival: not a schema
breakdown).
"""
from __future__ import annotations

import re

from indicators.health.parsers.zimbabwe_dhs_2010 import HEADINGS, WRAPPED, read_pages

from ._dhs8_edu import (STD_ATT, _men_extension, attendance, hh_attainment, literacy,
                        resp_attainment)
from ._survey_edu import OMITTED_A, _records, _relabel, to_education

SURVEY = "Zimbabwe DHS 2010"
PERIOD = "2010"
REFERENCE_PERIOD = "2010/11"

_HHF = "De facto female household population age 6 and over"
_HHM = "De facto male household population age 6 and over"
_PRI = "De facto household population of primary school age (6-12 years)"
_SEC = "De facto household population of secondary school age (13-18 years)"
_HH_CATS = STD_ATT + ["Don't know/missing"]
_LIT = ["Secondary school or higher", "Can read a whole sentence", "Can read part of a sentence",
        "Cannot read at all", "No card with required language", "Blind/visually impaired"]

SPECS = [
    hh_attainment("2.12.1", "female", _HHF, cats=_HH_CATS, dk=False),
    hh_attainment("2.12.2", "male", _HHM, cats=_HH_CATS, dk=False),
    *attendance("2.13", "6-12", "13-18", pri_pop=_PRI, sec_pop=_SEC),
    resp_attainment("3.2.1", "female", "Women age 15-49"),
    resp_attainment("3.2.2", "male", "Men age 15-49", ext_pop="Men age 15-54"),
    literacy("3.3.1", "female", "Women age 15-49", cats=_LIT),
    literacy("3.3.2", "male", "Men age 15-49", cats=_LIT, ext_pop="Men age 15-54"),
]


def parse(local_path: str):
    rx_a = re.compile(OMITTED_A[0])
    pages = [[rx_a.sub(OMITTED_A[1], l) for l in pg] for pg in read_pages(local_path)]
    pages = _men_extension(pages, ("3.2.2", "3.3.2"), "54")
    recs = _relabel(_records(pages, SPECS, "dhs", HEADINGS, WRAPPED, None, None), None)
    df = to_education(recs, SURVEY, PERIOD, REFERENCE_PERIOD, "dhs")
    ext = df["population"] == "Men age 15-54"
    df.loc[ext & (df["breakdown"] == "total"), "age_group"] = "15-54"
    return df


PARSERS = {"zimbabwe_dhs_2010_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Zimbabwe/zimbabwe_dhs_2010_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 87.0,
    ("gross_attendance_ratio", "primary", _PRI): 103.4,
    ("net_attendance_ratio", "secondary", _SEC): 47.8,
    ("gross_attendance_ratio", "secondary", _SEC): 54.1,
    ("median_years_schooling", "all", _HHF, "female"): 6.5,
    ("median_years_schooling", "all", _HHM, "male"): 6.7,
    ("attainment", "all", _HHF, "female", "No education"): 8.6,
    ("attainment", "all", _HHM, "male", "No education"): 5.5,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 2.3,
    ("attainment", "all", "Men age 15-49", "male", "No education"): 0.8,
    ("median_years_schooling", "all", "Men age 15-54", "male"): 9.9,
    ("literacy_rate", "all", "Women age 15-49", "female"): 93.8,
    ("literacy_rate", "all", "Men age 15-49", "male"): 95.9,
    ("literacy_rate", "all", "Men age 15-54", "male"): 95.7,
}
