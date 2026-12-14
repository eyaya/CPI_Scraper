"""Djibouti DISED Annuaire Statistique, Edition 2018, chapter 2.5 -> education
rows. Same PDF the trade indicator retains (indicators/trade/source_data/
Djibouti/Annuaire_Statistique_2018.pdf), read in place. See _dj_edu.

Kept (years no later edition prints):
  2.5.1  public primary enrolment, 2013-2014 to 2016-2017
  2.5.2  private primary enrolment, 2013-2014 to 2015-2016
  2.5.3  public middle, general secondary and technical/vocational secondary
         enrolment, 2013-2014 to 2015-2016
  2.5.4  private MIDDLE enrolment (this edition's table is "moyen privé"
         only -- its own population), 2013-2014 to 2017-2018
Overlap with the 2022 edition is checked (public middle 2016-17 35,949).
2.5.6 (added 2026-12-12): 2017 exam pass rates by sex (BEP-BAC PRO: total
only, the sex rows print '-'); every block consistent with its counts.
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
        start, got = 0, {}
        for key, keep in keys_keep:
            vals, i = D.values(lines, _LABEL, len(yrs), start)
            start = i + 1
            got[key] = dict(zip(yrs, vals))
            for y, v in zip(yrs, vals):
                if keep(y):
                    rows.append(D.rec(key, y, v, title[1:17].replace("\\", "")))
        return got

    take(r"^Tableau 2\.5\.1 : Caract", [("pri_pub", lambda y: y <= 2016)])
    take(r"^Tableau 2\.5\.2 : Caract", [("pri_pvt", lambda y: y <= 2015)])
    ms = take(r"^Tableau 2\.5\.3 : Caract", [("moy_pub", lambda y: y <= 2015),
                                             ("sec_pub", lambda y: y <= 2015),
                                             ("tech_pub", lambda y: y <= 2015)])
    if ms["moy_pub"].get(2016) != 35949:
        raise ValueError("2.5.3: 2016-17 public middle differs from the 2022 edition")
    take(r"^Tableau 2\.5\.4 : Caract", [("moy_pvt", lambda y: True)])
    # exam pass rates (table 2.5.6), added 2026-12-12; inconsistent blocks withheld
    _y, ex, withheld = D.exam_rows(tx, "Tableau 2.5.6", skip=())
    if not ex:
        raise ValueError("2.5.6: no exam rows")
    for exam, sex, year, pct in ex:
        rows.append(D.exam_rec(exam, sex, year, pct, "Tableau 2.5.6"))
    return pd.DataFrame(rows)


PARSERS = {"djibouti_annuaire_2018_edu": parse}
SOURCE_FILE = "indicators/trade/source_data/Djibouti/Annuaire_Statistique_2018.pdf"
CHECKS = {
    ("enrolment", "primary", D.POP["pri_pub"], "total", "Total", "2013"): 56156,
    ("enrolment", "upper_secondary", D.POP["sec_pub"], "total", "Total", "2014"): 15014,
    ("enrolment", "lower_secondary", D.POP["moy_pvt"], "total", "Total", "2017"): 5815,
    ("exam_pass_rate", D.EXAM_LEVEL["BAC Série Générale"], "Candidates sitting the BAC Série Générale", "total", "BAC Série Générale", "2017"): 46.3,
    ("exam_pass_rate", D.EXAM_LEVEL["OTI"], "Candidates sitting the OTI", "female", "OTI", "2017"): 72.7,
}
