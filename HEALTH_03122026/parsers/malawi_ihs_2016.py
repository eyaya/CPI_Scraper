"""Malawi IHS4 2016/17 report (NSO) -> tidy health rows.

Official name: "Fourth Integrated Household Survey (IHS4) 2016-2017,
Household Socio-economic Characteristics Report". Implemented by the National
Statistical Office (NSO) of Malawi, with technical support from the World Bank
(LSMS-ISA). Fieldwork 15 April 2016 - April 2017, so period = 2016,
reference_period = "2016/17", survey_type household_survey.
Source: NSO's own file, nsomalawi.mw/images/stories/data_on_line/economics/
ihs/IHS4/IHS4 REPORT.pdf, via its Wayback `id_` capture of 2020-06-06 (see
sources/malawi_ihs_2016.yaml; the poverty indicator retains the same report).

Read with the shared household-survey reader (parsers/hhs_report.py): the
national row is printed as "Malawi"; every group, including Region and
District, has its heading.

Tables (Chapter 4, Health):
* 4.1  % of persons who suffered an illness or injury in the 14 days preceding
       the survey -> illness_reported (by residence, region, sex, education,
       32 districts incl. Likoma and the four cities).
* 4.5  place of delivery of the child born in the last 24 months, women age
       12-49: column "Hospital" -> facility_delivery (as in IHS3).

NOT IN THIS ROUND: illness_consulted (Table 4.2 prints only the distribution of
actions taken - government facility, pharmacy, other facility ...; not
derived), skilled birth attendance (Table 4.6 prints the distribution by
attendant - nurse/midwife, doctor/clinician, ... - without a skilled total;
not derived), anthropometry (not in this report), health insurance,
disability.
Other health measures with no topic: chronic illness (4.3), who diagnosed it
(4.4), households with members / all under-fives sleeping under a bed net
(4.7), households reporting inadequate health care (9.1b), nutrition and
under-five clinic participation (9.13), deaths medically diagnosed (11.2).
"""
from __future__ import annotations

from .hhs_report import Col, TableSpec, parse_report, to_frame

SURVEY = "Malawi IHS 2016"
PERIOD = "2016"
REFERENCE_PERIOD = "2016/17"

ILL = "Persons (illness or injury in the 2 weeks preceding the survey)"
BIRTHS = "Women age 12-49 with a birth in the last 24 months (child born in the last 24 months)"
TOTALS = ("Malawi",)

SPECS = [
    # Proportion who suffered, Fever/Malaria, Sore throat, Headache, Stomach ache, Diarrhoea,
    # Respiratory infection, Other, Total
    TableSpec("4.1", "Proportion of persons reporting illness", 9,
              [Col(0, "illness_reported")], population=ILL),
    # Hospital, Home, Other, Total
    TableSpec("4.5", "Proportion by place of delivery", 4,
              [Col(0, "facility_delivery")], population=BIRTHS, sex="female", age_group="12-49"),
]

SOURCE_FILE = ("Malawi", "malawi_ihs_2016_report.pdf")
CHECKS = {
    ("illness_reported", ILL): 25.6,
    ("facility_delivery", BIRTHS): 95.3,
}


def parse(local_path: str):
    recs = parse_report(local_path, SPECS, total_labels=TOTALS)
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD, survey_type="household_survey")


PARSERS = {"malawi_ihs_2016": parse}
