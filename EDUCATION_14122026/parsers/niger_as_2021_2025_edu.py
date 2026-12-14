"""Niger, INS Annuaire statistique 2021-2025 (newest edition), education
chapter 14 -> education rows, school years 2020-2021 to 2024-2025.

Read through _ne_as (see there for rules): primary indicators (Tableau 14.09:
gross / net enrolment ratio, completion rate by sex, enrolled pupils),
secondary enrolment by cycle and sex (14.10), lower-secondary indicators
(14.17: GER, NER, completion). WITHHELD: Tableau 14.18 (upper secondary) as a
whole -- its "population scolarisée (17-19 ans)" has 22 girls against 15,921
boys and its gross enrolment ratios read 194-235 %, so the table is
self-contradictory; the primary NER 2021-2022 (total 64.44 outside boys 57.19 /
girls 61.0); the first-cycle enrolment block, whose 2022-2023 boys' figure is
printed "3 56 821".
Added 2026-12-12: gross / net intake rates (primary, lower secondary),
pupils per class and per teacher (pre-school and primary establishment tables
14.01 / 14.02, Total rows), BEPC pass rates by sex and region (14.14, sessions
2021-2025; Agadez 2021 withheld -- total 24.73 above both sexes 24.02 / 18.11)
and baccalauréat général / du technicien pass rates (14.19 / 14.20, '% admis'
of the Ensemble block).
"""
from __future__ import annotations

import pandas as pd

from indicators.education.parsers import _ne_as as N

EDITION = "INS Annuaire statistique 2021-2025"


def parse(local_path: str) -> pd.DataFrame:
    rows, _ = N.parse_edition(local_path, EDITION, max_period=None,
                              primary=r"Indicateursdel.Enseignementdupremierdegr",
                              secondary_counts=r"seconddegr.*Evolutiondeseffectifs",
                              lower=r"seconddegr.*\(1ercycle\)", upper=None,
    ratios=[(r"Enseignementpré-?scolaire", "pre_primary"), (r"Enseignementdupremierd[ée]gr.\(primaire\)", "primary")],
                              exam_max=9999, bac=True)
    return pd.DataFrame(rows)


PARSERS = {"niger_as_2021_2025_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Niger/niger_annuaire_statistique_2021_2025.pdf"
CHECKS = {
    ("gross_enrolment_ratio", "primary", "School-age population (primary)", "total", "Total", "2020"): 68.31,
    ("gross_intake_ratio_first_grade", "primary", "Entry-age population (primary)", "total", "Total", "2020"): 74.74,
    ("pupils_per_class", "primary", "Pupils per class, primary", "total", "Total", "2024"): 48,
    ("exam_pass_rate", "all", "Candidates sitting the BEPC", "total", "BEPC", "2023"): 57.47,
    ("exam_pass_rate", "all", "Candidates sitting the Baccalauréat général", "total", "Baccalauréat général", "2021"): 21.8,
    ("completion_rate", "primary", "Completion (primary)", "female", "Total", "2024"): 41.9,
    ("gross_enrolment_ratio", "lower_secondary", "School-age population (lower secondary (CEG, 13-16))", "total", "Total", "2020"): 29.3,
    ("enrolment", "primary", "Pupils enrolled in primary education", "male", "Total", "2020"): 1490055,
}
