"""Senegal continuous DHS 2016 (EDS-Continue, ANSD with ICF) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Senegal/
senegal_dhs_2016_final_report.pdf, ANSD's own file), read in place through
`discover: shared_copy` with the health module's page reader (lang fr).
Fieldwork March-November 2016 -> period 2016.

DHS-7 layout, French; the sample represents 4 "grandes régions" (Nord, Ouest,
Centre, Sud), kept as breakdown `zone` as in the health round:
  2.10             NAR / GAR by sex + GPIs, NIVEAU PRIMAIRE (6-11) and NIVEAU
                   SECONDAIRE (12-18) -- ages as the table's footnote prints them
  3.2.1 / 3.2.2    attainment of women / men 15-49 (+ men 15-59 rows) + median years
  3.3.1 / 3.3.2    literacy of women (six categories: no card AND blind) / men
                   (five: blind) 15-49 (+ men 15-59)
  4.3              % of children age 3-5 who attended an educational learning
                   programme during the school year + by type of establishment
                   (national categories, kept in French)
The pages bound after the questionnaires (pp. 328-338) reprint the tabulation
plan's empty shells; only the results chapter is read.

NOT IN THIS ROUND: household-population attainment (not tabulated this year),
organised learning at age 5, out-of-school, completion, learning outcomes.
"""
from __future__ import annotations

from indicators.education.parsers._frwest_edu import (
    MEN_SUBS, attendance, health_pages, parse_pages, pri, sec)
from indicators.education.parsers._senmali_edu import (
    BLIND, NO_CARD, OMITTED_DASH, ece_types, literacy7, resp_att)

SURVEY = "Senegal DHS 2016"
PERIOD = "2016"
REFERENCE_PERIOD = "2016"
_PRI, _SEC = pri("6-11"), sec("12-18")
_ECE35 = "Children age 3-5"
_TYPES = ["École maternelle", "Jardin d’enfants", "Daara, Coran, Arabe", "Case de Tout Petits", "Autre"]

SPECS = [
    attendance("2.10", "Taux de fréquentation scolaire", "NIVEAU PRIMAIRE", "NIVEAU SECONDAIRE",
               _PRI, "primary", "6-11"),
    attendance("2.10", "Taux de fréquentation scolaire", "NIVEAU SECONDAIRE", "NIVEAU PRIMAIRE",
               _SEC, "secondary", "12-18"),
    resp_att("3.2.1", "Niveau d’instruction : Femmes", "female", "Women age 15-49"),
    resp_att("3.2.2", "Niveau d’instruction : Hommes", "male", "Men age 15-49"),
    literacy7("3.3.1", "Alphabétisation : Femmes", "female", "Women age 15-49", (NO_CARD, BLIND)),
    literacy7("3.3.2", "Alphabétisation : Hommes", "male", "Men age 15-49", (BLIND,)),
    ece_types("4.3", "Programme d’apprentissage ou d’éveil", _TYPES, _ECE35),
]
SUBS = [OMITTED_DASH, (r"^Note : \(fin du tableau\)$", "")] + MEN_SUBS
HEADINGS = {"orphelin (père et/ou mère décédé)": "orphanhood"}
WRAPPED = {"orphelin (père et/ou", "ensemble"}


def parse(local_path: str):
    pages, mod = health_pages("senegal_dhs_2016", local_path)
    pages = pages[:300]                    # results chapters only (see docstring)
    return parse_pages(pages, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD, subs=SUBS,
                       headings={**mod.HEADINGS, **HEADINGS}, wrapped=set(mod.WRAPPED) | WRAPPED)


PARSERS = {"senegal_dhs_2016_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Senegal/senegal_dhs_2016_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 49.8,
    ("gross_attendance_ratio", "primary", _PRI): 74.8,
    ("net_attendance_ratio", "secondary", _SEC): 26.1,
    ("gross_attendance_ratio", "secondary", _SEC): 66.9,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 48.6,
    ("median_years_schooling", "all", "Women age 15-49", "female"): 1.2,
    ("literacy_rate", "all", "Women age 15-49", "female"): 44.9,
    ("literacy_rate", "all", "Men age 15-49", "male"): 61.7,
    ("literacy_rate", "all", "Men age 15-59", "male"): 59.5,
    ("early_learning_participation", "pre_primary", _ECE35): 33.9,
}
