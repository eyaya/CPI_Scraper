"""Malawi IHS5 2019/20 report (NSO) -> tidy health rows.

Official name: "Malawi Fifth Integrated Household Survey (IHS5) 2019-2020,
Household Socio-economic Characteristics Report". Implemented by the National
Statistical Office (NSO) of Malawi, with technical support from the World Bank
(LSMS-ISA). Fieldwork April 2019 - March 2020, so period = 2019,
reference_period = "2019/20", survey_type household_survey.
Source: NSO's own file, nsomalawi.mw/images/stories/data_on_line/economics/
ihs/IHS5/IHS5_Final_Report.pdf, via its Wayback `id_` capture of 2022-04-07
(see sources/malawi_ihs_2019.yaml).

Read with the shared household-survey reader (parsers/hhs_report.py). The
main tables print the national row as "Malawi" and residence / region / sex /
education; the district figures are in separate Annex tables ("Annex Table
4.1" -> table id A4.1), with no national row.

Tables:
* 4.1 / A4.1   % of persons who suffered an illness or injury in the 14 days
               preceding the survey -> illness_reported.
* 4.5 / A4.5   place of delivery of the child born in the last 24 months,
               women age 12-49: column "Hospital" -> facility_delivery.
               (4.5 breaks down by the education of the household HEAD.)
* 11.1         underweight / stunting / wasting TOTAL columns (z<-2, severe
               included), children 0-59 months. (Annex 11.1 prints only the
               severe and moderate columns by district, no total: not used.)
* 11.3 / A11.3 % of children age 9 months and older who received the measles
               vaccine -> vaccination_mcv1. The column heading is misprinted
               "(Aged 9 Years or Older"; the text says 9 months. The age rows
               print only oedema and are dropped.

LINE FIXES (printed figures checked against the report's own text):
* Table 11.3 national row prints "9.3.0"; the text (section 11.2.3) gives
  93.0 percent -> read as 93.0.

NOT IN THIS ROUND: illness_consulted (Table 4.2 prints only the distribution
of actions taken; not derived), skilled birth attendance (Table 4.6 prints
nurse/midwife and doctor/clinician separately, no skilled total; not
derived), health insurance, disability.
Other health measures with no topic: chronic illness (4.3), who diagnosed it
(4.4), households with members / all under-fives sleeping under a bed net
(4.7), adequacy of health care (9.1), nutrition / under-five clinic
participation (11.2), oedema (11.3).
"""
from __future__ import annotations

from .hhs_report import Col, TableSpec, parse_report, to_frame

SURVEY = "Malawi IHS 2019"
PERIOD = "2019"
REFERENCE_PERIOD = "2019/20"

ILL = "Persons (illness or injury in the 2 weeks preceding the survey)"
BIRTHS = "Women age 12-49 with a birth in the last 24 months (child born in the last 24 months)"
KIDS = "Children age 0-59 months (measured)"
MEASLES = "Children age 9-59 months"
TOTALS = ("Malawi",)
_DIST = dict(default_breakdown=("district", "District"))

SPECS = [
    # Proportion who suffered, Fever/Malaria, Cough/flu, Sore throat, Headache, Stomach ache,
    # Body/joint pains, Diarrhoea, Other, Total
    TableSpec("4.1", "Proportion of Persons Reporting Illness", 10,
              [Col(0, "illness_reported")], population=ILL),
    TableSpec("A4.1", "Proportion of Persons Reporting Illness", 10,
              [Col(0, "illness_reported")], population=ILL, **_DIST),
    # Hospital, Home, Other, Total
    TableSpec("4.5", "Proportion of Women by Place of Delivery", 4,
              [Col(0, "facility_delivery")], population=BIRTHS, sex="female", age_group="12-49"),
    TableSpec("A4.5", "Proportion by Place of Delivery", 4,
              [Col(0, "facility_delivery")], population=BIRTHS, sex="female", age_group="12-49",
              **_DIST),
    # Underweight severe / moderate / total, Stunted severe / moderate / total, Wasted x3
    TableSpec("11.1", "Nutritional Status of Children", 9,
              [Col(2, "underweight"), Col(5, "stunting"), Col(8, "wasting")],
              population=KIDS, age_group="0-59 months"),
    # Measles vaccine (9 months or older), Oedematic
    TableSpec("11.3", "Proportion of Children aged 0-59 Months who were Oedematic", 2,
              [Col(0, "vaccination_mcv1")], population=MEASLES, age_group="9-59 months"),
    TableSpec("A11.3", "Proportion of Children aged 0-59 Months who were Oedematic", 2,
              [Col(0, "vaccination_mcv1")], population=MEASLES, age_group="9-59 months", **_DIST),
]

FIXES = {
    "11.3": {
        "Malawi 9.3.0 2.5": "Malawi 93.0 2.5",
        # age rows print only the oedema column
        "00-11 2.3": None, "12-23 2.8": None, "24-35 2.7": None, "36-47 2.5": None,
        "40-59 2.3": None,
    },
}

SOURCE_FILE = ("Malawi", "malawi_ihs_2019_report.pdf")
CHECKS = {
    ("illness_reported", ILL): 26.9,
    ("facility_delivery", BIRTHS): 95.8,
    ("underweight", KIDS): 12.4,
    ("stunting", KIDS): 33.7,
    ("wasting", KIDS): 3.7,
    ("vaccination_mcv1", MEASLES): 93.0,
}


def parse(local_path: str):
    recs = parse_report(local_path, SPECS, total_labels=TOTALS, fixes=FIXES)
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD, survey_type="household_survey")


PARSERS = {"malawi_ihs_2019": parse}
