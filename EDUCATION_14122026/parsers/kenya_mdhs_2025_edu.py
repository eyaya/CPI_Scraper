"""Kenya Mini DHS 2025-26 final report (KNBS, MoH, with ICF) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Kenya/
kenya_dhs_2025_26_final_report.pdf, KNBS's own file), read in place through
`discover: shared_copy`. Fieldwork 2025-26 -> period 2025, reference_period
"2025-26".

The Mini DHS tabulates less education than a full DHS -- no attendance
ratios, no organised learning, no men's tables. Read here, every background
characteristic as printed, each with its COUNTY version (suffix C, the 47
counties as a region breakdown; the county tables' repeated national Total is
dropped, the main table carries it):
  2.10.1 / 2.10.3  attainment of the female / male household population age 6+,
                   STANDARD DHS categories (+ Don't know in the male main table
                   only) + median years
  3.2              attainment of women 15-49 (+ Missing) + median years
  3.3              literacy of women 15-49 + % literate

NOT EMITTED: Tables 2.10.2 / 2.10.4 (the same household population under the
new CBE -- competency-based curriculum -- categories). Their median and shared
categories repeat the standard tables, and Table 2.10.4's Total row prints a
"Don't know" cell and no median, contradicting its own header and every other
row of the table; the standard-category tables carry the population.
"""
from __future__ import annotations

import dataclasses

from indicators.health.parsers.kenya_mdhs_2025 import HEADINGS, WRAPPED

from ._dhs8_edu import STD_ATT, hh_attainment, literacy, parse_dhs8
from ._survey_edu import TableSpec, ecol

SURVEY = "Kenya Mini DHS 2025"
PERIOD = "2025"
REFERENCE_PERIOD = "2025-26"

_HHF = "De facto female household population age 6 and older"
_HHM = "De facto male household population age 6 and older"
_HHT = "Educational attainment of the {s} household population (standard DHS"


def _women_att(table, title):
    # 6 cats, Missing, Total, Median, Number
    cats = STD_ATT + ["Missing"]
    cols = [ecol(i, "attainment", category=c, base=9) for i, c in enumerate(cats)]
    cols.append(ecol(8, "median_years_schooling", base=9))
    return TableSpec(table, title, 10, cols, population="Women age 15-49", sex="female",
                     age_group="15-49")


def _set(sfx, county):
    c = ": County level" if county else ""
    return [
        hh_attainment("2.10.1" + sfx, "female", _HHF, dk=False, title=_HHT.format(s="female")),
        # the male MAIN table prints a Don't know column, its county table does not
        hh_attainment("2.10.3" + sfx, "male", _HHM, dk=not county, title=_HHT.format(s="male")),
        _women_att("3.2" + sfx, "Education" + c),
        literacy("3.3" + sfx, "female", "Women age 15-49", title="Literacy" + c),
    ]


_COUNTY = dict(header_end=r"^(background\s+)?characteristic\b|^County\b(?!,)",
               default_breakdown=("region", "County"))
SPECS = _set("", False) + [dataclasses.replace(s, **_COUNTY) for s in _set("C", True)]


def parse(local_path: str):
    df = parse_dhs8(local_path, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD,
                    headings=HEADINGS, wrapped=WRAPPED)
    county_total = df["table_ref"].str.endswith("C") & (df["breakdown"] == "total")
    return df.loc[~county_total].reset_index(drop=True)


PARSERS = {"kenya_mdhs_2025_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Kenya/kenya_dhs_2025_26_final_report.pdf"
CHECKS = {
    ("median_years_schooling", "all", _HHF, "female"): 7.2,
    ("median_years_schooling", "all", _HHM, "male"): 7.4,
    ("attainment", "all", _HHF, "female", "No education"): 12.0,
    ("attainment", "all", _HHM, "male", "No education"): 8.2,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 5.5,
    ("median_years_schooling", "all", "Women age 15-49", "female"): 8.7,
    ("literacy_rate", "all", "Women age 15-49", "female"): 91.7,
}
