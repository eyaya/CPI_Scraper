"""Liberia DHS 2007 final report (LISGIS, with Macro International) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Liberia/
liberia_dhs_2007_final_report.pdf, LISGIS's own file via its Wayback `id_`
capture), read in place through `discover: shared_copy`. Pages are read with
the health module's own reader and normaliser (liberia_dhs_2006._read_pages /
_prep). Fieldwork Dec 2006 - Apr 2007 -> period 2006, reference_period
"2006/07" (as the health round).

Tables (DHS-5), every background characteristic as printed (the health
module's geography: regions as `zone`, counties as `region`):
  2.4.1 / 2.4.2  attainment of the de facto female / male household population
                 age 6+: 5 categories (the top one is "Secondary or higher") +
                 Don't know/missing + median years
  2.5            NAR / GAR by sex + gender parity indices, PRIMARY SCHOOL (6-11)
                 and SECONDARY SCHOOL (12-17)
  3.2.1 / 3.2.2  attainment of women / men 15-49: 6 categories + Missing +
                 median years
  3.3.1 / 3.3.2  literacy of women / men 15-49: distribution + % literate
The men's tables print their Total as "Total 15-49" (no 15-59 extension in this
round).

NOT IN THIS ROUND: organised learning, out-of-school and completion rates (not
tabulated).
"""
from __future__ import annotations

from indicators.health.parsers.liberia_dhs_2006 import (HEADINGS as _H_HEADINGS,
                                                        WRAPPED as _H_WRAPPED, _prep, _read_pages)

from ._survey_edu import OMITTED_A, TableSpec, _apply_subs, _records, _relabel, ecol, to_education

SURVEY = "Liberia DHS 2006"
PERIOD = "2006"
REFERENCE_PERIOD = "2006/07"

HEADINGS = dict(_H_HEADINGS)
WRAPPED = set(_H_WRAPPED)

_HH_CATS = ["No education", "Some primary", "Completed primary", "Some secondary",
            "Secondary or higher"]
_ATT_CATS = ["No education", "Some primary", "Completed primary", "Some secondary",
             "Completed secondary", "More than secondary"]
_LIT_CATS = ["Secondary school or higher", "Can read a whole sentence",
             "Can read part of a sentence", "Cannot read at all",
             "No card with required language", "Blind/visually impaired", "Missing"]

_PRI = "De facto household population of primary school age (6-11 years)"
_SEC = "De facto household population of secondary school age (12-17 years)"
_GPI = "Ratio of female to male {r}, {lvl} school-age population ({ages} years)"
_HH_F = "De facto female household population age 6 and over"
_HH_M = "De facto male household population age 6 and over"


def _hh_attainment(table, sex, title, pop):
    # 5 categories, Don't know/missing, Total, Number, Median
    cols = [ecol(i, "attainment", category=c, base=7) for i, c in enumerate(_HH_CATS)]
    cols += [ecol(5, "attainment", category="Don't know/missing", base=7),
             ecol(8, "median_years_schooling", base=7)]
    return TableSpec(table, title, 9, cols, population=pop, sex=sex, age_group="6+")


def _attendance(section, skip, pop, lvl, ages):
    cols = []
    for off, topic, r in ((0, "net_attendance_ratio", "NAR"), (4, "gross_attendance_ratio", "GAR")):
        cols += [ecol(off, topic, lvl, sex="male"), ecol(off + 1, topic, lvl, sex="female"),
                 ecol(off + 2, topic, lvl),
                 ecol(off + 3, "gender_parity_index", lvl,
                      population=_GPI.format(r=r, lvl=lvl, ages=ages))]
    return TableSpec("2.5", "School attendance ratios", 8, cols, sections={section: pop},
                     skip_sections=(skip,), age_group=ages)


def _resp_attainment(table, sex, who, pop):
    # 6 categories, Missing, Total, Median, Number
    cols = [ecol(i, "attainment", category=c, base=9) for i, c in enumerate(_ATT_CATS)]
    cols += [ecol(6, "attainment", category="Missing", base=9),
             ecol(8, "median_years_schooling", base=9)]
    return TableSpec(table, f"Educational attainment: {who}", 10, cols, population=pop,
                     sex=sex, age_group="15-49")


def _literacy(table, sex, who, pop):
    n = len(_LIT_CATS)
    cols = [ecol(i, "literacy_status", category=c, base=n + 2) for i, c in enumerate(_LIT_CATS)]
    cols.append(ecol(n + 1, "literacy_rate", base=n + 2))
    return TableSpec(table, f"Literacy: {who}", n + 3, cols, population=pop, sex=sex,
                     age_group="15-49")


SPECS = [
    _hh_attainment("2.4.1", "female", "Educational attainment of the female household population", _HH_F),
    _hh_attainment("2.4.2", "male", "Educational attainment of the male household population", _HH_M),
    _attendance("PRIMARY SCHOOL", "SECONDARY SCHOOL", _PRI, "primary", "6-11"),
    _attendance("SECONDARY SCHOOL", "PRIMARY SCHOOL", _SEC, "secondary", "12-17"),
    _resp_attainment("3.2.1", "female", "Women", "Women age 15-49"),
    _resp_attainment("3.2.2", "male", "Men", "Men age 15-49"),
    _literacy("3.3.1", "female", "Women", "Women age 15-49"),
    _literacy("3.3.2", "male", "Men", "Men age 15-49"),
]

SUBS = [OMITTED_A, (r"^Total 15[–-]49 ", "Total ")]


def parse(local_path: str):
    pages = _apply_subs(_prep(_read_pages(local_path)), SUBS)
    recs = _relabel(_records(pages, SPECS, "dhs", HEADINGS, WRAPPED, None, None), None)
    return to_education(recs, SURVEY, PERIOD, REFERENCE_PERIOD, "dhs")


PARSERS = {"liberia_dhs_2006_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Liberia/liberia_dhs_2007_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 40.0,
    ("gross_attendance_ratio", "primary", _PRI): 82.7,
    ("net_attendance_ratio", "secondary", _SEC): 19.6,
    ("gross_attendance_ratio", "secondary", _SEC): 45.5,
    ("gender_parity_index", "primary", _GPI.format(r="NAR", lvl="primary", ages="6-11")): 0.93,
    ("median_years_schooling", "all", _HH_F, "female"): 0.0,
    ("median_years_schooling", "all", _HH_M, "male"): 1.7,
    ("attainment", "all", _HH_F, "female", "No education"): 55.8,
    ("attainment", "all", _HH_M, "male", "No education"): 39.2,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 42.4,
    ("attainment", "all", "Men age 15-49", "male", "No education"): 17.6,
    ("median_years_schooling", "all", "Men age 15-49", "male"): 5.8,
    ("literacy_rate", "all", "Women age 15-49", "female"): 40.8,
    ("literacy_rate", "all", "Men age 15-49", "male"): 70.3,
}
