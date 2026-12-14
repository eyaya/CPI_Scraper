"""Gabon DHS 2012 (EDSG-II, DGS -- now INSTAT Gabon -- with ICF) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Gabon/
gabon_dhs_2012_final_report.pdf, the DHS Program copy, labelled fallback in the
health descriptor), read in place through `discover: shared_copy`, with the
health module's own page reader. DHS-6 layout, French. Fieldwork January - May
2012 -> period 2012.

Tables (all background characteristics as printed):
  2.8.1 / 2.8.2   attainment of the de facto female / male household population
                  age 6+ (6 levels + "Ne sait pas/manquant"), median years
  2.9             NAR and GAR by sex with gender parity indices, NIVEAU PRIMAIRE
                  (6-11) and NIVEAU SECONDAIRE (12-18)
  3.2.1 / 3.2.2   attainment of women / men 15-49 (6 levels, median years); men's
                  50-59 / 15-59 rows kept as "Men age 15-59"
  3.3.1 / 3.3.2   literacy of women / men 15-49 (5-category distribution, + %
                  literate)

Residence is printed as Libreville/Port-Gentil, Autres villes, "Ensemble urbain",
Rural; provinces print Libreville/Port-Gentil apart from Estuaire / Ogooué
Maritime; the five survey "Régions" are kept as breakdown `zone` (as health).
NOT IN THIS ROUND: organised learning, out-of-school and completion rates.
"""
from __future__ import annotations

from indicators.health.parsers.gabon_dhs_2012 import HEADINGS, WRAPPED, read_pages

from ._edu_frc import (PRIMARY_FR, SECONDARY_FR, attendance, hh_attainment, literacy,
                       men_extension, parse_pages, resp_attainment)

SURVEY = "Gabon DHS 2012"
PERIOD = "2012"
REFERENCE_PERIOD = "2012"

_HH = ["Aucun", "Primaire incomplet", "Primaire complet", "Secondaire incomplet",
       "Secondaire complet", "Supérieur"]
_RESP = ["Sans instruction"] + _HH[1:]
_LIT = ["Secondaire ou supérieur", "Peut lire une phrase entière",
        "Peut lire une partie de la phrase", "Ne peut pas lire",
        "Pas de carte dans la langue de l'enquêté(e)/aveugle/malvoyant(e)/manquant"]

_PRI = "De facto household population of primary school age (6-11 years)"
_SEC = "De facto household population of secondary school age (12-18 years)"
_GPI = "Ratio of female to male {r}, {lvl} school-age population ({ages} years)"
_HHF = "De facto female household population age 6 and over"
_HHM = "De facto male household population age 6 and over"
_W, _M = "Women age 15-49", "Men age 15-49"
# labels the household tables wrap that the health tables never print wrapped
_WRAPPED = {"libreville/port-", "ogooué maritime", "estuaire (sans"}

SPECS = [
    hh_attainment("2.8.1", "Niveau d'instruction de la population des ménages: Femmes",
                  "female", _HHF, _HH),
    hh_attainment("2.8.2", "Niveau d'instruction de la population des ménages: Hommes",
                  "male", _HHM, _HH),
    attendance("2.9", "Taux de fréquentation scolaire", PRIMARY_FR, SECONDARY_FR, _PRI,
               "primary", "6-11", _GPI.replace("{lvl}", "primary").replace("{ages}", "6-11")),
    attendance("2.9", "Taux de fréquentation scolaire", SECONDARY_FR, PRIMARY_FR, _SEC,
               "secondary", "12-18", _GPI.replace("{lvl}", "secondary").replace("{ages}", "12-18")),
    resp_attainment("3.2.1", "Niveau d'instruction: Femmes", "female", _W, _RESP),
    resp_attainment("3.2.2", "Niveau d'instruction: Hommes", "male", _M, _RESP),
    literacy("3.3.1", "Alphabétisation: Femmes", "female", _W, _LIT),
    literacy("3.3.2", "Alphabétisation: Hommes", "male", _M, _LIT),
]


def parse(local_path: str):
    return parse_pages(read_pages(local_path), SPECS, SURVEY, PERIOD, REFERENCE_PERIOD,
                       headings=HEADINGS, wrapped=set(WRAPPED) | _WRAPPED, post=[men_extension])


PARSERS = {"gabon_dhs_2012_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Gabon/gabon_dhs_2012_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 87.1,
    ("gross_attendance_ratio", "primary", _PRI): 130.1,
    ("net_attendance_ratio", "secondary", _SEC): 54.1,
    ("gross_attendance_ratio", "secondary", _SEC): 85.1,
    ("median_years_schooling", "all", _HHF, "female"): 5.7,
    ("median_years_schooling", "all", _HHM, "male"): 6.4,
    ("attainment", "all", _W, "female", "Sans instruction"): 4.4,
    ("median_years_schooling", "all", _W, "female"): 7.8,
    ("median_years_schooling", "all", _M, "male"): 8.5,
    ("median_years_schooling", "all", "Men age 15-59", "male"): 8.5,
    ("literacy_rate", "all", _W, "female"): 88.7,
    ("literacy_rate", "all", _M, "male"): 91.3,
    ("literacy_rate", "all", "Men age 15-59", "male"): 91.2,
}
