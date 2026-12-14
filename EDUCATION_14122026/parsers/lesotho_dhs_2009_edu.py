"""Lesotho DHS 2009 final report (MOHSW with the support of BOS, and ICF Macro) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Lesotho/
lesotho_dhs_2009_final_report.pdf, the DHS Program's copy FR241 -- the
labelled fallback, as health; BOS a named partner), read in place through
`discover: shared_copy`. Fieldwork October 2009 - January 2010 -> period 2009,
reference_period "2009/10".

Tables (DHS-5 layout, every background characteristic as printed; the ten
districts are breakdown `region`, ecological zones `zone`):
  2.4              school attendance of de jure children age 10-14 by survivorship
                   of parents: % attending for orphans (both parents dead) and for
                   children with both parents alive and living with a parent (the
                   orphan/non-orphan ratio column is not a schema topic -> not emitted)
  2.5.1 / 2.5.2    attainment of the de facto household population age 6+ (female /
                   male): distribution over 7 categories + median years completed
  2.6              NAR / GAR by sex + GPIs, PRIMARY (6-12) and SECONDARY (13-17)
  3.2.1 / 3.2.2    attainment of women / men 15-49: distribution + median years
  3.3.1 / 3.3.2    literacy of women / men 15-49: distribution + % literate (the
                   women's table prints no "Blind/visually impaired" column)

Typography in SUBS (no figure changed): the men's tables close with "Total
15-49", "50-59", "Total men 15-59" -- the two extension rows are read as
population "Men age 15-59" (as Ghana DHS 2022); age sub-rows printed "..15-19"
keep their label without the leader dots.

NOT IN THIS ROUND: out-of-school, completion and learning outcomes (not
tabulated in DHS-5).
"""
from __future__ import annotations

from ._survey_edu import TableSpec, ecol, parse_dhs

SURVEY = "Lesotho DHS 2009"
PERIOD = "2009"
REFERENCE_PERIOD = "2009/10"

HEADINGS = {"district": "region", "ecological zone": "zone", "lesotho ecological zone": "zone"}

_ATT_CATS = ["No education", "Some primary", "Completed primary", "Some secondary",
             "Completed secondary", "More than secondary"]
_LIT_CATS = ["Secondary school or higher", "Can read a whole sentence",
             "Can read part of a sentence", "Cannot read at all",
             "No card with required language", "Blind/visually impaired"]

_PRI = "De facto household population of primary school age (6-12 years)"
_SEC = "De facto household population of secondary school age (13-17 years)"
_GPI = "Ratio of female to male {r}, {lvl} school-age population ({ages} years)"
_ORPH = "De jure children age 10-14 whose parents are both dead"
_NONORPH = ("De jure children age 10-14 with both parents alive and living with at "
            "least one parent")
_EXT = {"EXTENDED MEN SAMPLE": "Men age 15-59"}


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
    return TableSpec("2.6", "School attendance ratios", 8, cols, sections={section: pop},
                     skip_sections=(skip,), age_group=ages)


def _resp_attainment(table, sex, who, pop):
    cols = [ecol(i, "attainment", category=c, base=8) for i, c in enumerate(_ATT_CATS)]
    cols.append(ecol(7, "median_years_schooling", base=8))
    return TableSpec(table, f"Educational attainment by background characteristics: {who}", 9,
                     cols, population=pop, sex=sex, age_group="15-49",
                     sections=_EXT if sex == "male" else None)


SPECS = [
    # Both dead %, Number, Both alive %, Number, Ratio
    TableSpec("2.4", "School attendance by survivorship of parents", 5,
              [ecol(0, "current_attendance", category="Attending school", base=1,
                    population=_ORPH),
               ecol(2, "current_attendance", category="Attending school", base=3,
                    population=_NONORPH)],
              population=_ORPH, age_group="10-14"),
    _hh_attainment("2.5.1", "female", "Educational attainment of the female household population",
                   "De facto female household population age 6 and over"),
    _hh_attainment("2.5.2", "male", "Educational attainment of the male household population",
                   "De facto male household population age 6 and over"),
    _attendance("PRIMARY SCHOOL", "SECONDARY SCHOOL", _PRI, "primary", "6-12"),
    _attendance("SECONDARY SCHOOL", "PRIMARY SCHOOL", _SEC, "secondary", "13-17"),
    _resp_attainment("3.2.1", "female", "Women", "Women age 15-49"),
    _resp_attainment("3.2.2", "male", "Men", "Men age 15-49"),
    # women: Sec+, whole, part, cannot, no card (5), Total, % literate, Number
    TableSpec("3.3.1", "Literacy: Women", 8,
              [ecol(i, "literacy_status", category=c, base=7) for i, c in enumerate(_LIT_CATS[:5])]
              + [ecol(6, "literacy_rate", base=7)],
              population="Women age 15-49", sex="female", age_group="15-49"),
    TableSpec("3.3.2", "Literacy: Men", 9,
              [ecol(i, "literacy_status", category=c, base=8) for i, c in enumerate(_LIT_CATS)]
              + [ecol(7, "literacy_rate", base=8)],
              population="Men age 15-49", sex="male", age_group="15-49", sections=_EXT),
]

SUBS = [
    (r"^Total 15[–-]49 ", "Total "),
    (r"^(50[–-]59 (?:[\d.,]+ ){5})", r"EXTENDED MEN SAMPLE\nAge\n\1"),
    (r"^Total men 15[–-]59 ", "Total "),
    (r"^\.\.(?=\d)", ""),
]


def parse(local_path: str):
    df = parse_dhs(local_path, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD, subs=SUBS,
                   headings=HEADINGS)
    ext = df["population"] == "Men age 15-59"
    df.loc[ext & (df["breakdown"] == "total"), "age_group"] = "15-59"
    return df


PARSERS = {"lesotho_dhs_2009_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Lesotho/lesotho_dhs_2009_final_report.pdf"
CHECKS = {
    ("current_attendance", "all", _ORPH, "total", "Attending school"): 92.8,
    ("current_attendance", "all", _NONORPH, "total", "Attending school"): 94.5,
    ("net_attendance_ratio", "primary", _PRI): 94.3,
    ("gross_attendance_ratio", "primary", _PRI): 169.9,
    ("net_attendance_ratio", "secondary", _SEC): 34.3,
    ("gross_attendance_ratio", "secondary", _SEC): 46.7,
    ("net_attendance_ratio", "secondary", _SEC, "female"): 40.1,
    ("median_years_schooling", "all", "De facto female household population age 6 and over", "female"): 5.6,
    ("median_years_schooling", "all", "De facto male household population age 6 and over", "male"): 3.4,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 1.2,
    ("attainment", "all", "Men age 15-49", "male", "No education"): 11.2,
    ("attainment", "all", "Men age 15-59", "male", "No education"): 12.9,
    ("literacy_rate", "all", "Women age 15-49", "female"): 96.9,
    ("literacy_rate", "all", "Men age 15-49", "male"): 80.9,
    ("literacy_rate", "all", "Men age 15-59", "male"): 79.8,
}
