"""HCP Annuaire statistique du Maroc, 2015 edition (Excel, RAR archive at
hcp.ma/file/247155/), chapter Enseignement, "Données générales" sheets -> education
rows (enrolment) for school years 2012-2013, 2013-2014 ONLY:
the other years this edition prints are read from a later edition. Public
primary, secondary collégial and secondary qualifiant pupils (total and girls,
"Urbain + Rural" and "Milieu rural"); pre-school pupils by type + Total where
the edition prints a Total row. See _ma_edu for the shared rules.
"""
from __future__ import annotations

from indicators.education.parsers import _ma_edu as M

KEEP = {'2013', '2012'}


def parse(local_path: str):
    return M.parse_edition(local_path, KEEP, "Annuaire statistique du Maroc 2015")


PARSERS = {"morocco_asm_2015_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Morocco/morocco_annuaire_statistique_2015.rar"
CHECKS = {
    ("enrolment", "primary", M.POP['primary'][1], "total", "Total", "2012"): 3475190,
    ("enrolment", "upper_secondary", M.POP['upper_secondary'][1], "total", "Total", "2013"): 905309,
}
