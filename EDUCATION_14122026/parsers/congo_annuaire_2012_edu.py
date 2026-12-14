"""Congo INS, Annuaire statistique du Congo 2012, chapter 3.2 (education) ->
education rows: Tableau 3.2.17 (taux brut de scolarisation by cycle and sex,
2007/08-2011/12) and Tableau 3.2.20 (taux de rétention, primaire and collège,
2007/08-2011/12). Shared rules in _congo_annuaire_edu.

Added 2026-12-12: exam pass rates (Tableau 3.2.16 general -- CEPE, BEPC,
BACCALAUREAT; Tableau 3.2.27 technical -- vocational-school exit exams, BET,
technical BACCALAUREAT) for 2007/08 and 2008/09 only: later years are taken
from the 2014 edition, which revises the technical rates slightly (2009/10
vocational 35,90 -> 35,87). WITHHELD: technical vocational-school exit exam
2007/08 -- 28 489 admitted against 4 906 presented, so its 58,10 % cannot be
reconciled with its own counts. Tableau 3.2.19: taux brut d'admission
(gross intake ratio to the first grade) of primaire, collège, lycée, 2010/11
and 2011/12 (not printed in the 2014 edition)."""
from __future__ import annotations

import pandas as pd

from . import _congo_annuaire_edu as C

_PRI = "Population of official primaire school age"


_EARLY = ("2007/2008", "2008/2009")   # later years come from the 2014 edition


def parse(local_path: str):
    df = C.parse(local_path, r"^Tableau 3\.2\.17 : Evolution du taux brut de scolarisation",
                 r"^Tableau 3\.2\.20 : Evolution du taux de retention", "Tableau 3.2.17",
                 "Tableau 3.2.20", (160, 185))
    texts = C.texts_of(local_path, (160, 185))
    gen, _ = C.parse_exams(texts, r"^Tableau 3\.2\.16 : Résultats aux examens", "Tableau 3.2.16",
                           C.EXAMS_GENERAL, _EARLY, "enseignement général")
    tech, withheld = C.parse_exams(texts, r"^Tableau 3\.2\.27 : Evolution des résultats aux examens",
                                   "Tableau 3.2.27", C.EXAMS_TECH, _EARLY, "enseignement technique")
    if withheld != [("Examens de sortie des écoles professionnelles", "2007/2008")]:
        raise ValueError(f"unexpected withheld exam cells {withheld}")
    tba = C.parse_tba(texts, r"^Tableau 3\.2\.19 : Evolution du taux brut d'admission", "Tableau 3.2.19")
    return pd.concat([df, pd.DataFrame(gen + tech + tba)], ignore_index=True)


PARSERS = {"congo_annuaire_2012_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Congo/congo_annuaire_statistique_2012.pdf"
CHECKS = {
    ("exam_pass_rate", "primary", "Candidates sitting the CEPE (enseignement général)", "total", "CEPE", "2007"): 73.23,
    ("exam_pass_rate", "tvet", "Candidates sitting the BET (enseignement technique)", "total", "BET", "2008"): 61.3,
    ("gross_intake_ratio_first_grade", "primary",
     "Children of the official entry age for the first grade of primaire", "total", "Total", "2011"): 104.2,
    ("gross_enrolment_ratio", "primary", _PRI, "total", "Total", "2007"): 107.89,
    ("gross_enrolment_ratio", "upper_secondary", "Population of official lycée school age",
     "female", "Total", "2008"): 16.78,
    ("survival_rate", "primary", "Pupils of a primaire cohort (taux de rétention to the last grade)",
     "total", "Total", "2010"): 85.12,
}
