"""South Africa DHS 2016 final report (NDoH, Stats SA, SAMRC, with ICF) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/
South_Africa/south_africa_dhs_2016_final_report.pdf, the DHS Program's copy
FR337 -- the labelled fallback, as health: Stats SA only ever posted the key
indicators report), read in place through `discover: shared_copy`. Fieldwork
June - November 2016 -> period 2016.

Tables (DHS-7 layout, every background characteristic as printed; residence is
"Urban" / "Non-urban", the nine provinces are breakdown `region`):
  2.12.1 / 2.12.2  attainment of the de facto household population age 6+ (female /
                   male): distribution over 7 categories + median years completed
  2.13             net and gross attendance ratios by sex + GPIs, PRIMARY SCHOOL
                   (age 7-13) and SECONDARY SCHOOL (age 14-18) sections
  3.2.1 / 3.2.2    attainment of women / men 15-49: distribution + median years
  3.3.1 / 3.3.2    literacy of women / men 15-49: distribution + % literate
The men's tables close with "Total 15-49", "50-59", "Total 15-59": the two
extension rows are read as population "Men age 15-59" (as Ghana DHS 2022).

NOT IN THIS ROUND: organised-learning participation, out-of-school,
completion and learning outcomes (not tabulated in DHS-7).
"""
from __future__ import annotations

from ._survey_edu import TableSpec, ecol, parse_dhs

SURVEY = "South Africa DHS 2016"
PERIOD = "2016"
REFERENCE_PERIOD = "2016"

HEADINGS = {"province": "region"}

_ATT_CATS = ["No education", "Some primary", "Completed primary", "Some secondary",
             "Completed secondary", "More than secondary"]
_LIT_CATS = ["Higher than secondary schooling", "Can read a whole sentence",
             "Can read part of a sentence", "Cannot read at all",
             "No card with required language", "Blind/visually impaired"]

_PRI = "De facto household population of primary school age (7-13 years)"
_SEC = "De facto household population of secondary school age (14-18 years)"
_GPI = "Ratio of female to male {r}, {lvl} school-age population ({ages} years)"
_EXT = {"EXTENDED MEN SAMPLE": "Men age 15-59"}


def _hh_attainment(table, sex, title, pop):
    # No ed .. More than sec (6), DK, Total, Number, Median
    cols = [ecol(i, "attainment", category=c, base=8) for i, c in enumerate(_ATT_CATS)]
    cols += [ecol(6, "attainment", category="Don't know", base=8),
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
    # No ed .. More than sec (6), Total, Median, Number
    cols = [ecol(i, "attainment", category=c, base=8) for i, c in enumerate(_ATT_CATS)]
    cols.append(ecol(7, "median_years_schooling", base=8))
    return TableSpec(table, f"Educational attainment: {who}", 9, cols, population=pop,
                     sex=sex, age_group="15-49", sections=_EXT if sex == "male" else None)


def _literacy(table, sex, who, pop):
    # Higher than sec, Whole, Part, Cannot, No card, Blind (6), Total, % literate, Number
    cols = [ecol(i, "literacy_status", category=c, base=8) for i, c in enumerate(_LIT_CATS)]
    cols.append(ecol(7, "literacy_rate", base=8))
    return TableSpec(table, f"Literacy: {who}", 9, cols, population=pop, sex=sex,
                     age_group="15-49", sections=_EXT if sex == "male" else None)


SPECS = [
    _hh_attainment("2.12.1", "female", "Educational attainment of the female household population",
                   "De facto female household population age 6 and over"),
    _hh_attainment("2.12.2", "male", "Educational attainment of the male household population",
                   "De facto male household population age 6 and over"),
    _attendance("PRIMARY SCHOOL", "SECONDARY SCHOOL", _PRI, "primary", "7-13"),
    _attendance("SECONDARY SCHOOL", "PRIMARY SCHOOL", _SEC, "secondary", "14-18"),
    _resp_attainment("3.2.1", "female", "Women", "Women age 15-49"),
    _resp_attainment("3.2.2", "male", "Men", "Men age 15-49"),
    _literacy("3.3.1", "female", "Women", "Women age 15-49"),
    _literacy("3.3.2", "male", "Men", "Men age 15-49"),
]

SUBS = [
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


PARSERS = {"south_africa_dhs_2016_edu": parse}
SOURCE_FILE = "indicators/health/source_data/South_Africa/south_africa_dhs_2016_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 88.3,
    ("gross_attendance_ratio", "primary", _PRI): 112.3,
    ("net_attendance_ratio", "secondary", _SEC): 76.6,
    ("gross_attendance_ratio", "secondary", _SEC): 108.8,
    ("net_attendance_ratio", "primary", _PRI, "female"): 86.9,
    ("median_years_schooling", "all", "De facto female household population age 6 and over", "female"): 8.8,
    ("median_years_schooling", "all", "De facto male household population age 6 and over", "male"): 8.5,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 2.0,
    ("attainment", "all", "Men age 15-49", "male", "No education"): 1.9,
    ("median_years_schooling", "all", "Men age 15-49", "male"): 10.0,
    ("literacy_rate", "all", "Women age 15-49", "female"): 96.3,
    ("literacy_rate", "all", "Men age 15-49", "male"): 94.9,
    ("literacy_rate", "all", "Men age 15-59", "male"): 93.6,
}
