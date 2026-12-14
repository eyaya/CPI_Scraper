"""Uganda DHS 2006 final report (UBOS, with Macro International) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Uganda/
uganda_dhs_2006_final_report.pdf, UBOS's own file via a Wayback capture), read
in place through `discover: shared_copy`, with the health round's word-box page
reader. Fieldwork May-October 2006 -> period 2006.

DHS-5 layout, every background characteristic as printed (age, residence, the
9 regions, the Northern sub-regions / IDP camps where printed, wealth):
  3.1    attainment of the household population age 6+, ONE table with a MALE
         and a FEMALE section (6 categories + "Don't know/missing", Total,
         Number, Median years)
  3.2    NAR (male, female, total) and GAR (male, female, total) for primary
         (6-12) and secondary (13-18), and ONE Gender Parity Index column -- the
         GAR's (114.6 / 120.0 = 0.95 at the national primary level)
  4.2.1 / 4.2.2  attainment of women / men 15-49 (Number BEFORE Median), and the
         men's 50-54 row and 15-54 total
  4.3.1 / 4.3.2  literacy of women / men 15-49 (Number BEFORE % literate; the men's
         table adds "Missing"), and the men's 50-54 row and 15-54 total

Typography repaired, no figure changed: the men's extension prints as
"Total 15-49", "Men 50-54", "Total men 15-54"; DHS's "a" (median omitted) is
read as not available; the health reader's "Note:" prefix on two subtitle lines
is removed.

NOT IN THIS ROUND: organised learning, out-of-school, completion, learning
outcomes.
"""
from __future__ import annotations

from indicators.health.parsers import uganda_dhs_2006 as _health

from . import _edu_east
from ._dhs8_edu import EXT, STD_ATT, STD_LIT
from ._survey_edu import TableSpec, ecol

SURVEY = "Uganda DHS 2006"
PERIOD = "2006"
REFERENCE_PERIOD = "2006"

_HHF = "De facto female household population age 6 and over"
_HHM = "De facto male household population age 6 and over"
_PRI = "De facto household population of primary school age (6-12 years)"
_SEC = "De facto household population of secondary school age (13-18 years)"
_LIT = ["Secondary school or higher"] + STD_LIT[1:]
_EXTP = "Men age 15-54"
_HH_CATS = STD_ATT + ["Don't know/missing"]


def _hh(section, other, sex, pop):
    cols = [ecol(i, "attainment", category=c, base=8) for i, c in enumerate(_HH_CATS)]
    cols.append(ecol(9, "median_years_schooling", base=8))
    return TableSpec("3.1", "Educational attainment of household population", 10, cols,
                     sections={section: pop}, skip_sections=(other,), sex=sex, age_group="6+")


def _att(section, other, lvl, pop, ages):
    cols = [ecol(0, "net_attendance_ratio", lvl, sex="male"),
            ecol(1, "net_attendance_ratio", lvl, sex="female"),
            ecol(2, "net_attendance_ratio", lvl),
            ecol(3, "gross_attendance_ratio", lvl, sex="male"),
            ecol(4, "gross_attendance_ratio", lvl, sex="female"),
            ecol(5, "gross_attendance_ratio", lvl),
            ecol(6, "gender_parity_index", lvl,
                 population=f"Ratio of female to male GAR, {lvl} school-age population ({ages} years)")]
    return TableSpec("3.2", "School attendance ratios", 7, cols, sections={section: pop},
                     skip_sections=(other,), age_group=ages)


def _resp(table, sex, pop, ext=None):
    # 6 cats, Total, Number, Median
    cols = [ecol(i, "attainment", category=c, base=7) for i, c in enumerate(STD_ATT)]
    cols.append(ecol(8, "median_years_schooling", base=7))
    who = "Women" if sex == "female" else "Men"
    return TableSpec(table, f"Educational attainment: {who}", 9, cols, population=pop, sex=sex,
                     age_group="15-49", sections={EXT: ext} if ext else None)


def _lit(table, sex, pop, cats, ext=None):
    # cats, Total, Number, % literate
    n = len(cats)
    cols = [ecol(i, "literacy_status", category=c, base=n + 1) for i, c in enumerate(cats)]
    cols.append(ecol(n + 2, "literacy_rate", base=n + 1))
    who = "Women" if sex == "female" else "Men"
    return TableSpec(table, f"Literacy: {who}", n + 3, cols, population=pop, sex=sex,
                     age_group="15-49", sections={EXT: ext} if ext else None)


SPECS = [
    _hh("MALE", "FEMALE", "male", _HHM),
    _hh("FEMALE", "MALE", "female", _HHF),
    _att("PRIMARY SCHOOL", "SECONDARY SCHOOL", "primary", _PRI, "6-12"),
    _att("SECONDARY SCHOOL", "PRIMARY SCHOOL", "secondary", _SEC, "13-18"),
    _resp("4.2.1", "female", "Women age 15-49"),
    _resp("4.2.2", "male", "Men age 15-49", ext=_EXTP),
    _lit("4.3.1", "female", "Women age 15-49", _LIT),
    _lit("4.3.2", "male", "Men age 15-49", _LIT + ["Missing"], ext=_EXTP),
]

_SUBS = [
    (r"^Note: (Percent distribution of (?:the de facto male and female|women|men) )", r"\1"),
    (r"^Total 15-49 (?=[\d.]+ )", "Total "),
    (r"^Men 50-54 (?=[\d.]+ )", f"{EXT}\nAge\n50-54 "),
    (r"^Total men 15-54 (?=[\d.]+ )", "Total "),
]


def parse(local_path: str):
    pages = _edu_east.pages_from(_health, local_path)
    return _edu_east.parse_pages(pages, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD, ext_hi="54",
                                 headings=getattr(_health, "HEADINGS", None),
                                 wrapped=getattr(_health, "WRAPPED", None), subs=_SUBS)


PARSERS = {"uganda_dhs_2006_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Uganda/uganda_dhs_2006_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 81.8,
    ("gross_attendance_ratio", "primary", _PRI): 117.3,
    ("net_attendance_ratio", "secondary", _SEC): 16.3,
    ("gross_attendance_ratio", "secondary", _SEC): 22.3,
    ("attainment", "all", _HHM, "male", "No education"): 12.3,
    ("median_years_schooling", "all", _HHM, "male"): 3.3,
    ("attainment", "all", _HHF, "female", "No education"): 23.0,
    ("median_years_schooling", "all", _HHF, "female"): 2.2,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 19.3,
    ("median_years_schooling", "all", "Women age 15-49", "female"): 4.4,
    ("attainment", "all", "Men age 15-49", "male", "No education"): 4.9,
    ("median_years_schooling", "all", _EXTP, "male"): 5.5,
    ("literacy_rate", "all", "Women age 15-49", "female"): 56.3,
    ("literacy_rate", "all", "Men age 15-49", "male"): 82.8,
    ("literacy_rate", "all", _EXTP, "male"): 82.7,
}
