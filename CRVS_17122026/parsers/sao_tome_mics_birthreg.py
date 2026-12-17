"""Sao Tome and Principe MICS 2014 (Table CP.1) and 2019 (Table PR.1.1): birth registration of children
under 5, from the reports the education indicator retains. In every row the certificate parts must
add up to the registered total."""
import re
from functools import partial

import pandas as pd

from ._survey_br import HEADINGS, SEEN, U5, UNSEEN

ROUNDS = {2014: (206, "Table CP.1", "Table CP.1", 23), 2019: (209, "Table PR.1.1", "Tabela PR.1.1", 29)}
_HEAD = {**HEADINGS, "região": "region", "region": "region", "sex": "sex", "área": "residence", "idade": "age",
         "mother's education": "education", "educação da mãe": "education", "wealth index quintile": "wealth_quintile",
         "índice de bem-estar económico": "wealth_quintile",
         "dificuldade funcional (2-4 anos de idade) [a]": "functional_difficulty",
         "dificuldade funcional (18-49 anos)": "mother_functional_difficulty"}
_CUTS = (("birth_certificate_rate", SEEN), ("birth_certificate_rate", UNSEEN), ("registered_no_certificate_rate", "Total"),
         ("birth_registration_rate", "Total"))
_V = r"\(?\d*[.,]\d\)?"


def parse(path, year):
    import pymupdf
    page, ref, start, count = ROUNDS[year]
    with pymupdf.open(path) as doc:
        text = doc[page - 1].get_text()
    text = re.sub(r"[ \xa0]+", " ", text[text.index(start):]).replace("’", "'")
    text = re.sub(r"(?<=\d) (?=\d{3}\b)", "", text)                     # "1 842"
    head, out, seen = ("total", "Total"), [], 0
    ls = [l.strip() for l in text.split("\n") if l.strip()]
    for i, l in enumerate(ls):
        if l.lower() in _HEAD:
            head = (_HEAD[l.lower()], l)
            continue
        cells = ls[i + 1:i + 6]
        if len(cells) < 5 or re.match(_V, l) or not all(re.fullmatch(_V, c) for c in cells[:4]) \
                or not re.fullmatch(r"[\d,]+", cells[4]):
            continue
        v = [float(c.strip("()").replace(",", ".")) for c in cells[:4]]
        if abs(sum(v[:3]) - v[3]) > 0.151:
            raise ValueError(f"STP {year} {l}: {v[:3]} do not add up to {v[3]}")
        seen += 1
        b, label = head if l != "Total" else ("total", "Total")
        if b == "age" and re.fullmatch(r"\d+-\d+", l):
            l += " months"
        res = b == "residence"
        for (topic, cat), x in zip(_CUTS, v):
            out.append({
                "survey": f"Sao Tome and Principe MICS {year}", "survey_type": "mics", "data_owner": "nso", "topic": topic,
                "category": cat, "population": U5, "sex": "total", "age_group": "Total", "breakdown": b,
                "breakdown_label": label, "characteristic": l, "geography": l if b == "region" else "Total country",
                "locality": ("urban" if l[:3] == "Urb" else "rural") if res else "all", "time_basis": "survey",
                "period": str(year), "reference_period": str(year), "frequency": "ad_hoc", "measure": "share", "value": x,
                "unit": "percent", "base_n": cells[4].replace(",", ""),
                "flag": "based on 25-49 unweighted cases" if cells[3].startswith("(") else "", "table_ref": ref,
                "series_code": ""})
    if seen != count:
        raise ValueError(f"STP MICS {year}: {seen} rows read, expected {count}")
    return pd.DataFrame(out)


PARSERS = {f"sao_tome_mics_{y}_birthreg": partial(parse, year=y) for y in ROUNDS}
_D = "indicators/education/source_data/Sao_Tome_and_Principe/"
SOURCE_FILE = {"sao_tome_mics_2014_birthreg": _D + "stp_mics_2014_final_report_en.pdf",
               "sao_tome_mics_2019_birthreg": _D + "stp_mics_2019_final_report_pt.pdf"}
CHECKS = {"sao_tome_mics_2014_birthreg": [(dict(topic="birth_registration_rate", period="2014"), 95.2)],
          "sao_tome_mics_2019_birthreg": [(dict(topic="birth_registration_rate", period="2019"), 98.6)]}
