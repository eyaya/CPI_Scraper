"""Malawi 2018 Population and Housing Census, thematic "Disability Report"
(NSO) -> tidy disability_prevalence rows.

Implemented by the National Statistical Office (NSO) of Malawi (enumeration
September 2018): period = 2018, reference_period = "2018", survey_type
census.
Source: NSO's own file, nsomalawi.mw/images/stories/data_on_line/demography/
census_2018/Thematic_Reports/Disability Report.pdf, via its Wayback `id_`
capture of 2021-06-29 (see sources/malawi_census_2018.yaml).

DEFINITION (report chapter 2): usual residents age 5 and older who declared
any difficulty seeing, hearing, walking/climbing, speaking, intellectual,
self-care or other difficulty (albinism and epilepsy reported separately);
prevalence = persons with a disability / population age 5+. The report's
Table 3.1 rate (10.4 percent).

Read with hhs_report.parse_grid:
* 3.1  prevalence by sex (male / female / both sexes) for Malawi, urban /
       rural, the 3 regions and urban / rural within each region (those rows
       carry the region in `geography`, breakdown residence). Base = the
       printed population age 5+.

LINE FIXES: the region labels wrap downwards ("Northern 956,606 ..." then
"Region" on the next line, likewise "Southern"): read as "Northern Region" /
"Southern Region" (the Central row prints "Central Region" on one line).

NOT IN THIS REPORT AS A TABLE: prevalence by district (Figure 3.4 only) and by
five-year age group (Figure 3.3 only); the NSO's Series G Excel tables (Tier 2)
print COUNTS only (persons with each difficulty, population), so no rate is
taken from them (not derived). Albinism / epilepsy prevalence (Tables
3.6-3.8) are not disability_prevalence as defined above and are not emitted.
"""
from __future__ import annotations

from .hhs_report import GCol, GridSpec, parse_grid, read_pages, to_frame

SURVEY = "Malawi PHC 2018"
PERIOD = "2018"
REFERENCE_PERIOD = "2018"

POP = ("Persons age 5 and older (any difficulty seeing, hearing, walking/climbing, speaking, "
       "intellectual, self-care or other)")

SPECS = [
    # Population 5+ male, female, both; PWD male, female, both; prevalence male, female, both
    GridSpec("3.1", "Number of Persons with Disabilities and Prevalence", 9,
             [[GCol(6, sex="male", base=0), GCol(7, sex="female", base=1), GCol(8, base=2)]],
             topic="disability_prevalence", population=POP, age_group="5+", rows="place",
             row_slugs={"Urban": "residence", "Rural": "residence"}, total_labels=("Malawi",),
             nest_residence=True,
             expect=("Malawi", "Urban", "Rural", "Northern Region", "Central Region", "Southern Region"),
             fixes={
                 "Northern 956,606 1,014,090 1,970,696 116,001 132,547 248,548 12.1 13.1 12.6":
                     "Northern Region 956,606 1,014,090 1,970,696 116,001 132,547 248,548 12.1 13.1 12.6",
                 "Southern 3,159,131 3,447,366 6,606,497 274,473 349,838 624,311 8.7 10.1 9.4":
                     "Southern Region 3,159,131 3,447,366 6,606,497 274,473 349,838 624,311 8.7 10.1 9.4",
                 "Region": None,
             }),
]

SOURCE_FILE = ("Malawi", "malawi_census_2018_disability.pdf")
CHECKS = {("disability_prevalence", POP): 10.4}


def parse(local_path: str):
    pages = read_pages(local_path)
    recs = [r for spec in SPECS for r in parse_grid(pages, spec)]
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD, survey_type="census")


PARSERS = {"malawi_census_2018": parse}
