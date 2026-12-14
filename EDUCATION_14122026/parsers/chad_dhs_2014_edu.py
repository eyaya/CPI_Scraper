"""Chad EDS-MICS 2014-15 (INSEED with MSP, ICF and UNICEF) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Chad/
chad_dhs_2014_final_report.pdf, INSEED's own file via Wayback), read in place
through `discover: shared_copy`. DHS-7 layout, French. Fieldwork October 2014
- April 2015 -> period 2014, reference_period "2014/15".

Tables (all background characteristics as printed, 23 regions):
  2.9.1 / 2.9.2   attainment of the de facto female / male household population
                  age 6+ (6 levels + "Ne sait pas/manquant"), median years
  2.10            NAR and GAR by sex with gender parity indices, NIVEAU PRIMAIRE
                  (6-11) and NIVEAU SECONDAIRE (12-18, partly on the continuation
                  page)
  3.2.1 / 3.2.2   attainment of women / men 15-49 (6 levels, median years); the
                  men's 50-59 row kept under "Men age 15-59" (the shared health
                  reader drops the "Ensemble 15-59" row, so no 15-59 total)
  3.3.1 / 3.3.2   literacy of women / men 15-49 (6-category distribution, + %
                  literate; here "literate" counts secondary-or-higher schooling)

Medians printed "a" (not computed: fewer than half attended school) or "-"
are not emitted. Pages are read with the health module's own reader.
NOT IN THIS ROUND: Table 20.9 (ECE attendance of children 36-59 months) --
printed beside running text whose lines interleave with the table rows, so it
cannot be read safely; out-of-school and completion rates (not tabulated).
"""
from __future__ import annotations

from indicators.health.parsers.chad_dhs_2014 import HEADINGS, WRAPPED, read_pages

from ._edu_frc import (PRIMARY_FR, SECONDARY_FR, attendance, hh_attainment, literacy,
                       men_extension, parse_pages, resp_attainment)
from ._survey_edu import OMITTED_A

SURVEY = "Chad DHS 2014"
PERIOD = "2014"
REFERENCE_PERIOD = "2014/15"

_HH = ["Aucun", "Primaire incomplet", "Primaire complet", "Secondaire incomplet",
       "Secondaire complet", "Supérieur"]
_RESP = ["Sans instruction"] + _HH[1:]
_LIT = ["Secondaire ou supérieur", "Peut lire une phrase entière",
        "Peut lire une partie de la phrase", "Ne peut pas lire",
        "Pas de carte dans la langue de l'enquêté(e)", "Manquant"]

_PRI = "De facto household population of primary school age (6-11 years)"
_SEC = "De facto household population of secondary school age (12-18 years)"
_GPI = "Ratio of female to male {r}, {lvl} school-age population ({ages} years)"
_HHF = "De facto female household population age 6 and over"
_HHM = "De facto male household population age 6 and over"
_W, _M = "Women age 15-49", "Men age 15-49"

SPECS = [
    hh_attainment("2.9.1", "Niveau d’instruction de la population des ménages : Femme",
                  "female", _HHF, _HH),
    hh_attainment("2.9.2", "Niveau d’instruction de la population des ménages : Homme",
                  "male", _HHM, _HH),
    attendance("2.10", "Taux de fréquentation scolaire", PRIMARY_FR, SECONDARY_FR, _PRI,
               "primary", "6-11", _GPI.replace("{lvl}", "primary").replace("{ages}", "6-11")),
    attendance("2.10", "Taux de fréquentation scolaire", SECONDARY_FR, PRIMARY_FR, _SEC,
               "secondary", "12-18", _GPI.replace("{lvl}", "secondary").replace("{ages}", "12-18")),
    resp_attainment("3.2.1", "Niveau d’instruction : Femmes", "female", _W, _RESP),
    resp_attainment("3.2.2", "Niveau d’instruction : Hommes", "male", _M, _RESP),
    literacy("3.3.1", "Alphabétisation : Femmes", "female", _W, _LIT),
    literacy("3.3.2", "Alphabétisation : Hommes", "male", _M, _LIT),
]


def parse(local_path: str):
    return parse_pages(read_pages(local_path), SPECS, SURVEY, PERIOD, REFERENCE_PERIOD,
                       headings=HEADINGS, wrapped=set(WRAPPED) | {"ennedi est , ennedi"},
                       post=[men_extension],
                       subs=[OMITTED_A,
                             # "-" printed for a median not computed -> the engine's "na"
                             (r"(?<=\s)-(?=(?:\s+[\d,()*]+)*$)", "na")])


PARSERS = {"chad_dhs_2014_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Chad/chad_dhs_2014_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 50.9,
    ("gross_attendance_ratio", "primary", _PRI): 79.1,
    ("net_attendance_ratio", "secondary", _SEC): 19.6,
    ("gross_attendance_ratio", "secondary", _SEC): 28.3,
    ("gender_parity_index", "secondary",
     _GPI.format(r="NAR", lvl="secondary", ages="12-18")): 0.59,
    ("median_years_schooling", "all", _HHF, "female"): 0.0,
    ("median_years_schooling", "all", _HHM, "male"): 0.3,
    ("attainment", "all", _W, "female", "Sans instruction"): 62.4,
    ("median_years_schooling", "all", _M, "male"): 3.9,
    ("literacy_rate", "all", _W, "female"): 22.1,
    ("literacy_rate", "all", _M, "male"): 54.0,
}
