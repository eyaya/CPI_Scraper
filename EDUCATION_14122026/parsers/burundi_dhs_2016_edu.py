"""Burundi DHS 2016-17 (EDSB-III, ISTEEBU with MSPLS and ICF) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/
Burundi/burundi_dhs_2016_final_report.pdf, ISTEEBU's own file via Wayback),
read in place through `discover: shared_copy`. DHS-7 layout, French.
Fieldwork October 2016 - March 2017 -> period 2016, reference_period
"2016/17".

Tables (all background characteristics as printed, 18 provinces):
  2.11.1 / 2.11.2  attainment of the de facto female / male household population
                   age 6+ (6 levels; the male table also prints "Ne sait pas/
                   manquant", the female table does not), median years
  2.12             NAR and GAR by sex with gender parity indices, NIVEAU PRIMAIRE
                   (7-12) and NIVEAU SECONDAIRE (13-18, on the continuation page)
  3.2.1 / 3.2.2    attainment of women / men 15-49 (6 levels, median years); men's
                   50-59 / 15-59 rows kept as "Men age 15-59"
  3.3.1 / 3.3.2    literacy of women (5 categories incl. blind) / men (4) 15-49,
                   + % literate; men's 15-59 rows as above
  18.9             % of children 36-59 months attending an early childhood
                   education programme (préscolaire, classe d'éveil, jardin
                   d'enfants, garderie communautaire)

Pages are read with the health module's own clean-up (`_prep`).
NOT IN THIS ROUND: out-of-school and completion rates (not tabulated); Table
18.6 (school attendance among working children, a child-labour table).
"""
from __future__ import annotations

from indicators.health.parsers.burundi_dhs_2016 import HEADINGS, WRAPPED, _prep
from indicators.health.parsers.dhs_report import read_pdf_lines

from ._edu_frc import (PRIMARY_FR, SECONDARY_FR, TableSpec, attendance, ecol, hh_attainment,
                       literacy, men_extension, parse_pages, resp_attainment)

SURVEY = "Burundi DHS 2016"
PERIOD = "2016"
REFERENCE_PERIOD = "2016/17"

_HH = ["Aucun", "Primaire incomplet", "Primaire complet", "Secondaire incomplet",
       "Secondaire complet", "Supérieur"]
_RESP = ["Sans instruction"] + _HH[1:]
_LITW = ["Supérieur", "Peut lire une phrase entière", "Peut lire une partie de la phrase",
         "Ne peut pas lire", "Aveugle/malvoyant"]

_PRI = "De facto household population of primary school age (7-12 years)"
_SEC = "De facto household population of secondary school age (13-18 years)"
_GPI = "Ratio of female to male {r}, {lvl} school-age population ({ages} years)"
_HHF = "De facto female household population age 6 and over"
_HHM = "De facto male household population age 6 and over"
_W, _M = "Women age 15-49", "Men age 15-49"
_ECE = "Children age 36-59 months"

SPECS = [
    hh_attainment("2.11.1", "Niveau d’instruction de la population des ménages : Femme",
                  "female", _HHF, _HH, dk=False),
    hh_attainment("2.11.2", "Niveau d’instruction de la population des ménages : Homme",
                  "male", _HHM, _HH),
    attendance("2.12", "Taux de fréquentation scolaire", PRIMARY_FR, SECONDARY_FR, _PRI,
               "primary", "7-12", _GPI.replace("{lvl}", "primary").replace("{ages}", "7-12")),
    attendance("2.12", "Taux de fréquentation scolaire", SECONDARY_FR, PRIMARY_FR, _SEC,
               "secondary", "13-18", _GPI.replace("{lvl}", "secondary").replace("{ages}", "13-18")),
    resp_attainment("3.2.1", "Niveau d’instruction : Femme", "female", _W, _RESP),
    resp_attainment("3.2.2", "Niveau d’instruction : Homme", "male", _M, _RESP),
    literacy("3.3.1", "Alphabétisation : Femme", "female", _W, _LITW),
    literacy("3.3.2", "Alphabétisation : Homme", "male", _M, _LITW[:4]),
    TableSpec("18.9", "Education de la petite enfance", 2,
              [ecol(0, "early_learning_participation", "pre_primary", base=1)],
              population=_ECE, age_group="36-59 months"),
]


def parse(local_path: str):
    pages = _prep(read_pdf_lines(local_path, lang="fr"))
    return parse_pages(pages, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD,
                       headings={**HEADINGS, "âge en mois": "age"}, wrapped=WRAPPED,
                       post=[men_extension],
                       drop=[r"^1 A achevé (?:avec )?6 classes du niveau primaire",
                             r"^2 Le secondaire 1er cycle dure 4 années",
                             r"^1 C.est-à-dire les (?:femmes|hommes) qui ont fréquenté",
                             r"^de phrase$"])


PARSERS = {"burundi_dhs_2016_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Burundi/burundi_dhs_2016_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 80.7,
    ("gross_attendance_ratio", "primary", _PRI): 114.2,
    ("net_attendance_ratio", "secondary", _SEC): 30.0,
    ("gross_attendance_ratio", "secondary", _SEC): 50.2,
    ("net_attendance_ratio", "secondary", _SEC, "female"): 32.5,
    ("median_years_schooling", "all", _HHF, "female"): 1.4,
    ("median_years_schooling", "all", _HHM, "male"): 2.2,
    ("attainment", "all", _W, "female", "Sans instruction"): 36.2,
    ("median_years_schooling", "all", _M, "male"): 4.6,
    ("median_years_schooling", "all", "Men age 15-59", "male"): 4.2,
    ("literacy_rate", "all", _W, "female"): 67.9,
    ("literacy_rate", "all", _M, "male"): 79.0,
    ("literacy_rate", "all", "Men age 15-59", "male"): 76.2,
    ("early_learning_participation", "pre_primary", _ECE): 7.2,
}
