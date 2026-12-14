"""Burundi DHS 2010 (EDSB-II, ISTEEBU -- now INSBU -- and INSP with ICF) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Burundi/
burundi_dhs_2010_final_report.pdf, ISTEEBU's own file via Wayback), read in
place through `discover: shared_copy`, with the health module's own page reader
(`_prep(_read(path))`). DHS-6 layout, French. Fieldwork August 2010 - January
2011 -> period 2010, reference_period "2010/11".

Tables (all background characteristics as printed):
  2.12.1 / 2.12.2  attainment of the de facto female / male household population
                   age 6+ (Aucun, primaire incomplet/complet, secondaire premier /
                   second cycle, supérieur, ne sait pas/manquant), median years
  2.13             NAR and GAR by sex with gender parity indices, NIVEAU PRIMAIRE
                   (7-12) and NIVEAU SECONDAIRE (13-18)
  3.2.1 / 3.2.2    attainment of women / men 15-49 (6 levels, median years); men's
                   50-59 / 15-59 rows kept as "Men age 15-59"
  3.3.1 / 3.3.2    literacy of women / men 15-49 (5-category distribution, + %
                   literate)

Every header here ends on a line "et économique ..." ("Caractéristique
sociodémographique et économique"), so each spec names that line. DHS's "a"
(median not computed, <50% attended school) is read as missing.
NOT IN THIS ROUND: organised learning, out-of-school and completion rates.
The orphanhood attendance table (2.10) is not an education-schema topic.
"""
from __future__ import annotations

from indicators.health.parsers import burundi_dhs_2010 as _h

from ._edu_frc import (PRIMARY_FR, SECONDARY_FR, attendance, hh_attainment, literacy,
                       men_extension, parse_pages, resp_attainment)
from ._survey_edu import OMITTED_A

SURVEY = "Burundi DHS 2010"
PERIOD = "2010"
REFERENCE_PERIOD = "2010/11"

_HH = ["Aucun", "Primaire incomplet", "Primaire complet", "Secondaire premier cycle",
       "Secondaire second cycle", "Supérieur"]
_LIT = ["Secondaire ou supérieur", "Peut lire une phrase entière",
        "Peut lire une partie de la phrase", "Ne peut pas lire",
        "Pas de carte dans la langue de l'enquêté(e)/aveugle/malvoyant(e)/manquant"]

_PRI = "De facto household population of primary school age (7-12 years)"
_SEC = "De facto household population of secondary school age (13-18 years)"
_GPI = "Ratio of female to male {r}, {lvl} school-age population ({ages} years)"
_HHF = "De facto female household population age 6 and over"
_HHM = "De facto male household population age 6 and over"
_W, _M = "Women age 15-49", "Men age 15-49"
_HDR = r"^(?:et )?[ée]conomique\b"

SPECS = [
    hh_attainment("2.12.1", "Niveau d'instruction de la population des ménages: Femme",
                  "female", _HHF, _HH, header_end=_HDR),
    hh_attainment("2.12.2", "Niveau d'instruction de la population des ménages: Homme",
                  "male", _HHM, _HH, header_end=_HDR),
    attendance("2.13", "Taux de fréquentation scolaire", PRIMARY_FR, SECONDARY_FR, _PRI,
               "primary", "7-12", _GPI.replace("{lvl}", "primary").replace("{ages}", "7-12"),
               header_end=_HDR),
    attendance("2.13", "Taux de fréquentation scolaire", SECONDARY_FR, PRIMARY_FR, _SEC,
               "secondary", "13-18", _GPI.replace("{lvl}", "secondary").replace("{ages}", "13-18"),
               header_end=_HDR),
    resp_attainment("3.2.1", "Niveau d'instruction: Femmes", "female", _W, _HH, header_end=_HDR),
    resp_attainment("3.2.2", "Niveau d'instruction: Hommes", "male", _M, _HH, header_end=_HDR),
    literacy("3.3.1", "Alphabétisation: Femmes", "female", _W, _LIT, header_end=_HDR),
    literacy("3.3.2", "Alphabétisation: Hommes", "male", _M, _LIT, header_end=_HDR),
]


def read_pages(local_path: str):
    return _h._prep(_h._read(local_path))


def parse(local_path: str):
    return parse_pages(read_pages(local_path), SPECS, SURVEY, PERIOD, REFERENCE_PERIOD,
                       headings=_h.HEADINGS, wrapped=_h.WRAPPED, post=[men_extension],
                       subs=[OMITTED_A],
                       # footnote 1 is printed glued to its text after the last row
                       drop=[r"^1A achevé 6 classes du niveau primaire"])


PARSERS = {"burundi_dhs_2010_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Burundi/burundi_dhs_2010_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 73.3,
    ("gross_attendance_ratio", "primary", _PRI): 131.2,
    ("net_attendance_ratio", "secondary", _SEC): 11.9,
    ("gross_attendance_ratio", "secondary", _SEC): 26.0,
    ("median_years_schooling", "all", _HHF, "female"): 0.5,
    ("median_years_schooling", "all", _HHM, "male"): 1.8,
    ("attainment", "all", _W, "female", "Aucun"): 44.8,
    ("median_years_schooling", "all", _W, "female"): 1.6,
    ("median_years_schooling", "all", _M, "male"): 3.9,
    ("median_years_schooling", "all", "Men age 15-59", "male"): 3.6,
    ("literacy_rate", "all", _W, "female"): 61.5,
    ("literacy_rate", "all", _M, "male"): 79.0,
    ("literacy_rate", "all", "Men age 15-59", "male"): 76.9,
}
