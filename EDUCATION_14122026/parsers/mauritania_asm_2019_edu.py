"""Mauritania Annuaire Statistique 2019 (Office National de la Statistique, now
ANSADE), chapter 5 EDUCATION -> education rows for school years
2016-2017, 2017-2018, 2018-2019 ONLY (the other years it prints come from
no later edition online; overlapping years are identical across editions).
Fundamental-education GER, NER, gross intake ratio to 1AF, retention to 6AF (survival_rate) and repetition
rate by sex; pupils by sex in fundamental and secondary education (boys + girls
checked against the total). See _mr_edu for the shared rules.
"""
from __future__ import annotations

from indicators.education.parsers import _mr_edu as M

KEEP = {'2016', '2018', '2017'}


def parse(local_path: str):
    return M.parse_edition(local_path, KEEP, "Annuaire Statistique 2019")


PARSERS = {"mauritania_asm_2019_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Mauritania/mauritania_annuaire_statistique_2019.pdf"
CHECKS = {
    ("gross_intake_ratio_first_grade", "primary", M.RATES["Taux brut d'admission"][1], "total", "Total", "2018"): 99.3,
    ("enrolment", "primary", M.POP_PRI, "total", "Total", "2018"): 677516,
    ("enrolment", "secondary", M.POP_SEC, "total", "Total", "2018"): 258591,
    ("gross_enrolment_ratio", "primary", M.RATES["Taux brut de scolarisation"][1], "total", "Total", "2018"): 103.7,
    ("net_enrolment_ratio", "primary", M.RATES["Taux net de scolarisation"][1], "female", "Total", "2016"): 81.8,
}
