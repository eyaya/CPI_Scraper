"""Rwanda DHS 2005 final report (Direction de la Statistique / INS, now NISR, with ORC Macro) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Rwanda/
rwanda_dhs_2005_final_report.pdf -- the statistics office's own file via a
Wayback capture; provenance in the health descriptor), read in place through
`discover: shared_copy`. Fieldwork February - July 2005 -> period 2005.

DHS-4/5 layout, every background characteristic as printed:
  2.3.1 / 2.3.2  attainment of the de facto female / male household population
                 age 6+: No education, Primary, Primary complete, Secondary
                 incomplete, Secondary complete, Superior (labels as printed;
                 "Primary" = some primary). NO median column in this round.
  2.4            NAR / GAR by sex for the DE JURE household population, PRIMARY
                 SCHOOL and SECONDARY SCHOOL; ONE gender parity index, of the GAR
  3.3.1 / 3.3.2  attainment of women 15-49 / men 15-59 (No education, Primary,
                 Secondary, More than secondary); no median column
  3.4.1 / 3.4.2  literacy of women 15-49 / men 15-59 (Secondary school or higher,
                 Can read a whole sentence, Can read part of a sentence, Cannot
                 read at all) + percent literate; the Total "includes those with
                 missing information" (footnote 1)

SCHOOL AGES: the attendance table's own footnote defines primary school age as
6-11 and secondary as 12-18; the report's narrative says "age 7-12". The
populations follow the table's footnote (the definition the figures carry).

NOT IN THIS ROUND: median years of schooling (not printed), organised
learning, out-of-school, completion and learning outcomes. Table 16.3
(attendance by orphanhood / OVC status) is not an education-schema topic.
"""
from __future__ import annotations

from indicators.health.parsers.rwanda_dhs_2005 import HEADINGS, WRAPPED

from indicators.education.parsers._dhs8_edu import parse_dhs8
from indicators.education.parsers._survey_edu import TableSpec, ecol

SURVEY = "Rwanda DHS 2005"
PERIOD = "2005"
REFERENCE_PERIOD = "2005"

_HHF = "De facto female household population age 6 and over"
_HHM = "De facto male household population age 6 and over"
_PRI = "De jure household population of primary school age (6-11 years)"
_SEC = "De jure household population of secondary school age (12-18 years)"
_W = "Women age 15-49"
_M = "Men age 15-59"
_HH_CATS = ["No education", "Primary", "Primary complete", "Secondary incomplete",
            "Secondary complete", "Superior"]
_R_CATS = ["No education", "Primary", "Secondary", "More than secondary"]
_LIT = ["Secondary school or higher", "Can read a whole sentence", "Can read part of a sentence",
        "Cannot read at all"]


def _hh(table, sex, pop):
    # 6 categories, Total, Number
    cols = [ecol(i, "attainment", category=c, base=7) for i, c in enumerate(_HH_CATS)]
    title = f"Educational attainment of household population: {sex}"
    return TableSpec(table, title, 8, cols, population=pop, sex=sex, age_group="6+")


def _att(section, skip, pop, lvl, ages):
    cols = [ecol(0, "net_attendance_ratio", lvl, sex="male"),
            ecol(1, "net_attendance_ratio", lvl, sex="female"),
            ecol(2, "net_attendance_ratio", lvl),
            ecol(3, "gross_attendance_ratio", lvl, sex="male"),
            ecol(4, "gross_attendance_ratio", lvl, sex="female"),
            ecol(5, "gross_attendance_ratio", lvl),
            ecol(6, "gender_parity_index", lvl,
                 population=f"Ratio of female to male GAR, {lvl} school-age population ({ages} years)")]
    return TableSpec("2.4", "School attendance ratios", 7, cols, sections={section: pop},
                     skip_sections=(skip,), age_group=ages)


def _resp(table, sex, pop, age):
    # 4 categories, Total, Number
    cols = [ecol(i, "attainment", category=c, base=5) for i, c in enumerate(_R_CATS)]
    who = "women" if sex == "female" else "men"
    return TableSpec(table, f"Educational attainment by background characteristics: {who}", 6,
                     cols, population=pop, sex=sex, age_group=age)


def _lit(table, sex, pop, age):
    # 4 categories, Total, Number, Percent literate
    cols = [ecol(i, "literacy_status", category=c, base=5) for i, c in enumerate(_LIT)]
    cols.append(ecol(6, "literacy_rate", base=5))
    who = "women" if sex == "female" else "men"
    return TableSpec(table, f"Literacy: {who}", 7, cols, population=pop, sex=sex, age_group=age)


SPECS = [
    _hh("2.3.1", "female", _HHF),
    _hh("2.3.2", "male", _HHM),
    _att("PRIMARY SCHOOL", "SECONDARY SCHOOL", _PRI, "primary", "6-11"),
    _att("SECONDARY SCHOOL", "PRIMARY SCHOOL", _SEC, "secondary", "12-18"),
    _resp("3.3.1", "female", _W, "15-49"),
    _resp("3.3.2", "male", _M, "15-59"),
    _lit("3.4.1", "female", _W, "15-49"),
    _lit("3.4.2", "male", _M, "15-59"),
]


# Table 3.3.2 runs straight into the chapter text (no footnote): end it there.
SUBS = [(r"^(The data by age show that the proportion of men and women)",
         r"Note: (end of table)\n\1")]


def parse(local_path: str):
    return parse_dhs8(local_path, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD, subs=SUBS,
                      headings=HEADINGS, wrapped=WRAPPED)


PARSERS = {"rwanda_dhs_2005_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Rwanda/rwanda_dhs_2005_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 75.2,
    ("gross_attendance_ratio", "primary", _PRI): 135.2,
    ("gender_parity_index", "primary",
     "Ratio of female to male GAR, primary school-age population (6-11 years)"): 1.03,
    ("net_attendance_ratio", "secondary", _SEC): 4.1,
    ("gross_attendance_ratio", "secondary", _SEC): 6.9,
    ("attainment", "all", _HHF, "female", "No education"): 29.1,
    ("attainment", "all", _HHM, "male", "No education"): 21.5,
    ("attainment", "all", _W, "female", "No education"): 23.4,
    ("attainment", "all", _M, "male", "No education"): 17.4,
    ("literacy_rate", "all", _W, "female"): 70.3,
    ("literacy_rate", "all", _M, "male"): 77.5,
}
