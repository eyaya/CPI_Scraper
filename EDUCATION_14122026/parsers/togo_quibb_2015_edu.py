"""Togo QUIBB 2015 (INSEED, report April 2016) -> education rows.

  Tableau II-I  literacy rate (15+) by sex and by age group x sex;
  Annexe 2.1    literacy rate and primary / secondary net attendance rates,
                Ensemble, Urbain / Rural, Homme / Femme (see _tg_quibb).
The study domains (Grand Lomé / Autre Urbain / Milieu Rural) are not read:
"Milieu Rural" repeats "Rural" for every education column but prints a
different primary ACCESS figure (86 vs 80.6), and Grand Lomé / Autre urbain are
not areas of the region list. Checks: Annexe 2.1's Ensemble / Homme / Femme
literacy equal Tableau II-I's.
"""
from __future__ import annotations

import pandas as pd

from indicators.education.parsers import _tg_quibb as Q

SURVEY, PERIOD = "Togo QUIBB 2015", "2015"


def parse(local_path: str) -> pd.DataFrame:
    doc, pages = Q.tokens(local_path)
    rows = []
    # Tableau II-I
    c = Q.page_with(pages, r"^Tableau II-I: Taux d'alphab", 20)
    s = c.index("Masculin")
    vals = []
    j = c.index("Ensemble", s) + 1
    while len(vals) < 3:
        vals.append(float(c[j].replace(",", ".")))
        j += 1
    nat = dict(zip(("male", "female", "total"), vals))
    for sex, v in nat.items():
        rows.append(Q.rec(SURVEY, PERIOD, "literacy_rate", sex, "total", "Total", v, "Tableau II-I"))
    ages = ("15 -19 ans", "20 - 29 ans", "30 - 39 ans", "40 - 49 ans", "50 - 59 ans", "60 ans ou plus")
    for a in ages:
        v, _ = Q.row_values(c, a, 3, s)
        band = a.replace(" ans", "").replace(" ou plus", "+").replace(" ", "")
        for sex, x in zip(("male", "female", "total"), v):
            r = Q.rec(SURVEY, PERIOD, "literacy_rate", sex, "total", "Total", x, "Tableau II-I")
            r.update(breakdown="age", breakdown_label="Tranche d'âge", characteristic=band, age_group=band)
            rows.append(r)
    # Annexe 2.1
    c = Q.page_with(pages, r"^Annexe 2\. 1 : Indicateurs d", 60)
    s = next(i for i, x in enumerate(c) if x.startswith("Annexe 2. 1"))
    got = {}
    for lab, br, char, sex in (("Ensemble", "total", "Total", "total"),
                               ("Urbain", "residence", "Urbain", "total"),
                               ("Rural", "residence", "Rural", "total"),
                               ("Homme", "total", "Total", "male"),
                               ("Femme", "total", "Total", "female")):
        v, _ = Q.row_values(c, lab, 7, s)
        got[(char, sex)] = v
        for key, k in (("literacy_rate", 0), ("nar_primary", 2), ("nar_secondary", 5)):
            if key == "literacy_rate" and br == "total":
                continue          # national / sex literacy come from Tableau II-I
            rows.append(Q.rec(SURVEY, PERIOD, key, sex, br, char, v[k], "Annexe 2.1"))
    for sex in ("total", "male", "female"):
        if got[("Total", sex)][0] != nat[sex]:
            raise ValueError(f"literacy {sex}: Annexe {got[('Total', sex)][0]} != Tableau {nat[sex]}")
    return pd.DataFrame(rows)


PARSERS = {"togo_quibb_2015_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Togo/togo_quibb_2015_rapport.pdf"
CHECKS = {
    ("literacy_rate", "all", "Population aged 15 and over"): 63.3,
    ("literacy_rate", "all", "Population aged 15 and over", "female"): 51.0,
    ("net_attendance_ratio", "primary", "Children aged 6-11 attending primary school"): 84.8,
    ("net_attendance_ratio", "secondary", "Children aged 12-18 attending secondary school"): 49.1,
    ("net_attendance_ratio", "primary", "Children aged 6-11 attending primary school", "male"): 86.3,
}
