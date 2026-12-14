"""Madagascar DHS 2008-09 (EDSMD-IV, INSTAT with ICF Macro) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/
Madagascar/madagascar_dhs_2008_final_report.pdf, INSTAT's own file), read in
place through `discover: shared_copy`, with the health module's own page reader
(`_prep(_read(path))`). DHS-5 layout, French. Fieldwork November 2008 - August
2009 -> period 2008, reference_period "2008/09".

Tables (all background characteristics as printed: residence Capitale / Autres
villes / Ensemble urbain / Rural, 22 regions, wealth quintiles):
  2.11.1 / 2.11.2  attainment of the de facto female / male household population
                   age 6+ (6 levels + "Ne sait pas/manquant"), median years
  2.12             NAR and GAR by sex with gender parity indices, NIVEAU PRIMAIRE
                   (6-10) on the first page and NIVEAU SECONDAIRE (11-17) on the
                   "Suite" page
  3.4.1 / 3.4.2    attainment of women / men 15-49 (6 levels, median years); the
                   men's "Hommes 50-59" / "Ensemble des hommes 15-59" rows kept
                   as "Men age 15-59"
  3.5.1 / 3.5.2    literacy of women / men 15-49 (5-category distribution, + %
                   literate)

NOT IN THIS ROUND: organised learning, out-of-school and completion rates; the
orphanhood attendance table (2.9) is not an education-schema topic.
"""
from __future__ import annotations

from indicators.health.parsers import madagascar_dhs_2008 as _h

from ._edu_frc import (PRIMARY_FR, SECONDARY_FR, attendance, hh_attainment, literacy,
                       men_extension, parse_pages, resp_attainment)

SURVEY = "Madagascar DHS 2008"
PERIOD = "2008"
REFERENCE_PERIOD = "2008/09"

_HH = ["Sans instruction", "Primaire incomplet", "Primaire complet", "Secondaire incomplet",
       "Secondaire complet", "Supérieur"]
_LIT = ["Secondaire ou plus", "Peut lire la phrase entière",
        "Peut lire une partie de la phrase", "Ne peut pas lire", "Autre/manquant"]

_PRI = "De facto household population of primary school age (6-10 years)"
_SEC = "De facto household population of secondary school age (11-17 years)"
_GPI = "Ratio of female to male {r}, {lvl} school-age population ({ages} years)"
_HHF = "De facto female household population age 6 and over"
_HHM = "De facto male household population age 6 and over"
_W, _M = "Women age 15-49", "Men age 15-49"

SPECS = [
    hh_attainment("2.11.1", "Niveau d'instruction de la population des ménages : Femmes",
                  "female", _HHF, _HH),
    hh_attainment("2.11.2", "Niveau d'instruction de la population des ménages : Hommes",
                  "male", _HHM, _HH),
    attendance("2.12", "Taux de fréquentation scolaire", PRIMARY_FR, SECONDARY_FR, _PRI,
               "primary", "6-10", _GPI.replace("{lvl}", "primary").replace("{ages}", "6-10")),
    attendance("2.12", "Taux de fréquentation scolaire", SECONDARY_FR, PRIMARY_FR, _SEC,
               "secondary", "11-17", _GPI.replace("{lvl}", "secondary").replace("{ages}", "11-17")),
    resp_attainment("3.4.1", "Niveau d'instruction : Femmes", "female", _W, _HH),
    resp_attainment("3.4.2", "Niveau d'instruction : Hommes", "male", _M, _HH),
    literacy("3.5.1", "Alphabétisation : Femmes", "female", _W, _LIT),
    literacy("3.5.2", "Alphabétisation : Hommes", "male", _M, _LIT),
]


def read_pages(local_path: str):
    return _h._prep(_h._read(local_path))


def parse(local_path: str):
    return parse_pages(read_pages(local_path), SPECS, SURVEY, PERIOD, REFERENCE_PERIOD,
                       headings=_h.HEADINGS, wrapped=_h.WRAPPED, post=[men_extension],
                       # the men's extension rows, in the wording men_extension reads
                       subs=[(r"^Hommes 50-59 ", "50-59 "),
                             (r"^Ensemble des hommes 15-59 ", "Ensemble 15-59 "),
                             # numbered footnotes printed bare after the last row:
                             # written as "Note :" so the engine ends the table there
                             (r"^\d (A achevé avec succès \d classes)", r"Note : \1"),
                             (r"^1 (C'est-à-dire les (?:femmes|hommes))", r"Note : \1")])


PARSERS = {"madagascar_dhs_2008_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Madagascar/madagascar_dhs_2008_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 81.2,
    ("gross_attendance_ratio", "primary", _PRI): 125.2,
    ("net_attendance_ratio", "secondary", _SEC): 28.4,
    ("gross_attendance_ratio", "secondary", _SEC): 34.6,
    ("median_years_schooling", "all", _HHF, "female"): 2.1,
    ("median_years_schooling", "all", _HHM, "male"): 2.2,
    ("attainment", "all", _W, "female", "Sans instruction"): 18.5,
    ("median_years_schooling", "all", _W, "female"): 3.3,
    ("median_years_schooling", "all", _M, "male"): 3.4,
    ("median_years_schooling", "all", "Men age 15-59", "male"): 3.3,
    ("literacy_rate", "all", _W, "female"): 74.7,
    ("literacy_rate", "all", _M, "male"): 78.3,
    ("literacy_rate", "all", "Men age 15-59", "male"): 78.5,
}
