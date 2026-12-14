"""Djibouti INSTAD Annuaire Statistique, Edition 2022, chapter 2.5 -> education
rows. Same PDF the trade indicator retains (indicators/trade/source_data/
Djibouti/Annuaire_Statistique_2022.pdf), read in place. See _dj_edu.

Kept (years the 2025 edition does not print, or populations it does not print):
  2.5.1  public primary enrolment, 2017-2018 only (2018-19 on: 2025 edition)
  2.5.2  private primary enrolment, 2016-2017 to 2020-2021 (the 2025 edition
         prints only total and public, and a private figure is not derived)
  2.5.3  public middle and general secondary enrolment, 2016-2017 and
         2017-2018; public technical and vocational secondary, 2016-2017 to
         2020-2021 (the 2025 edition's TVET line includes vocational training
         and differs -- its own population)
  2.5.4  private middle + secondary enrolment, 2016-2017 to 2020-2021
Where this edition and the 2025 one overlap they print the same values
(checked: public primary 2018-19 56,427; public middle 2018-19 37,183).
2.5.6 (added 2026-12-12): 2021 exam pass rates by sex. WITHHELD as
self-contradictory: BEF Arabe (total 68% vs 204 admitted of 354 present, and
girls + boys admitted != total) and BAC ARABE (boys 84% vs 113 of 159).
"""
from __future__ import annotations

import pandas as pd

from indicators.education.parsers import _dj_edu as D
from indicators.education.parsers import _eaf_edu as E

_LABEL = r"^Nombre d.élèves"


def parse(local_path: str) -> pd.DataFrame:
    tx = D.texts(local_path, 50, 58)
    rows = []

    def take(title, keys_keep):
        lines = E.table(tx, title)
        yrs = next(D.years_of(l) for l in lines if D.years_of(l))
        start = 0
        got = {}
        for key, keep in keys_keep:
            vals, i = D.values(lines, _LABEL, len(yrs), start)
            start = i + 1
            got[key] = dict(zip(yrs, vals))
            for y, v in zip(yrs, vals):
                if keep(y):
                    rows.append(D.rec(key, y, v, title[1:17].replace("\\", "")))
        return got

    pub = take(r"^Tableau 2\.5\.1 : Caract", [("pri_pub", lambda y: y == 2017)])
    if pub["pri_pub"].get(2018) != 56427:
        raise ValueError("2.5.1: 2018-19 public primary differs from the 2025 edition")
    take(r"^Tableau 2\.5\.2 : Caract", [("pri_pvt", lambda y: True)])
    ms = take(r"^Tableau 2\.5\.3 : Caract", [("moy_pub", lambda y: y <= 2017),
                                             ("sec_pub", lambda y: y <= 2017),
                                             ("tech_pub", lambda y: True)])
    if ms["moy_pub"].get(2018) != 37183:
        raise ValueError("2.5.3: 2018-19 public middle differs from the 2025 edition")
    take(r"^Tableau 2\.5\.4 : Caract", [("moysec_pvt", lambda y: True)])
    # exam pass rates (table 2.5.6), added 2026-12-12; inconsistent blocks withheld
    _y, ex, withheld = D.exam_rows(tx, "Tableau 2.5.6", skip=())
    if not ex:
        raise ValueError("2.5.6: no exam rows")
    for exam, sex, year, pct in ex:
        rows.append(D.exam_rec(exam, sex, year, pct, "Tableau 2.5.6"))
    return pd.DataFrame(rows)


PARSERS = {"djibouti_annuaire_2022_edu": parse}
SOURCE_FILE = "indicators/trade/source_data/Djibouti/Annuaire_Statistique_2022.pdf"
CHECKS = {
    ("enrolment", "primary", D.POP["pri_pub"], "total", "Total", "2017"): 54476,
    ("enrolment", "primary", D.POP["pri_pvt"], "total", "Total", "2020"): 9151,
    ("enrolment", "lower_secondary", D.POP["moy_pub"], "total", "Total", "2016"): 35949,
    ("enrolment", "tvet", D.POP["tech_pub"], "total", "Total", "2019"): 3681,
    ("enrolment", "secondary", D.POP["moysec_pvt"], "total", "Total", "2018"): 6830,
    ("exam_pass_rate", D.EXAM_LEVEL["BEF"], "Candidates sitting the BEF", "total", "BEF", "2021"): 63.0,
    ("exam_pass_rate", D.EXAM_LEVEL["BAC SG"], "Candidates sitting the BAC SG", "male", "BAC SG", "2021"): 76.0,
}
