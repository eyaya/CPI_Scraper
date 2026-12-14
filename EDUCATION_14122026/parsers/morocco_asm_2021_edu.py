"""HCP Annuaire statistique du Maroc, 2021 edition (Excel, RAR archive at
hcp.ma/file/248147/), chapter Enseignement, "Données générales" sheets -> education
rows (enrolment) for school years 2018-2019, 2019-2020, 2020-2021 ONLY:
the other years this edition prints are read from a later edition. Public
primary, secondary collégial and secondary qualifiant pupils (total and girls,
"Urbain + Rural" and "Milieu rural"); pre-school pupils by type + Total where
the edition prints a Total row. See _ma_edu for the shared rules.
"""
from __future__ import annotations

from indicators.education.parsers import _ma_edu as M

KEEP = {'2019', '2020', '2018'}


def parse(local_path: str):
    return M.parse_edition(local_path, KEEP, "Annuaire statistique du Maroc 2021")


PARSERS = {"morocco_asm_2021_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Morocco/morocco_annuaire_statistique_2021.rar"
CHECKS = {
    ("enrolment", "upper_secondary", M.POP['upper_secondary'][1], "total", "Total", "2020"): 1052774,
    ("enrolment", "pre_primary", M.POP['pre_primary'][1], "total", "Total", "2020"): 875313,
}
