"""Nigeria DHS 2018 final report (NPC, with ICF) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Nigeria/
nigeria_dhs_2018_final_report.pdf -- the DHS Program copy, as the health
round), read in place through `discover: shared_copy`. Fieldwork 2018 ->
period 2018.
The NDHS is run by the National Population Commission (NPC), the source of
record for Nigeria's DHS rounds (user decision 2026-11-27, see health).

Tables (DHS-7 layout, all background characteristics as printed):
  2.13.1 / 2.13.2  attainment of the de facto female / male household population
                   age 6+: 6-category distribution (no "don't know" column) +
                   median years completed
  2.14             net and gross attendance ratios by sex + gender parity indices,
                   PRIMARY SCHOOL (age 7-12) and SECONDARY SCHOOL (age 13-18)
  3.2.1 / 3.2.2    attainment of women / men 15-49: distribution + median years
  3.3.1 / 3.3.2    literacy of women / men 15-49: distribution + % literate (the
                   women's table prints no "no card with required language"
                   column; the men's does)

GEOGRAPHY: six zones under "Zone" (breakdown `zone`); the 36 states + FCT
under "State", each block introduced by its zone name as a sub-heading. States
are `region` with breakdown_label "State" (as in the health module).

Typography in SUBS (no figure changed): "a" (omitted median) -> "na"; the
men's tables close with "Total 15-49", "50-59", "Total 15-59" -- "Total 15-49"
is the Total; the two extension rows are their own population "Men age 15-59".

NOT IN THIS ROUND: participation in organised learning (not tabulated in
this round), out-of-school, completion and learning outcomes.
"""
from __future__ import annotations

from ._survey_edu import OMITTED_A, TableSpec, ecol, parse_dhs

SURVEY = "Nigeria DHS 2018"
PERIOD = "2018"
REFERENCE_PERIOD = "2018"

_ZONES = ("north central", "north east", "north west", "south east", "south south", "south west")
HEADINGS = {"zone": "zone", "state": "region", **{z: "region" for z in _ZONES}}

_ATT_CATS = ["No education", "Some primary", "Completed primary", "Some secondary",
             "Completed secondary", "More than secondary"]
_LIT_CATS = ["Higher than secondary schooling", "Can read a whole sentence",
             "Can read part of a sentence", "Cannot read at all",
             "No card with required language", "Blind/visually impaired"]

_PRI = "De facto household population of primary school age (7-12 years)"
_SEC = "De facto household population of secondary school age (13-18 years)"
_GPI = "Ratio of female to male {r}, {lvl} school-age population ({ages} years)"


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
    return TableSpec("2.14", "School attendance ratios", 8, cols, sections={section: pop},
                     skip_sections=(skip,), age_group=ages)


def _resp_attainment(table, sex, who, pop):
    cols = [ecol(i, "attainment", category=c, base=8) for i, c in enumerate(_ATT_CATS)]
    cols.append(ecol(7, "median_years_schooling", base=8))
    return TableSpec(table, f"Educational attainment: {who}", 9, cols, population=pop,
                     sex=sex, age_group="15-49",
                     sections={"EXTENDED MEN SAMPLE": "Men age 15-59"} if sex == "male" else None)


def _literacy(table, sex, who, pop):
    cats = _LIT_CATS if sex == "male" else [c for c in _LIT_CATS if not c.startswith("No card")]
    n = len(cats)
    cols = [ecol(i, "literacy_status", category=c, base=n + 2) for i, c in enumerate(cats)]
    cols.append(ecol(n + 1, "literacy_rate", base=n + 2))
    return TableSpec(table, f"Literacy: {who}", n + 3, cols, population=pop, sex=sex,
                     age_group="15-49",
                     sections={"EXTENDED MEN SAMPLE": "Men age 15-59"} if sex == "male" else None)


SPECS = [
    _hh_attainment("2.13.1", "female", "Educational attainment of the female household population",
                   "De facto female household population age 6 and over"),
    _hh_attainment("2.13.2", "male", "Educational attainment of the male household population",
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
                   headings=HEADINGS)
    df.loc[df["breakdown"] == "region", "breakdown_label"] = "State"
    ext = df["population"] == "Men age 15-59"
    df.loc[ext & (df["breakdown"] == "total"), "age_group"] = "15-59"
    return df


PARSERS = {"nigeria_dhs_2018_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Nigeria/nigeria_dhs_2018_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 60.5,
    ("gross_attendance_ratio", "primary", _PRI): 85.6,
    ("net_attendance_ratio", "secondary", _SEC): 49.4,
    ("gross_attendance_ratio", "secondary", _SEC): 70.8,
    ("gender_parity_index", "primary", _GPI.format(r="NAR", lvl="primary", ages="7-12")): 0.95,
    ("median_years_schooling", "all", "De facto female household population age 6 and over", "female"): 3.6,
    ("median_years_schooling", "all", "De facto male household population age 6 and over", "male"): 5.4,
    ("attainment", "all", "De facto female household population age 6 and over", "female", "No education"): 36.0,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 34.9,
    ("attainment", "all", "Men age 15-49", "male", "No education"): 21.5,
    ("literacy_rate", "all", "Women age 15-49", "female"): 53.1,
    ("literacy_rate", "all", "Men age 15-49", "male"): 72.0,
    ("literacy_rate", "all", "Men age 15-59", "male"): 71.3,
}
