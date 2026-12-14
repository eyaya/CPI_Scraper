"""HCP Annuaire statistique du Maroc, 2013 edition (Excel, RAR archive at
hcp.ma/file/247153/), chapter Enseignement, "Données générales" sheets -> education
rows (enrolment) for school years 2010-2011, 2011-2012 ONLY:
the other years this edition prints are read from a later edition. Public
primary, secondary collégial and secondary qualifiant pupils (total and girls,
"Urbain + Rural" and "Milieu rural"); pre-school pupils by type + Total where
the edition prints a Total row. See _ma_edu for the shared rules.
"""
from __future__ import annotations

from indicators.education.parsers import _ma_edu as M

KEEP = {'2011', '2010'}


def parse(local_path: str):
    return M.parse_edition(local_path, KEEP, "Annuaire statistique du Maroc 2013")


PARSERS = {"morocco_asm_2013_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Morocco/morocco_annuaire_statistique_2013.rar"
CHECKS = {
    ("new_entrants_first_grade", "primary", M.NEW1, "total", "Total", "2011"): 518680,
    ("enrolment", "primary", M.POP['primary'][1], "total", "Total", "2011"): 3500755,
    ("enrolment", "primary", M.POP['primary'][1], "total", "Total", "2010"): 3530458,
}
