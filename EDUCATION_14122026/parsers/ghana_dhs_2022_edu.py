"""Ghana DHS 2022 final report (GSS, with ICF) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Ghana/
ghana_dhs_2022_final_report.pdf, GSS's own file via its Wayback `id_`
capture), read in place through `discover: shared_copy`. Fieldwork 17 October
2022 - 14 January 2023 -> period 2022, reference_period "2022/23".

Tables (DHS-8 layout, all background characteristics as printed):
  2.11.1 / 2.11.2  attainment of the de facto household population age 6+ (female /
                   male): distribution over 7 categories + median years completed
  2.12             net and gross attendance ratios by sex + their gender parity
                   indices, PRIMARY SCHOOL (age 7-12) and SECONDARY SCHOOL (age 13-18)
                   sections (one spec per section)
  2.13             participation rate in organised learning (adjusted NAR, SDG 4.2.2)
                   for children age 5 at the start of the school year, + the
                   distribution by what they attend
  3.2.1 / 3.2.2    attainment of women / men 15-49: distribution + median years
  3.3.1 / 3.3.2    literacy of women / men 15-49: distribution + % literate

Typography handled in `SUBS` (no figure is changed): "a" (median omitted because
more than half completed 0 years) -> "na"; the men's tables close with "Total
15-49", then "50-59" and "Total 15-59" rows for the extended men's sample --
"Total 15-49" is the Total, and the two extension rows are read as their own
population ("Men age 15-59", via an inserted section line).

NOT IN THIS ROUND: out-of-school rates, completion rates and learning
outcomes (DHS-8 does not tabulate them); Table C.15 (attendance by single year
of age, a data-quality appendix).
"""
from __future__ import annotations

from ._survey_edu import OMITTED_A, TableSpec, ecol, parse_dhs

SURVEY = "Ghana DHS 2022"
PERIOD = "2022"
REFERENCE_PERIOD = "2022/23"

_ATT_CATS = ["No education", "Some primary", "Completed primary", "Some secondary",
             "Completed secondary", "More than secondary"]
_LIT_CATS = ["Higher than secondary schooling", "Can read a whole sentence",
             "Can read part of a sentence", "Cannot read at all",
             "No card with required language", "Blind/visually impaired"]

_PRI = "De facto household population of primary school age (7-12 years)"
_SEC = "De facto household population of secondary school age (13-18 years)"
_GPI = "Ratio of female to male {r}, {lvl} school-age population ({ages} years)"
_ECE = ("Children age 5 at the beginning of the school year "
        "(1 year younger than the official primary school entry age)")


def _hh_attainment(table, sex, title, pop):
    # No ed, Some prim, Compl prim, Some sec, Compl sec, More than sec, DK, Total, N, Median
    cols = [ecol(i, "attainment", category=c, base=8) for i, c in enumerate(_ATT_CATS)]
    cols += [ecol(6, "attainment", category="Don't know", base=8),
             ecol(9, "median_years_schooling", base=8)]
    return TableSpec(table, title, 10, cols, population=pop, sex=sex, age_group="6+")


def _attendance(section, skip, pop, lvl, ages):
    # NAR: Male, Female, Total, GPI | GAR: Male, Female, Total, GPI
    cols = []
    for off, topic, r in ((0, "net_attendance_ratio", "NAR"), (4, "gross_attendance_ratio", "GAR")):
        cols += [ecol(off, topic, lvl, sex="male"), ecol(off + 1, topic, lvl, sex="female"),
                 ecol(off + 2, topic, lvl),
                 ecol(off + 3, "gender_parity_index", lvl,
                      population=_GPI.format(r=r, lvl=lvl, ages=ages))]
    return TableSpec("2.12", "School attendance ratios", 8, cols, sections={section: pop},
                     skip_sections=(skip,), age_group=ages)


def _resp_attainment(table, sex, who, pop):
    # No ed .. More than sec (6), Total, Median, N
    cols = [ecol(i, "attainment", category=c, base=8) for i, c in enumerate(_ATT_CATS)]
    cols.append(ecol(7, "median_years_schooling", base=8))
    return TableSpec(table, f"Educational attainment: {who}", 9, cols, population=pop,
                     sex=sex, age_group="15-49",
                     sections={"EXTENDED MEN SAMPLE": "Men age 15-59"} if sex == "male" else None)


def _literacy(table, sex, who, pop):
    # Higher than sec, Whole, Part, Cannot, No card, Blind (6), Total, % literate, N
    cols = [ecol(i, "literacy_status", category=c, base=8) for i, c in enumerate(_LIT_CATS)]
    cols.append(ecol(7, "literacy_rate", base=8))
    return TableSpec(table, f"Literacy: {who}", 9, cols, population=pop, sex=sex,
                     age_group="15-49",
                     sections={"EXTENDED MEN SAMPLE": "Men age 15-59"} if sex == "male" else None)


SPECS = [
    _hh_attainment("2.11.1", "female", "Educational attainment of the female household population",
                   "De facto female household population age 6 and over"),
    _hh_attainment("2.11.2", "male", "Educational attainment of the male household population",
                   "De facto male household population age 6 and over"),
    _attendance("PRIMARY SCHOOL", "SECONDARY SCHOOL", _PRI, "primary", "7-12"),
    _attendance("SECONDARY SCHOOL", "PRIMARY SCHOOL", _SEC, "secondary", "13-18"),
    # ECE programme, Primary school, Neither, Total, Adjusted NAR, N
    TableSpec("2.13", "Participation rate in organised learning", 6,
              [ecol(0, "current_attendance", category="Early childhood education programme", base=5),
               ecol(1, "current_attendance", category="Primary school", base=5),
               ecol(2, "current_attendance",
                    category="Neither early childhood education nor primary school", base=5),
               ecol(4, "early_learning_participation", "pre_primary", base=5)],
              population=_ECE, age_group="5"),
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
    df = parse_dhs(local_path, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD, subs=SUBS)
    ext = df["population"] == "Men age 15-59"
    df.loc[ext & (df["breakdown"] == "total"), "age_group"] = "15-59"
    return df


PARSERS = {"ghana_dhs_2022_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Ghana/ghana_dhs_2022_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 81.7,
    ("gross_attendance_ratio", "primary", _PRI): 108.5,
    ("net_attendance_ratio", "secondary", _SEC): 55.6,
    ("gross_attendance_ratio", "secondary", _SEC): 73.0,
    ("net_attendance_ratio", "primary", _PRI, "female"): 81.8,
    ("early_learning_participation", "pre_primary", _ECE): 88.4,
    ("median_years_schooling", "all", "De facto female household population age 6 and over", "female"): 5.1,
    ("median_years_schooling", "all", "De facto male household population age 6 and over", "male"): 6.3,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 16.1,
    ("attainment", "all", "Men age 15-49", "male", "No education"): 10.0,
    ("literacy_rate", "all", "Women age 15-49", "female"): 60.8,
    ("literacy_rate", "all", "Men age 15-49", "male"): 73.8,
    ("literacy_rate", "all", "Men age 15-59", "male"): 71.7,
}
