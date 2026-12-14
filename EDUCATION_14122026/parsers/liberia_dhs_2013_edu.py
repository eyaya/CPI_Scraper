"""Liberia DHS 2013 final report (LISGIS, with ICF) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Liberia/
liberia_dhs_2013_final_report.pdf, LISGIS's own file via its Wayback `id_`
capture), read in place through `discover: shared_copy`. Pages are read with
the health module's own reader and normaliser (liberia_dhs_2013._read_pages /
_prep) and handed to the shared engine. Fieldwork 2013 -> period 2013.

Tables (DHS-6), every background characteristic as printed (the health
module's geography: 15 counties -> `region`, the statistical regions -> `zone`;
residence incl. Monrovia):
  2.12.1 / 2.12.2  attainment of the de facto female / male household population
                   age 6+: 6-category distribution + median years
  2.13             NAR / GAR by sex + gender parity indices, PRIMARY SCHOOL (6-11)
                   and, on the continuation page, SECONDARY SCHOOL (12-17)
  3.2.1 / 3.2.2    attainment of women / men 15-49: distribution + median years
  3.3.1 / 3.3.2    literacy of women / men 15-49: distribution + % literate

Typography (no figure changed): Table 2.13's continuation title is shortened to
"Table 2.13—Continued" so the engine keeps the primary page; in Tables 3.2.2, 3.3.1 and 3.3.2 the "Total"
label stands on a line of its own above its numbers; `_join_totals` rejoins the
two lines.

NOT IN THIS ROUND: organised learning, out-of-school and completion rates (not
tabulated).
"""
from __future__ import annotations

import re

from indicators.health.parsers.liberia_dhs_2013 import (HEADINGS as _H_HEADINGS,
                                                        WRAPPED as _H_WRAPPED, _prep, _read_pages)

from ._survey_edu import OMITTED_A, TableSpec, _apply_subs, _records, _relabel, ecol, to_education

SURVEY = "Liberia DHS 2013"
PERIOD = "2013"
REFERENCE_PERIOD = "2013"

HEADINGS = dict(_H_HEADINGS)
WRAPPED = set(_H_WRAPPED)

_ATT_CATS = ["No education", "Some primary", "Completed primary", "Some secondary",
             "Completed secondary", "More than secondary"]
_LIT_W = ["Secondary school or higher", "Can read a whole sentence",
          "Can read part of a sentence", "Cannot read at all",
          "No card with required language", "Blind/visually impaired"]
_LIT_M = _LIT_W[:5]

_PRI = "De facto household population of primary school age (6-11 years)"
_SEC = "De facto household population of secondary school age (12-17 years)"
_GPI = "Ratio of female to male {r}, {lvl} school-age population ({ages} years)"
_HH_F = "De facto female household population age 6 and over"
_HH_M = "De facto male household population age 6 and over"


def _hh_attainment(table, sex, title, pop):
    # 6 categories, Total, Number, Median
    cols = [ecol(i, "attainment", category=c, base=7) for i, c in enumerate(_ATT_CATS)]
    cols.append(ecol(8, "median_years_schooling", base=7))
    return TableSpec(table, title, 9, cols, population=pop, sex=sex, age_group="6+")


def _attendance(section, skip, pop, lvl, ages):
    cols = []
    for off, topic, r in ((0, "net_attendance_ratio", "NAR"), (4, "gross_attendance_ratio", "GAR")):
        cols += [ecol(off, topic, lvl, sex="male"), ecol(off + 1, topic, lvl, sex="female"),
                 ecol(off + 2, topic, lvl),
                 ecol(off + 3, "gender_parity_index", lvl,
                      population=_GPI.format(r=r, lvl=lvl, ages=ages))]
    return TableSpec("2.13", "School attendance ratios", 8, cols, sections={section: pop},
                     skip_sections=(skip,), age_group=ages)


def _resp_attainment(table, sex, who, pop):
    # 6 categories, Total, Median, Number
    cols = [ecol(i, "attainment", category=c, base=8) for i, c in enumerate(_ATT_CATS)]
    cols.append(ecol(7, "median_years_schooling", base=8))
    return TableSpec(table, f"Educational attainment: {who}", 9, cols, population=pop,
                     sex=sex, age_group="15-49")


def _literacy(table, sex, who, pop, cats):
    n = len(cats)
    cols = [ecol(i, "literacy_status", category=c, base=n + 2) for i, c in enumerate(cats)]
    cols.append(ecol(n + 1, "literacy_rate", base=n + 2))
    return TableSpec(table, f"Literacy: {who}", n + 3, cols, population=pop, sex=sex,
                     age_group="15-49")


SPECS = [
    _hh_attainment("2.12.1", "female", "Educational attainment of the female household population", _HH_F),
    _hh_attainment("2.12.2", "male", "Educational attainment of the male household population", _HH_M),
    _attendance("PRIMARY SCHOOL", "SECONDARY SCHOOL", _PRI, "primary", "6-11"),
    _attendance("SECONDARY SCHOOL", "PRIMARY SCHOOL", _SEC, "secondary", "12-17"),
    _resp_attainment("3.2.1", "female", "Women", "Women age 15-49"),
    _resp_attainment("3.2.2", "male", "Men", "Men age 15-49"),
    _literacy("3.3.1", "female", "Women", "Women age 15-49", _LIT_W),
    _literacy("3.3.2", "male", "Men", "Men age 15-49", _LIT_M),
]

SUBS = [
    OMITTED_A,
    # The continuation page repeats the full title ("School attendance
    # ratios—Continued"), which the engine would take for the table's start
    # and so drop the PRIMARY page: shorten it to a plain continuation marker.
    (r"^Table 2\.13 School attendance ratios\W*Continued.*$", "Table 2.13—Continued"),
]

_NUMS = re.compile(r"^[\d.,()* ]+$")


def _join_totals(pages):
    out = []
    for p in pages:
        new, i = [], 0
        while i < len(p):
            if p[i] == "Total" and i + 1 < len(p) and _NUMS.match(p[i + 1]):
                new.append("Total " + p[i + 1])
                i += 2
                continue
            new.append(p[i])
            i += 1
        out.append(new)
    return out


def parse(local_path: str):
    pages = _apply_subs(_join_totals(_prep(_read_pages(local_path))), SUBS)
    recs = _relabel(_records(pages, SPECS, "dhs", HEADINGS, WRAPPED, None, None), None)
    return to_education(recs, SURVEY, PERIOD, REFERENCE_PERIOD, "dhs")


PARSERS = {"liberia_dhs_2013_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Liberia/liberia_dhs_2013_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 38.3,
    ("gross_attendance_ratio", "primary", _PRI): 82.2,
    ("net_attendance_ratio", "secondary", _SEC): 22.8,
    ("gross_attendance_ratio", "secondary", _SEC): 48.7,
    ("gender_parity_index", "secondary", _GPI.format(r="GAR", lvl="secondary", ages="12-17")): 0.78,
    ("median_years_schooling", "all", _HH_F, "female"): 0.0,
    ("median_years_schooling", "all", _HH_M, "male"): 2.5,
    ("attainment", "all", _HH_F, "female", "No education"): 47.1,
    ("attainment", "all", _HH_M, "male", "No education"): 32.7,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 33.2,
    ("attainment", "all", "Men age 15-49", "male", "No education"): 12.9,
    ("median_years_schooling", "all", "Men age 15-49", "male"): 6.5,
    ("literacy_rate", "all", "Women age 15-49", "female"): 47.9,
    ("literacy_rate", "all", "Men age 15-49", "male"): 71.4,
}
