"""Malawi IHS3 2010/11 report (NSO) -> tidy health rows.

Official name: "Third Integrated Household Survey (IHS3) 2010-2011, Household
Socio-economic Characteristics Report". Implemented by the National
Statistical Office (NSO) of Malawi, with technical support from the World Bank
(LSMS-ISA). Fieldwork March 2010 - March 2011, so period = 2010,
reference_period = "2010/11", survey_type household_survey.
Source: NSO's own file, nsomalawi.mw/images/stories/data_on_line/economics/
ihs/IHS3/IHS3_Report.pdf, via its Wayback `id_` capture of 2016-12-24 (see
sources/malawi_ihs_2010.yaml; the poverty indicator retains the same file).

Read with the shared household-survey reader (parsers/hhs_report.py): the
national row is printed as "Malawi"; regions are printed without a heading in
Tables 4.5 / 4.6 and are followed by the districts (also without a heading).
"Rural North / Rural Centre / Rural South" are printed under residence and
kept there (locality "other").

Tables (Chapter 4, Health):
* 4.1  % of persons who suffered an illness or injury in the 14 days preceding
       the survey -> illness_reported (by residence, sex, education,
       consumption quintile, 3 regions, 31 districts).
* 4.5  place of delivery of the child born in the last 24 months, women age
       12-49: column "Hospital" -> facility_delivery (the report's text calls
       it delivery "at the health facility": 83.5 percent).
* 4.6  "Proportion of births attended by skilled health personnel" (doctor,
       clinical officer, nurse, midwife) -> skilled_birth_attendance.
The education breakdown in 4.5 / 4.6 is the woman's (4.6) as printed.

NOT IN THIS ROUND: illness_consulted (Table 4.2 prints the distribution of
actions taken by the ill - government facility, other facility, pharmacy ...
- with no "consulted" total; not derived), anthropometry (Table 11.1 prints
severe (z<-3) and moderate (-3<=z<-2) separately; the stunting / underweight /
wasting totals appear only in the text, so nothing is emitted), health
insurance, disability.
Other health measures with no topic: chronic illness (4.3), who diagnosed it
(4.4), women 12-49 who gave birth in the last 24 months and who "regularly
went to a health clinic" when pregnant (4.5), households with members / all
under-fives sleeping under a bed net (4.7).
"""
from __future__ import annotations

from .hhs_report import Col, TableSpec, parse_report, to_frame

SURVEY = "Malawi IHS 2010"
PERIOD = "2010"
REFERENCE_PERIOD = "2010/11"

ILL = "Persons (illness or injury in the 2 weeks preceding the survey)"
BIRTHS = "Women age 12-49 with a birth in the last 24 months (child born in the last 24 months)"
REGIONS = ("Northern region", "Central region", "Southern region")
TOTALS = ("Malawi",)

SPECS = [
    # Proportion who suffered, Fever/Malaria, Diarrhoea, Respiratory, Headache, Sore throat/flu, Other, Total
    TableSpec("4.1", "Proportion of persons reporting illness", 8,
              [Col(0, "illness_reported")], population=ILL),
    # Gave birth in last 24 months, Regularly went to clinic, Hospital, Home, Other, Total
    TableSpec("4.5", "Proportion of women age 12-49", 6,
              [Col(2, "facility_delivery")], population=BIRTHS, sex="female", age_group="12-49"),
    # Doctor, Nurse, Midwife, TBA, Friend/relative, Self, Other, Skilled personnel
    TableSpec("4.6", "Proportion of type of child delivery attendant", 8,
              [Col(7, "skilled_birth_attendance")], population=BIRTHS, sex="female", age_group="12-49"),
]

HEADINGS: dict = {}     # all headings are in hhs_report.HHS_HEADINGS

SOURCE_FILE = ("Malawi", "malawi_ihs_2010_report.pdf")
CHECKS = {
    ("illness_reported", ILL): 17.8,
    ("facility_delivery", BIRTHS): 83.5,
    ("skilled_birth_attendance", BIRTHS): 83.3,
}


def parse(local_path: str):
    recs = parse_report(local_path, SPECS, headings=HEADINGS, total_labels=TOTALS, regions=REGIONS)
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD, survey_type="household_survey")


PARSERS = {"malawi_ihs_2010": parse}
