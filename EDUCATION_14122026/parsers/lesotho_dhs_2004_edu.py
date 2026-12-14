"""Lesotho DHS 2004 final report (MOHSW and BOS, with ORC Macro) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Lesotho/
lesotho_dhs_2004_final_report.pdf, BOS's own file via its Wayback `id_`
capture), read in place through `discover: shared_copy`. Fieldwork
September 2004 - January 2005 -> period 2004, reference_period "2004/05".
Districts are breakdown `region`, ecological zones `zone`.

Tables (DHS-4 layout, every background characteristic as printed):
  2.3.1 / 2.3.2  attainment of the de facto household population age 6+ (women /
                 men): 7-category distribution + median years
  2.4            % of the de jure household population 6-24 currently attending
                 school, by age (rows) and sex; only the Total-residence column
                 of each sex block is emitted -- the Urban / Rural columns would
                 need a second breakdown on rows already cut by age
  2.5            NAR / GAR by sex, PRIMARY (6-12) and SECONDARY (13-17), de jure
                 population; the single GPI column is the GAR-based index
  3.2.1 / 3.2.2  attainment of women 15-49 / men 15-59 + median years
  3.3.1 / 3.3.2  literacy of women 15-49 / men 15-59: distribution + % literate

NOT IN THIS ROUND: out-of-school, completion and learning outcomes (not
tabulated in DHS-4).
"""
from __future__ import annotations

from ._survey_edu import TableSpec, ecol, parse_dhs

SURVEY = "Lesotho DHS 2004"
PERIOD = "2004"
REFERENCE_PERIOD = "2004/05"

HEADINGS = {"district": "region", "ecological zone": "zone"}

_ATT_CATS = ["No education", "Some primary", "Completed primary", "Some secondary",
             "Completed secondary", "More than secondary"]
_LIT_CATS = ["Secondary school or higher", "Can read a whole sentence",
             "Can read part of a sentence", "Cannot read at all",
             "No card with required language", "Missing"]
_PRI = "De jure household population of primary school age (6-12 years)"
_SEC = "De jure household population of secondary school age (13-17 years)"
_GPI = "Ratio of female to male GAR, {lvl} school-age population ({ages} years)"
_ATTEND = "De jure household population age 6-24"


def _hh_attainment(table, sex, who, pop):
    cols = [ecol(i, "attainment", category=c, base=8) for i, c in enumerate(_ATT_CATS)]
    cols += [ecol(6, "attainment", category="Don't know/missing", base=8),
             ecol(9, "median_years_schooling", base=8)]
    return TableSpec(table, f"Educational attainment of household population: {who}", 10, cols,
                     population=pop, sex=sex, age_group="6+")


def _attendance(section, skip, pop, lvl, ages):
    cols = [ecol(0, "net_attendance_ratio", lvl, sex="male"),
            ecol(1, "net_attendance_ratio", lvl, sex="female"),
            ecol(2, "net_attendance_ratio", lvl),
            ecol(3, "gross_attendance_ratio", lvl, sex="male"),
            ecol(4, "gross_attendance_ratio", lvl, sex="female"),
            ecol(5, "gross_attendance_ratio", lvl),
            ecol(6, "gender_parity_index", lvl, population=_GPI.format(lvl=lvl, ages=ages))]
    return TableSpec("2.5", "School attendance ratios", 7, cols, sections={section: pop},
                     skip_sections=(skip,), age_group=ages)


def _resp_attainment(table, sex, who, pop, age):
    # 6 categories, Total, Number, Median
    cols = [ecol(i, "attainment", category=c, base=7) for i, c in enumerate(_ATT_CATS)]
    cols.append(ecol(8, "median_years_schooling", base=7))
    return TableSpec(table, f"Educational attainment by background characteristics: {who}", 9,
                     cols, population=pop, sex=sex, age_group=age)


def _literacy(table, sex, who, pop, age):
    # 6 categories, Total, Number, % literate
    cols = [ecol(i, "literacy_status", category=c, base=7) for i, c in enumerate(_LIT_CATS)]
    cols.append(ecol(8, "literacy_rate", base=7))
    return TableSpec(table, f"Literacy: {who}", 9, cols, population=pop, sex=sex, age_group=age)


SPECS = [
    _hh_attainment("2.3.1", "female", "women", "De facto female household population age 6 and over"),
    _hh_attainment("2.3.2", "male", "men", "De facto male household population age 6 and over"),
    # Male: Urban, Rural, Total | Female: ... | Total: ...
    TableSpec("2.4", "School attendance", 9,
              [ecol(2, "current_attendance", category="Attending school", sex="male"),
               ecol(5, "current_attendance", category="Attending school", sex="female"),
               ecol(8, "current_attendance", category="Attending school")],
              population=_ATTEND, default_breakdown=("age", "Age"),
              header_end=r"^Age Urban Rural Total"),
    _attendance("PRIMARY SCHOOL", "SECONDARY SCHOOL", _PRI, "primary", "6-12"),
    _attendance("SECONDARY SCHOOL", "PRIMARY SCHOOL", _SEC, "secondary", "13-17"),
    _resp_attainment("3.2.1", "female", "women", "Women age 15-49", "15-49"),
    _resp_attainment("3.2.2", "male", "men", "Men age 15-59", "15-59"),
    _literacy("3.3.1", "female", "women", "Women age 15-49", "15-49"),
    _literacy("3.3.2", "male", "men", "Men age 15-59", "15-59"),
]


# Table 2.4 (age rows only) has no footnote: the running text and Figure 2.2
# follow directly, so an end marker is inserted after its last row (22-24).
SUBS = [(r"^(22-24(?: [\d.]+){9})$", "\\1\nNote: end of Table 2.4")]


def parse(local_path: str):
    return parse_dhs(local_path, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD, headings=HEADINGS,
                     subs=SUBS)


PARSERS = {"lesotho_dhs_2004_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Lesotho/lesotho_dhs_2004_final_report.pdf"
CHECKS = {
    ("median_years_schooling", "all", "De facto female household population age 6 and over", "female"): 4.8,
    ("median_years_schooling", "all", "De facto male household population age 6 and over", "male"): 2.8,
    ("net_attendance_ratio", "primary", _PRI): 84.6,
    ("gross_attendance_ratio", "primary", _PRI): 127.9,
    ("net_attendance_ratio", "secondary", _SEC): 20.7,
    ("gross_attendance_ratio", "secondary", _SEC): 36.3,
    ("gender_parity_index", "secondary", _GPI.format(lvl="secondary", ages="13-17")): 1.32,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 2.0,
    ("attainment", "all", "Men age 15-59", "male", "No education"): 17.1,
    ("median_years_schooling", "all", "Men age 15-59", "male"): 5.0,
    ("literacy_rate", "all", "Women age 15-49", "female"): 94.9,
    ("literacy_rate", "all", "Men age 15-59", "male"): 75.2,
}
