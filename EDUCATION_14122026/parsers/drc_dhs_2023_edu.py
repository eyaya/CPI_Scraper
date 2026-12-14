"""DR Congo DHS 2023-24 (EDS-RDC III, INS with ESPK and ICF) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/
DR_Congo/drc_dhs_2023_24_final_report.pdf -- the DHS Program copy FR393, no
NSO copy surviving; labelled fallback in the health descriptor), read in place
through `discover: shared_copy`. DHS-8 layout, French. Fieldwork 2023-2024 ->
period 2023, reference_period "2023/24".

Tables (all background characteristics as printed, 26 provinces):
  2.9.1 / 2.9.2   attainment of the de facto female / male household population
                  age 6+: 6 levels + "Ne sait pas", median years
  3.2.1 / 3.2.2   attainment of women / men 15-49 (6 levels, median years); the
                  men's 50-59 / 15-59 rows kept as "Men age 15-59"
  3.3.1 / 3.3.2   literacy of women / men 15-49 (6-category distribution incl.
                  "no card in the respondent's language", + % literate)
  20.3            NAR and GAR by sex with gender parity indices, NIVEAU PRIMAIRE
                  (6-11) and NIVEAU SECONDAIRE (12-18) -- in this report the
                  education-of-children tables sit in chapter 20
  20.4.1          participation in organised learning: children one year younger
                  than the primary entry age (5) -- distribution by what they attend
                  + adjusted NAR (SDG 4.2.2)
  20.4.2          the same distribution for children age 3-5. Its last header reads
                  "TNF ajusté" but the column printed under it is the 100.0 Total,
                  so only the distribution is emitted.

Pages are read with the health module's own reader (split-table markers and
footnotes turned into "Note :" lines, wrapped headings joined).

NOT IN THIS ROUND: out-of-school and completion rates (not tabulated).
"""
from __future__ import annotations

from indicators.health.parsers.drc_dhs_2023 import HEADINGS, WRAPPED, read_pages

from ._edu_frc import (PRIMARY_FR, SECONDARY_FR, TableSpec, attendance, ecol, hh_attainment,
                       literacy, men_extension, parse_pages, resp_attainment)

SURVEY = "DR Congo DHS 2023"
PERIOD = "2023"
REFERENCE_PERIOD = "2023/24"

_HH = ["Aucun", "Primaire incomplet", "Primaire complet", "Secondaire incomplet",
       "Secondaire complet", "Supérieur"]
_RESP = ["Aucun niveau"] + _HH[1:]
_LIT = ["Supérieur", "Peut lire une phrase entière", "Peut lire une partie de phrase",
        "Ne peut pas lire", "Pas de carte dans la langue de l'enquêté(e)",
        "Aveugle/malvoyant(e)"]
_ECE_CATS = ["Programme d'éducation préscolaire", "École primaire",
             "Ni un programme d'éducation préscolaire, ni l'école primaire"]

_PRI = "De facto household population of primary school age (6-11 years)"
_SEC = "De facto household population of secondary school age (12-18 years)"
_GPI = "Ratio of female to male {r}, {lvl} school-age population ({ages} years)"
_HHF = "De facto female household population age 6 and over"
_HHM = "De facto male household population age 6 and over"
_W, _M = "Women age 15-49", "Men age 15-49"
_ECE5 = ("Children age 5 at the beginning of the school year "
         "(1 year younger than the official primary school entry age)")
_ECE35 = "Children age 3-5 at the beginning of the school year"

SPECS = [
    hh_attainment("2.9.1", "Niveau d’instruction de la population des ménages : Femme",
                  "female", _HHF, _HH),
    hh_attainment("2.9.2", "Niveau d’instruction de la population des ménages : Homme",
                  "male", _HHM, _HH),
    resp_attainment("3.2.1", "Niveau d’instruction : Femme", "female", _W, _RESP),
    resp_attainment("3.2.2", "Niveau d’instruction : Homme", "male", _M, _RESP),
    literacy("3.3.1", "Alphabétisation : Femme", "female", _W, _LIT),
    literacy("3.3.2", "Alphabétisation : Homme", "male", _M, _LIT),
    attendance("20.3", "Taux de fréquentation scolaire", PRIMARY_FR, SECONDARY_FR, _PRI,
               "primary", "6-11", _GPI.replace("{lvl}", "primary").replace("{ages}", "6-11")),
    attendance("20.3", "Taux de fréquentation scolaire", SECONDARY_FR, PRIMARY_FR, _SEC,
               "secondary", "12-18", _GPI.replace("{lvl}", "secondary").replace("{ages}", "12-18")),
    # preschool, primary, neither, Total, adjusted NAR, N
    TableSpec("20.4.1", "Taux de participation dans des activités d’apprentissage organisées", 6,
              [ecol(i, "current_attendance", category=c, base=5) for i, c in enumerate(_ECE_CATS)]
              + [ecol(4, "early_learning_participation", "pre_primary", base=5)],
              population=_ECE5, age_group="5"),
    # preschool, primary, neither, Total, N  (header says "TNF ajusté" over the Total)
    TableSpec("20.4.2", "Taux de participation dans des activités d’apprentissage organisées", 5,
              [ecol(i, "current_attendance", category=c, base=4) for i, c in enumerate(_ECE_CATS)],
              population=_ECE35, age_group="3-5"),
]


def parse(local_path: str):
    return parse_pages(read_pages(local_path), SPECS, SURVEY, PERIOD, REFERENCE_PERIOD,
                       headings=HEADINGS, wrapped=set(WRAPPED) | {"ne sait pas/information"},
                       post=[men_extension])


PARSERS = {"drc_dhs_2023_edu": parse}
SOURCE_FILE = "indicators/health/source_data/DR_Congo/drc_dhs_2023_24_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 83.0,
    ("gross_attendance_ratio", "primary", _PRI): 117.7,
    ("net_attendance_ratio", "secondary", _SEC): 52.8,
    ("gross_attendance_ratio", "secondary", _SEC): 66.2,
    ("net_attendance_ratio", "secondary", _SEC, "female"): 50.6,
    ("early_learning_participation", "pre_primary", _ECE5): 54.0,
    ("current_attendance", "all", _ECE35, "total", "Programme d'éducation préscolaire"): 7.7,
    ("median_years_schooling", "all", _HHF, "female"): 4.5,
    ("attainment", "all", _W, "female", "Aucun niveau"): 14.7,
    ("median_years_schooling", "all", _M, "male"): 9.4,
    ("median_years_schooling", "all", "Men age 15-59", "male"): 9.4,
    ("literacy_rate", "all", _W, "female"): 59.1,
    ("literacy_rate", "all", _M, "male"): 85.8,
    ("literacy_rate", "all", "Men age 15-59", "male"): 85.5,
}
