"""The Gambia DHS 2019-20 final report (GBoS, with ICF) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Gambia/
gambia_dhs_2019_20_final_report.pdf, GBoS's own file via its Wayback `id_`
capture), read in place through `discover: shared_copy`. Fieldwork 2019-20 ->
period 2019, reference_period "2019/20".

Tables (DHS-7 layout, all background characteristics as printed):
  2.12.1 / 2.12.2  attainment of the de facto female / male household population
                   age 6+: 7-category distribution + median years completed
  2.13             net and gross attendance ratios by sex + gender parity indices,
                   PRIMARY SCHOOL (age 7-12) and SECONDARY SCHOOL (age 13-18)
  3.2.1 / 3.2.2    attainment of women / men 15-49: distribution + median years
  3.3.1 / 3.3.2    literacy of women / men 15-49: distribution + % literate

GEOGRAPHY (as the health module): the 8 Local Government Areas -> `region`.

Typography in SUBS (no figure changed): "a" (omitted median) -> "na"; the men's
tables close with "Total 15-49", "50-59", "Total 15-59" -- "Total 15-49" is the
Total; the extension rows are their own population "Men age 15-59".

NOT IN THIS ROUND: organised learning participation (not tabulated), out-of-
school, completion and learning outcomes.
"""
from __future__ import annotations

from indicators.health.parsers.gambia_dhs_2019 import HEADINGS as _H_HEADINGS, WRAPPED as _H_WRAPPED

from ._survey_edu import OMITTED_A, TableSpec, ecol, parse_dhs

SURVEY = "Gambia DHS 2019"
PERIOD = "2019"
REFERENCE_PERIOD = "2019/20"

HEADINGS = dict(_H_HEADINGS)
WRAPPED = set(_H_WRAPPED)

_ATT_CATS = ["No education", "Some primary", "Completed primary", "Some secondary",
             "Completed secondary", "More than secondary"]
_LIT_CATS = ["Higher than secondary schooling", "Can read a whole sentence",
             "Can read part of a sentence", "Cannot read at all",
             "No card with required language", "Blind/visually impaired"]

_PRI = "De facto household population of primary school age (7-12 years)"
_SEC = "De facto household population of secondary school age (13-18 years)"
_GPI = "Ratio of female to male {r}, {lvl} school-age population ({ages} years)"


def _hh_attainment(table, sex, title, pop):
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
    _attendance("PRIMARY SCHOOL", "SECONDARY SCHOOL", _PRI, "primary", "7-12"),
    _attendance("SECONDARY SCHOOL", "PRIMARY SCHOOL", _SEC, "secondary", "13-18"),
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
                   headings=HEADINGS, wrapped=WRAPPED)
    ext = df["population"] == "Men age 15-59"
    df.loc[ext & (df["breakdown"] == "total"), "age_group"] = "15-59"
    return df


PARSERS = {"gambia_dhs_2019_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Gambia/gambia_dhs_2019_20_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 74.1,
    ("gross_attendance_ratio", "primary", _PRI): 100.1,
    ("net_attendance_ratio", "secondary", _SEC): 46.1,
    ("gross_attendance_ratio", "secondary", _SEC): 62.5,
    ("gender_parity_index", "primary", _GPI.format(r="NAR", lvl="primary", ages="7-12")): 1.12,
    ("median_years_schooling", "all", "De facto female household population age 6 and over", "female"): 1.6,
    ("median_years_schooling", "all", "De facto male household population age 6 and over", "male"): 2.2,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 34.7,
    ("attainment", "all", "Men age 15-49", "male", "No education"): 21.6,
    ("literacy_rate", "all", "Women age 15-49", "female"): 47.2,
    ("literacy_rate", "all", "Men age 15-49", "male"): 67.4,
    ("literacy_rate", "all", "Men age 15-59", "male"): 66.8,
}
