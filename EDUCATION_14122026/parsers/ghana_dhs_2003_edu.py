"""Ghana DHS 2003 final report (GSS, NMIMR, with ORC Macro) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Ghana/
ghana_dhs_2003_final_report.pdf -- the DHS Program's copy, the labelled
fallback the health descriptor documents), read in place through `discover:
shared_copy`. Pages are read with the health module's own reader and
normaliser (ghana_dhs_2003._read_pages / _prep). Fieldwork 2003 -> period 2003.

Tables (DHS-4), every background characteristic as printed (age, residence,
10 regions, wealth):
  2.3.1 / 2.3.2  attainment of the de facto female / male household population
                 age 6+: 6 categories + Don't know/missing + median years
  2.4            NAR / GAR by sex, PRIMARY SCHOOL (6-11) and SECONDARY SCHOOL
                 (12-18), for the DE JURE household population; ONE gender parity
                 index per level, of the GAR (footnote 3)
  3.2.1 / 3.2.2  attainment of women / men 15-49: distribution + median years
                 (Number printed BEFORE the median in this round)
  3.3.1 / 3.3.2  literacy of women / men 15-49: distribution ("No card/visually
                 impaired" is one printed category) + % literate (Number printed
                 BEFORE the percentage)

Typography: lines with no letter or digit (table rules drawn as glyph runs)
are dropped before reading; no figure is changed.

NOT IN THIS ROUND: organised learning, out-of-school and completion rates (not
tabulated).
"""
from __future__ import annotations

from indicators.health.parsers.ghana_dhs_2003 import (HEADINGS as _H_HEADINGS,
                                                      WRAPPED as _H_WRAPPED, _prep, _read_pages)

from ._survey_edu import OMITTED_A, TableSpec, _apply_subs, _records, _relabel, ecol, to_education

SURVEY = "Ghana DHS 2003"
PERIOD = "2003"
REFERENCE_PERIOD = "2003"

HEADINGS = dict(_H_HEADINGS)
WRAPPED = set(_H_WRAPPED)

_ATT_CATS = ["No education", "Some primary", "Completed primary", "Some secondary",
             "Completed secondary", "More than secondary"]
_LIT_CATS = ["Secondary school or higher", "Can read a whole sentence",
             "Can read part of a sentence", "Cannot read at all",
             "No card/visually impaired", "Missing"]

_PRI = "De jure household population of primary school age (6-11 years)"
_SEC = "De jure household population of secondary school age (12-18 years)"
_GPI = "Ratio of female to male GAR, {lvl} school-age population ({ages} years)"
_HH_F = "De facto female household population age 6 and over"
_HH_M = "De facto male household population age 6 and over"


def _hh_attainment(table, sex, title, pop):
    # 6 categories, Don't know/missing, Total, Number, Median
    cols = [ecol(i, "attainment", category=c, base=8) for i, c in enumerate(_ATT_CATS)]
    cols += [ecol(6, "attainment", category="Don't know/missing", base=8),
             ecol(9, "median_years_schooling", base=8)]
    return TableSpec(table, title, 10, cols, population=pop, sex=sex, age_group="6+")


def _attendance(section, skip, pop, lvl, ages):
    # NAR M F T, GAR M F T, GPI (of the GAR)
    cols = [ecol(0, "net_attendance_ratio", lvl, sex="male"),
            ecol(1, "net_attendance_ratio", lvl, sex="female"),
            ecol(2, "net_attendance_ratio", lvl),
            ecol(3, "gross_attendance_ratio", lvl, sex="male"),
            ecol(4, "gross_attendance_ratio", lvl, sex="female"),
            ecol(5, "gross_attendance_ratio", lvl),
            ecol(6, "gender_parity_index", lvl, population=_GPI.format(lvl=lvl, ages=ages))]
    return TableSpec("2.4", "School attendance ratios", 7, cols, sections={section: pop},
                     skip_sections=(skip,), age_group=ages)


def _resp_attainment(table, sex, who, pop):
    # 6 categories, Total, Number, Median
    cols = [ecol(i, "attainment", category=c, base=7) for i, c in enumerate(_ATT_CATS)]
    cols.append(ecol(8, "median_years_schooling", base=7))
    return TableSpec(table, f"Educational attainment by background characteristics: {who}", 9,
                     cols, population=pop, sex=sex, age_group="15-49")


def _literacy(table, sex, who, pop):
    # 6 categories, Total, Number, Percent literate
    cols = [ecol(i, "literacy_status", category=c, base=7) for i, c in enumerate(_LIT_CATS)]
    cols.append(ecol(8, "literacy_rate", base=7))
    return TableSpec(table, f"Literacy: {who}", 9, cols, population=pop, sex=sex,
                     age_group="15-49")


SPECS = [
    _hh_attainment("2.3.1", "female", "Educational attainment of household population: women", _HH_F),
    _hh_attainment("2.3.2", "male", "Educational attainment of household population: men", _HH_M),
    _attendance("PRIMARY SCHOOL", "SECONDARY SCHOOL", _PRI, "primary", "6-11"),
    _attendance("SECONDARY SCHOOL", "PRIMARY SCHOOL", _SEC, "secondary", "12-18"),
    _resp_attainment("3.2.1", "female", "women", "Women age 15-49"),
    _resp_attainment("3.2.2", "male", "men", "Men age 15-49"),
    _literacy("3.3.1", "female", "women", "Women age 15-49"),
    _literacy("3.3.2", "male", "men", "Men age 15-49"),
]

SUBS = [OMITTED_A]


def _drop_rules(pages):
    """Drop lines with no letter or digit: the PDF draws its table rules as runs
    of glyphs that extract as a line of symbols between header and body."""
    return [[l for l in p if any(ch.isalnum() for ch in l)] for p in pages]


def parse(local_path: str):
    pages = _apply_subs(_drop_rules(_prep(_read_pages(local_path))), SUBS)
    recs = _relabel(_records(pages, SPECS, "dhs", HEADINGS, WRAPPED, None, None), None)
    return to_education(recs, SURVEY, PERIOD, REFERENCE_PERIOD, "dhs")


PARSERS = {"ghana_dhs_2003_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Ghana/ghana_dhs_2003_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 60.4,
    ("gross_attendance_ratio", "primary", _PRI): 95.4,
    ("net_attendance_ratio", "secondary", _SEC): 34.8,
    ("gross_attendance_ratio", "secondary", _SEC): 40.6,
    ("gender_parity_index", "primary", _GPI.format(lvl="primary", ages="6-11")): 0.94,
    ("gender_parity_index", "secondary", _GPI.format(lvl="secondary", ages="12-18")): 0.91,
    ("median_years_schooling", "all", _HH_F, "female"): 2.1,
    ("median_years_schooling", "all", _HH_M, "male"): 3.9,
    ("attainment", "all", _HH_F, "female", "No education"): 37.4,
    ("attainment", "all", _HH_M, "male", "No education"): 25.9,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 28.2,
    ("attainment", "all", "Men age 15-49", "male", "No education"): 17.6,
    ("median_years_schooling", "all", "Men age 15-49", "male"): 8.3,
    ("literacy_rate", "all", "Women age 15-49", "female"): 55.0,
    ("literacy_rate", "all", "Men age 15-49", "male"): 72.9,
}
