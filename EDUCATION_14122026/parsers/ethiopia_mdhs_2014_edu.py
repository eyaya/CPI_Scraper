"""Ethiopia Mini DHS 2014 report (CSA) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Ethiopia/
ethiopia_mdhs_2014_report.pdf, CSA's own file via a Wayback capture), read in
place through `discover: shared_copy` with the health round's page reader.
Fieldwork January-March 2014 -> period 2014.

CSA typeset this report itself: every table prints a WEIGHTED and an UNWEIGHTED
count side by side, so the column positions are written here rather than taken
from the DHS-8 helper. `base_n` carries the weighted count. Tables, every
background characteristic as printed (age, residence, the 11 regions, wealth):
  2.9.1 / 2.9.2  attainment of the female / male household population age 6+
                 (the female table prints NO "Don't know/missing" column, the male
                 table does) + median years
  2.10           NAR / GAR by sex + GPIs, primary (7-14) and secondary (15-18)
  3.2            attainment of women 15-49 + median years
  3.3            literacy of women 15-49 (incl. a "Missing" category)

NOT IN THIS ROUND: any men's table (women-only individual questionnaire),
organised learning, out-of-school, completion, learning outcomes.
"""
from __future__ import annotations

from indicators.health.parsers import ethiopia_mdhs_2014 as _health
from indicators.health.parsers.ethiopia_mdhs_2014 import HEADINGS, WRAPPED

from . import _edu_east
from ._dhs8_edu import STD_ATT, STD_LIT, attendance
from ._survey_edu import TableSpec, ecol

SURVEY = "Ethiopia Mini DHS 2014"
PERIOD = "2014"
REFERENCE_PERIOD = "2014"

_HHF = "De facto female household population age 6 and over"
_HHM = "De facto male household population age 6 and over"
_PRI = "De facto household population of primary school age (7-14 years)"
_SEC = "De facto household population of secondary school age (15-18 years)"
_W = "Women age 15-49"
_LIT = ["Secondary school or higher"] + STD_LIT[1:] + ["Missing"]


def _hh(table, sex, pop, dk):
    cats = STD_ATT + (["Don't know/missing"] if dk else [])
    n = len(cats)                      # cats, Total, Weighted N, Unweighted N, Median
    cols = [ecol(i, "attainment", category=c, base=n + 1) for i, c in enumerate(cats)]
    cols.append(ecol(n + 3, "median_years_schooling", base=n + 1))
    return TableSpec(table, f"Educational attainment of the {sex} household population", n + 4,
                     cols, population=pop, sex=sex, age_group="6+")


# women: 6 cats, Total, Median, Weighted N, Unweighted N
_RESP = TableSpec("3.2", "Educational attainment", 10,
                  [ecol(i, "attainment", category=c, base=8) for i, c in enumerate(STD_ATT)]
                  + [ecol(7, "median_years_schooling", base=8)],
                  population=_W, sex="female", age_group="15-49")
# women: 7 cats, Total, % literate, Weighted N, Unweighted N
_LITS = TableSpec("3.3", "Literacy", 11,
                  [ecol(i, "literacy_status", category=c, base=9) for i, c in enumerate(_LIT)]
                  + [ecol(8, "literacy_rate", base=9)],
                  population=_W, sex="female", age_group="15-49")

SPECS = [
    _hh("2.9.1", "female", _HHF, dk=False),
    _hh("2.9.2", "male", _HHM, dk=True),
    *attendance("2.10", "7-14", "15-18", pri_pop=_PRI, sec_pop=_SEC),
    _RESP,
    _LITS,
]


def parse(local_path: str):
    pages = _edu_east.pages_from(_health, local_path)
    return _edu_east.parse_pages(
        pages, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD, headings=HEADINGS, wrapped=WRAPPED,
        # Table 2.9.2's note prints without its "Note:" prefix
        subs=[(r"^(Total includes \d+ unweighted cases)", r"Note: \1")])


PARSERS = {"ethiopia_mdhs_2014_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Ethiopia/ethiopia_mdhs_2014_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 65.2,
    ("gross_attendance_ratio", "primary", _PRI): 86.6,
    ("net_attendance_ratio", "secondary", _SEC): 15.2,
    ("gross_attendance_ratio", "secondary", _SEC): 24.5,
    ("attainment", "all", _HHF, "female", "No education"): 47.9,
    ("attainment", "all", _HHM, "male", "No education"): 36.6,
    ("median_years_schooling", "all", _HHM, "male"): 1.1,
    ("attainment", "all", _W, "female", "No education"): 48.0,
    ("median_years_schooling", "all", _W, "female"): 0.4,
    ("literacy_rate", "all", _W, "female"): 41.3,
}
