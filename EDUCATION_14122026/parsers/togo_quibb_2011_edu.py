"""Togo QUIBB 2011 (DGSCN, final report) -> education rows.

  Tableau 3.1  literacy rate (15+) by sex and by age group x sex (printed
               column-wise: six age labels, then the male, female and
               Ensemble columns);
  Tableau 3.2  (annex) literacy rate and primary / secondary net attendance
               rates, Ensemble, Urbain / Rural, the six regions (Maritime,
               Plateaux, Centrale, Kara, Savanes, Lomé), Masculin / Féminin
               (see _tg_quibb).
Checks: Tableau 3.2's Ensemble / Masculin / Féminin literacy equal Tableau 3.1.
"""
from __future__ import annotations

import pandas as pd

from indicators.education.parsers import _tg_quibb as Q

SURVEY, PERIOD = "Togo QUIBB 2011", "2011"
_REGIONS = ("Maritime", "Plateaux", "Centrale", "Kara", "Savanes", "Lomé")
_AGES = ("15-19", "20-29", "30-39", "40-49", "50-59", "60+")


def parse(local_path: str) -> pd.DataFrame:
    doc, pages = Q.tokens(local_path)
    rows = []
    c = Q.page_with(pages, r"^Tableau 3\.1 : Taux d", 10)
    s = next(i for i, x in enumerate(c) if x.startswith("Tableau 3.1"))
    nat_v, _ = Q.row_values(c, "Ensemble", 3, s)
    nat = dict(zip(("male", "female", "total"), nat_v))
    for sex, v in nat.items():
        rows.append(Q.rec(SURVEY, PERIOD, "literacy_rate", sex, "total", "Total", v, "Tableau 3.1"))
    k = c.index("60 ans ou plus", s) + 1
    vals = [float(x.replace(",", ".")) for x in c[k:k + 18]]
    for si, sex in enumerate(("male", "female", "total")):
        for ai, band in enumerate(_AGES):
            r = Q.rec(SURVEY, PERIOD, "literacy_rate", sex, "total", "Total", vals[6 * si + ai], "Tableau 3.1")
            r.update(breakdown="age", breakdown_label="Tranche d'âge", characteristic=band, age_group=band)
            rows.append(r)
    c = Q.page_with(pages, r"^Tableau 3\.2 : Indicateurs d", 50)
    s = next(i for i, x in enumerate(c) if x.startswith("Tableau 3.2"))
    got = {}
    spec = ([("Ensemble", "total", "Total", "total"), ("Urbain", "residence", "Urbain", "total"),
             ("Rural", "residence", "Rural", "total")]
            + [(r, "region", r, "total") for r in _REGIONS]
            + [("Masculin", "total", "Total", "male"), ("Féminin", "total", "Total", "female")])
    for lab, br, char, sex in spec:
        v, _ = Q.row_values(c, lab, 7, s)
        got[(char, sex)] = v
        for key, kk in (("literacy_rate", 0), ("nar_primary", 2), ("nar_secondary", 5)):
            if key == "literacy_rate" and br == "total":
                continue
            rows.append(Q.rec(SURVEY, PERIOD, key, sex, br, char, v[kk], "Tableau 3.2"))
    for sex in ("total", "male", "female"):
        if got[("Total", sex)][0] != nat[sex]:
            raise ValueError(f"literacy {sex}: 3.2 {got[('Total', sex)][0]} != 3.1 {nat[sex]}")
    return pd.DataFrame(rows)


PARSERS = {"togo_quibb_2011_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Togo/togo_quibb_2011_rapport.pdf"
CHECKS = {
    ("literacy_rate", "all", "Population aged 15 and over"): 60.3,
    ("literacy_rate", "all", "Population aged 15 and over", "male"): 74.0,
    ("net_attendance_ratio", "primary", "Children aged 6-11 attending primary school"): 81.8,
    ("net_attendance_ratio", "secondary", "Children aged 12-18 attending secondary school"): 41.0,
    ("net_attendance_ratio", "primary", "Children aged 6-11 attending primary school", "female"): 79.0,
}
