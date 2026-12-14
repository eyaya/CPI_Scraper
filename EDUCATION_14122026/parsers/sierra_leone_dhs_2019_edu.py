"""Sierra Leone DHS 2019 final report (Stats SL, with ICF) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/
Sierra_Leone/sierra_leone_dhs_2019_final_report.pdf, Stats SL's own file via
its Wayback `id_` capture), read in place through `discover: shared_copy`.
Fieldwork May - August 2019 -> period 2019.

Tables (DHS-7 layout, all background characteristics as printed):
  2.12.1 / 2.12.2  attainment of the de facto female / male household population
                   age 6+: 7-category distribution + median years completed
  2.13             net and gross attendance ratios by sex + gender parity indices,
                   PRIMARY SCHOOL (age 6-11) and SECONDARY SCHOOL (age 12-17)
  3.2.1 / 3.2.2    attainment of women / men 15-49: distribution + median years
  3.3.1 / 3.3.2    literacy of women / men 15-49: distribution + % literate

GEOGRAPHY (as the health module): the 5 provinces -> `region`; the 16
districts -> breakdown `district`.

Typography in SUBS (no figure changed): "a" (omitted median) -> "na"; the
men's tables close with "Total 15-49", "50-59", "Total 15-59" -- "Total 15-49"
is the Total; the two extension rows are their own population "Men age 15-59".

NOT IN THIS ROUND: participation in organised learning (not tabulated in this
DHS-7 report), out-of-school, completion and learning outcomes.
"""
from __future__ import annotations

from ._survey_edu import OMITTED_A, TableSpec, ecol, parse_dhs

SURVEY = "Sierra Leone DHS 2019"
PERIOD = "2019"
REFERENCE_PERIOD = "2019"

HEADINGS = {"province": "region", "district": "district"}

_ATT_CATS = ["No education", "Some primary", "Completed primary", "Some secondary",
             "Completed secondary", "More than secondary"]
_LIT_CATS = ["Higher than secondary schooling", "Can read a whole sentence",
             "Can read part of a sentence", "Cannot read at all",
             "No card with required language", "Blind/visually impaired"]

_PRI = "De facto household population of primary school age (6-11 years)"
_SEC = "De facto household population of secondary school age (12-17 years)"
_GPI = "Ratio of female to male {r}, {lvl} school-age population ({ages} years)"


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
    cols = [ecol(i, "attainment", category=c, base=8) for i, c in enumerate(_ATT_CATS)]
    cols.append(ecol(7, "median_years_schooling", base=8))
    return TableSpec(table, f"Educational attainment: {who}", 9, cols, population=pop,
                     sex=sex, age_group="15-49",
                     sections={"EXTENDED MEN SAMPLE": "Men age 15-59"} if sex == "male" else None)


def _literacy(table, sex, who, pop):
    cols = [ecol(i, "literacy_status", category=c, base=8) for i, c in enumerate(_LIT_CATS)]
    cols.append(ecol(7, "literacy_rate", base=8))
    return TableSpec(table, f"Literacy: {who}", 9, cols, population=pop, sex=sex,
                     age_group="15-49",
                     sections={"EXTENDED MEN SAMPLE": "Men age 15-59"} if sex == "male" else None)


SPECS = [
    _hh_attainment("2.12.1", "female", "Educational attainment of the female household population",
                   "De facto female household population age 6 and over"),
    _hh_attainment("2.12.2", "male", "Educational attainment of the male household population",
                   "De facto male household population age 6 and over"),
    _attendance("PRIMARY SCHOOL", "SECONDARY SCHOOL", _PRI, "primary", "6-11"),
    _attendance("SECONDARY SCHOOL", "PRIMARY SCHOOL", _SEC, "secondary", "12-17"),
    _resp_attainment("3.2.1", "female", "Women", "Women age 15-49"),
    _resp_attainment("3.2.2", "male", "Men", "Men age 15-49"),
    _literacy("3.3.1", "female", "Women", "Women age 15-49"),
    _literacy("3.3.2", "male", "Men", "Men age 15-49"),
]

SUBS = [
    OMITTED_A,
    (r"^Total 15[–-]49 ", "Total "),
    (r"^(50[–-]59 (?:[\d.,]+ ){5})", r"EXTENDED MEN SAMPLE\nAge\n\1"),
    (r"^Total 15[–-]59 ", "Total "),
]


def parse(local_path: str):
    df = parse_dhs(local_path, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD, subs=SUBS,
                   headings=HEADINGS)
    ext = df["population"] == "Men age 15-59"
    df.loc[ext & (df["breakdown"] == "total"), "age_group"] = "15-59"
    return df


PARSERS = {"sierra_leone_dhs_2019_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Sierra_Leone/sierra_leone_dhs_2019_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 86.8,
    ("gross_attendance_ratio", "primary", _PRI): 128.0,
    ("net_attendance_ratio", "secondary", _SEC): 45.1,
    ("gross_attendance_ratio", "secondary", _SEC): 72.4,
    ("gender_parity_index", "primary", _GPI.format(r="NAR", lvl="primary", ages="6-11")): 1.04,
    ("median_years_schooling", "all", "De facto female household population age 6 and over", "female"): 1.2,
    ("median_years_schooling", "all", "De facto male household population age 6 and over", "male"): 2.8,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 45.5,
    ("attainment", "all", "Men age 15-49", "male", "No education"): 29.2,
    ("literacy_rate", "all", "Women age 15-49", "female"): 42.8,
    ("literacy_rate", "all", "Men age 15-49", "male"): 62.2,
    ("literacy_rate", "all", "Men age 15-59", "male"): 58.9,
}
