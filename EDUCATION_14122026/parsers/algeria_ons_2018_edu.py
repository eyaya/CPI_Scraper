"""Algeria ONS Données Statistiques n. 871, "Les principaux indicateurs du
secteur de l'éducation nationale, année scolaire 2018-2019" -> education rows.

Enrolment by wilaya (48) and national TOTAL, both sexes and girls ("dont
Filles", a COUNT here -> sex female), school years 2015/16-2018/19:
  Tab 01 préparatoire (pre-primary), Tab 05 primaire, Tab 09 moyen,
  Tab 11 secondaire;
and Tab 06 new entrants to the 1st year of primary ("nouveaux élèves inscrits
en 1ère année"), same layout -> topic new_entrants_first_grade.
Checks: the 48 wilayas sum to the printed TOTAL in every column; the
2015/16 totals equal the yearbook n. 32 figures (same survey label, so the
overlapping year merges). NOT READ: grade breakdowns
(Tab 04, 08), teachers (no ratio printed, none derived), establishments.
See _dz_edu for shared rules.
"""
from __future__ import annotations

import re

import pdfplumber
import pandas as pd

from indicators.education.parsers import _dz_edu as D

_TABLES = {"01": "pre_primary", "05": "primary", "06": "new1", "09": "lower_secondary", "11": "upper_secondary"}
_YEARS = ("2015/16", "2016/17", "2017/18", "2018/19")
_ROW = re.compile(r"^(.+?)\s+((?:\d+\s+){7}\d+)$")


def parse(local_path: str) -> pd.DataFrame:
    with pdfplumber.open(local_path) as pdf:
        texts = [p.extract_text() or "" for p in pdf.pages]
    rows = []
    for tab, key in _TABLES.items():
        text = next(t for t in texts if re.search(rf"^Tab {tab} :", t, re.M))
        lines = text.splitlines()
        start = next(k for k, l in enumerate(lines) if re.match(rf"^Tab {tab} :", l))
        wil, total = [], None
        for l in lines[start + 1:]:
            m = _ROW.match(l.strip())
            if not m:
                continue
            name, nums = m.group(1).strip(), [int(x) for x in m.group(2).split()]
            if name.upper() == "TOTAL":
                total = nums
                break
            wil.append((name, nums))
        if total is None or len(wil) != 48:
            raise ValueError(f"Tab {tab}: {len(wil)} wilayas, total {total}")
        for c in range(8):
            if sum(n[c] for _, n in wil) != total[c]:
                raise ValueError(f"Tab {tab} column {c}: wilayas sum != TOTAL")
        topic = "new_entrants_first_grade" if key == "new1" else "enrolment"
        for name, nums in wil + [("Total country", total)]:
            for j, ay in enumerate(_YEARS):
                rows.append(D.rec(key, "total", name, ay, "count", nums[2 * j], f"ONS n. 871, Tab {tab}",
                                  topic=topic))
                rows.append(D.rec(key, "female", name, ay, "count", nums[2 * j + 1], f"ONS n. 871, Tab {tab}",
                                  topic=topic))
    return pd.DataFrame(rows)


PARSERS = {"algeria_ons_2018_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Algeria/algeria_ons_871_education_2018_2019.pdf"
CHECKS = {
    ("enrolment", "primary", D.POP["primary"], "total", "Total", "2018"): 4513749,
    ("enrolment", "primary", D.POP["primary"], "female", "Total", "2015"): 1946681,
    ("enrolment", "lower_secondary", D.POP["lower_secondary"], "total", "Total", "2017"): 2811648,
    ("enrolment", "upper_secondary", D.POP["upper_secondary"], "female", "Total", "2018"): 670240,
    ("enrolment", "pre_primary", D.POP["pre_primary"], "total", "Total", "2016"): 501398,
    ("new_entrants_first_grade", "primary", D.POP["new1"], "total", "Total", "2018"): 934521,
    ("new_entrants_first_grade", "primary", D.POP["new1"], "female", "Total", "2015"): 408538,
}
