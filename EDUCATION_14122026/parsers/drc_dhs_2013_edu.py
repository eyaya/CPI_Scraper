"""DR Congo DHS 2013-14 (EDS-RDC II, MPSMRM / MSP / INS with ICF) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/DR_Congo/
drc_dhs_2013_14_final_report.pdf), read in place through `discover:
shared_copy`, with the health module's own page reader. DHS-6 layout, French.
Fieldwork November 2013 - February 2014 -> period 2013, reference_period
"2013/14".

Tables (all background characteristics as printed, 11 provinces):
  2.9.1 / 2.9.2   attainment of the de facto female / male household population
                  age 6+ (6 levels + "Ne sait pas/manquant"), median years
  2.10            NAR and GAR by sex with gender parity indices, NIVEAU PRIMAIRE
                  (6-11) and NIVEAU SECONDAIRE (12-18)
  3.2.1 / 3.2.2   attainment of women / men 15-49 (6 levels, median years); men's
                  50-59 / 15-59 rows kept as "Men age 15-59"
  3.3.1 / 3.3.2   literacy of women / men 15-49 (7-category distribution, + %
                  literate; "literate" counts secondary-or-higher schooling)

NOT IN THIS ROUND: organised learning, out-of-school and completion rates.
"""
from __future__ import annotations

from indicators.health.parsers.drc_dhs_2013 import HEADINGS, WRAPPED, read_pages

from ._edu_frc import (PRIMARY_FR, SECONDARY_FR, attendance, hh_attainment, literacy,
                       men_extension, parse_pages, resp_attainment)

SURVEY = "DR Congo DHS 2013"
PERIOD = "2013"
REFERENCE_PERIOD = "2013/14"

_HH = ["Aucun", "Primaire incomplet", "Primaire complet", "Secondaire incomplet",
       "Secondaire complet", "Supérieur"]
_RESP = ["Sans instruction"] + _HH[1:]
_LIT = ["Secondaire ou supérieur", "Peut lire une phrase entière",
        "Peut lire une partie de la phrase", "Ne peut pas lire",
        "Pas de carte dans la langue de l'enquêté(e)", "Aveugle/malvoyant(e)", "Manquant"]

_PRI = "De facto household population of primary school age (6-11 years)"
_SEC = "De facto household population of secondary school age (12-18 years)"
_GPI = "Ratio of female to male {r}, {lvl} school-age population ({ages} years)"
_HHF = "De facto female household population age 6 and over"
_HHM = "De facto male household population age 6 and over"
_W, _M = "Women age 15-49", "Men age 15-49"
# 2.10's header ends "socio-économique Homme Femme ..." (not "sociodémographique").
_HDR = r"^socio-?[ée]conomique\b"

SPECS = [
    hh_attainment("2.9.1", "Niveau d’instruction de la population des ménages : Femme",
                  "female", _HHF, _HH),
    hh_attainment("2.9.2", "Niveau d’instruction de la population des ménages : Homme",
                  "male", _HHM, _HH),
    attendance("2.10", "Taux de fréquentation scolaire", PRIMARY_FR, SECONDARY_FR, _PRI,
               "primary", "6-11", _GPI.replace("{lvl}", "primary").replace("{ages}", "6-11"),
               header_end=_HDR),
    attendance("2.10", "Taux de fréquentation scolaire", SECONDARY_FR, PRIMARY_FR, _SEC,
               "secondary", "12-18", _GPI.replace("{lvl}", "secondary").replace("{ages}", "12-18"),
               header_end=_HDR),
    resp_attainment("3.2.1", "Niveau d’instruction : Femmes", "female", _W, _RESP),
    resp_attainment("3.2.2", "Niveau d’instruction : Homme", "male", _M, _RESP),
    literacy("3.3.1", "Alphabétisation : Femme", "female", _W, _LIT),
    literacy("3.3.2", "Alphabétisation : Homme", "male", _M, _LIT),
]


def parse(local_path: str):
    return parse_pages(read_pages(local_path), SPECS, SURVEY, PERIOD, REFERENCE_PERIOD,
                       headings=HEADINGS, wrapped=WRAPPED, post=[men_extension],
                       # literacy footnote "1 C'est-à-dire les femmes/hommes qui ont ..."
                       drop=[r"^1 C\S+est-à-dire les (?:femmes|hommes)"])


PARSERS = {"drc_dhs_2013_edu": parse}
SOURCE_FILE = "indicators/health/source_data/DR_Congo/drc_dhs_2013_14_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 80.4,
    ("gross_attendance_ratio", "primary", _PRI): 118.3,
    ("net_attendance_ratio", "secondary", _SEC): 42.9,
    ("gross_attendance_ratio", "secondary", _SEC): 57.9,
    ("median_years_schooling", "all", _HHF, "female"): 3.1,
    ("median_years_schooling", "all", _HHM, "male"): 5.1,
    ("attainment", "all", _W, "female", "Sans instruction"): 15.4,
    ("median_years_schooling", "all", _W, "female"): 5.6,
    ("median_years_schooling", "all", _M, "male"): 8.3,
    ("median_years_schooling", "all", "Men age 15-59", "male"): 8.3,
    ("literacy_rate", "all", _W, "female"): 63.8,
    ("literacy_rate", "all", _M, "male"): 88.1,
    ("literacy_rate", "all", "Men age 15-59", "male"): 88.0,
}
