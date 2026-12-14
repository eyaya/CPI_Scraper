"""São Tomé and Príncipe RGPH 2001, thematic report "Características
educacional da população" (INE STP, 2003) -> education rows. Census 2001 ->
period 2001. NSO's own file via its Wayback `id_` capture.

Read:
  Tabela B.7  taxa específica de escolarização (share of the age group in
              school) for ages 6-14 and 5-11, by sex, total / urban / rural.
              The table's third row, "Total", has no stated age band and is
              not read (its population cannot be named);
  Tabela D.1  taxa bruta de alfabetização by sex, urban / rural and the seven
              districts, RGPH 2001 columns only (the RGPH 1991 columns are
              before the 2000 floor, and their male / female cells add up to
              the total -- shares, not rates). The table prints no national row.
"""
from __future__ import annotations

import re

import pdfplumber
import pandas as pd

SURVEY = "Sao Tome and Principe RGPH 2001"
PERIOD = "2001"
_N = r"\d+,\d"
_DIST = ("Água Grande", "Mé-Zóchi", "Cantagalo", "Caué", "Lembá", "Lobata", "Príncipe")


def _f(s):
    return float(s.replace(",", "."))


def _rec(topic, pop, sex, age, br, ch, value, table):
    return {
        "survey": SURVEY, "survey_type": "census", "data_owner": "nso",
        "topic": topic, "level": "all", "category": "Total", "population": pop, "sex": sex,
        "age_group": age, "breakdown": br,
        "breakdown_label": {"total": "Total", "residence": "Meio de residência", "region": "Distrito"}[br],
        "characteristic": "Total" if br == "total" else ch,
        "geography": ch if br == "region" else "Total country",
        "locality": {"Urbano": "urban", "Rural": "rural"}.get(ch, "all") if br == "residence" else "all",
        "period": PERIOD, "reference_period": PERIOD, "frequency": "ad_hoc",
        "measure": "rate", "value": value, "unit": "percent", "base_n": "", "flag": "",
        "table_ref": table, "series_code": "",
    }


def parse(local_path: str) -> pd.DataFrame:
    with pdfplumber.open(local_path) as pdf:
        texts = [p.extract_text() or "" for p in pdf.pages]
    rows = []
    t = next(x for x in texts if "Tabela B.7: Taxa específica de escolarização" in x)
    n = 0
    for l in t.splitlines():
        m = re.match(rf"^(6-14|5-11)((?: {_N}){{9}})$", l.strip())
        if not m:
            continue
        v = [_f(x) for x in m.group(2).split()]
        age = m.group(1)
        for g, (br, ch) in enumerate((("total", "Total"), ("residence", "Urbano"), ("residence", "Rural"))):
            for k, sex in enumerate(("total", "male", "female")):
                rows.append(_rec("age_specific_enrolment_rate", f"Population aged {age} years", sex, age,
                                 br, ch, v[3 * g + k], "Tabela B.7"))
        n += 1
    if n != 2:
        raise ValueError(f"B.7: {n} rows")
    t = next(x for x in texts if "Tabela D.1: Taxa Bruta de Alfabetização" in x)
    got = {}
    for l in t.splitlines():
        l = l.strip()
        m6 = re.match(rf"^(.+?) ({_N}) ({_N}) ({_N}) ({_N}) ({_N}) ({_N})$", l)
        m3 = re.match(rf"^(Urbano|Rural) ({_N}) ({_N}) ({_N})$", l)
        if m3:
            got[m3.group(1)] = [_f(m3.group(k)) for k in (2, 3, 4)]
        elif m6 and m6.group(1) in _DIST:
            got[m6.group(1)] = [_f(m6.group(k)) for k in (5, 6, 7)]
    if set(got) != {"Urbano", "Rural", *_DIST}:
        raise ValueError(f"D.1: {sorted(got)}")
    for lab, v in got.items():
        br = "residence" if lab in ("Urbano", "Rural") else "region"
        for k, sex in enumerate(("total", "male", "female")):
            rows.append(_rec("literacy_rate", "Resident population (gross literacy rate)", sex, "Total",
                             br, lab, v[k], "Tabela D.1"))
    return pd.DataFrame(rows)


PARSERS = {"sao_tome_rgph_2001_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Sao_Tome_and_Principe/stp_rgph_2001_educacao.pdf"
CHECKS = {
    ("age_specific_enrolment_rate", "all", "Population aged 6-14 years", "total", "Total"): 86.4,
    ("age_specific_enrolment_rate", "all", "Population aged 5-11 years", "female", "Total"): 74.0,
}
