"""Algeria ONS "Elèves et étudiants inscrits entre 2000-2005" -> education
rows (national enrolment, school years 2000/01-2004/05).

This file keeps the pre-2003/04 wording for every year -- "1er et 2ème
cycles" and "3ème cycle" of the enseignement fondamental -- so those go to
their own populations (fond12 / fond3 / fond_all in _dz_edu), not to
primary / middle. Secondary enrolment with the girls' percentage; MESRS
graduation and post-graduation enrolment. UFC, hors-MESRS and graduates are
not read. Check: 1st-2nd + 3rd cycle = printed fondamental total each year.
"""
from __future__ import annotations

import fitz
import pandas as pd

from indicators.education.parsers import _dz_edu as D

_YEARS = ("2000/01", "2001/02", "2002/03", "2003/04", "2004/05")
_TABLE = "ONS, Elèves et étudiants inscrits entre 2000-2005"


def parse(local_path: str) -> pd.DataFrame:
    fitz.TOOLS.mupdf_display_errors(False)
    tok = [l.strip() for p in fitz.open(local_path) for l in p.get_text().splitlines() if l.strip()]
    rows, got = [], {}
    for key, label in (("fond12", "1er et 2ème"), ("fond3", "3ème"),
                       ("fond_all", "Total  des élèves du fondamental"),
                       ("upper_secondary", "Elèves inscrits"),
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
        if got["fond12"][j] + got["fond3"][j] != got["fond_all"][j]:
            raise ValueError(f"fondamental cycles != total in {_YEARS[j]}")
    return pd.DataFrame(rows)


PARSERS = {"algeria_ons_2000_2005_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Algeria/algeria_ons_eleves_inscrits_2000_2005.pdf"
CHECKS = {
    ("enrolment", "primary", D.POP["fond12"], "total", "Total", "2000"): 4720950,
    ("enrolment", "upper_secondary", D.POP["upper_secondary"], "total", "Total", "2004"): 1123123,
    ("enrolment", "tertiary", D.POP["tertiary"], "total", "Total", "2003"): 622980,
}
