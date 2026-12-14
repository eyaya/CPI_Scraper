"""Tunisia INS statistics page 84, "Etudiants réguliers inscrits" (source:
Ministère de l'Enseignement Supérieur et de la Recherche Scientifique),
2014-2022, by field of study -> education rows (enrolment, tertiary; category =
the field as printed, both sexes). The page prints NO total row, so no
"Total" category is emitted and none is summed. Graduates (same page) are not
a schema topic. See _tn_edu.
"""
from __future__ import annotations

import pandas as pd

from indicators.education.parsers import _tn_edu as T

POP = "Regular students enrolled in higher education, by field of study"


def parse(local_path: str):
    years, rows = T.series(T.page_lines(local_path), "Etudiants réguliers inscrits")
    if len(rows) < 15:
        raise ValueError(f"tertiary fields: only {len(rows)} rows")
    out = [T.rec("tertiary", POP, "total", y, v, "INS statistiques/84", category=field)
           for field, vals in rows.items() for y, v in zip(years, vals)]
    return pd.DataFrame(out)


PARSERS = {"tunisia_ins_tertiary_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Tunisia/tunisia_ins_statistiques_84.html"
CHECKS = {
    ("enrolment", "tertiary", POP, "total", "Santé", "2014"): 20529,
    ("enrolment", "tertiary", POP, "total", "Arts", "2022"): 13002,
}
