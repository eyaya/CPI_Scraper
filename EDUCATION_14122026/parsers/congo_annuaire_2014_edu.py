"""Congo INS, Annuaire statistique du Congo 2014, chapter 3.2 (education) ->
education rows: Tableau 3.2.10 (taux brut de scolarisation by cycle and sex,
2009/10-2013/14) and Tableau 3.2.12 (taux de rétention, primaire and collège).
Rows printing fewer cells than years (préscolaire garçon / fille) are withheld.
Shared rules in _congo_annuaire_edu.

Added 2026-12-12: exam pass rates 2009/10-2013/14, Tableau 3.2.7 (general:
CEPE, BEPC, BACCALAUREAT) and 3.2.20 (technical: vocational-school exit
exams, BET, technical BACCALAUREAT). Columns 2012/2013 and 2013/2014 of
Tableau 3.2.7 and the CEPE 2010/11-2011/12 counts are marked "** données
partielles" -- flagged."""
from __future__ import annotations

import pandas as pd

from . import _congo_annuaire_edu as C

_PRI = "Population of official primaire school age"


_YEARS = ("2009/2010", "2010/2011", "2011/2012", "2012/2013", "2013/2014")


def parse(local_path: str):
    df = C.parse(local_path, r"^Tableau 3\.2\.10 : Evolution du taux brut de scolarisation",
                 r"^Tableau 3\.2\.12 : Evolution du taux de retention", "Tableau 3.2.10",
                 "Tableau 3.2.12", (170, 195))
    texts = C.texts_of(local_path, (170, 195))
    gen, w1 = C.parse_exams(texts, r"^Tableau 3\.2\.7 : Résultats aux examens", "Tableau 3.2.7",
                            C.EXAMS_GENERAL, _YEARS, "enseignement général")
    tech, w2 = C.parse_exams(texts, r"^Tableau 3\.2\.20 : Evolution des résultats aux examens",
                             "Tableau 3.2.20", C.EXAMS_TECH, _YEARS, "enseignement technique")
    if w1 or w2:
        raise ValueError(f"unexpected withheld exam cells {w1 + w2}")
    return pd.concat([df, pd.DataFrame(gen + tech)], ignore_index=True)


PARSERS = {"congo_annuaire_2014_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Congo/congo_annuaire_statistique_2014.pdf"
CHECKS = {
    ("exam_pass_rate", "upper_secondary", "Candidates sitting the BACCALAUREAT (enseignement général)",
     "total", "BACCALAUREAT", "2011"): 17.27,
    ("exam_pass_rate", "tvet", "Candidates sitting the BACCALAUREAT (enseignement technique)",
     "total", "BACCALAUREAT", "2013"): 27.12,
    ("gross_enrolment_ratio", "primary", _PRI, "total", "Total", "2013"): 172.09,
    ("gross_enrolment_ratio", "primary", _PRI, "female", "Total", "2012"): 94.01,
    ("gross_enrolment_ratio", "upper_secondary", "Population of official lycée school age",
     "total", "Total", "2012"): 18.74,
}
