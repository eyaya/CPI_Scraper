"""Madagascar DHS 2021 (EDSMD-V, INSTAT with ICF) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/
Madagascar/madagascar_dhs_2021_final_report.pdf, INSTAT's own file), read in
place through `discover: shared_copy`. DHS-8 layout, French. Fieldwork March -
December 2021 -> period 2021.

Tables (all background characteristics as printed):
  2.12.1 / 2.12.2  attainment of the de facto female / male household population
                   age 6+: 8 national levels + "Ne sait pas/manquant", median years
  2.13             net and gross attendance ratios by sex with gender parity indices,
                   NIVEAU PRIMAIRE (6-10) and NIVEAU SECONDAIRE (11-17)
  3.2.1 / 3.2.2    attainment of women / men 15-49 (8 levels + median years)
  3.3.1 / 3.3.2    literacy of women / men 15-49 (distribution + % literate)

Page clean-up is the health module's own (`_prep`: margin words, "À suivre…",
wrapped headings joined) -- imported, not copied. Antananarivo and
"Analamanga sans Antananarivo" are sub-domains of Analamanga printed inside the
region list: kept as breakdown special_area, as in health. The men's tables end
"Ensemble 15-49", "50-59", "Ensemble 15-59" (men_extension).

The 8 levels are Madagascar's own cycles (primaire, secondaire 1er cycle,
secondaire 2nd cycle, supérieur), kept as printed in `category`.
NOT IN THIS ROUND: organised-learning participation, out-of-school and
completion rates (not tabulated by EDSMD-V).
"""
from __future__ import annotations

from indicators.health.parsers.dhs_report import read_pdf_lines
from indicators.health.parsers.madagascar_dhs_2021 import WRAPPED, _prep

from ._edu_frc import (PRIMARY_FR, SECONDARY_FR, attendance, hh_attainment, literacy,
                       men_extension, parse_pages, resp_attainment, special_areas)

SURVEY = "Madagascar DHS 2021"
PERIOD = "2021"
REFERENCE_PERIOD = "2021"

_CATS = ["Aucun", "Primaire incomplet", "Primaire complet", "Secondaire 1 incomplet",
         "Secondaire 1 complet", "Secondaire 2 incomplet", "Secondaire 2 complet", "Supérieur"]
_LIT = ["Supérieur", "Peut lire une phrase entière", "Peut lire une partie de phrase",
        "Ne peut pas lire", "Aveugle/malvoyant(e)"]
_HDR = r"^(caract[ée]ristiques?\s+)?sociod[ée]mographiques?\b(?!.*EDSMD)"

_PRI = "De facto household population of primary school age (6-10 years)"
_SEC = "De facto household population of secondary school age (11-17 years)"
_GPI = "Ratio of female to male {r}, {lvl} school-age population ({ages} years)"
_HHF = "De facto female household population age 6 and over"
_HHM = "De facto male household population age 6 and over"
_W, _M = "Women age 15-49", "Men age 15-49"

SPECS = [
    hh_attainment("2.12.1", "Niveau d’instruction de la population des ménages : Femme",
                  "female", _HHF, _CATS, header_end=_HDR),
    hh_attainment("2.12.2", "Niveau d’instruction de la population des ménages : Homme",
                  "male", _HHM, _CATS, header_end=_HDR),
    attendance("2.13", "Taux de fréquentation scolaire", PRIMARY_FR, SECONDARY_FR, _PRI,
               "primary", "6-10", _GPI.replace("{lvl}", "primary").replace("{ages}", "6-10"),
               header_end=_HDR),
    attendance("2.13", "Taux de fréquentation scolaire", SECONDARY_FR, PRIMARY_FR, _SEC,
               "secondary", "11-17", _GPI.replace("{lvl}", "secondary").replace("{ages}", "11-17"),
               header_end=_HDR),
    resp_attainment("3.2.1", "Niveau d’instruction : Femme", "female", _W, _CATS, header_end=_HDR),
    resp_attainment("3.2.2", "Niveau d’instruction : Homme", "male", _M, _CATS, header_end=_HDR),
    literacy("3.3.1", "Alphabétisation : Femme", "female", _W, _LIT, header_end=_HDR),
    literacy("3.3.2", "Alphabétisation : Homme", "male", _M, _LIT, header_end=_HDR),
]


def parse(local_path: str):
    pages = _prep(read_pdf_lines(local_path, lang="fr"))
    return parse_pages(pages, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD, wrapped=WRAPPED,
                       post=[men_extension,
                             special_areas({"Antananarivo", "Analamanga sans Antananarivo"})],
                       drop=[r"^\d A achevé avec succès \d classes"])


PARSERS = {"madagascar_dhs_2021_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Madagascar/madagascar_dhs_2021_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 73.4,
    ("gross_attendance_ratio", "primary", _PRI): 107.5,
    ("net_attendance_ratio", "secondary", _SEC): 29.2,
    ("gross_attendance_ratio", "secondary", _SEC): 36.0,
    ("net_attendance_ratio", "primary", _PRI, "male"): 71.3,
    ("median_years_schooling", "all", _HHF, "female"): 2.9,
    ("median_years_schooling", "all", _HHM, "male"): 2.8,
    ("attainment", "all", _HHF, "female", "Aucun"): 19.5,
    ("attainment", "all", _M, "male", "Aucun"): 13.8,
    ("literacy_rate", "all", _W, "female"): 76.1,
    ("literacy_rate", "all", _M, "male"): 78.7,
    ("median_years_schooling", "all", "Men age 15-59", "male"): 3.9,
}
