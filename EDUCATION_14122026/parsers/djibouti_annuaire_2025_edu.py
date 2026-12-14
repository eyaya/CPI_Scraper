"""Djibouti INSTAD Annuaire Statistique, Edition 2025, chapter 2.5 -> education
rows (school years 2018-2019 to 2022-2023; the latest edition, so all its
years are kept).

Same PDF the trade indicator retains (indicators/trade/source_data/Djibouti/
Annuaire_Statistique_2025.pdf), read in place. See _dj_edu.
  2.5.1  primary (public + private): "Ensemble d'élèves" and "dont public"
  2.5.2  middle (moyen)            : same
  2.5.3  general secondary         : same
  2.5.4  technical education and vocational training, 2019-2020 to 2022-2023
Check: public <= total in every year. Schools, classrooms, divisions and
teachers are not schema topics (no ratio printed; none derived).
2.5.6 (added 2026-12-12): 2023 exam pass rates (% admis, per candidates present)
by sex -- OTI, BEF Arabe, BAC series, BEP / BAC PRO. BEF 2023 WITHHELD: its
counts and rate are identical to the 2021 BEF row of the 2022 edition (a copy).
"""
from __future__ import annotations

import pandas as pd

from indicators.education.parsers import _dj_edu as D
from indicators.education.parsers import _eaf_edu as E


def parse(local_path: str) -> pd.DataFrame:
    tx = D.texts(local_path, 44, 52)
    rows = []
    for tab, title, k_all, k_pub in (
            ("2.5.1", r"^Tableau 2\.5\.1 : Caract", "pri_all", "pri_pub"),
            ("2.5.2", r"^Tableau 2\.5\.2 :", "moy_all", "moy_pub"),
            ("2.5.3", r"^Tableau 2\.5\.3 :", "sec_all", "sec_pub"),
            ("2.5.4", r"^Tableau 2\.5\.4 :", "tfp_all", "tfp_pub")):
        lines = E.table(tx, title)
        yrs = next(D.years_of(l) for l in lines if D.years_of(l))
        tot, i = D.values(lines, r"^Ensemble d.élèves", len(yrs))
        pub, _ = D.values(lines, r"^[Dd]ont public", len(yrs), i)
        for y, a, b in zip(yrs, tot, pub):
            if b > a:
                raise ValueError(f"{tab} {y}: public {b} > total {a}")
            rows.append(D.rec(k_all, y, a, f"Tableau {tab}"))
            rows.append(D.rec(k_pub, y, b, f"Tableau {tab}"))
    # exam pass rates (table 2.5.6), added 2026-12-12; inconsistent blocks withheld
    _y, ex, withheld = D.exam_rows(tx, "Tableau 2.5.6", skip=('BEF',))
    if not ex:
        raise ValueError("2.5.6: no exam rows")
    for exam, sex, year, pct in ex:
        rows.append(D.exam_rec(exam, sex, year, pct, "Tableau 2.5.6"))
    return pd.DataFrame(rows)


PARSERS = {"djibouti_annuaire_2025_edu": parse}
SOURCE_FILE = "indicators/trade/source_data/Djibouti/Annuaire_Statistique_2025.pdf"
CHECKS = {
    ("enrolment", "primary", D.POP["pri_all"], "total", "Total", "2022"): 73213,
    ("enrolment", "primary", D.POP["pri_pub"], "total", "Total", "2018"): 56427,
    ("enrolment", "lower_secondary", D.POP["moy_all"], "total", "Total", "2020"): 46342,
    ("enrolment", "upper_secondary", D.POP["sec_pub"], "total", "Total", "2022"): 16412,
    ("enrolment", "tvet", D.POP["tfp_all"], "total", "Total", "2019"): 4898,
    ("exam_pass_rate", D.EXAM_LEVEL["BAC SG"], "Candidates sitting the BAC SG", "total", "BAC SG", "2023"): 92.0,
    ("exam_pass_rate", D.EXAM_LEVEL["OTI"], "Candidates sitting the OTI", "female", "OTI", "2023"): 86.0,
}
