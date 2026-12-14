"""Namibia DHS 2013 final report (MoHSS and NSA, with ICF) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Namibia/
namibia_dhs_2013_final_report.pdf, the DHS Program's copy FR298 -- the
labelled fallback, as health: NSA's portal is script-rendered with no file
list), read in place through `discover: shared_copy`. Fieldwork May -
September 2013 -> period 2013.

Tables (DHS-6 layout, every background characteristic as printed; the 14
regions are breakdown `region`):
  2.11.1 / 2.11.2  attainment of the de facto household population age 6+ (female /
                   male): distribution over 7 categories + median years completed
  2.12             net and gross attendance ratios by sex + GPIs, PRIMARY SCHOOL and
                   SECONDARY SCHOOL sections
  3.2.1 / 3.2.2    attainment of women / men 15-49: distribution + median years
  3.3.1 / 3.3.2    literacy of women / men 15-49: distribution + % literate

The school ages: Table 2.12's footnote prints the template placeholders
"(A-B years)" / "(C-D years)"; the chapter text on the same spread (p. 24)
gives "primary schooling for the population age 6-12 and secondary schooling
for the population age 13-17", which is what the populations carry. The men's
tables print "Total 15-49" (no extension rows), read as the Total.

NOT IN THIS ROUND: out-of-school, completion and learning outcomes (not
tabulated in DHS-6).
"""
from __future__ import annotations

from ._survey_edu import TableSpec, ecol, parse_dhs

SURVEY = "Namibia DHS 2013"
PERIOD = "2013"
REFERENCE_PERIOD = "2013"

_ATT_CATS = ["No education", "Some primary", "Completed primary", "Some secondary",
             "Completed secondary", "More than secondary"]
_LIT_CATS = ["Secondary school or higher", "Can read a whole sentence",
             "Can read part of a sentence", "Cannot read at all",
             "No card with required language", "Blind/visually impaired"]

_PRI = "De facto household population of primary school age (6-12 years)"
_SEC = "De facto household population of secondary school age (13-17 years)"
_GPI = "Ratio of female to male {r}, {lvl} school-age population ({ages} years)"


def _hh_attainment(table, sex, title, pop):
    # No ed .. More than sec (6), DK/missing, Total, Number, Median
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
    return TableSpec("2.12", "School attendance ratios", 8, cols, sections={section: pop},
                     skip_sections=(skip,), age_group=ages)


def _resp_attainment(table, sex, who, pop):
    cols = [ecol(i, "attainment", category=c, base=8) for i, c in enumerate(_ATT_CATS)]
    cols.append(ecol(7, "median_years_schooling", base=8))
    return TableSpec(table, f"Educational attainment: {who}", 9, cols, population=pop,
                     sex=sex, age_group="15-49")


def _literacy(table, sex, who, pop):
    cols = [ecol(i, "literacy_status", category=c, base=8) for i, c in enumerate(_LIT_CATS)]
    cols.append(ecol(7, "literacy_rate", base=8))
    return TableSpec(table, f"Literacy: {who}", 9, cols, population=pop, sex=sex,
                     age_group="15-49")


SPECS = [
    _hh_attainment("2.11.1", "female", "Educational attainment of the female household population",
                   "De facto female household population age 6 and over"),
    _hh_attainment("2.11.2", "male", "Educational attainment of the male household population",
                   "De facto male household population age 6 and over"),
    _attendance("PRIMARY SCHOOL", "SECONDARY SCHOOL", _PRI, "primary", "6-12"),
    _attendance("SECONDARY SCHOOL", "PRIMARY SCHOOL", _SEC, "secondary", "13-17"),
    _resp_attainment("3.2.1", "female", "Women", "Women age 15-49"),
    _resp_attainment("3.2.2", "male", "Men", "Men age 15-49"),
    _literacy("3.3.1", "female", "Women", "Women age 15-49"),
    _literacy("3.3.2", "male", "Men", "Men age 15-49"),
]

SUBS = [(r"^Total 15[–-]49 ", "Total ")]


def parse(local_path: str):
    return parse_dhs(local_path, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD, subs=SUBS)


PARSERS = {"namibia_dhs_2013_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Namibia/namibia_dhs_2013_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 90.1,
    ("gross_attendance_ratio", "primary", _PRI): 129.6,
    ("net_attendance_ratio", "secondary", _SEC): 49.6,
    ("gross_attendance_ratio", "secondary", _SEC): 60.5,
    ("net_attendance_ratio", "secondary", _SEC, "female"): 53.4,
    ("median_years_schooling", "all", "De facto female household population age 6 and over", "female"): 6.6,
    ("median_years_schooling", "all", "De facto male household population age 6 and over", "male"): 6.0,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 4.6,
    ("attainment", "all", "Men age 15-49", "male", "No education"): 7.7,
    ("median_years_schooling", "all", "Women age 15-49", "female"): 9.1,
    ("literacy_rate", "all", "Women age 15-49", "female"): 93.4,
    ("literacy_rate", "all", "Men age 15-49", "male"): 90.5,
}
