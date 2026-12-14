"""Guinea DHS 2024-25 final report (INS, with ICF) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Guinea/
guinea_dhs_2024_final_report.pdf, INS's own file), read in place through
`discover: shared_copy` with the health module's page reader. Fieldwork
2024-2025 -> period 2024, reference_period "2024/25".

DHS-8 layout, French, every background characteristic as printed:
  2.9.1a / 2.9.2a  attainment of the de facto household population age 6+
                   (female / male): 7-category distribution + median years
  2.9.1b / 2.9.2b  the same for the household population age 5+
  3.2.1 / 3.2.2    attainment of women / men 15-49 (+ men 15-59 extension rows)
  3.3.1 / 3.3.2    literacy of women / men 15-49 (+ men 15-59)
  21.3             NAR / GAR by sex + GPIs, NIVEAU PRIMAIRE (6-11) and NIVEAU
                   SECONDAIRE (12-18) (in this round the attendance tables sit in
                   chapter 21, "Situation des enfants de moins de 18 ans")
  21.4.1           participation in organised learning (adjusted NAR) at age 5
  21.4.2           the same for children age 3-5
  21.5             % of children age 6 attending primary school

`category` carries the English DHS category name (see _frwest_edu); labels are
as printed. "a" (median not computed) is not emitted.

NOT IN THIS ROUND: out-of-school, completion and learning outcomes (not
tabulated by DHS-8).
"""
from __future__ import annotations

from ._frwest_edu import (ECE, FOOTNOTE_A, MEN_SUBS, OMITTED_A, TableSpec, attendance, ecol, health_pages,
                          hh_attainment, literacy, organised_learning, parse_pages, pri,
                          resp_attainment, sec)

SURVEY = "Guinea DHS 2024"
PERIOD = "2024"
REFERENCE_PERIOD = "2024/25"
_PRI, _SEC = pri("6-11"), sec("12-18")
_ECE35 = "Children age 3-5 at the beginning of the school year"
_SIX = "Children age 6"

_HH = "Niveau d’instruction de la population des ménages"
SPECS = [
    hh_attainment("2.9.1a", "female", _HH, "De facto female household population age 6 and over"),
    hh_attainment("2.9.2a", "male", _HH, "De facto male household population age 6 and over"),
    hh_attainment("2.9.1b", "female", _HH, "De facto female household population age 5 and over"),
    hh_attainment("2.9.2b", "male", _HH, "De facto male household population age 5 and over"),
    resp_attainment("3.2.1", "Niveau d’instruction : Femme", "female", "Women age 15-49"),
    resp_attainment("3.2.2", "Niveau d’instruction : Homme", "male", "Men age 15-49"),
    literacy("3.3.1", "Alphabétisation : Femme", "female", "Women age 15-49"),
    literacy("3.3.2", "Alphabétisation : Homme", "male", "Men age 15-49"),
    attendance("21.3", "Taux de fréquentation scolaire", "NIVEAU PRIMAIRE", "NIVEAU SECONDAIRE",
               _PRI, "primary", "6-11"),
    attendance("21.3", "Taux de fréquentation scolaire", "NIVEAU SECONDAIRE", "NIVEAU PRIMAIRE",
               _SEC, "secondary", "12-18"),
    organised_learning("21.4.1", "Taux de participation dans des activités d’apprentissage"),
    organised_learning("21.4.2", "Taux de participation dans des activités d’apprentissage"),
    TableSpec("21.5", "Taux de fréquentation à l’école", 2,
              [ecol(0, "current_attendance", category="Primary school", base=1)],
              population=_SIX, age_group="6"),
]
for _s in SPECS[2:4]:
    _s.age_group = "5+"
SPECS[11].population, SPECS[11].age_group = _ECE35, "3-5"
SUBS = [OMITTED_A, FOOTNOTE_A] + MEN_SUBS + [
    # chapter-21 running footer: its "18" defeats the engine's footer rule
    (r"^\d{3} • Situation des enfants de moins de 18 ans$", "Note : (page footer)"),
]


def parse(local_path: str):
    pages, mod = health_pages("guinea_dhs_2024", local_path)
    return parse_pages(pages, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD, subs=SUBS,
                       headings=mod.HEADINGS, wrapped=mod.WRAPPED)


PARSERS = {"guinea_dhs_2024_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Guinea/guinea_dhs_2024_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 65.1,
    ("gross_attendance_ratio", "primary", _PRI): 97.0,
    ("net_attendance_ratio", "secondary", _SEC): 25.0,
    ("gross_attendance_ratio", "secondary", _SEC): 34.6,
    ("early_learning_participation", "pre_primary", ECE): 46.0,
    ("early_learning_participation", "pre_primary", _ECE35): 27.1,
    ("current_attendance", "all", _SIX, "total", "Primary school"): 47.0,
    ("median_years_schooling", "all", "De facto male household population age 6 and over", "male"): 0.7,
    ("attainment", "all", "De facto female household population age 6 and over", "female", "No education"): 56.3,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 62.4,
    ("attainment", "all", "Men age 15-49", "male", "No education"): 41.8,
    ("literacy_rate", "all", "Women age 15-49", "female"): 27.3,
    ("literacy_rate", "all", "Men age 15-49", "male"): 49.2,
    ("literacy_rate", "all", "Men age 15-59", "male"): 46.2,
}
