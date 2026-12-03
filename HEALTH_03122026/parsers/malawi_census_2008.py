"""Malawi 2008 Population and Housing Census, thematic report "Disability and
Elderly" (NSO) -> tidy disability_prevalence rows.

Implemented by the National Statistical Office (NSO) of Malawi (census night
8 June 2008): period = 2008, reference_period = "2008", survey_type census.
Source: NSO's own file, nsomalawi.mw/images/stories/data_on_line/demography/
census_2008/Main Report/ThematicReports/Disability and Elderly.pdf, via its
Wayback `id_` capture of 2022-01-19 (see sources/malawi_census_2008.yaml).

DEFINITION (report section 2.1): all usual household members were asked
whether they have problems seeing, speaking, hearing, walking/climbing or any
other problem; anyone reporting at least one problem is a person with
disability. Prevalence = persons with disability / total population, ALL
AGES (the report's own rate; Table 2.4 also prints it for age 5+ and broad
age groups). No severity scale (not Washington Group).

Read with hhs_report.parse_grid (cross-tabulations):
* 2.1  prevalence rate by residence, 3 regions, 28 districts + 4 cities
       (both sexes; base = total population).
* 2.2  prevalence rate by sex, for the same places (male / female columns;
       the persons-with-disability counts and sex shares are not emitted).
* 2.3  prevalence rate by 5-year age group x sex ("Malawi" = national row).
* 2.4  prevalence rate for age 5+, 5-14, 15-64, 65+ x sex.
District names as printed ("Blanytre", "Mzuzu", "Nkhatabay").

NOT EMITTED: counts of persons with disability, percentage distributions of
persons with disability (by type, cause, age, education, ...).
"""
from __future__ import annotations

from .hhs_report import GCol, GridSpec, parse_grid, read_pages, to_frame

SURVEY = "Malawi PHC 2008"
PERIOD = "2008"
REFERENCE_PERIOD = "2008"

POP = "Persons (problems seeing, speaking, hearing, walking/climbing or other)"
_PLACES = dict(rows="place", row_slugs={"Urban": "residence", "Rural": "residence"},
               row_default="district", total_labels=("Total", "Malawi"), pages=3)

SPECS = [
    # Total population, % of population, Persons with disability, % of PWD, Prevalence rate
    GridSpec("2.1", "Disability prevalence rate, proportion",
             5, [[GCol(4, base=0)]], topic="disability_prevalence", population=POP,
             expect=("Total", "Urban", "Rural", "Northern Region", "Central Region", "Southern Region",
                     "Chitipa", "Neno"), **_PLACES),
    # PWD male, female, Prevalence male, female, % male, female
    GridSpec("2.2", "Disability prevalence rate, percentage", 6,
             [[GCol(2, sex="male"), GCol(3, sex="female")]], topic="disability_prevalence", population=POP,
             expect=("Total", "Northern Region", "Central Region", "Southern Region", "Neno"), **_PLACES),
    # Prevalence total, male, female, Proportion with disability total, male, female
    GridSpec("2.3", "Prevalence rate, proportion of persons", 6,
             [[GCol(0), GCol(1, sex="male"), GCol(2, sex="female")]], topic="disability_prevalence",
             population=POP, total_labels=("Malawi",), expect=("Malawi", "0-4", "95 and over")),
    # Prevalence total, male, female
    GridSpec("2.4", "Prevalence rate by age groups", 3,
             [[GCol(0), GCol(1, sex="male"), GCol(2, sex="female")]], topic="disability_prevalence",
             population=POP, expect=("5+", "65+")),
]

SOURCE_FILE = ("Malawi", "malawi_census_2008_disability.pdf")
CHECKS = {("disability_prevalence", POP): 3.8}


def parse(local_path: str):
    pages = read_pages(local_path)
    recs = [r for spec in SPECS for r in parse_grid(pages, spec)]
    # Tables 2.1-2.3 all print the national rate (3.8, and 3.8 / 3.8 by sex): keep each once
    seen, out = {}, []
    for r in recs:
        k = (r["sex"], r["breakdown"], r["breakdown_value"], r["age_group"])
        if k in seen:
            if r["breakdown"] not in ("total", "sex") or seen[k] != r["value"]:
                raise ValueError(f"duplicate census disability row {k}: {seen[k]} vs {r['value']}")
            continue
        seen[k] = r["value"]
        out.append(r)
    return to_frame(out, SURVEY, PERIOD, REFERENCE_PERIOD, survey_type="census")


PARSERS = {"malawi_census_2008": parse}
