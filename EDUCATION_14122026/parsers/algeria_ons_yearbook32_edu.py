"""Annuaire Statistique de l'Algérie n. 32 (ONS), Chapitre VII Education ->
education rows.

  Tableau 1  taux de scolarisation across the general population censuses
             (RGPH 1966, 1977, 1987, 1998, 2008), ages 6-14 and 6-15, by sex.
             Each census is its own round ("Algeria RGPH <year>", survey_type
             census, period = census year); "-" (not computed) is skipped.
             The 2008 wilaya rates sit in the yearbook's demography chapter
             (not read).
  Tableau 2  national enrolment by level, 2011/12-2015/16: primary, middle,
             secondary and higher education (graduation, excl. UFC and
             hors-MESRS -- the same definition as the series files' MESRS
             graduation line). The printed "Total" (all levels) is not a
             schema population and is used only as a check.
See _dz_edu for the shared ONS rules.
"""
from __future__ import annotations

import re

import pdfplumber
import pandas as pd

from indicators.education.parsers import _dz_edu as D

_N = r"\d{1,3}(?: \d{3})*"


def _rate_row(census, age, sex, value):
    return {
        "survey": f"Algeria RGPH {census}", "survey_type": "census", "data_owner": "nso",
        "topic": "age_specific_enrolment_rate", "level": "all", "category": "Total",
        "population": f"Population aged {age} years", "sex": sex, "age_group": age,
        "breakdown": "total", "breakdown_label": "Total", "characteristic": "Total",
        "geography": "Total country", "locality": "all", "period": census,
        "reference_period": census, "frequency": "ad_hoc", "measure": "rate",
        "value": value, "unit": "percent", "base_n": "", "flag": "",
        "table_ref": "Annuaire Statistique n. 32, Chap. VII, Tableau 1", "series_code": "",
    }


def parse(local_path: str) -> pd.DataFrame:
    with pdfplumber.open(local_path) as pdf:
        text = next(t for t in (p.extract_text() or "" for p in pdf.pages[:12])
                    if "Tableau 1: Evolution du taux de scolarisation" in t and "RGPH 1966" in t)
    lines = [l.strip() for l in text.splitlines()]
    rows = []
    # Tableau 1
    for l in lines:
        m = re.match(r"^RGPH (\d{4})\*?\s+(.*)$", l)
        if not m:
            continue
        cells = m.group(2).split()
        if len(cells) != 6:
            raise ValueError(f"Tableau 1 row {l!r}")
        for k, (age, sex) in enumerate([(a, s) for a in ("6-14", "6-15")
                                        for s in ("male", "female", "total")]):
            if cells[k] != "-":
                rows.append(_rate_row(m.group(1), age, sex, float(cells[k].replace(",", "."))))
    # Tableau 2
    i = next(k for k, l in enumerate(lines) if l.startswith("Tableau 2:"))
    hdr = next(l for l in lines[i:] if l.startswith("Niveau d"))
    years = re.findall(r"\d{4}/\d{2}", hdr)
    got = {}
    for key, label in (("primary", "Enseignement primaire"), ("lower_secondary", "Enseignement moyen"),
                       ("upper_secondary", "Enseignement secondaire"),
                       ("tertiary", "Enseignement supérieur"), ("total", "Total")):
        l = next(x for x in lines[i:] if x.startswith(label))
        vals = [D.to_int(v) for v in re.findall(_N + r"(?=\s|$)", re.sub(r"\(.*?\)|\*", " ", l))]
        vals = [v for v in vals if v > 1000][-len(years):]
        if len(vals) != len(years):
            raise ValueError(f"Tableau 2 {label}: {vals}")
        got[key] = vals
    for j, ay in enumerate(years):
        if sum(got[k][j] for k in ("primary", "lower_secondary", "upper_secondary", "tertiary")) \
                != got["total"][j]:
            raise ValueError(f"Tableau 2: levels do not sum to Total in {ay}")
        for key in ("primary", "lower_secondary", "upper_secondary", "tertiary"):
            rows.append(D.rec(key, "total", "Total country", ay, "count", got[key][j],
                              "Annuaire Statistique n. 32, Chap. VII, Tableau 2"))
    return pd.DataFrame(rows)


PARSERS = {"algeria_ons_yearbook32_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Algeria/algeria_ons_annuaire32_education.pdf"
CHECKS = {
    ("age_specific_enrolment_rate", "all", "Population aged 6-14 years", "total", "Total", "2008"): 92.05,
    ("age_specific_enrolment_rate", "all", "Population aged 6-14 years", "female", "Total", "1966"): 36.9,
    ("age_specific_enrolment_rate", "all", "Population aged 6-15 years", "male", "Total", "1998"): 83.1,
    ("enrolment", "primary", D.POP["primary"], "total", "Total", "2011"): 3429361,
    ("enrolment", "tertiary", D.POP["tertiary"], "total", "Total", "2015"): 1315744,
}
