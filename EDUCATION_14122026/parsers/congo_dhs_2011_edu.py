"""Congo DHS 2011-12 (EDSC-II, CNSEE -- now INS -- with MSP and ICF) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Congo/
congo_dhs_2011_12_final_report.pdf, CNSEE's own file via Wayback), read in
place through `discover: shared_copy`. DHS-6 layout, French. Fieldwork
September 2011 - February 2012 -> period 2011, reference_period "2011/12".
The file's damaged pages (158-171, health chapters) do not touch the
education tables.

Tables (all background characteristics as printed, 12 départements):
  2.9.1 / 2.9.2   attainment of the de facto female / male household population
                  age 6+ (6 levels + "Ne sait pas/manquant"), median years
  2.10            NAR and GAR by sex with gender parity indices, NIVEAU PRIMAIRE
                  (6-11) and NIVEAU SECONDAIRE (12-18)
  3.2.1 / 3.2.2   attainment of women / men 15-49 (6 levels, median years); men's
                  50-59 / 15-59 rows kept as "Men age 15-59"
  3.3.1 / 3.3.2   literacy of women / men 15-49 (6-category distribution, + %
                  literate; "literate" counts secondary-or-higher schooling)

Pages are read with the health module's own reader.
NOT IN THIS ROUND: organised learning, out-of-school and completion rates.
"""
from __future__ import annotations

from indicators.health.parsers.congo_dhs_2011 import HEADINGS, WRAPPED, read_pages

from ._edu_frc import (PRIMARY_FR, SECONDARY_FR, attendance, hh_attainment, literacy,
                       men_extension, parse_pages, resp_attainment)

SURVEY = "Congo DHS 2011"
PERIOD = "2011"
REFERENCE_PERIOD = "2011/12"

_HH = ["Aucun", "Primaire incomplet", "Primaire complet", "Secondaire incomplet",
       "Secondaire complet", "Supérieur"]
_RESP = ["Sans instruction"] + _HH[1:]
_LIT = ["Secondaire ou supérieur", "Peut lire une phrase entière",
        "Peut lire une partie de la phrase", "Ne peut pas lire", "Aveugle/malvoyant(e)",
        "Pas de carte dans la langue de l'enquêté(e)/manquant"]

_PRI = "De facto household population of primary school age (6-11 years)"
_SEC = "De facto household population of secondary school age (12-18 years)"
_GPI = "Ratio of female to male {r}, {lvl} school-age population ({ages} years)"
_HHF = "De facto female household population age 6 and over"
_HHM = "De facto male household population age 6 and over"
_W, _M = "Women age 15-49", "Men age 15-49"

SPECS = [
    hh_attainment("2.9.1", "Niveau d'instruction de la population des ménages: Femme",
                  "female", _HHF, _HH),
    hh_attainment("2.9.2", "Niveau d'instruction de la population des ménages: Homme",
                  "male", _HHM, _HH),
    attendance("2.10", "Taux de fréquentation scolaire", PRIMARY_FR, SECONDARY_FR, _PRI,
               "primary", "6-11", _GPI.replace("{lvl}", "primary").replace("{ages}", "6-11")),
    attendance("2.10", "Taux de fréquentation scolaire", SECONDARY_FR, PRIMARY_FR, _SEC,
               "secondary", "12-18", _GPI.replace("{lvl}", "secondary").replace("{ages}", "12-18")),
    resp_attainment("3.2.1", "Niveau d'instruction: Femme", "female", _W, _RESP),
    resp_attainment("3.2.2", "Niveau d'instruction: Homme", "male", _M, _RESP),
    literacy("3.3.1", "Alphabétisation: Femme", "female", _W, _LIT),
    literacy("3.3.2", "Alphabétisation: Homme", "male", _M, _LIT),
]


def parse(local_path: str):
    return parse_pages(read_pages(local_path), SPECS, SURVEY, PERIOD, REFERENCE_PERIOD,
                       headings=HEADINGS, wrapped=WRAPPED, post=[men_extension])


PARSERS = {"congo_dhs_2011_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Congo/congo_dhs_2011_12_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 91.7,
    ("gross_attendance_ratio", "primary", _PRI): 122.9,
    ("net_attendance_ratio", "secondary", _SEC): 56.5,
    ("gross_attendance_ratio", "secondary", _SEC): 78.1,
    ("median_years_schooling", "all", _HHF, "female"): 5.5,
    ("median_years_schooling", "all", _HHM, "male"): 6.5,
    ("attainment", "all", _W, "female", "Sans instruction"): 5.8,
    ("median_years_schooling", "all", _W, "female"): 7.7,
    ("median_years_schooling", "all", _M, "male"): 8.7,
    ("median_years_schooling", "all", "Men age 15-59", "male"): 8.7,
    ("literacy_rate", "all", _W, "female"): 82.2,
    ("literacy_rate", "all", _M, "male"): 92.1,
    ("literacy_rate", "all", "Men age 15-59", "male"): 91.8,
}
