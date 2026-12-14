"""Senegal continuous DHS 2023 (EDS-Continue, ANSD with ICF; tables report) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Senegal/
senegal_dhs_2023_tableaux.pdf, ANSD's own file), read in place through
`discover: shared_copy` with the shared DHS page reader (lang fr). Fieldwork
2023 -> period 2023.

DHS-8 layout, French, every background characteristic as printed:
  2.11.1 / 2.11.2  attainment of the de facto household population age 6+
                   (female / male): 7-category distribution + median years
  2.12             NAR / GAR by sex + GPIs, NIVEAU PRIMAIRE (6-11) and NIVEAU
                   SECONDAIRE (12-18)
  2.13             % of children age 3-5 (de jure) who attended an educational
                   learning programme during the school year, + by type of
                   establishment (national categories, kept in French)
  2.14             participation in organised learning (adjusted NAR) at age 5
  3.2.1 / 3.2.2    attainment of women / men 15-49 (+ men 15-59 rows)
  3.3.1 / 3.3.2    literacy of women / men 15-49 (+ men 15-59)

`category` carries the English DHS category name for the standard DHS
categories (see _frwest_edu); Table 2.13's establishment types are national
categories and stay as printed. "a" (median not computed) is not emitted.

NOT IN THIS ROUND: 3.4.x participation EVER in a literacy programme (no schema
topic: SDG 4.3.1 is the last 12 months); out-of-school, completion, learning
outcomes (not tabulated by DHS-8).
"""
from __future__ import annotations

from ._frwest_edu import (ECE, FOOTNOTE_A, MEN_SUBS, OMITTED_A, TableSpec, attendance, ecol,
                          health_pages, hh_attainment, literacy, organised_learning, parse_pages,
                          pri, resp_attainment, sec)

SURVEY = "Senegal DHS 2023"
PERIOD = "2023"
REFERENCE_PERIOD = "2023"
_PRI, _SEC = pri("6-11"), sec("12-18")
_ECE35 = "Children age 3-5 (de jure population)"
_TYPES = ["École maternelle", "Jardin d’enfant", "Case des Tout Petits", "École primaire (élémentaire)",
          "École coranique", "Centre communautaire/Autre"]

_HH = "Niveau d’instruction de la population des ménages : "
SPECS = [
    hh_attainment("2.11.1", "female", _HH + "Femme", "De facto female household population age 6 and over"),
    hh_attainment("2.11.2", "male", _HH + "Homme", "De facto male household population age 6 and over"),
    attendance("2.12", "Taux de fréquentation scolaire", "NIVEAU PRIMAIRE", "NIVEAU SECONDAIRE",
               _PRI, "primary", "6-11"),
    attendance("2.12", "Taux de fréquentation scolaire", "NIVEAU SECONDAIRE", "NIVEAU PRIMAIRE",
               _SEC, "secondary", "12-18"),
    TableSpec("2.13", "Programme d’apprentissage ou d’éveil", 8,
              [ecol(i, "current_attendance", category=c, base=7) for i, c in enumerate(_TYPES)]
              + [ecol(6, "early_learning_participation", "pre_primary", base=7)],
              population=_ECE35, age_group="3-5"),
    organised_learning("2.14", "Taux de participation dans des activités d’apprentissage"),
    resp_attainment("3.2.1", "Niveau d’instruction : Femme", "female", "Women age 15-49"),
    resp_attainment("3.2.2", "Niveau d’instruction : Homme", "male", "Men age 15-49"),
    literacy("3.3.1", "Alphabétisation : Femme", "female", "Women age 15-49"),
    literacy("3.3.2", "Alphabétisation : Homme", "male", "Men age 15-49"),
]
SUBS = [OMITTED_A, FOOTNOTE_A] + MEN_SUBS
HEADINGS = {"orphelin (père et/ou mère décédé)": "orphanhood"}
# label text printed on the line above the rest of its row
WRAPPED = {"ne sait pas/information"}


def parse(local_path: str):
    pages, mod = health_pages("senegal_dhs_2023", local_path)
    return parse_pages(pages, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD, subs=SUBS,
                       headings={**mod.HEADINGS, **HEADINGS}, wrapped=set(mod.WRAPPED) | WRAPPED)


PARSERS = {"senegal_dhs_2023_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Senegal/senegal_dhs_2023_tableaux.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 59.2,
    ("gross_attendance_ratio", "primary", _PRI): 82.8,
    ("net_attendance_ratio", "secondary", _SEC): 36.5,
    ("gross_attendance_ratio", "secondary", _SEC): 46.9,
    ("early_learning_participation", "pre_primary", _ECE35): 22.4,
    ("early_learning_participation", "pre_primary", ECE): 37.2,
    ("attainment", "all", "De facto female household population age 6 and over", "female", "No education"): 47.6,
    ("median_years_schooling", "all", "De facto male household population age 6 and over", "male"): 0.5,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 43.5,
    ("attainment", "all", "Men age 15-49", "male", "No education"): 37.1,
    ("literacy_rate", "all", "Women age 15-49", "female"): 50.6,
    ("literacy_rate", "all", "Men age 15-49", "male"): 65.6,
    ("literacy_rate", "all", "Men age 15-59", "male"): 64.2,
}
