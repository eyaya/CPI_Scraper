"""HCP Annuaire statistique du Maroc, 2011 edition (Excel, RAR archive at
hcp.ma/file/247151/), chapter Enseignement, "Données générales" sheets -> education
rows (enrolment) for school years 2008-2009, 2009-2010 ONLY:
the other years this edition prints are read from a later edition. Public
primary, secondary collégial and secondary qualifiant pupils (total and girls,
"Urbain + Rural" and "Milieu rural"); pre-school pupils by type + Total where
the edition prints a Total row. See _ma_edu for the shared rules.
"""
from __future__ import annotations

from indicators.education.parsers import _ma_edu as M

KEEP = {'2008', '2009'}


def parse(local_path: str):
    return M.parse_edition(local_path, KEEP, "Annuaire statistique du Maroc 2011")


PARSERS = {"morocco_asm_2011_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Morocco/morocco_annuaire_statistique_2011.rar"
CHECKS = {
    ("enrolment", "primary", M.POP['primary'][1], "total", "Total", "2009"): 3518753,
    ("enrolment", "upper_secondary", M.POP['upper_secondary'][1], "total", "Total", "2008"): 731203,
}
