"""Mali DHS 2018 (EDSM-VI, INSTAT with ICF) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Mali/
mali_dhs_2018_final_report.pdf, INSTAT's own file), read in place through
`discover: shared_copy` with the health module's page reader (lang fr).
Fieldwork 2018 -> period 2018.

DHS-7 layout, French, every background characteristic as printed:
  2.12.1 / 2.12.2  attainment of the de facto household population age 6+
                   (female / male) on Mali's scale -- Aucun, Primaire incomplet,
                   Primaire complet, Secondaire incomplet, Supérieur (no
                   "completed secondary" step) + "Ne sait pas/manquant" + median
  2.13             NAR / GAR by sex + GPIs, NIVEAU PRIMAIRE (7-12) and NIVEAU
                   SECONDAIRE (13-18), ages as the table's notes print them
  3.2.1 / 3.2.2    attainment of women / men 15-49 (+ men 15-59), same scale; no
                   median column in these respondent tables
  3.3.1 / 3.3.2    literacy of women / men 15-49 (+ men 15-59): "Supérieur",
                   whole sentence, part, cannot read, no card, blind; Total, %, N

Residence prints Bamako / Autres villes / "Ensemble urbain" / Rural: "Ensemble
urbain" is the urban total (a residence row, not the national row), kept as
printed, as the health round does.

NOT IN THIS ROUND: early learning, organised learning, out-of-school,
completion, learning outcomes (not tabulated by this round).
"""
from __future__ import annotations

from indicators.education.parsers._frwest_edu import (
    FOOTNOTE_A, MEN_SUBS, attendance, health_pages, parse_pages, pri, sec)
from indicators.education.parsers._senmali_edu import (
    BLIND, MALI_ATT, NO_CARD, attain, literacy7)

SURVEY = "Mali DHS 2018"
PERIOD = "2018"
REFERENCE_PERIOD = "2018"
_PRI, _SEC = pri("7-12"), sec("13-18")
_HH = "Niveau d’instruction de la population des ménages : "

SPECS = [
    attain("2.12.1", _HH + "Femme", "female", "De facto female household population age 6 and over",
           MALI_ATT, extra=("Don't know",), tail=("total", "n", "median"), age_group="6+"),
    attain("2.12.2", _HH + "Homme", "male", "De facto male household population age 6 and over",
           MALI_ATT, extra=("Don't know",), tail=("total", "n", "median"), age_group="6+",
           ext_sections=False),
    attendance("2.13", "Taux de fréquentation scolaire", "NIVEAU PRIMAIRE", "NIVEAU SECONDAIRE",
               _PRI, "primary", "7-12"),
    attendance("2.13", "Taux de fréquentation scolaire", "NIVEAU SECONDAIRE", "NIVEAU PRIMAIRE",
               _SEC, "secondary", "13-18"),
    attain("3.2.1", "Niveau d’instruction : Femmes", "female", "Women age 15-49", MALI_ATT),
    attain("3.2.2", "Niveau d’instruction : Hommes", "male", "Men age 15-49", MALI_ATT),
    literacy7("3.3.1", "Alphabétisation : Femmes", "female", "Women age 15-49", (NO_CARD, BLIND)),
    literacy7("3.3.2", "Alphabétisation : Hommes", "male", "Men age 15-49", (NO_CARD, BLIND)),
]
SUBS = [FOOTNOTE_A] + MEN_SUBS


def parse(local_path: str):
    pages, mod = health_pages("mali_dhs_2018", local_path)
    return parse_pages(pages, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD, subs=SUBS,
                       headings=dict(mod.HEADINGS), wrapped=set(mod.WRAPPED))


PARSERS = {"mali_dhs_2018_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Mali/mali_dhs_2018_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 50.6,
    ("gross_attendance_ratio", "primary", _PRI): 68.9,
    ("net_attendance_ratio", "secondary", _SEC): 29.9,
    ("gross_attendance_ratio", "secondary", _SEC): 45.8,
    ("attainment", "all", "De facto female household population age 6 and over", "female", "No education"): 60.8,
    ("median_years_schooling", "all", "De facto female household population age 6 and over", "female"): 0.0,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 65.5,
    ("attainment", "all", "Men age 15-49", "male", "No education"): 53.2,
    ("attainment", "all", "Men age 15-59", "male", "No education"): 55.4,
    ("literacy_rate", "all", "Women age 15-49", "female"): 27.5,
    ("literacy_rate", "all", "Men age 15-49", "male"): 46.6,
    ("literacy_rate", "all", "Men age 15-59", "male"): 45.3,
}
