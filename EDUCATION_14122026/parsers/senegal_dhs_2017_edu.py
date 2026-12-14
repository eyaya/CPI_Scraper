"""Senegal continuous DHS 2017 (EDS-Continue, ANSD with ICF) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Senegal/
senegal_dhs_2017_final_report.pdf, ANSD's own file), read in place through
`discover: shared_copy` with the health module's page reader (lang fr).
Fieldwork 2017 -> period 2017.

DHS-7 layout, French, every background characteristic as printed:
  2.10.1 / 2.10.2  attainment of the de facto household population age 6+
                   (female / male): 7-category distribution + median years
  2.11             NAR / GAR by sex + GPIs, NIVEAU PRIMAIRE and NIVEAU SECONDAIRE;
                   the footnote prints the template "(A-B ans)", so the ages 6-11 /
                   12-18 are those of the report's definition box (as in 2018)
  3.2.1 / 3.2.2    attainment of women (with a "Manquant" column) / men 15-49
                   (+ men 15-59 rows)
  3.3.1 / 3.3.2    literacy of women / men 15-49 (+ men 15-59); five categories,
                   the fifth "Pas de carte dans la langue de l'enquêté(e)" for both
  16.3             % of children age 3-5 who attended an educational learning
                   programme during the school year + by type of establishment
                   (national categories, kept in French)

`category` carries the English DHS category name for the standard categories;
16.3's establishment types stay as printed. "a" and "-" medians are not emitted.

NOT IN THIS ROUND: 16.4.x / 16.5 learning support and materials (no schema
topic); organised learning at age 5, out-of-school, completion, learning
outcomes (not tabulated).
"""
from __future__ import annotations

from indicators.education.parsers._frwest_edu import (
    FOOTNOTE_A, MEN_SUBS, OMITTED_A, attendance, health_pages, hh_attainment, parse_pages, pri,
    sec)
from indicators.education.parsers._senmali_edu import OMITTED_DASH, ece_types, literacy7, resp_att

SURVEY = "Senegal DHS 2017"
PERIOD = "2017"
REFERENCE_PERIOD = "2017"
_PRI, _SEC = pri("6-11"), sec("12-18")
_ECE35 = "Children age 3-5"
_TYPES = ["École maternelle", "Jardin d’enfants", "Daara, Coran, Arabe", "Case de Tout Petits", "Autre"]

_HH = "Niveau d’instruction de la population des ménages"
SPECS = [
    hh_attainment("2.10.1", "female", _HH, "De facto female household population age 6 and over"),
    hh_attainment("2.10.2", "male", _HH, "De facto male household population age 6 and over"),
    attendance("2.11", "Taux de fréquentation scolaire", "NIVEAU PRIMAIRE", "NIVEAU SECONDAIRE",
               _PRI, "primary", "6-11"),
    attendance("2.11", "Taux de fréquentation scolaire", "NIVEAU SECONDAIRE", "NIVEAU PRIMAIRE",
               _SEC, "secondary", "12-18"),
    resp_att("3.2.1", "Niveau d’instruction : Femmes", "female", "Women age 15-49", missing=True),
    resp_att("3.2.2", "Niveau d’instruction : Hommes", "male", "Men age 15-49"),
    literacy7("3.3.1", "Alphabétisation : Femmes", "female", "Women age 15-49"),
    literacy7("3.3.2", "Alphabétisation : Hommes", "male", "Men age 15-49"),
    ece_types("16.3", "Programme d’apprentissage ou d’éveil", _TYPES, _ECE35),
]
SUBS = [OMITTED_A, OMITTED_DASH, FOOTNOTE_A,
        (r"^Ensemble 15[–-]491 ", "Ensemble 15-49 "),
        (r"^Note : \(fin du tableau\)$", "")] + MEN_SUBS
HEADINGS = {"âge en mois": "age", "niveau d’instruction de la mère": "education",
            "niveau d'instruction de la mère": "education",
            "orphelin (père et/ou mère décédé)": "orphanhood"}
WRAPPED = {"niveau d’instruction de la", "orphelin (père et/ou mère"}


def parse(local_path: str):
    pages, mod = health_pages("senegal_dhs_2017", local_path)
    return parse_pages(pages, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD, subs=SUBS,
                       headings={**mod.HEADINGS, **HEADINGS}, wrapped=set(mod.WRAPPED) | WRAPPED)


PARSERS = {"senegal_dhs_2017_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Senegal/senegal_dhs_2017_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 53.8,
    ("gross_attendance_ratio", "primary", _PRI): 80.6,
    ("net_attendance_ratio", "secondary", _SEC): 25.8,
    ("gross_attendance_ratio", "secondary", _SEC): 62.7,
    ("attainment", "all", "De facto female household population age 6 and over", "female", "No education"): 49.7,
    ("attainment", "all", "De facto male household population age 6 and over", "male", "No education"): 43.9,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 46.2,
    ("median_years_schooling", "all", "Women age 15-49", "female"): 2.5,
    ("attainment", "all", "Men age 15-49", "male", "No education"): 35.6,
    ("median_years_schooling", "all", "Men age 15-59", "male"): 4.2,
    ("literacy_rate", "all", "Women age 15-49", "female"): 47.4,
    ("literacy_rate", "all", "Men age 15-49", "male"): 60.4,
    ("literacy_rate", "all", "Men age 15-59", "male"): 59.1,
    ("early_learning_participation", "pre_primary", _ECE35): 24.4,
}
