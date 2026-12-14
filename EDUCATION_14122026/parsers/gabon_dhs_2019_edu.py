"""Gabon DHS 2019-21 (EDSG-III, DGS with ICF) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Gabon/
gabon_dhs_2019_final_report.pdf -- the DHS Program copy FR371, the NSO's own
copy being unreachable; labelled fallback in the health descriptor), read in
place through `discover: shared_copy`. DHS-7 layout, French. Fieldwork in two
phases, Nov 2019 - Mar 2020 and Jun - Oct 2021 -> period 2019, reference
period "2019/21".

Tables (all background characteristics as printed):
  2.11.1 / 2.11.2  attainment of the de facto female / male household population
                   age 6+: 6 levels + "Ne sait pas/manquant", median years
  2.12             NAR and GAR by sex with gender parity indices, NIVEAU PRIMAIRE
                   (6-10) and NIVEAU SECONDAIRE (11-17)
  3.2.1 / 3.2.2    attainment of women / men 15-49 (8 levels incl. secondary 1er /
                   2e cycle, median years)
  3.3.1 / 3.3.2    literacy of women / men 15-49 (distribution + % literate)

Women and men were interviewed to age 64: tables 3.2.x / 3.3.x end "Ensemble
15-49" (national), "50-64" and "Ensemble 15-64", the last two kept under
"Women/Men age 15-64". Pages are read with the health module's own reader
(sidebars dropped, sideways tables turned back, wrapped labels joined).
Province rows (Libreville and Port-Gentil printed apart from Estuaire /
Ogooué-Maritime) are kept as printed, as in health.

NOT IN THIS ROUND: organised learning, out-of-school and completion rates.
"""
from __future__ import annotations

from indicators.health.parsers.gabon_dhs_2019 import HEADINGS, WRAPPED, read_pages

from ._edu_frc import (PRIMARY_FR, SECONDARY_FR, attendance, hh_attainment, literacy,
                       men_extension, parse_pages, resp_attainment)

SURVEY = "Gabon DHS 2019"
PERIOD = "2019"
REFERENCE_PERIOD = "2019/21"

_HH = ["Aucun", "Primaire incomplet", "Primaire complet", "Secondaire incomplet",
       "Secondaire complet", "Supérieur"]
_RESP = ["Aucun niveau", "Primaire incomplet", "Primaire complet",
         "Secondaire 1er cycle incomplet", "Secondaire 1er cycle complet",
         "Secondaire 2e cycle incomplet", "Secondaire 2e cycle complet", "Supérieur"]
_LIT = ["Supérieur", "Peut lire une phrase entière", "Peut lire une partie de phrase",
        "Ne peut pas lire", "Aveugle/malvoyant(e)"]

_PRI = "De facto household population of primary school age (6-10 years)"
_SEC = "De facto household population of secondary school age (11-17 years)"
_GPI = "Ratio of female to male {r}, {lvl} school-age population ({ages} years)"
_HHF = "De facto female household population age 6 and over"
_HHM = "De facto male household population age 6 and over"
_W, _M = "Women age 15-49", "Men age 15-49"

SPECS = [
    hh_attainment("2.11.1", "Niveau d’instruction de la population des ménages : Femme",
                  "female", _HHF, _HH),
    hh_attainment("2.11.2", "Niveau d’instruction de la population des ménages : Homme",
                  "male", _HHM, _HH),
    attendance("2.12", "Taux de fréquentation scolaire", PRIMARY_FR, SECONDARY_FR, _PRI,
               "primary", "6-10", _GPI.replace("{lvl}", "primary").replace("{ages}", "6-10")),
    attendance("2.12", "Taux de fréquentation scolaire", SECONDARY_FR, PRIMARY_FR, _SEC,
               "secondary", "11-17", _GPI.replace("{lvl}", "secondary").replace("{ages}", "11-17")),
    resp_attainment("3.2.1", "Niveau d’instruction : Femme", "female", _W, _RESP),
    resp_attainment("3.2.2", "Niveau d’instruction : Homme", "male", _M, _RESP),
    literacy("3.3.1", "Alphabétisation : Femme", "female", _W, _LIT),
    literacy("3.3.2", "Alphabétisation : Homme", "male", _M, _LIT),
]


def parse(local_path: str):
    return parse_pages(read_pages(local_path), SPECS, SURVEY, PERIOD, REFERENCE_PERIOD,
                       headings=HEADINGS, wrapped=WRAPPED, post=[men_extension],
                       drop=[r"^\d A achevé avec succès \d classes"])


PARSERS = {"gabon_dhs_2019_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Gabon/gabon_dhs_2019_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 87.8,
    ("gross_attendance_ratio", "primary", _PRI): 131.0,
    ("net_attendance_ratio", "secondary", _SEC): 63.6,
    ("gross_attendance_ratio", "secondary", _SEC): 104.5,
    ("net_attendance_ratio", "secondary", _SEC, "female"): 66.8,
    ("median_years_schooling", "all", _HHF, "female"): 7.2,
    ("median_years_schooling", "all", _HHM, "male"): 7.5,
    ("attainment", "all", _W, "female", "Aucun niveau"): 5.9,
    ("attainment", "all", _M, "male", "Supérieur"): 17.7,
    ("median_years_schooling", "all", "Women age 15-64", "female"): 9.0,
    ("literacy_rate", "all", _W, "female"): 90.0,
    ("literacy_rate", "all", "Women age 15-64", "female"): 88.9,
}
