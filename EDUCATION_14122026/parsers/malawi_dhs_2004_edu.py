"""Malawi DHS 2004 final report (NSO, with ORC Macro) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Malawi/
malawi_dhs_2004_final_report.pdf, the DHS Program copy; provenance and the
fallback note in the health descriptor), read in place through
`discover: shared_copy`. Fieldwork Oct 2004 - Jan 2005 -> period 2004,
reference_period "2004/05". Pages are read with the health round's own reader
(malawi_dhs_2004.read_pages: rotated pages turned upright word by word).

DHS-4 tables (every background characteristic as printed, incl. the 10 named
districts + "Other districts" as a `district` breakdown):
  2.4.1 / 2.4.2  attainment of the household population age 6+ (No education,
                 Primary 1-4, Primary 5-8, Secondary or higher, Missing) + median years
  2.5.1          primary NAR / GAR by sex (6-13) + GPI for GAR
  2.5.2          secondary NAR / GAR by sex (14-17) + GPI for GAR
                 (both for the DE JURE household population, as printed)
  3.2.1 / 3.2.2  attainment of women 15-49 / men 15-54 + median years
  3.3.1 / 3.3.2  literacy of women 15-49 / men 15-54 (Secondary school or
                 higher counted literate; Missing column) + percent literate
  2.6            grade repetition and dropout rates by primary standard 1-8
                 (de jure population age 5-24; category = the standard)
The 2004 GPI is printed for the GAR only (footnote 3), so no NAR GPI is emitted.
The men's tables run to age 54 throughout (one 15-54 sample, not an extension).

NOT IN THIS ROUND: organised learning, out-of-school, completion, learning
outcomes (not tabulated).
"""
from __future__ import annotations

from indicators.health.parsers.malawi_dhs_2004 import HEADINGS, WRAPPED, read_pages

from ._survey_edu import TableSpec, _records, _relabel, ecol, to_education

SURVEY = "Malawi DHS 2004"
PERIOD = "2004"
REFERENCE_PERIOD = "2004/05"

_HHF = "De facto female household population age 6 and over"
_HHM = "De facto male household population age 6 and over"
_PRI = "De jure household population of primary school age (6-13 years)"
_SEC = "De jure household population of secondary school age (14-17 years)"
_W = "Women age 15-49"
_M = "Men age 15-54"
_ATT = ["No education", "Primary 1-4", "Primary 5-8", "Secondary or higher"]
_LIT = ["Secondary school or higher", "Can read a whole sentence", "Can read part of a sentence",
        "Cannot read at all", "Missing"]


def _hh(table, sex, pop):
    cats = _ATT + ["Missing"]
    cols = [ecol(i, "attainment", category=c, base=6) for i, c in enumerate(cats)]
    cols.append(ecol(7, "median_years_schooling", base=6))
    who = "women" if sex == "female" else "men"
    return TableSpec(table, f"Educational attainment of household population: {who}", 8, cols,
                     population=pop, sex=sex, age_group="6+")


def _att(table, title, lvl, pop, ages):
    cols = [ecol(0, "net_attendance_ratio", lvl, sex="male"),
            ecol(1, "net_attendance_ratio", lvl, sex="female"),
            ecol(2, "net_attendance_ratio", lvl),
            ecol(3, "gross_attendance_ratio", lvl, sex="male"),
            ecol(4, "gross_attendance_ratio", lvl, sex="female"),
            ecol(5, "gross_attendance_ratio", lvl),
            ecol(6, "gender_parity_index", lvl,
                 population=f"Ratio of female to male GAR, {lvl} school-age population ({ages} years)")]
    return TableSpec(table, title, 7, cols, population=pop, age_group=ages)


def _resp(table, sex, pop, age):
    cols = [ecol(i, "attainment", category=c, base=5) for i, c in enumerate(_ATT)]
    cols.append(ecol(6, "median_years_schooling", base=5))
    who = "women" if sex == "female" else "men"
    return TableSpec(table, f"Educational attainment by background characteristics: {who}", 7,
                     cols, population=pop, sex=sex, age_group=age)


