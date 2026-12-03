"""Malawi IHS6 2024/25 cross-section report (NSO) -> tidy health rows.

Official name: "Sixth Integrated Household Survey (IHS6) 2024-2025, Cross
Section Report". Implemented by the National Statistical Office (NSO) of
Malawi, with World Bank support (SADC Regional Statistical Capacity Building
Project); the Dzaleka refugee-camp sample was added with UNHCR. Fieldwork July
2024 - June 2025, so period = 2024, reference_period = "2024/25", survey_type
household_survey.
Source: NSO's own file on its current CMS,
cms.nsomalawi.mw/api/download/774/IHS6_Cross_Section-Report.pdf (see
sources/malawi_ihs_2024.yaml).

Read with the shared household-survey reader (parsers/hhs_report.py). This
report leaves EMPTY CELLS BLANK (no dash), so district rows print a varying
count of numbers; every table here is read with lead=1 - only the row label
and its FIRST number, the column emitted, which is never blank. The national
row is printed as "Malawi"; every group has its heading. The "Dzaleka Camp"
row (refugee camp, analysed separately and excluded from the national
figures) is printed under District and kept as printed (breakdown district).

Tables (Chapter 4 tables, "Health"):
* 4.1   % of persons who suffered an illness or injury in the two weeks before
        the survey ("Proportion who suffered") -> illness_reported (residence,
        region, 32 districts + Dzaleka Camp, sex).
* 4.7   place of delivery for the child born in the last 24 months: column
        "Hospital" -> facility_delivery (as in IHS3-IHS5; the table title says
        "a child less than 5 years", the column heading "born in the last 24
        months"; the population follows the earlier rounds).
* 4.10  "Prevalence of any disability (individuals ages five years or older)":
        column "Any difficulty" (seeing, hearing, walking/climbing steps,
        concentrating/remembering, self-care, communicating; severity not
        stated in the report) -> disability_prevalence (residence, region,
        sex, age group, districts).

NOT IN THIS ROUND: illness_consulted (Table 4.2 prints only the distribution of
actions taken; not derived), skilled birth attendance (Table 4.8 prints
doctor/clinical officer and nurse/midwife separately; not derived),
anthropometry (Table 11.1 prints severe and moderate separately, no total;
not derived), health insurance.
Other health measures with no topic: chronic illness (4.3-4.5), who diagnosed
it (4.6), households with members / all under-fives sleeping under a bed net
(4.9), disability by domain (4.10, other columns), adequacy of health care
(9.1), nutrition / under-five clinic participation (11.2).
"""
from __future__ import annotations

from .hhs_report import Col, TableSpec, parse_report, to_frame

SURVEY = "Malawi IHS 2024"
PERIOD = "2024"
REFERENCE_PERIOD = "2024/25"

ILL = "Persons (illness or injury in the 2 weeks preceding the survey)"
BIRTHS = "Women age 12-49 with a birth in the last 24 months (child born in the last 24 months)"
DIS = ("Persons age 5 and older (any difficulty seeing, hearing, walking/climbing steps, "
       "concentrating/remembering, self-care or communicating)")
TOTALS = ("Malawi",)

SPECS = [
    TableSpec("4.1", "Proportion of Persons Reporting Illness", 1,
              [Col(0, "illness_reported")], population=ILL),
    TableSpec("4.7", "Place of delivery for a child", 1,
              [Col(0, "facility_delivery")], population=BIRTHS, sex="female", age_group="12-49"),
    TableSpec("4.10", "Prevalence of Any Disability", 1,
              [Col(0, "disability_prevalence")], population=DIS, age_group="5+"),
]
LEADS = {"4.1": 1, "4.7": 1, "4.10": 1}
SPILLS = ("4.1",)   # its last row (Female) is on the next, untitled page

SOURCE_FILE = ("Malawi", "malawi_ihs_2024_report.pdf")
CHECKS = {
    ("illness_reported", ILL): 35.3,
    ("facility_delivery", BIRTHS): 96.9,
    ("disability_prevalence", DIS): 13.7,
}


def parse(local_path: str):
    recs = parse_report(local_path, SPECS, total_labels=TOTALS, leads=LEADS, spills=SPILLS)
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD, survey_type="household_survey")


PARSERS = {"malawi_ihs_2024": parse}
