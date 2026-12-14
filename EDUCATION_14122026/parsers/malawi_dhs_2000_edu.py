"""Malawi DHS 2000 final report (NSO, with ORC Macro) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Malawi/
malawi_dhs_2000_final_report.pdf, the DHS Program copy; provenance in the
health descriptor), read in place through `discover: shared_copy`. Fieldwork
Jul - Nov 2000 -> period 2000. Pages are read with the health round's own
reader (malawi_dhs_2000.read_pages); the report's typewriter rules ("_____")
are dropped before the tables are read (layout only).

DHS-4 tables (every background characteristic as printed, incl. 11 named
districts + "Other districts" as a `district` breakdown in Table 2.4):
  2.4  attainment of the female / male household population age 6+ (FEMALE /
       MALE blocks: No education, 0-4 / 5-8 years of primary, Secondary, More
       than secondary, Don't know/missing) + median years
  2.5  NAR / GAR by sex, primary (6-13) and secondary (14-17), de jure
       population (no GPI printed in 2000)
  2.6  grade repetition and dropout rates by primary standard 1-8 (de jure
       population age 5-24; category = the standard)
  3.2  attainment of women 15-49 / men 15-54 + median years (WOMEN / MEN blocks)
  3.3  literacy of women 15-49 / men 15-54 + percent literate. In 2000 "percent
       literate" counts secondary schooling and reading a WHOLE sentence only
       (the Note under the table), unlike later rounds that add "part of a
       sentence"; the population label says so.
The men's sample is 15-54 throughout (one sample, not an extension).

NOT IN THIS ROUND: organised learning, out-of-school, completion, learning
outcomes (not tabulated).
"""
from __future__ import annotations

import re

from indicators.health.parsers.malawi_dhs_2000 import HEADINGS, WRAPPED, read_pages

from ._survey_edu import TableSpec, _records, _relabel, ecol, to_education

SURVEY = "Malawi DHS 2000"
PERIOD = "2000"
REFERENCE_PERIOD = "2000"

_HHF = "De facto female household population age 6 and over"
_HHM = "De facto male household population age 6 and over"
_PRI = "De jure household population of primary school age (6-13 years)"
_SEC = "De jure household population of secondary school age (14-17 years)"
_REP = "De jure household population age 5-24 years, students by primary standard"
_W = "Women age 15-49"
_M = "Men age 15-54"
_LITW = "Women age 15-49 (literate = secondary schooling or can read a whole sentence)"
_LITM = "Men age 15-54 (literate = secondary schooling or can read a whole sentence)"

_HH_CATS = ["No education", "0-4 years of primary", "5-8 years of primary", "Secondary",
            "More than secondary", "Don't know/missing"]
_RESP_CATS = ["No education", "Primary 1-4", "Primary 5-8", "Secondary", "More than secondary"]
_LIT_CATS = ["Cannot read at all", "Can read part of a sentence", "Can read a whole sentence",
             "No card in respondent's language", "Secondary school or higher"]


def _blocks(table, title, ncols, cols_fn, blocks):
    """One spec per sex block (FEMALE/MALE, WOMEN/MEN), each skipping the other."""
    names = [b[0] for b in blocks]
    return [TableSpec(table, title, ncols, cols_fn(), sections={name: pop},
                      skip_sections=tuple(n for n in names if n != name), sex=sex, age_group=age)
            for name, pop, sex, age in blocks]


def _hh_cols():
    cols = [ecol(i, "attainment", category=c, base=7) for i, c in enumerate(_HH_CATS)]
    return cols + [ecol(8, "median_years_schooling", base=7)]


def _resp_cols():
    cols = [ecol(i, "attainment", category=c, base=6) for i, c in enumerate(_RESP_CATS)]
    return cols + [ecol(7, "median_years_schooling", base=6)]


def _lit_cols():
    cols = [ecol(i, "literacy_status", category=c, base=6) for i, c in enumerate(_LIT_CATS)]
    return cols + [ecol(7, "literacy_rate", base=6)]


