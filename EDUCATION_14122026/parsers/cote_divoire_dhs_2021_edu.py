"""Côte d'Ivoire DHS 2021 final report (INS, with ICF) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/
Cote_dIvoire/cote_divoire_dhs_2021_final_report.pdf, ANStat's own file via its
Wayback `id_` capture), read in place through `discover: shared_copy` with the
health module's page reader (its damaged-stream pdfplumber re-read included).
Fieldwork December 2020 - April 2021 -> period 2021 (as the health round).

DHS-8 layout, French, every background characteristic as printed:
  2.9.1 / 2.9.2  attainment of the de facto household population age 6+ (female /
                 male): 7-category distribution + median years completed
  2.9.3 / 2.9.4  the same for the household population age 6-24 (female / male)
  2.10           NAR / GAR by sex + GPIs, NIVEAU PRIMAIRE (6-11) and NIVEAU
                 SECONDAIRE (12-18). THE REPORT TABULATES THIS TABLE WITHOUT
                 ABIDJAN ("sans Abidjan"): its Ensemble is the country excluding
                 Abidjan, so the population says so and the figures are never
                 national attendance ratios.
  3.2.1 / 3.2.2  attainment of women / men 15-49 (+ men 15-59 extension rows)
  3.3.1 / 3.3.2  literacy of women / men 15-49 (+ men 15-59)

`category` carries the English DHS category name (see _frwest_edu); labels are
as printed. "a" (median not computed) is not emitted. GPIs are printed to one
decimal in this report.

NOT IN THIS ROUND: participation in organised learning (no such table in this
report); out-of-school, completion and learning outcomes (not tabulated by
DHS-8).
"""
from __future__ import annotations

from ._frwest_edu import (FOOTNOTE_A, MEN_SUBS, OMITTED_A, attendance, health_pages, hh_attainment,
                          literacy, parse_pages, resp_attainment)

SURVEY = "Côte d'Ivoire DHS 2021"
PERIOD = "2021"
REFERENCE_PERIOD = "2021"
_PRI = "De facto household population of primary school age (6-11 years), excluding Abidjan"
_SEC = "De facto household population of secondary school age (12-18 years), excluding Abidjan"

_HH = "Niveau d’instruction de la population des ménages : "
SPECS = [
    hh_attainment("2.9.1", "female", _HH + "Femme", "De facto female household population age 6 and over"),
    hh_attainment("2.9.2", "male", _HH + "Homme", "De facto male household population age 6 and over"),
    hh_attainment("2.9.3", "female", _HH + "Femme (6", "De facto female household population age 6-24"),
    hh_attainment("2.9.4", "male", _HH + "Homme (6", "De facto male household population age 6-24"),
    attendance("2.10", "Taux de fréquentation scolaire", "NIVEAU PRIMAIRE", "NIVEAU SECONDAIRE",
               _PRI, "primary", "6-11"),
    attendance("2.10", "Taux de fréquentation scolaire", "NIVEAU SECONDAIRE", "NIVEAU PRIMAIRE",
               _SEC, "secondary", "12-18"),
    resp_attainment("3.2.1", "Niveau d’instruction : Femme", "female", "Women age 15-49"),
    resp_attainment("3.2.2", "Niveau d’instruction : Homme", "male", "Men age 15-49"),
    literacy("3.3.1", "Alphabétisation : Femme", "female", "Women age 15-49"),
    literacy("3.3.2", "Alphabétisation : Homme", "male", "Men age 15-49"),
]
for _s in SPECS[2:4]:
    _s.age_group = "6-24"
SUBS = [OMITTED_A, FOOTNOTE_A] + MEN_SUBS


def parse(local_path: str):
    pages, mod = health_pages("cote_divoire_dhs_2021", local_path)
    return parse_pages(pages, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD, subs=SUBS,
                       headings=mod.HEADINGS, wrapped=mod.WRAPPED)


PARSERS = {"cote_divoire_dhs_2021_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Cote_dIvoire/cote_divoire_dhs_2021_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 69.2,
    ("gross_attendance_ratio", "primary", _PRI): 92.8,
    ("net_attendance_ratio", "secondary", _SEC): 46.3,
    ("gross_attendance_ratio", "secondary", _SEC): 70.5,
    ("median_years_schooling", "all", "De facto female household population age 6 and over", "female"): 1.2,
    ("median_years_schooling", "all", "De facto male household population age 6 and over", "male"): 3.3,
    ("median_years_schooling", "all", "De facto female household population age 6-24", "female"): 2.7,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 49.3,
    ("attainment", "all", "Men age 15-49", "male", "No education"): 33.9,
    ("literacy_rate", "all", "Women age 15-49", "female"): 44.6,
    ("literacy_rate", "all", "Men age 15-49", "male"): 64.6,
    ("literacy_rate", "all", "Men age 15-59", "male"): 62.8,
}
