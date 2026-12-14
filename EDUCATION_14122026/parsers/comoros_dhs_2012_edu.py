"""Comoros EDS-MICS 2012 (DGSP, now INSEED, with ICF) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/
Comoros/comoros_dhs_2012_final_report.pdf -- the DHS Program copy FR278, no NSO
copy surviving; labelled fallback in the health descriptor), read in place
through `discover: shared_copy`. DHS-6 layout, French. Fieldwork 2012 ->
period 2012.

Tables (all background characteristics as printed: residence incl. Moroni /
Autres villes / Ensemble urbain, the three islands as region, wealth):
  2.9.1 / 2.9.2   attainment of the de facto female / male household population
                  age 6+ (6 levels + "Ne sait pas/manquant"), median years
  2.10            NAR and GAR by sex with gender parity indices, NIVEAU PRIMAIRE
                  (6-11) and NIVEAU SECONDAIRE (12-18)
  3.2.1 / 3.2.2   attainment of women / men 15-49 (6 levels + "Manquant", median
                  years); men's 50-59 / 15-59 rows kept as "Men age 15-59"
  3.3.1 / 3.3.2   literacy of women / men 15-49 (7-category distribution, + %
                  literate; "literate" counts secondary-or-higher schooling)

Pages are read with the health module's own reader and clean-up (vertical pages
turned upright; footnotes turned into "Note:" lines). A median printed "-" is
not emitted.
NOT IN THIS ROUND: organised learning, out-of-school and completion rates;
Table 15.5 (school attendance of working children, a child-labour table).
"""
from __future__ import annotations

from indicators.health.parsers.comoros_dhs_2012 import HEADINGS, WRAPPED, _prep, _read

from ._edu_frc import (PRIMARY_FR, SECONDARY_FR, attendance, hh_attainment, literacy,
                       men_extension, parse_pages, resp_attainment)

SURVEY = "Comoros DHS 2012"
PERIOD = "2012"
REFERENCE_PERIOD = "2012"

_HH = ["Aucun", "Primaire incomplet", "Primaire complet", "Secondaire incomplet",
       "Secondaire complet", "Supérieur"]
_RESP = ["Sans instruction"] + _HH[1:] + ["Manquant"]
_LIT = ["Secondaire ou supérieur", "Peut lire une phrase entière",
        "Peut lire une partie de la phrase", "Ne peut pas lire",
        "Pas de carte dans la langue de l'enquêté(e)", "Aveugle/malvoyant(e)", "Manquant"]

_PRI = "De facto household population of primary school age (6-11 years)"
_SEC = "De facto household population of secondary school age (12-18 years)"
_GPI = "Ratio of female to male {r}, {lvl} school-age population ({ages} years)"
_HHF = "De facto female household population age 6 and over"
_HHM = "De facto male household population age 6 and over"
_W, _M = "Women age 15-49", "Men age 15-49"

SPECS = [
    hh_attainment("2.9.1", "Niveau d’instruction de la population des ménages: Femmes",
                  "female", _HHF, _HH),
    hh_attainment("2.9.2", "Niveau d’instruction de la population des ménages: Hommes",
                  "male", _HHM, _HH, header_end=r"^graphique\b"),   # "sociodémo-" / "graphique"
    attendance("2.10", "Taux de fréquentation scolaire", PRIMARY_FR, SECONDARY_FR, _PRI,
               "primary", "6-11", _GPI.replace("{lvl}", "primary").replace("{ages}", "6-11")),
    attendance("2.10", "Taux de fréquentation scolaire", SECONDARY_FR, PRIMARY_FR, _SEC,
               "secondary", "12-18", _GPI.replace("{lvl}", "secondary").replace("{ages}", "12-18")),
    resp_attainment("3.2.1", "Niveau d'instruction: Femmes", "female", _W, _RESP),
    resp_attainment("3.2.2", "Niveau d'instruction: Hommes", "male", _M, _RESP),
    literacy("3.3.1", "Alphabétisation: Femmes", "female", _W, _LIT),
    literacy("3.3.2", "Alphabétisation: Hommes", "male", _M, _LIT),
]


def parse(local_path: str):
    return parse_pages(_prep(_read(local_path)), SPECS, SURVEY, PERIOD, REFERENCE_PERIOD,
                       headings=HEADINGS, wrapped=set(WRAPPED) | {"ensemble"},
                       post=[men_extension],
                       subs=[(r"^1 (C.est-à-dire les (?:femmes|hommes) qui ont, au moins)", r"Note : "),
                             (r"(?<=\s)-(?=(?:\s+[\d,()*]+)*$)", "na")])


PARSERS = {"comoros_dhs_2012_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Comoros/comoros_dhs_2012_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 73.1,
    ("gross_attendance_ratio", "primary", _PRI): 127.9,
    ("net_attendance_ratio", "secondary", _SEC): 56.6,
    ("gross_attendance_ratio", "secondary", _SEC): 88.2,
    ("net_attendance_ratio", "primary", _PRI, "female"): 70.8,
    ("median_years_schooling", "all", _HHF, "female"): 2.5,
    ("median_years_schooling", "all", _HHM, "male"): 3.6,
    ("attainment", "all", _W, "female", "Sans instruction"): 31.0,
    ("median_years_schooling", "all", _M, "male"): 6.9,
    ("median_years_schooling", "all", "Men age 15-59", "male"): 6.7,
    ("literacy_rate", "all", _M, "male"): 77.2,
    ("literacy_rate", "all", "Men age 15-59", "male"): 75.0,
}
