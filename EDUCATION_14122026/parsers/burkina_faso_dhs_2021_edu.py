"""Burkina Faso DHS 2021 final report (INSD, with ICF) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/
Burkina_Faso/burkina_faso_dhs_2021_final_report.pdf, INSD's own file via its
Wayback `id_` capture), read in place through `discover: shared_copy` with the
health module's page reader (indicators/health/parsers/burkina_faso_dhs_2021.py)
so its label re-joins apply. Fieldwork July - December 2021 -> period 2021.

DHS-8 layout, French, every background characteristic as printed:
  2.11.1 / 2.11.2  attainment of the de facto household population age 6+ (female /
                   male): 7-category distribution + median years completed
  2.12             NAR / GAR by sex + GPIs, NIVEAU PRIMAIRE (6-11) and NIVEAU
                   SECONDAIRE (12-18) sections
  2.13             participation in organised learning (adjusted NAR) at age 5
  3.2.1 / 3.2.2    attainment of women / men 15-49 (+ men 15-59 extension rows)
  3.3.1 / 3.3.2    literacy of women / men 15-49 (+ men 15-59)

`category` carries the English DHS category name (see _frwest_edu); labels are
as printed. "a" (median not computed, >50% completed 0 years) is not emitted.

NOT IN THIS ROUND: out-of-school, completion and learning-outcome rates (DHS-8
does not tabulate them).
"""
from __future__ import annotations

from ._frwest_edu import (ECE, FOOTNOTE_A, MEN_SUBS, OMITTED_A, attendance, health_pages, hh_attainment,
                          literacy, organised_learning, parse_pages, pri, resp_attainment, sec)

SURVEY = "Burkina Faso DHS 2021"
PERIOD = "2021"
REFERENCE_PERIOD = "2021"
_PRI, _SEC = pri("6-11"), sec("12-18")

SPECS = [
    hh_attainment("2.11.1", "female", "Niveau d’instruction de la population des ménages : Femme",
                  "De facto female household population age 6 and over"),
    hh_attainment("2.11.2", "male", "Niveau d’instruction de la population des ménages : Homme",
                  "De facto male household population age 6 and over"),
    attendance("2.12", "Taux de fréquentation scolaire", "NIVEAU PRIMAIRE", "NIVEAU SECONDAIRE",
               _PRI, "primary", "6-11"),
    attendance("2.12", "Taux de fréquentation scolaire", "NIVEAU SECONDAIRE", "NIVEAU PRIMAIRE",
               _SEC, "secondary", "12-18"),
    organised_learning("2.13", "Taux de participation dans des activités d’apprentissage"),
    resp_attainment("3.2.1", "Niveau d’instruction : Femme", "female", "Women age 15-49"),
    resp_attainment("3.2.2", "Niveau d’instruction : Homme", "male", "Men age 15-49"),
    literacy("3.3.1", "Alphabétisation : Femme", "female", "Women age 15-49"),
    literacy("3.3.2", "Alphabétisation : Homme", "male", "Men age 15-49"),
]
SUBS = [OMITTED_A, FOOTNOTE_A] + MEN_SUBS


def parse(local_path: str):
    pages, mod = health_pages("burkina_faso_dhs_2021", local_path)
    return parse_pages(pages, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD, subs=SUBS,
                       headings=mod.HEADINGS, wrapped=mod.WRAPPED)


PARSERS = {"burkina_faso_dhs_2021_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Burkina_Faso/burkina_faso_dhs_2021_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 60.9,
    ("gross_attendance_ratio", "primary", _PRI): 82.1,
    ("net_attendance_ratio", "secondary", _SEC): 32.0,
    ("gross_attendance_ratio", "secondary", _SEC): 44.7,
    ("early_learning_participation", "pre_primary", ECE): 15.9,
    ("median_years_schooling", "all", "De facto male household population age 6 and over", "male"): 1.0,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 58.3,
    ("attainment", "all", "Men age 15-49", "male", "No education"): 45.2,
    ("literacy_rate", "all", "Women age 15-49", "female"): 38.6,
    ("literacy_rate", "all", "Men age 15-49", "male"): 52.0,
    ("literacy_rate", "all", "Men age 15-59", "male"): 48.6,
}
