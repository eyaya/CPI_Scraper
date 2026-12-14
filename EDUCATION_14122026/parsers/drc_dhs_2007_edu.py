"""DR Congo DHS 2007 (EDS-RDC I, Ministère du Plan with INS, Macro) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/DR_Congo/
drc_dhs_2007_final_report.pdf, the DHS Program copy, labelled fallback in the
health descriptor), read in place through `discover: shared_copy`, with the
health module's own page reader (`_prep(_title_fix(read_pdf_lines(...)))`).
DHS-5 layout, French. Fieldwork January - August 2007 -> period 2007.

Tables (all background characteristics as printed, 11 provinces):
  2.3.1 / 2.3.2   attainment of the de facto female / male household population
                  age 6+ (6 levels, no "ne sait pas" column), median years
  2.4             NAR and GAR by sex with gender parity indices, NIVEAU PRIMAIRE
                  (6-11) and NIVEAU SECONDAIRE (12-18)
  3.3.1 / 3.3.2   attainment of women / men 15-49 (6 levels, median years); the
                  men's "Hommes 50-59 ans" / "Ensemble 15-59 ans" rows kept as
                  "Men age 15-59"
  3.4.1 / 3.4.2   literacy of women / men 15-49 (4-category distribution, + %
                  literate)

NOT IN THIS ROUND: organised learning, out-of-school and completion rates.
"""
from __future__ import annotations

from indicators.health.parsers import drc_dhs_2007 as _h
from indicators.health.parsers.dhs_report import read_pdf_lines

from ._edu_frc import (PRIMARY_FR, SECONDARY_FR, attendance, hh_attainment, literacy,
                       men_extension, parse_pages, resp_attainment)

SURVEY = "DR Congo DHS 2007"
PERIOD = "2007"
REFERENCE_PERIOD = "2007"

_HH = ["Sans instruction", "Primaire incomplet", "Primaire complet", "Secondaire incomplet",
       "Secondaire complet", "Supérieur"]
_LIT = ["Secondaire ou plus", "Peut lire la phrase entière",
        "Peut lire une partie de la phrase", "Ne peut pas lire"]

_PRI = "De facto household population of primary school age (6-11 years)"
_SEC = "De facto household population of secondary school age (12-18 years)"
_GPI = "Ratio of female to male {r}, {lvl} school-age population ({ages} years)"
_HHF = "De facto female household population age 6 and over"
_HHM = "De facto male household population age 6 and over"
_W, _M = "Women age 15-49", "Men age 15-49"

SPECS = [
    hh_attainment("2.3.1", "Niveau d’instruction de la population des ménages : Femmes",
                  "female", _HHF, _HH, dk=False),
    hh_attainment("2.3.2", "Niveau d’instruction de la population des ménages : Hommes",
                  "male", _HHM, _HH, dk=False),
    attendance("2.4", "Taux de fréquentation scolaire", PRIMARY_FR, SECONDARY_FR, _PRI,
               "primary", "6-11", _GPI.replace("{lvl}", "primary").replace("{ages}", "6-11")),
    attendance("2.4", "Taux de fréquentation scolaire", SECONDARY_FR, PRIMARY_FR, _SEC,
               "secondary", "12-18", _GPI.replace("{lvl}", "secondary").replace("{ages}", "12-18")),
    resp_attainment("3.3.1", "Niveau d’instruction : Femmes", "female", _W, _HH),
    resp_attainment("3.3.2", "Niveau d’instruction : Hommes", "male", _M, _HH),
    literacy("3.4.1", "Alphabétisation : Femmes", "female", _W, _LIT),
    literacy("3.4.2", "Alphabétisation : Hommes", "male", _M, _LIT),
]


def read_pages(local_path: str):
    return _h._prep(_h._title_fix(read_pdf_lines(local_path, lang="fr")))


def parse(local_path: str):
    return parse_pages(read_pages(local_path), SPECS, SURVEY, PERIOD, REFERENCE_PERIOD,
                       headings=_h.HEADINGS, wrapped=_h.WRAPPED, post=[men_extension],
                       subs=[(r"^Ensemble (15-[45]9) ans ", r"Ensemble \1 "),
                             (r"^Hommes 50-59 ans ", "50-59 "),
                             # literacy footnote 1 printed bare: ends the table
                             (r"^1 (Y compris les non déterminés)$", r"Note : \1")])


PARSERS = {"drc_dhs_2007_edu": parse}
SOURCE_FILE = "indicators/health/source_data/DR_Congo/drc_dhs_2007_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 61.0,
    ("gross_attendance_ratio", "primary", _PRI): 101.1,
    ("net_attendance_ratio", "secondary", _SEC): 28.9,
    ("gross_attendance_ratio", "secondary", _SEC): 44.2,
    ("median_years_schooling", "all", _HHF, "female"): 2.1,
    ("median_years_schooling", "all", _HHM, "male"): 4.4,
    ("attainment", "all", _W, "female", "Sans instruction"): 20.8,
    ("median_years_schooling", "all", _W, "female"): 4.7,
    ("median_years_schooling", "all", _M, "male"): 7.5,
    ("median_years_schooling", "all", "Men age 15-59", "male"): 7.4,
    ("literacy_rate", "all", _W, "female"): 58.9,
    ("literacy_rate", "all", _M, "male"): 85.8,
    ("literacy_rate", "all", "Men age 15-59", "male"): 85.2,
}
