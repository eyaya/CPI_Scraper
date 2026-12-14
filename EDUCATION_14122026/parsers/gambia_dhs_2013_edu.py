"""Gambia DHS 2013 final report (GBoS, with ICF) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Gambia/
gambia_dhs_2013_final_report.pdf, GBoS's own file via its Wayback `id_`
capture), read in place through `discover: shared_copy`. The pages are read
with the health module's own reader (gambia_dhs_2013._read_pages) and handed
to the shared engine. Fieldwork 2013 -> period 2013.

Tables (DHS-6), every background characteristic as printed (8 Local
Government Areas as `region`):
  2.12.1 / 2.12.2  attainment of the de facto female / male household population
                   age 6+: 6 categories + Don't know/missing + median years
  2.13             NAR / GAR by sex + gender parity indices, PRIMARY SCHOOL (7-12)
                   and SECONDARY SCHOOL (13-18)
  3.2.1 / 3.2.2    attainment of women / men 15-49: distribution + median years
  3.3.1 / 3.3.2    literacy of women / men 15-49: distribution + % literate
The men's tables close with "Total 15-49", "50-59", "Total 15-59": "Total 15-49"
is the Total, the extension rows are their own population "Men age 15-59".

NOT IN THIS ROUND: Table 2.11 (attendance by survivorship of parents -- the
orphanhood cut is not a schema topic); organised learning, out-of-school and
completion rates (not tabulated).
"""
from __future__ import annotations

from indicators.health.parsers.gambia_dhs_2013 import HEADINGS as _H_HEADINGS, _read_pages

from ._survey_edu import OMITTED_A, TableSpec, _apply_subs, _records, _relabel, ecol, to_education

SURVEY = "Gambia DHS 2013"
PERIOD = "2013"
REFERENCE_PERIOD = "2013"

HEADINGS = dict(_H_HEADINGS)
WRAPPED: set = set()

_ATT_CATS = ["No education", "Some primary", "Completed primary", "Some secondary",
             "Completed secondary", "More than secondary"]
_LIT_W = ["Secondary school or higher", "Can read a whole sentence",
          "Can read part of a sentence", "Cannot read at all",
          "No card with required language", "Missing"]
_LIT_M = _LIT_W[:5] + ["Blind/visually impaired", "Missing"]

_PRI = "De facto household population of primary school age (7-12 years)"
_SEC = "De facto household population of secondary school age (13-18 years)"
_GPI = "Ratio of female to male {r}, {lvl} school-age population ({ages} years)"
_HH_F = "De facto female household population age 6 and over"
_HH_M = "De facto male household population age 6 and over"
_EXT = {"EXTENDED MEN SAMPLE": "Men age 15-59"}


def _hh_attainment(table, sex, title, pop):
    # 6 categories, Don't know/missing, Total, Number, Median
    cols = [ecol(i, "attainment", category=c, base=8) for i, c in enumerate(_ATT_CATS)]
    cols += [ecol(6, "attainment", category="Don't know/missing", base=8),
             ecol(9, "median_years_schooling", base=8)]
    return TableSpec(table, title, 10, cols, population=pop, sex=sex, age_group="6+")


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
                     sex=sex, age_group="15-49", sections=_EXT if sex == "male" else None)


def _literacy(table, sex, who, pop, cats):
    n = len(cats)
    cols = [ecol(i, "literacy_status", category=c, base=n + 2) for i, c in enumerate(cats)]
    cols.append(ecol(n + 1, "literacy_rate", base=n + 2))
    return TableSpec(table, f"Literacy: {who}", n + 3, cols, population=pop, sex=sex,
                     age_group="15-49", sections=_EXT if sex == "male" else None)


SPECS = [
    _hh_attainment("2.12.1", "female", "Educational attainment of the female household population", _HH_F),
    _hh_attainment("2.12.2", "male", "Educational attainment of the male household population", _HH_M),
    _attendance("PRIMARY SCHOOL", "SECONDARY SCHOOL", _PRI, "primary", "7-12"),
    _attendance("SECONDARY SCHOOL", "PRIMARY SCHOOL", _SEC, "secondary", "13-18"),
    _resp_attainment("3.2.1", "female", "Women", "Women age 15-49"),
    _resp_attainment("3.2.2", "male", "Men", "Men age 15-49"),
    _literacy("3.3.1", "female", "Women", "Women age 15-49", _LIT_W),
    _literacy("3.3.2", "male", "Men", "Men age 15-49", _LIT_M),
]

SUBS = [
    OMITTED_A,
    (r"^Total 15[–-]49 ", "Total "),
    (r"^(50[–-]59 (?:[\d.,]+ ){5})", r"EXTENDED MEN SAMPLE\nAge\n\1"),
    (r"^Total 15[–-]59 ", "Total "),
]


def parse(local_path: str):
    pages = _apply_subs(_read_pages(local_path), SUBS)
    recs = _relabel(_records(pages, SPECS, "dhs", HEADINGS, WRAPPED, None, None), None)
    df = to_education(recs, SURVEY, PERIOD, REFERENCE_PERIOD, "dhs")
    ext = df["population"] == "Men age 15-59"
    df.loc[ext & (df["breakdown"] == "total"), "age_group"] = "15-59"
    return df


PARSERS = {"gambia_dhs_2013_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Gambia/gambia_dhs_2013_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 65.6,
    ("gross_attendance_ratio", "primary", _PRI): 89.6,
    ("net_attendance_ratio", "secondary", _SEC): 41.0,
    ("gross_attendance_ratio", "secondary", _SEC): 54.8,
    ("gender_parity_index", "secondary", _GPI.format(r="NAR", lvl="secondary", ages="13-18")): 0.89,
    ("median_years_schooling", "all", _HH_F, "female"): 0.0,
    ("median_years_schooling", "all", _HH_M, "male"): 1.1,
    ("attainment", "all", _HH_F, "female", "No education"): 51.5,
    ("attainment", "all", _HH_M, "male", "No education"): 42.5,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 46.5,
    ("attainment", "all", "Men age 15-49", "male", "No education"): 30.5,
    ("median_years_schooling", "all", "Men age 15-59", "male"): 6.7,
    ("literacy_rate", "all", "Women age 15-49", "female"): 45.0,
    ("literacy_rate", "all", "Men age 15-49", "male"): 69.9,
    ("literacy_rate", "all", "Men age 15-59", "male"): 68.3,
}
