"""Kenya DHS 2003 final report (CBS, now KNBS; MoH; KEMRI; ORC Macro) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Kenya/
kenya_dhs_2003_final_report.pdf, KNBS's own file), read in place through
`discover: shared_copy`, with the health round's page reader. Fieldwork
April-September 2003 -> period 2003.

DHS-4/5 layout, every background characteristic as printed (age, residence, the
8 provinces, wealth). Kenya printed its OWN attainment categories ("Primary
incomplete", "Primary complete", "Secondary incomplete", "Secondary complete"),
kept as printed:
  2.3.1 / 2.3.2  attainment of the household population age 6+ (6 categories +
                 "Don't know/missing", Total, Number, Median)
  2.5            NAR (male, female, total) and GAR (male, female, total) for the
                 DE JURE population, primary (6-13) and secondary (14-17), and ONE
                 gender parity index column, the GAR's (footnote 3)
  3.2.1 / 3.2.2  attainment of women 15-49 / men 15-54 (the men's sample runs to 54
                 and its Total covers it) (Number BEFORE Median)
  3.3.1 / 3.3.2  literacy of women 15-49 / men 15-54 (5 categories incl. "Missing";
                 Number BEFORE % literate)

NOT IN THIS ROUND: organised learning, out-of-school, completion, learning
outcomes.
"""
from __future__ import annotations

from indicators.health.parsers import kenya_dhs_2003 as _health

from . import _edu_east
from ._survey_edu import TableSpec, ecol

SURVEY = "Kenya DHS 2003"
PERIOD = "2003"
REFERENCE_PERIOD = "2003"

_HHF = "De facto female household population age 6 and over"
_HHM = "De facto male household population age 6 and over"
_PRI = "De jure household population of primary school age (6-13 years)"
_SEC = "De jure household population of secondary school age (14-17 years)"
_W, _M = "Women age 15-49", "Men age 15-54"
_ATT = ["No education", "Primary incomplete", "Primary complete", "Secondary incomplete",
        "Secondary complete", "More than secondary"]
_LIT = ["Secondary school or higher", "Can read a whole sentence", "Can read part of a sentence",
        "Cannot read at all", "Missing"]


def _hh(table, sex, pop):
    cats = _ATT + ["Don't know/missing"]
    cols = [ecol(i, "attainment", category=c, base=8) for i, c in enumerate(cats)]
    cols.append(ecol(9, "median_years_schooling", base=8))
    s = "females" if sex == "female" else "males"
    return TableSpec(table, f"Educational attainment of household population: {s}", 10, cols,
                     population=pop, sex=sex, age_group="6+")


def _att(section, other, lvl, pop, ages):
    cols = [ecol(0, "net_attendance_ratio", lvl, sex="male"),
            ecol(1, "net_attendance_ratio", lvl, sex="female"),
            ecol(2, "net_attendance_ratio", lvl),
            ecol(3, "gross_attendance_ratio", lvl, sex="male"),
            ecol(4, "gross_attendance_ratio", lvl, sex="female"),
            ecol(5, "gross_attendance_ratio", lvl),
            ecol(6, "gender_parity_index", lvl,
                 population=f"Ratio of female to male GAR, {lvl} school-age population "
                            f"({ages} years, de jure)")]
    return TableSpec("2.5", "School attendance ratios", 7, cols, sections={section: pop},
                     skip_sections=(other,), age_group=ages)


def _resp(table, sex, pop, age):
    cols = [ecol(i, "attainment", category=c, base=7) for i, c in enumerate(_ATT)]
    cols.append(ecol(8, "median_years_schooling", base=7))
    who = "women" if sex == "female" else "men"
    return TableSpec(table, f"Educational attainment by background characteristics: {who}", 9,
                     cols, population=pop, sex=sex, age_group=age)


def _lit(table, sex, pop, age):
    n = len(_LIT)
    cols = [ecol(i, "literacy_status", category=c, base=n + 1) for i, c in enumerate(_LIT)]
    cols.append(ecol(n + 2, "literacy_rate", base=n + 1))
    who = "women" if sex == "female" else "men"
    return TableSpec(table, f"Literacy: {who}", n + 3, cols, population=pop, sex=sex, age_group=age)


SPECS = [
    _hh("2.3.1", "female", _HHF),
    _hh("2.3.2", "male", _HHM),
    _att("PRIMARY SCHOOL", "SECONDARY SCHOOL", "primary", _PRI, "6-13"),
    _att("SECONDARY SCHOOL", "PRIMARY SCHOOL", "secondary", _SEC, "14-17"),
    _resp("3.2.1", "female", _W, "15-49"),
    _resp("3.2.2", "male", _M, "15-54"),
    _lit("3.3.1", "female", _W, "15-49"),
    _lit("3.3.2", "male", _M, "15-54"),
]


def parse(local_path: str):
    pages = _edu_east.pages_from(_health, local_path)
    return _edu_east.parse_pages(pages, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD,
                                 headings=getattr(_health, "HEADINGS", None),
                                 wrapped=(getattr(_health, "WRAPPED", None) or set())
                                 | {"don't know/", "don’t know/"})


PARSERS = {"kenya_dhs_2003_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Kenya/kenya_dhs_2003_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 78.7,
    ("gross_attendance_ratio", "primary", _PRI): 109.5,
    ("net_attendance_ratio", "secondary", _SEC): 12.5,
    ("gross_attendance_ratio", "secondary", _SEC): 22.7,
    ("attainment", "all", _HHF, "female", "No education"): 22.9,
    ("median_years_schooling", "all", _HHF, "female"): 4.3,
    ("median_years_schooling", "all", _HHM, "male"): 5.0,
    ("attainment", "all", _W, "female", "No education"): 12.7,
    ("median_years_schooling", "all", _W, "female"): 7.0,
    ("attainment", "all", _M, "male", "No education"): 6.4,
    ("median_years_schooling", "all", _M, "male"): 7.2,
    ("literacy_rate", "all", _W, "female"): 78.5,
    ("literacy_rate", "all", _M, "male"): 88.1,
}
