"""Cameroon DHS 2018 (EDSC-V, INS with MINSANTE and ICF) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/
Cameroon/cameroon_dhs_2018_final_report.pdf, INS's own file), read in place
through `discover: shared_copy`. DHS-7 layout, French. Fieldwork June 2018 -
January 2019 -> period 2018.

Tables (all background characteristics as printed):
  2.12.1 / 2.12.2  attainment of the de facto female / male household population
                   age 6+: 6 levels + "Ne sait pas/manquant", median years
  2.13             NAR and GAR by sex with gender parity indices, NIVEAU PRIMAIRE
                   (6-11) and NIVEAU SECONDAIRE (12-18)
  3.2.1 / 3.2.2    attainment of women / men 15-49 (6 levels, median years)
  3.3.1 / 3.3.2    literacy of women / men 15-49 (6-category distribution incl.
                   "no card in the respondent's language", + % literate)

Residence prints Yaoundé/Douala, Autre urbain, Ensemble urbain, Rural; the
12 "regions" include Yaoundé and Douala beside "Centre (Sans Yaoundé)" and
"Littoral (Sans Douala)" -- all kept as printed, as in health. The report
footnotes that the Sud-Ouest region reflects mainly urban areas (security).
Pages are read with the health module's own reader, which drops the men's
"50-64" and "Ensemble 15-64" extension rows (and rewrites "Ensemble 15-49" as
the national row): the 15-64 men's figures are therefore not emitted.

NOT IN THIS ROUND: organised learning, out-of-school and completion rates.
"""
from __future__ import annotations

from indicators.health.parsers.cameroon_dhs_2018 import HEADINGS, WRAPPED, read_pages

from ._edu_frc import (PRIMARY_FR, SECONDARY_FR, attendance, hh_attainment, literacy,
                       parse_pages, resp_attainment)

SURVEY = "Cameroon DHS 2018"
PERIOD = "2018"
REFERENCE_PERIOD = "2018"

_HH = ["Aucun", "Primaire incomplet", "Primaire complet", "Secondaire incomplet",
       "Secondaire complet", "Supérieur"]
_RESP = ["Aucun niveau"] + _HH[1:]
_LIT = ["Supérieur", "Peut lire une phrase entière", "Peut lire une partie de phrase",
        "Ne peut pas lire", "Pas de carte dans la langue de l'enquêté(e)",
        "Aveugle/malvoyant(e)"]

_PRI = "De facto household population of primary school age (6-11 years)"
_SEC = "De facto household population of secondary school age (12-18 years)"
_GPI = "Ratio of female to male {r}, {lvl} school-age population ({ages} years)"
_HHF = "De facto female household population age 6 and over"
_HHM = "De facto male household population age 6 and over"
_W, _M = "Women age 15-49", "Men age 15-49"

SPECS = [
    hh_attainment("2.12.1", "Niveau d’instruction de la population des ménages : Femmes",
                  "female", _HHF, _HH),
    hh_attainment("2.12.2", "Niveau d’instruction de la population des ménages : Hommes",
                  "male", _HHM, _HH),
    attendance("2.13", "Taux de fréquentation scolaire", PRIMARY_FR, SECONDARY_FR, _PRI,
               "primary", "6-11", _GPI.replace("{lvl}", "primary").replace("{ages}", "6-11")),
    attendance("2.13", "Taux de fréquentation scolaire", SECONDARY_FR, PRIMARY_FR, _SEC,
               "secondary", "12-18", _GPI.replace("{lvl}", "secondary").replace("{ages}", "12-18")),
    resp_attainment("3.2.1", "Niveau d’instruction : Femmes", "female", _W, _RESP),
    resp_attainment("3.2.2", "Niveau d’instruction : Hommes", "male", _M, _RESP),
    literacy("3.3.1", "Alphabétisation : Femmes", "female", _W, _LIT),
    literacy("3.3.2", "Alphabétisation : Hommes", "male", _M, _LIT),
]


def parse(local_path: str):
    return parse_pages(read_pages(local_path), SPECS, SURVEY, PERIOD, REFERENCE_PERIOD,
                       headings=HEADINGS, wrapped=WRAPPED,
                       drop=[r"^\d A achevé avec succès \d classes",
                             r"^1 C.est-à-dire les (femmes|hommes) qui ont fréquenté"])


PARSERS = {"cameroon_dhs_2018_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Cameroon/cameroon_dhs_2018_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 77.5,
    ("gross_attendance_ratio", "primary", _PRI): 108.8,
    ("net_attendance_ratio", "secondary", _SEC): 51.1,
    ("gross_attendance_ratio", "secondary", _SEC): 70.0,
    ("gender_parity_index", "primary",
     _GPI.format(r="NAR", lvl="primary", ages="6-11")): 0.95,
    ("median_years_schooling", "all", _HHF, "female"): 4.7,
    ("attainment", "all", _HHF, "female", "Aucun"): 22.6,
    ("attainment", "all", _W, "female", "Aucun niveau"): 20.4,
    ("median_years_schooling", "all", _M, "male"): 8.3,
    ("literacy_rate", "all", _W, "female"): 70.1,
    ("literacy_rate", "all", _M, "male"): 82.9,
}
