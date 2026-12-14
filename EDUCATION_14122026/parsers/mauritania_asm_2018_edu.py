"""Mauritania Annuaire Statistique 2018 (Office National de la Statistique, now
ANSADE), chapter 5 EDUCATION -> education rows for school years
2013-2014, 2014-2015, 2015-2016 ONLY (the other years it prints come from
the 2019 edition; overlapping years are identical across editions).
Fundamental-education GER, NER, gross intake ratio to 1AF, retention to 6AF (survival_rate) and repetition
rate by sex; pupils by sex in fundamental and secondary education (boys + girls
checked against the total). See _mr_edu for the shared rules.
"""
from __future__ import annotations

from indicators.education.parsers import _mr_edu as M

KEEP = {'2014', '2015', '2013'}


def parse(local_path: str):
    return M.parse_edition(local_path, KEEP, "Annuaire Statistique 2018")


PARSERS = {"mauritania_asm_2018_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Mauritania/mauritania_annuaire_statistique_2018.pdf"
CHECKS = {
    ("enrolment", "primary", M.POP_PRI, "total", "Total", "2013"): 592249,
    ("survival_rate", "primary", M.RATES["Taux de retention"][1], "total", "Total", "2014"): 68.8,
}
