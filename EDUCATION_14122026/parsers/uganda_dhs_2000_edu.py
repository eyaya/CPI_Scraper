"""Uganda DHS 2000-2001 final report (UBOS, with ORC Macro) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Uganda/
uganda_dhs_2000_01_final_report.pdf, UBOS's own file), read in place through
`discover: shared_copy`, with the health round's word-box page reader.
Fieldwork September 2000 - March 2001 -> period 2000, reference_period
"2000-01".

DHS-4 layout: each table carries BOTH sexes in sections, so each is read as two
specs. Every background characteristic as printed (age, residence, the 4
regions, wealth):
  2.4  attainment of the household population age 6+, MALE and FEMALE sections
       (6 categories + "Don't know/missing", Total, Number, Median years)
  3.2  attainment of women 15-49 (WOMEN) and men 15-54 (MEN), Number BEFORE
       Median
  3.3  literacy of women 15-49 and men 15-54 (6 categories incl. "No card with
       required language" and "Missing"; Number BEFORE % literate). NOTE the
       2000-01 definition, printed under the table: "Percent literate includes
       those who have attended secondary school and those who can read a whole
       sentence" -- reading PART of a sentence does not count, unlike later
       rounds. The figure is kept as printed; its population says so.

The health reader prefixes the tables' subtitle lines with "Note:"; that prefix
is removed (typography only).

NOT IN THIS ROUND: school attendance ratios (the 2000-01 report prints none),
organised learning, out-of-school, completion, learning outcomes.
"""
from __future__ import annotations

from indicators.health.parsers import uganda_dhs_2000 as _health

from . import _edu_east
from ._dhs8_edu import STD_ATT
from ._survey_edu import TableSpec, ecol

SURVEY = "Uganda DHS 2000-01"
PERIOD = "2000"
REFERENCE_PERIOD = "2000-01"

_HHF = "De facto female household population age 6 and over"
_HHM = "De facto male household population age 6 and over"
_W, _M = "Women age 15-49", "Men age 15-54"
_WL = "Women age 15-49 (literate: secondary school or can read a whole sentence)"
_ML = "Men age 15-54 (literate: secondary school or can read a whole sentence)"
_LIT = ["Secondary school or higher", "Can read a whole sentence", "Can read part of a sentence",
        "Cannot read at all", "No card with required language", "Missing"]


def _hh(section, other, sex, pop):
    cats = STD_ATT + ["Don't know/missing"]
    cols = [ecol(i, "attainment", category=c, base=8) for i, c in enumerate(cats)]
    cols.append(ecol(9, "median_years_schooling", base=8))
    return TableSpec("2.4", "Educational attainment of household population", 10, cols,
                     sections={section: pop}, skip_sections=(other,), sex=sex, age_group="6+")


def _resp(section, other, sex, pop, age):
    cols = [ecol(i, "attainment", category=c, base=7) for i, c in enumerate(STD_ATT)]
    cols.append(ecol(8, "median_years_schooling", base=7))
    return TableSpec("3.2", "Educational attainment by background characteristics", 9, cols,
                     sections={section: pop}, skip_sections=(other,), sex=sex, age_group=age)


def _lit(section, other, sex, pop, age):
    n = len(_LIT)
    cols = [ecol(i, "literacy_status", category=c, base=n + 1) for i, c in enumerate(_LIT)]
    cols.append(ecol(n + 2, "literacy_rate", base=n + 1))
    return TableSpec("3.3", "Literacy", n + 3, cols, sections={section: pop},
                     skip_sections=(other,), sex=sex, age_group=age)


SPECS = [
    _hh("MALE", "FEMALE", "male", _HHM),
    _hh("FEMALE", "MALE", "female", _HHF),
    _resp("WOMEN", "MEN", "female", _W, "15-49"),
    _resp("MEN", "WOMEN", "male", _M, "15-54"),
    _lit("WOMEN", "MEN", "female", _WL, "15-49"),
    _lit("MEN", "WOMEN", "male", _ML, "15-54"),
]

_SUBS = [(r"^Note: (Percent distribution of (?:the de facto male and female|women and men) )", r"\1"),
         # 3.2's footnotes print glued to their digit ("1Completed 7th grade ...")
         (r"^([12])(Completed \d+th grade)", r"Note: \1 \2")]


def parse(local_path: str):
    pages = _edu_east.pages_from(_health, local_path)
    return _edu_east.parse_pages(pages, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD,
                                 headings=getattr(_health, "HEADINGS", None),
                                 wrapped=(getattr(_health, "WRAPPED", None) or set())
                                 | {"don't know/", "don’t know/"}, subs=_SUBS)


PARSERS = {"uganda_dhs_2000_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Uganda/uganda_dhs_2000_01_final_report.pdf"
CHECKS = {
    ("attainment", "all", _HHM, "male", "No education"): 15.2,
    ("median_years_schooling", "all", _HHM, "male"): 3.1,
    ("attainment", "all", _HHF, "female", "No education"): 26.5,
    ("median_years_schooling", "all", _HHF, "female"): 1.9,
    ("attainment", "all", _W, "female", "No education"): 21.9,
    ("median_years_schooling", "all", _W, "female"): 3.9,
    ("attainment", "all", _M, "male", "No education"): 6.2,
    ("median_years_schooling", "all", _M, "male"): 5.5,
    ("literacy_rate", "all", _WL, "female"): 47.5,
    ("literacy_rate", "all", _ML, "male"): 64.3,
}