def _attendance():
    out = []
    for section, skip, lvl, pop, ages in (("PRIMARY SCHOOL", "SECONDARY SCHOOL", "primary", _PRI, "6-13"),
                                          ("SECONDARY SCHOOL", "PRIMARY SCHOOL", "secondary", _SEC, "14-17")):
        cols = [ecol(0, "net_attendance_ratio", lvl, sex="male"),
                ecol(1, "net_attendance_ratio", lvl, sex="female"),
                ecol(2, "net_attendance_ratio", lvl),
                ecol(3, "gross_attendance_ratio", lvl, sex="male"),
                ecol(4, "gross_attendance_ratio", lvl, sex="female"),
                ecol(5, "gross_attendance_ratio", lvl)]
        out.append(TableSpec("2.5", "School attendance ratios", 6, cols, sections={section: pop},
                             skip_sections=(skip,), age_group=ages))
    return out


def _rep_drop():
    out = []
    for section, skip, topic in (("REPETITION RATE", "DROPOUT RATE", "repetition_rate"),
                                 ("DROPOUT RATE", "REPETITION RATE", "dropout_rate")):
        cols = [ecol(i, topic, "primary", category=f"Standard {i + 1}") for i in range(8)]
        out.append(TableSpec("2.6", "Grade repetition and dropout rates", 8, cols,
                             sections={section: _REP}, skip_sections=(skip,), age_group="5-24"))
    return out


SPECS = [
    *_blocks("2.4", "Educational attainment of household population", 9, _hh_cols,
             [("FEMALE", _HHF, "female", "6+"), ("MALE", _HHM, "male", "6+")]),
    *_attendance(),
    *_rep_drop(),
    *_blocks("3.2", "Educational attainment by background characteristics", 8, _resp_cols,
             [("WOMEN", _W, "female", "15-49"), ("MEN", _M, "male", "15-54")]),
    *_blocks("3.3", "Literacy", 8, _lit_cols,
             [("WOMEN", _LITW, "female", "15-49"), ("MEN", _LITM, "male", "15-54")]),
]

_RULE = re.compile(r"^[_\s]+$")


def _prep(pg):
    """Drop typewriter rules; join a footnote marker printed alone on its line
    ("1" / "The NAR for ...") to its text so the table ends at the footnote."""
    out = []
    for l in pg:
        if _RULE.match(l):
            continue
        if out and re.fullmatch(r"\d", out[-1].strip()):
            l = out.pop().strip() + " " + l
        out.append(l)
    return out


def parse(local_path: str):
    pages = [_prep(pg) for pg in read_pages(local_path)]
    recs = _relabel(_records(pages, SPECS, "dhs", HEADINGS, WRAPPED, None, None), None)
    return to_education(recs, SURVEY, PERIOD, REFERENCE_PERIOD, "dhs")


PARSERS = {"malawi_dhs_2000_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Malawi/malawi_dhs_2000_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 78.2,
    ("gross_attendance_ratio", "primary", _PRI): 106.8,
    ("net_attendance_ratio", "secondary", _SEC): 7.7,
    ("gross_attendance_ratio", "secondary", _SEC): 26.8,
    ("median_years_schooling", "all", _HHF, "female"): 1.4,
    ("attainment", "all", _HHF, "female", "No education"): 28.4,
    ("attainment", "all", _W, "female", "No education"): 27.0,
    ("attainment", "all", _M, "male", "No education"): 10.4,
    ("median_years_schooling", "all", _W, "female"): 3.1,
    ("median_years_schooling", "all", _M, "male"): 5.1,
    ("literacy_rate", "all", _LITW, "female"): 48.6,
    ("literacy_rate", "all", _LITM, "male"): 72.1,
    ("repetition_rate", "primary", _REP, "total", "Standard 1"): 45.3,
    ("dropout_rate", "primary", _REP, "total", "Standard 8"): 11.5,
}
