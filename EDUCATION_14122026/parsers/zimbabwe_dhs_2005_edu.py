"""Zimbabwe DHS 2005-06 final report (CSO, now ZIMSTAT, with Macro International) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Zimbabwe/
zimbabwe_dhs_2005_final_report.pdf, ZIMSTAT's own file via Wayback;
provenance in the health descriptor), read in place through
`discover: shared_copy`. Fieldwork Aug 2005 - Mar 2006 -> period 2005,
reference_period "2005/06". Pages are read with the health round's own reader
(zimbabwe_dhs_2005.read_pages: two-column pages clipped to the table).

DHS-5 tables (every background characteristic as printed, provinces as `region`):
  2.3    attainment of the household population age 6+, FEMALE / MALE blocks
         (No education ... More than secondary, Don't know/missing; no Total
         column) + median years
  2.4    NAR / GAR by sex, primary (7-12) and secondary (13-18), de jure
         population, + GPI (of the GAR, footnote 3)
  3.2.1 / 3.2.2  attainment of women / men 15-49 + median years; the men's
         table adds a "Total 15-54" row (men 15-54, emitted under its own population)
  3.3.1 / 3.3.2  literacy of women / men 15-49 ("Secondary school or higher"
         counted literate; Missing column) + percent literate; men's "Total 15-54" row

NOT IN THIS ROUND: organised learning, out-of-school, completion, learning
outcomes (not tabulated); 18.3 (attendance by orphanhood: not a schema breakdown).
"""
from __future__ import annotations

import re

from indicators.health.parsers.zimbabwe_dhs_2005 import HEADINGS, WRAPPED, read_pages

from ._dhs8_edu import EXT, _men_extension
from ._survey_edu import OMITTED_A, TableSpec, _records, _relabel, ecol, to_education

SURVEY = "Zimbabwe DHS 2005"
PERIOD = "2005"
REFERENCE_PERIOD = "2005/06"

_HHF = "De facto female household population age 6 and over"
_HHM = "De facto male household population age 6 and over"
_PRI = "De jure household population of primary school age (7-12 years)"
_SEC = "De jure household population of secondary school age (13-18 years)"
_ATT = ["No education", "Some primary", "Completed primary", "Some secondary",
        "Completed secondary", "More than secondary"]
_LIT = ["Secondary school or higher", "Can read a whole sentence", "Can read part of a sentence",
        "Cannot read at all", "No card with required language", "Blind/visually impaired", "Missing"]


def _hh():
    cats = _ATT + ["Don't know/missing"]
    cols = [ecol(i, "attainment", category=c, base=7) for i, c in enumerate(cats)]
    cols.append(ecol(8, "median_years_schooling", base=7))
    return [TableSpec("2.3", "Educational attainment of household population", 9, cols,
                      sections={name: pop}, skip_sections=(other,), sex=sex, age_group="6+")
            for name, other, pop, sex in (("FEMALE", "MALE", _HHF, "female"),
                                          ("MALE", "FEMALE", _HHM, "male"))]


def _att():
    out = []
    for section, skip, lvl, pop, ages in (("PRIMARY SCHOOL", "SECONDARY SCHOOL", "primary", _PRI, "7-12"),
                                          ("SECONDARY SCHOOL", "PRIMARY SCHOOL", "secondary", _SEC, "13-18")):
        cols = [ecol(0, "net_attendance_ratio", lvl, sex="male"),
                ecol(1, "net_attendance_ratio", lvl, sex="female"),
                ecol(2, "net_attendance_ratio", lvl),
                ecol(3, "gross_attendance_ratio", lvl, sex="male"),
                ecol(4, "gross_attendance_ratio", lvl, sex="female"),
                ecol(5, "gross_attendance_ratio", lvl),
                ecol(6, "gender_parity_index", lvl,
                     population=f"Ratio of female to male GAR, {lvl} school-age population ({ages} years)")]
        out.append(TableSpec("2.4", "School attendance ratios", 7, cols, sections={section: pop},
                             skip_sections=(skip,), age_group=ages))
    return out


def _resp(table, sex, pop, ext_pop=None):
    # cats, Total, Number of women/men, Median years
    cols = [ecol(i, "attainment", category=c, base=7) for i, c in enumerate(_ATT)]
    cols.append(ecol(8, "median_years_schooling", base=7))
    who = "women" if sex == "female" else "men"
    return TableSpec(table, f"Educational attainment: {who}", 9, cols, population=pop, sex=sex,
                     age_group="15-49", sections={EXT: ext_pop} if ext_pop else None)


def _lit(table, sex, pop, ext_pop=None):
    # cats, Total, Number, Percent literate
    cols = [ecol(i, "literacy_status", category=c, base=8) for i, c in enumerate(_LIT)]
    cols.append(ecol(9, "literacy_rate", base=8))
    who = "women" if sex == "female" else "men"
    return TableSpec(table, f"Literacy: {who}", 10, cols, population=pop, sex=sex,
                     age_group="15-49", sections={EXT: ext_pop} if ext_pop else None)


SPECS = [
    *_hh(),
    *_att(),
    _resp("3.2.1", "female", "Women age 15-49"),
    _resp("3.2.2", "male", "Men age 15-49", "Men age 15-54"),
    _lit("3.3.1", "female", "Women age 15-49"),
    _lit("3.3.2", "male", "Men age 15-49", "Men age 15-54"),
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


PARSERS = {"zimbabwe_dhs_2005_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Zimbabwe/zimbabwe_dhs_2005_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 91.4,
    ("gross_attendance_ratio", "primary", _PRI): 120.4,
    ("net_attendance_ratio", "secondary", _SEC): 44.5,
    ("gross_attendance_ratio", "secondary", _SEC): 49.9,
    ("median_years_schooling", "all", _HHF, "female"): 6.1,
    ("attainment", "all", _HHF, "female", "No education"): 11.9,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 4.3,
    ("attainment", "all", "Men age 15-49", "male", "No education"): 1.3,
    ("median_years_schooling", "all", "Women age 15-49", "female"): 7.6,
    ("median_years_schooling", "all", "Men age 15-49", "male"): 8.6,
    ("median_years_schooling", "all", "Men age 15-54", "male"): 8.4,
    ("literacy_rate", "all", "Women age 15-49", "female"): 91.2,
    ("literacy_rate", "all", "Men age 15-49", "male"): 95.4,
    ("literacy_rate", "all", "Men age 15-54", "male"): 95.1,
}
