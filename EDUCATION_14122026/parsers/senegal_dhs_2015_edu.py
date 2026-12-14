"""Senegal continuous DHS 2015 (EDS-Continue, ANSD with ICF) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Senegal/
senegal_dhs_2015_final_report.pdf, ANSD's own file), read in place through
`discover: shared_copy` with the health module's page reader (lang fr).
Fieldwork 2015 -> period 2015.

DHS-7 layout, French; the sample represents 4 "grandes régions" (Nord, Ouest,
Centre, Sud), kept as breakdown `zone` as in the health round:
  2.11             NAR / GAR by sex + GPIs, NIVEAU PRIMAIRE and NIVEAU SECONDAIRE.
                   The footnote prints the template "(A-B ans)"; the ages 6-11 /
                   12-18 are those the chapter text uses ("enfants ... de 12-18 ans").
  3.2.1 / 3.2.2    attainment of women / men 15-49 (+ men 15-59 rows) + median
                   years. "Secondaire" includes the "moyen" (lower-secondary) cycle,
                   as the table notes.
  3.3.1 / 3.3.2    literacy of women / men 15-49 (+ men 15-59): six categories
                   (no card AND blind) for both
  15.3             % of children age 3-5 who attended an educational learning
                   programme + by type of establishment (kept in French). The
                   table prints NO national row (it stops after the wealth
                   quintiles); the text quotes 35 % but that is not a table cell,
                   so no national figure is emitted or checked.

`category` carries the English DHS category name; "-" medians are not emitted.

NOT IN THIS ROUND: household-population attainment (not tabulated this year),
organised learning at age 5, out-of-school, completion, learning outcomes.
"""
from __future__ import annotations

from indicators.education.parsers._frwest_edu import (
    MEN_SUBS, attendance, health_pages, parse_pages, pri, sec)
from indicators.education.parsers._senmali_edu import (
    BLIND, NO_CARD, OMITTED_DASH, ece_types, literacy7, resp_att)

SURVEY = "Senegal DHS 2015"
PERIOD = "2015"
REFERENCE_PERIOD = "2015"
_PRI, _SEC = pri("6-11"), sec("12-18")
_ECE35 = "Children age 3-5"
_TYPES = ["École maternelle", "Jardin d’enfants", "Établissement coranique", "Case de Tout Petits",
          "Autre"]

SPECS = [
    attendance("2.11", "Taux de fréquentation scolaire", "NIVEAU PRIMAIRE", "NIVEAU SECONDAIRE",
               _PRI, "primary", "6-11"),
    attendance("2.11", "Taux de fréquentation scolaire", "NIVEAU SECONDAIRE", "NIVEAU PRIMAIRE",
               _SEC, "secondary", "12-18"),
    resp_att("3.2.1", "Niveau d’instruction : Femmes", "female", "Women age 15-49"),
    resp_att("3.2.2", "Niveau d’instruction : Hommes", "male", "Men age 15-49"),
    literacy7("3.3.1", "Alphabétisation : Femmes", "female", "Women age 15-49", (NO_CARD, BLIND)),
    literacy7("3.3.2", "Alphabétisation : Hommes", "male", "Men age 15-49", (NO_CARD, BLIND)),
    ece_types("15.3", "Programme d’apprentissage ou d’éveil", _TYPES, _ECE35),
]
SUBS = [OMITTED_DASH, (r"^Note : \(fin du tableau\)$", "")] + MEN_SUBS
HEADINGS = {"orphelin (père et/ou mère décédé)": "orphanhood"}
WRAPPED = {"orphelin (père et/ou", "orphelin (père et/ou mère", "ensemble"}


def parse(local_path: str):
    pages, mod = health_pages("senegal_dhs_2015", local_path)
    return parse_pages(pages, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD, subs=SUBS,
                       headings={**mod.HEADINGS, **HEADINGS}, wrapped=set(mod.WRAPPED) | WRAPPED)


PARSERS = {"senegal_dhs_2015_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Senegal/senegal_dhs_2015_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 50.7,
    ("gross_attendance_ratio", "primary", _PRI): 73.8,
    ("net_attendance_ratio", "secondary", _SEC): 28.9,
    ("gross_attendance_ratio", "secondary", _SEC): 69.2,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 50.9,
    ("attainment", "all", "Men age 15-49", "male", "No education"): 36.9,
    ("median_years_schooling", "all", "Men age 15-49", "male"): 4.2,
    ("median_years_schooling", "all", "Men age 15-59", "male"): 4.0,
    ("literacy_rate", "all", "Women age 15-49", "female"): 42.1,
    ("literacy_rate", "all", "Men age 15-49", "male"): 58.3,
    ("literacy_rate", "all", "Men age 15-59", "male"): 56.6,
}
