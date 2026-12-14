"""Ethiopia Mini DHS 2019 final report (EPHI with CSA, ICF) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Ethiopia/
ethiopia_mdhs_2019_final_report.pdf -- the DHS Program copy, the labelled
fallback, as in health), read in place through `discover: shared_copy` with the
health round's own page reader. Fieldwork March-June 2019 -> period 2019.
Counted as NSO-produced on the same basis as the health round: EPHI ran it
"in partnership with CSA".

A women-only mini survey: it prints three education tables, every background
characteristic as printed (age, residence, the 11 regions, wealth):
  2.9   attainment of the FEMALE household population age 6+ (6 categories +
        "Don't know/missing") + median years
  3.2   attainment of women 15-49 + median years
  3.3   literacy of women 15-49

NOT IN THIS ROUND: the male household table, school attendance ratios and any
men's table (not tabulated in the mini survey; the page after Table 2.9 is
blank), organised learning, out-of-school, completion, learning outcomes.
"""
from __future__ import annotations

from indicators.health.parsers import ethiopia_mdhs_2019 as _health
from indicators.health.parsers.ethiopia_mdhs_2019 import HEADINGS, WRAPPED

from . import _edu_east
from ._dhs8_edu import hh_attainment, literacy, resp_attainment

SURVEY = "Ethiopia Mini DHS 2019"
PERIOD = "2019"
REFERENCE_PERIOD = "2019"

_HHF = "De facto female household population age 6 and over"

SPECS = [
    hh_attainment("2.9", "female", _HHF),
    resp_attainment("3.2", "female", "Women age 15-49"),
    literacy("3.3", "female", "Women age 15-49"),
]


def parse(local_path: str):
    pages = _edu_east.pages_from(_health, local_path)
    df = _edu_east.parse_pages(pages, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD,
                               headings=HEADINGS,
                               wrapped=WRAPPED | {"don't know/", "don’t know/"})
    df.loc[df["category"] == "Don't know", "category"] = "Don't know/missing"
    return df


PARSERS = {"ethiopia_mdhs_2019_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Ethiopia/ethiopia_mdhs_2019_final_report.pdf"
CHECKS = {
    ("attainment", "all", _HHF, "female", "No education"): 43.1,
    ("median_years_schooling", "all", _HHF, "female"): 0.6,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 40.4,
    ("median_years_schooling", "all", "Women age 15-49", "female"): 2.5,
    ("literacy_rate", "all", "Women age 15-49", "female"): 47.6,
}
