"""Algeria ONS "Elèves et étudiants inscrits entre 2006 - 2010" -> education
rows (national enrolment, school years 2006/07-2009/10).

Primary, middle, primary+middle total and secondary enrolment with the girls'
percentage of pupils; MESRS graduation and post-graduation enrolment. The
UFC (continuing-education university), out-of-MESRS institutions and graduate
counts are not read (graduates are not a schema topic; UFC / hors MESRS are
outside the yearbook's own "Enseignement supérieur" definition). Checks:
primary + middle = printed total in every year. See _dz_edu for shared rules.
"""
from __future__ import annotations

import fitz
import pandas as pd

from indicators.education.parsers import _dz_edu as D

_YEARS = ("2006/07", "2007/08", "2008/09", "2009/10")
_TABLE = "ONS, Elèves et étudiants inscrits entre 2006-2010"


def parse(local_path: str) -> pd.DataFrame:
    fitz.TOOLS.mupdf_display_errors(False)
    tok = [l.strip() for p in fitz.open(local_path) for l in p.get_text().splitlines() if l.strip()]
    rows, got = [], {}
    for key, label in (("primary", "Enseignement  Primaire"), ("lower_secondary", "Enseignement  Moyen"),
                       ("prim_moy", "Total"), ("upper_secondary", "Elèves inscrits"),
                       ("tertiary", "- Inscrits en graduation"),
                       ("postgrad", "- Inscrits en post")):
        i = next(k for k, t in enumerate(tok) if t.startswith(label))
        counts, pcts = D.series(tok, i + 1, len(_YEARS))
        if len(counts) != len(_YEARS):
            raise ValueError(f"{label}: {counts}")
        got[key] = counts
        for j, ay in enumerate(_YEARS):
            rows.append(D.rec(key, "total", "Total country", ay, "count", counts[j], _TABLE))
            if pcts:
                rows.append(D.rec(key, "female", "Total country", ay, "share", pcts[j], _TABLE))
    for j in range(len(_YEARS)):
        if got["primary"][j] + got["lower_secondary"][j] != got["prim_moy"][j]:
            raise ValueError(f"primary + middle != total in {_YEARS[j]}")
    return pd.DataFrame(rows)


PARSERS = {"algeria_ons_2006_2010_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Algeria/algeria_ons_eleves_inscrits_2006_2010.pdf"
CHECKS = {
    ("enrolment", "primary", D.POP["primary"], "total", "Total", "2006"): 4078954,
    ("enrolment", "upper_secondary", D.POP["upper_secondary"], "total", "Total", "2009"): 1171180,
    ("enrolment", "tertiary", D.POP["tertiary"], "total", "Total", "2008"): 1048899,
    ("enrolment", "lower_secondary", D.POP["lower_secondary"] + " (girls as % of all pupils)",
     "female", "Total", "2007"): 49.33,
}
