"""HCP Annuaire statistique du Maroc, 2025 edition (Excel, ZIP archive at
hcp.ma/file/248151/), chapter Enseignement, "Données générales" sheets -> education
rows (enrolment) for school years 2021-2022, 2022-2023, 2023-2024, 2024-2025 ONLY:
the other years this edition prints are read from a later edition. Public
primary, secondary collégial and secondary qualifiant pupils (total and girls,
"Urbain + Rural" and "Milieu rural"); pre-school pupils by type + Total where
the edition prints a Total row. See _ma_edu for the shared rules.
"""
from __future__ import annotations

from indicators.education.parsers import _ma_edu as M

KEEP = {'2022', '2023', '2024', '2021'}


def parse(local_path: str):
    return M.parse_edition(local_path, KEEP, "Annuaire statistique du Maroc 2025")


PARSERS = {"morocco_asm_2025_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Morocco/morocco_annuaire_statistique_2025.zip"
CHECKS = {
    ("new_entrants_first_grade", "primary", M.NEW1, "total", "Total", "2024"): 517676,
    ("exam_pass_rate", "primary", "Candidates sitting the Examen de la 6ème année du primaire", "total", "Examen de la 6ème année du primaire", "2023"): 96.5,
    ("enrolment", "primary", M.POP['primary'][1], "total", "Total", "2024"): 3643498,
    ("enrolment", "primary", M.POP['primary'][1], "female", "Total", "2024"): 1753739,
    ("enrolment", "lower_secondary", M.POP['lower_secondary'][1], "total", "Total", "2021"): 1781047,
    ("enrolment", "pre_primary", M.POP['pre_primary'][1], "total", "Total", "2024"): 943122,
}
