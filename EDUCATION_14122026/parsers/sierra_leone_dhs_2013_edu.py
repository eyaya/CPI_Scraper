"""Sierra Leone DHS 2013 final report (Stats SL, with MoHS and ICF) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/
Sierra_Leone/sierra_leone_dhs_2013_final_report.pdf -- Stats SL's own copy via a
Wayback capture of statistics.sl), read in place through `discover: shared_copy`.
Fieldwork Jun-Oct 2013 -> period 2013.

Pages come from the health round's own reader and preparation (indicators.
health.parsers.sierra_leone_dhs_2013._read_pages / _prep): text read in its own
orientation, and an "Age" heading put over the men-only "50-59" row.

Tables (DHS-6 layout, all background characteristics as printed: 4 regions as
`region`, 14 districts as `district`):
  2.12.1 / 2.12.2  attainment of the de facto female / male household population
                   age 6+: 7-category distribution (incl. "Don't know/missing")
                   + median years completed
  2.13             NAR and GAR by sex + gender parity indices, PRIMARY SCHOOL
                   (age 6-11) and SECONDARY SCHOOL (age 12-17) sections
  3.2.1 / 3.2.2    attainment of women / men 15-49: distribution + median years
  3.3.1 / 3.3.2    literacy of women / men 15-49: 5-category distribution (the
                   last is "Blind/visually impaired/missing") + % literate
The men's tables close with "Total 15-49", "50-59", "Total 15-59": the first is
the Total; the two extension rows are their own population "Men age 15-59".
A "15-24" aggregate age row is printed beside 15-19 and 20-24; kept as printed.

NOT IN THIS ROUND: Table 2.11 (school attendance by survivorship of parents --
orphanhood, no schema topic); organised learning, out-of-school, completion.
"""
from __future__ import annotations

import pandas as pd

from indicators.education.parsers._survey_edu import (OMITTED_A, TableSpec, _apply_subs,
                                                      _records, _relabel, ecol, to_education)
from indicators.health.parsers import sierra_leone_dhs_2013 as _h

SURVEY = "Sierra Leone DHS 2013"
PERIOD = "2013"
REFERENCE_PERIOD = "2013"

HEADINGS = {**_h.HEADINGS, "district": "district", "region": "region"}

_HH_CATS = ["No education", "Some primary", "Completed primary", "Some secondary",
            "Completed secondary", "More than secondary", "Don't know/missing"]
_ATT_CATS = _HH_CATS[:6]
_LIT_CATS = ["Secondary school or higher", "Can read a whole sentence",
             "Can read part of a sentence", "Cannot read at all",
             "Blind/visually impaired/missing"]

_PRI = "De facto household population of primary school age (6-11 years)"
_SEC = "De facto household population of secondary school age (12-17 years)"
_GPI = "Ratio of female to male {r}, {lvl} school-age population ({ages} years)"
_HH_F = "De facto female household population age 6 and over"
_HH_M = "De facto male household population age 6 and over"
_EXT = "Men age 15-59"


def _hh_attainment(table, sex, title, pop):
    # 7 categories, Total, Number, Median
    cols = [ecol(i, "attainment", category=c, base=8) for i, c in enumerate(_HH_CATS)]
    cols.append(ecol(9, "median_years_schooling", base=8))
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


def _ext(sex):
    return {"EXTENDED MEN SAMPLE": _EXT} if sex == "male" else None


def _resp_attainment(table, sex, who, pop):
    # 6 categories, Total, Median, Number
    cols = [ecol(i, "attainment", category=c, base=8) for i, c in enumerate(_ATT_CATS)]
    cols.append(ecol(7, "median_years_schooling", base=8))
    return TableSpec(table, f"Educational attainment: {who}", 9, cols, population=pop,
                     sex=sex, age_group="15-49", sections=_ext(sex))


def _literacy(table, sex, who, pop):
    # 5 categories, Total, % literate, Number
    cols = [ecol(i, "literacy_status", category=c, base=7) for i, c in enumerate(_LIT_CATS)]
    cols.append(ecol(6, "literacy_rate", base=7))
    return TableSpec(table, f"Literacy: {who}", 8, cols, population=pop, sex=sex,
                     age_group="15-49", sections=_ext(sex))


SPECS = [
    _hh_attainment("2.12.1", "female", "Educational attainment of the female household population", _HH_F),
    _hh_attainment("2.12.2", "male", "Educational attainment of the male household population", _HH_M),
    _attendance("PRIMARY SCHOOL", "SECONDARY SCHOOL", _PRI, "primary", "6-11"),
    _attendance("SECONDARY SCHOOL", "PRIMARY SCHOOL", _SEC, "secondary", "12-17"),
    _resp_attainment("3.2.1", "female", "Women", "Women age 15-49"),
    _resp_attainment("3.2.2", "male", "Men", "Men age 15-49"),
    _literacy("3.3.1", "female", "Women", "Women age 15-49"),
    _literacy("3.3.2", "male", "Men", "Men age 15-49"),
]

# health _prep already inserts "Age" above the men's "50-59" row; _pages puts
# the section marker above that.
SUBS = [
    OMITTED_A,
    (r"^Total 15-49 ", "Total "),
    (r"^Total 15-59 ", "Total "),
]


def _pages(path: str) -> list[list[str]]:
    pages = _h._prep(_h._read_pages(path))
    out = []
    for p in pages:
        new = []
        for i, s in enumerate(p):
            # the men's extension: "Age" (inserted by health _prep) directly
            # followed by "50-59 ..." gets the section marker above it
            if s == "Age" and i + 1 < len(p) and p[i + 1].startswith("50-59 "):
                new.append("EXTENDED MEN SAMPLE")
            new.append(s)
        out.append(new)
    return out


def parse(local_path: str) -> pd.DataFrame:
    pages = _apply_subs(_pages(local_path), SUBS)
    recs = _relabel(_records(pages, SPECS, "dhs", HEADINGS, _h.WRAPPED, None, None), None)
    df = to_education(recs, SURVEY, PERIOD, REFERENCE_PERIOD, "dhs", "nso")
    ext = df["population"] == _EXT
    df.loc[ext & (df["breakdown"] == "total"), "age_group"] = "15-59"
    return df


PARSERS = {"sierra_leone_dhs_2013_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Sierra_Leone/sierra_leone_dhs_2013_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 71.2,
    ("gross_attendance_ratio", "primary", _PRI): 104.0,
    ("net_attendance_ratio", "secondary", _SEC): 40.0,
    ("gross_attendance_ratio", "secondary", _SEC): 64.9,
    ("gender_parity_index", "secondary", _GPI.format(r="GAR", lvl="secondary", ages="12-17")): 0.85,
    ("attainment", "all", _HH_F, "female", "No education"): 51.0,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 55.8,
    ("attainment", "all", "Men age 15-49", "male", "No education"): 40.3,
    ("median_years_schooling", "all", "Men age 15-49", "male"): 5.3,
    ("median_years_schooling", "all", _EXT, "male"): 4.8,
    ("literacy_rate", "all", "Women age 15-49", "female"): 35.5,
    ("literacy_rate", "all", "Men age 15-49", "male"): 53.9,
    ("literacy_rate", "all", _EXT, "male"): 51.5,
}
