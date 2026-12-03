"""Malawi IHS2 2004/05 report (NSO) -> tidy health rows.

Official name: "Integrated Household Survey 2004-2005" (IHS-2), Volume I:
Household Socio-economic Characteristics. Implemented by the National
Statistical Office (NSO) of Malawi, with technical support from the World
Bank. Fieldwork 8 March 2004 - March 2005, so period = 2004, reference_period
= "2004/05", survey_type household_survey.
Source: NSO's own file, nsomalawi.mw/images/stories/data_on_line/economics/
ihs/IHS2/IHS2_Report.pdf, via its Wayback `id_` capture of 2022-06-08 (see
sources/malawi_ihs_2004.yaml; the poverty indicator retains the same file).

Read with the shared household-survey reader (parsers/hhs_report.py): the
national row is printed as "Malawi"; the three regions are printed without a
heading, each followed by its districts (cities are districts here).

Tables (Chapter 4, Health):
* 4.1  % of persons ill or injured in the 14 days preceding the survey
       (col 1 "Proportion ill/injured"; the disease columns are a distribution
       of the ill and are not emitted) -> illness_reported. Breakdowns: sex of
       household head, residence, per capita expenditure quintile, 3 regions,
       27 districts.
* 4.5  stunting / underweight / wasting (-2 SD) of children 6-59 months, by
       sex, residence, mother's education, quintile, regions, districts.
       (The -3 SD "severe" columns are not emitted.)

NOT IN THIS ROUND: care sought / consultation (Table 4.2 is chronic illness;
there is no action-taken table), skilled birth attendance (Table 4.4 prints
only the distribution by attendant - doctor, nurse, midwife ... - with no
skilled total; not derived), health insurance, disability.
Other health measures with no topic: chronic illness prevalence (4.2),
households with a death (4.3), women 12-49 who gave birth in the past 24
months (4.4), nutrition-programme participation (4.6), households with a
member / all under-fives sleeping under a bed net (4.7: not ITN ownership).
"""
from __future__ import annotations

from .hhs_report import Col, TableSpec, parse_report, to_frame

SURVEY = "Malawi IHS 2004"
PERIOD = "2004"
REFERENCE_PERIOD = "2004/05"

ILL = "Persons (illness or injury in the 2 weeks preceding the survey)"
KIDS = "Children age 6-59 months (measured)"
REGIONS = ("Northern Region", "Central Region", "Southern Region")
TOTALS = ("Malawi",)

SPECS = [
    # Proportion ill/injured, Fever/malaria, Diarrhoea, Respiratory, Headache, Other, Total
    TableSpec("4.1", "Proportion of persons reporting illness", 7,
              [Col(0, "illness_reported")], population=ILL),
    # Stunted, Severe stunted, Underweight, Severe underweight, Wasted, Severe wasted
    TableSpec("4.5", "Prevalence of Stunting, Underweight and Wasting", 6,
              [Col(0, "stunting"), Col(2, "underweight"), Col(4, "wasting")],
              population=KIDS, age_group="6-59 months"),
]

HEADINGS: dict = {}     # all headings are in hhs_report.HHS_HEADINGS

SOURCE_FILE = ("Malawi", "malawi_ihs_2004_report.pdf")
CHECKS = {
    ("illness_reported", ILL): 26.1,
    ("stunting", KIDS): 43.2,
    ("underweight", KIDS): 22.2,
    ("wasting", KIDS): 4.6,
}


def parse(local_path: str):
    recs = parse_report(local_path, SPECS, headings=HEADINGS, total_labels=TOTALS, regions=REGIONS)
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD, survey_type="household_survey")


PARSERS = {"malawi_ihs_2004": parse}
