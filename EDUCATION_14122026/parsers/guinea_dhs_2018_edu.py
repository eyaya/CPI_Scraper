"""Guinea DHS 2018 final report (EDS V; INS, with ICF) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Guinea/
guinea_dhs_2018_final_report.pdf), read in place through `discover:
shared_copy` with the health module's page reader. Fieldwork 2018 -> period
2018.

DHS-7 layout, French, every background characteristic as printed:
  2.12.1 / 2.12.2  attainment of the de facto household population age 6+
                   (female / male): 6 categories + "Ne sait pas/manquant" +
                   median years completed
  2.13             NAR / GAR by sex + GPIs, NIVEAU PRIMAIRE (6-11) and NIVEAU
                   SECONDAIRE (12-18) (ages from the table's footnote 1)
  3.2.1 / 3.2.2    attainment of women / men 15-49 (6 categories; this round
                   prints no median) (+ men 15-59 extension rows)
  3.3.1 / 3.3.2    literacy of women / men 15-49 (+ men 15-59)

`category` carries the English DHS category name (see _frwest_edu); labels are
as printed ("Aucun" = No education).

NOT IN THIS ROUND: participation in organised learning, out-of-school,
completion and learning outcomes (not tabulated by DHS-7).
"""
from __future__ import annotations

from ._frwest_edu import (FOOTNOTE_A, MEN_SUBS, attendance, health_pages, hh_attainment,
                          literacy, parse_pages, pri, resp_attainment, sec)

SURVEY = "Guinea DHS 2018"
PERIOD = "2018"
REFERENCE_PERIOD = "2018"
_PRI, _SEC = pri("6-11"), sec("12-18")

_HH = "Niveau d’instruction de la population des ménages : "
SPECS = [
    hh_attainment("2.12.1", "female", _HH + "Femme", "De facto female household population age 6 and over"),
    hh_attainment("2.12.2", "male", _HH + "Homme", "De facto male household population age 6 and over"),
    attendance("2.13", "Taux de fréquentation scolaire", "NIVEAU PRIMAIRE", "NIVEAU SECONDAIRE",
               _PRI, "primary", "6-11"),
    attendance("2.13", "Taux de fréquentation scolaire", "NIVEAU SECONDAIRE", "NIVEAU PRIMAIRE",
               _SEC, "secondary", "12-18"),
    resp_attainment("3.2.1", "Niveau d’instruction : Femme", "female", "Women age 15-49",
                    ncols=8, median=None, n=7),
    resp_attainment("3.2.2", "Niveau d’instruction : Homme", "male", "Men age 15-49",
                    ncols=8, median=None, n=7),
    literacy("3.3.1", "Alphabétisation : Femme", "female", "Women age 15-49"),
    literacy("3.3.2", "Alphabétisation : Homme", "male", "Men age 15-49"),
]
SUBS = [FOOTNOTE_A] + MEN_SUBS


def parse(local_path: str):
    pages, mod = health_pages("guinea_dhs_2018", local_path)
    return parse_pages(pages, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD, subs=SUBS,
                       headings=mod.HEADINGS, wrapped=mod.WRAPPED)


PARSERS = {"guinea_dhs_2018_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Guinea/guinea_dhs_2018_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 60.5,
    ("gross_attendance_ratio", "primary", _PRI): 89.4,
    ("net_attendance_ratio", "secondary", _SEC): 28.1,
    ("gross_attendance_ratio", "secondary", _SEC): 40.0,
    ("attainment", "all", "De facto female household population age 6 and over", "female", "No education"): 60.6,
    ("median_years_schooling", "all", "De facto female household population age 6 and over", "female"): 0.0,
    ("attainment", "all", "Men age 15-49", "male", "No education"): 45.1,
    ("attainment", "all", "Men age 15-59", "male", "No education"): 48.6,
    ("literacy_rate", "all", "Women age 15-49", "female"): 24.4,
}