def _lit(table, sex, pop, age):
    cols = [ecol(i, "literacy_status", category=c, base=6) for i, c in enumerate(_LIT)]
    cols.append(ecol(7, "literacy_rate", base=6))
    who = "women" if sex == "female" else "men"
    return TableSpec(table, f"Literacy: {who}", 8, cols, population=pop, sex=sex, age_group=age)


_REP = "De jure household population age 5-24 years, students by primary standard"


def _rep_drop(table, title):
    """Repetition / dropout rates by primary standard 1-8 (columns), two sections."""
    out = []
    for section, skip, topic in (("REPETITION RATE", "DROPOUT RATE", "repetition_rate"),
                                 ("DROPOUT RATE", "REPETITION RATE", "dropout_rate")):
        cols = [ecol(i, topic, "primary", category=f"Standard {i + 1}") for i in range(8)]
        out.append(TableSpec(table, title, 8, cols, sections={section: _REP},
                             skip_sections=(skip,), age_group="5-24"))
    return out


SPECS = [
    _hh("2.4.1", "female", _HHF),
    *_rep_drop("2.6", "Grade repetition and dropout rates"),
    _hh("2.4.2", "male", _HHM),
    _att("2.5.1", "School attendance ratios: primary school", "primary", _PRI, "6-13"),
    _att("2.5.2", "School attendance ratios: secondary school", "secondary", _SEC, "14-17"),
    _resp("3.2.1", "female", _W, "15-49"),
    _resp("3.2.2", "male", _M, "15-54"),
    _lit("3.3.1", "female", _W, "15-49"),
    _lit("3.3.2", "male", _M, "15-54"),
]


def _end_after_total(pages):
    """Every table here prints its Total row LAST; on a page carrying one of
    these tables, end the table after that row (running text follows directly,
    e.g. under Table 2.4.2, which the engine would otherwise read as rows)."""
    titles = tuple(f"Table {s.table} " for s in SPECS)
    out = []
    for pg in pages:
        if sum("...." in l for l in pg) < 3 and any(l.startswith(titles) for l in pg):
            last = max((i for i, l in enumerate(pg) if l.startswith("Total ")), default=None)
            if last is not None:
                pg = pg[:last + 1] + ["Note: end of table"] + pg[last + 1:]
        out.append(pg)
    return out


def parse(local_path: str):
    pages = _end_after_total(read_pages(local_path))
    recs = _relabel(_records(pages, SPECS, "dhs", HEADINGS, WRAPPED, None, None), None)
    return to_education(recs, SURVEY, PERIOD, REFERENCE_PERIOD, "dhs")


PARSERS = {"malawi_dhs_2004_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Malawi/malawi_dhs_2004_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 82.0,
    ("gross_attendance_ratio", "primary", _PRI): 105.8,
    ("net_attendance_ratio", "secondary", _SEC): 11.4,
    ("gross_attendance_ratio", "secondary", _SEC): 29.6,
    ("median_years_schooling", "all", _HHF, "female"): 1.8,
    ("median_years_schooling", "all", _HHM, "male"): 3.1,
    ("attainment", "all", _HHF, "female", "No education"): 30.1,
    ("attainment", "all", _HHM, "male", "No education"): 20.2,
    ("attainment", "all", _W, "female", "No education"): 23.4,
    ("attainment", "all", _M, "male", "No education"): 11.7,
    ("median_years_schooling", "all", _W, "female"): 4.1,
    ("median_years_schooling", "all", _M, "male"): 5.6,
    ("literacy_rate", "all", _W, "female"): 62.4,
    ("literacy_rate", "all", _M, "male"): 79.3,
    ("repetition_rate", "primary", _REP, "total", "Standard 1"): 44.7,
    ("dropout_rate", "primary", _REP, "total", "Standard 8"): 9.9,
}
