"""Ethiopia DHS 2005 final report (CSA, with ORC Macro) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Ethiopia/
ethiopia_dhs_2005_final_report.pdf, ESS's own file via a Wayback capture), read
in place through `discover: shared_copy` with the health round's page reader.
Fieldwork April-August 2005 -> period 2005.

DHS-5 layout, every background characteristic as printed (age, residence, the
11 regions, wealth). The school system then was grades 1-6 primary:
  2.5.1 / 2.5.2  attainment of the female / male household population age 6+
                 (6 categories + "Don't know/missing", Total, Number) -- NO median
  2.6            NAR (male, female, total) and GAR (male, female, total) for
                 primary (7-12) and secondary (13-18), and ONE gender parity index
                 column, the GAR's (footnote 3)
  3.2.1 / 3.2.2  attainment of women 15-49 / men 15-59 (Number BEFORE Median); the
                 men's table covers the whole 15-59 sample, so its population is
                 "Men age 15-59"
  3.3.1 / 3.3.2  literacy of women 15-49 / men 15-59 (7 categories incl. "Missing";
                 Number BEFORE % literate)

NOT IN THIS ROUND: median years for the household population (not printed),
organised learning, out-of-school, completion, learning outcomes.
"""
from __future__ import annotations

from indicators.health.parsers import ethiopia_dhs_2005 as _health
from indicators.health.parsers.ethiopia_dhs_2005 import HEADINGS, WRAPPED

from . import _edu_east
from ._dhs8_edu import STD_ATT, STD_LIT
from ._survey_edu import TableSpec, ecol

SURVEY = "Ethiopia DHS 2005"
PERIOD = "2005"
REFERENCE_PERIOD = "2005"

_HHF = "De facto female household population age 6 and over"
_HHM = "De facto male household population age 6 and over"
_PRI = "De facto household population of primary school age (7-12 years)"
_SEC = "De facto household population of secondary school age (13-18 years)"
_W, _M = "Women age 15-49", "Men age 15-59"
_LIT = ["Secondary school or higher"] + STD_LIT[1:] + ["Missing"]


def _hh(table, sex, pop):
    cats = STD_ATT + ["Don't know/missing"]
    cols = [ecol(i, "attainment", category=c, base=8) for i, c in enumerate(cats)]
    return TableSpec(table, f"Educational attainment of household population: {sex}", 9, cols,
                     population=pop, sex=sex, age_group="6+")


def _att(section, other, lvl, pop, ages):
    cols = [ecol(0, "net_attendance_ratio", lvl, sex="male"),
            ecol(1, "net_attendance_ratio", lvl, sex="female"),
            ecol(2, "net_attendance_ratio", lvl),
            ecol(3, "gross_attendance_ratio", lvl, sex="male"),
            ecol(4, "gross_attendance_ratio", lvl, sex="female"),
            ecol(5, "gross_attendance_ratio", lvl),
            ecol(6, "gender_parity_index", lvl,
                 population=f"Ratio of female to male GAR, {lvl} school-age population ({ages} years)")]
    return TableSpec("2.6", "School attendance ratios", 7, cols, sections={section: pop},
                     skip_sections=(other,), age_group=ages)


def _resp(table, sex, pop, age):
    cols = [ecol(i, "attainment", category=c, base=7) for i, c in enumerate(STD_ATT)]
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
    _hh("2.5.1", "female", _HHF),
    _hh("2.5.2", "male", _HHM),
    _att("PRIMARY SCHOOL", "SECONDARY SCHOOL", "primary", _PRI, "7-12"),
    _att("SECONDARY SCHOOL", "PRIMARY SCHOOL", "secondary", _SEC, "13-18"),
    _resp("3.2.1", "female", _W, "15-49"),
    _resp("3.2.2", "male", _M, "15-59"),
    _lit("3.3.1", "female", _W, "15-49"),
    _lit("3.3.2", "male", _M, "15-59"),
]


def parse(local_path: str):
    pages = _edu_east.pages_from(_health, local_path)
    return _edu_east.parse_pages(pages, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD,
                                 headings=HEADINGS,
                                 wrapped=WRAPPED | {"don't know/", "don’t know/"})


PARSERS = {"ethiopia_dhs_2005_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Ethiopia/ethiopia_dhs_2005_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 42.3,
    ("gross_attendance_ratio", "primary", _PRI): 77.1,
    ("net_attendance_ratio", "secondary", _SEC): 15.6,
    ("gross_attendance_ratio", "secondary", _SEC): 23.5,
    ("attainment", "all", _HHF, "female", "No education"): 66.8,
    ("attainment", "all", _HHM, "male", "No education"): 52.4,
    ("attainment", "all", _W, "female", "No education"): 65.9,
    ("median_years_schooling", "all", _W, "female"): 0.0,
    ("attainment", "all", _M, "male", "No education"): 42.9,
    ("median_years_schooling", "all", _M, "male"): 1.3,
    ("literacy_rate", "all", _W, "female"): 29.2,
    ("literacy_rate", "all", _M, "male"): 58.9,
}
