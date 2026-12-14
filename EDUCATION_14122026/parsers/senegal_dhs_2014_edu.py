"""Senegal continuous DHS 2014 (EDS-Continue, ANSD with ICF; tables report) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Senegal/
senegal_dhs_2014_tableaux.pdf, ANSD's own file), read in place through
`discover: shared_copy` with the health module's page reader (lang fr).
Fieldwork 2014 -> period 2014.

DHS-7 layout, French; the sample represents 4 "grandes régions", kept as
breakdown `zone` as in the health round:
  2.2              NAR / GAR by sex + GPIs, NIVEAU PRIMAIRE (6-11) and NIVEAU
                   SECONDAIRE (12-16 -- as THIS table's footnote prints it; later
                   rounds print 12-18, so the populations differ and are not chained)
  2.3              % of children age 3-5 who attended an educational learning
                   programme + by type of establishment (kept in French)
  3.2.1 / 3.2.2    attainment of women / men 15-49 (+ men 15-59 rows) + median years
  3.3.1 / 3.3.2    literacy of women / men 15-49 (+ men 15-59): four categories +
                   "Autre" (no card in the language or blind/visually impaired,
                   combined as footnote 1 says)

NOT IN THIS ROUND: household-population attainment (not tabulated), organised
learning at age 5, out-of-school, completion, learning outcomes.
"""
from __future__ import annotations

from indicators.education.parsers._frwest_edu import (
    MEN_SUBS, attendance, health_pages, parse_pages, pri, sec)
from indicators.education.parsers._senmali_edu import OMITTED_DASH, ece_types, literacy7, resp_att

SURVEY = "Senegal DHS 2014"
PERIOD = "2014"
REFERENCE_PERIOD = "2014"
_PRI, _SEC = pri("6-11"), sec("12-16")
_ECE35 = "Children age 3-5"
_TYPES = ["École maternelle", "Jardin d’enfants", "Daara, Coran, Arabe", "Case de Tout Petits", "Autre"]
_OTHER = "Other (no card in required language or blind/visually impaired)"

SPECS = [
    attendance("2.2", "Taux de fréquentation scolaire", "NIVEAU PRIMAIRE", "NIVEAU SECONDAIRE",
               _PRI, "primary", "6-11"),
    attendance("2.2", "Taux de fréquentation scolaire", "NIVEAU SECONDAIRE", "NIVEAU PRIMAIRE",
               _SEC, "secondary", "12-16"),
    ece_types("2.3", "Programme d’apprentissage ou d’éveil", _TYPES, _ECE35),
    resp_att("3.2.1", "Niveau d’instruction : Femmes", "female", "Women age 15-49"),
    resp_att("3.2.2", "Niveau d’instruction : Hommes", "male", "Men age 15-49"),
    literacy7("3.3.1", "Alphabétisation : Femmes", "female", "Women age 15-49", (_OTHER,)),
    literacy7("3.3.2", "Alphabétisation : Hommes", "male", "Men age 15-49", (_OTHER,)),
]
SUBS = [OMITTED_DASH, (r"^Note : \(fin du tableau\)$", "")] + MEN_SUBS
HEADINGS = {"orphelin (père et/ou mère décédé)": "orphanhood",
            "quintiles de bien- être économique": "wealth_quintile"}
WRAPPED = {"orphelin (père et/ou"}


def parse(local_path: str):
    pages, mod = health_pages("senegal_dhs_2014", local_path)
    return parse_pages(pages, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD, subs=SUBS,
                       headings={**mod.HEADINGS, **HEADINGS}, wrapped=set(mod.WRAPPED) | WRAPPED)


PARSERS = {"senegal_dhs_2014_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Senegal/senegal_dhs_2014_tableaux.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 51.4,
    ("gross_attendance_ratio", "primary", _PRI): 75.3,
    ("net_attendance_ratio", "secondary", _SEC): 27.4,
    ("gross_attendance_ratio", "secondary", _SEC): 67.9,
    ("early_learning_participation", "pre_primary", _ECE35): 32.8,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 51.0,
    ("median_years_schooling", "all", "Women age 15-49", "female"): 0.0,
    ("attainment", "all", "Men age 15-49", "male", "No education"): 37.7,
    ("median_years_schooling", "all", "Men age 15-59", "male"): 3.7,
    ("literacy_rate", "all", "Women age 15-49", "female"): 40.8,
    ("literacy_rate", "all", "Men age 15-49", "male"): 56.5,
    ("literacy_rate", "all", "Men age 15-59", "male"): 54.7,
}
