"""Central African Republic ICASEES, Annuaire statistique 2018-2021 (VF),
education chapter -> education rows.

ICASEES (the NSO) publishes the tables; their source line is the Ministry of
National Education's statistical yearbook (MEN, "Annuaire statistique de
l'éducation nationale"). NSO-published official statistics: data_owner nso,
survey_type admin, survey "Central African Republic Education Statistics
(ICASEES Annuaire)". period = first year of the school year.

Read: Tableaux 70 (2017-2018) and 71 (2018-2019) -- fondamental 2 and general
secondary education together, by Inspection académique (8 IAs = breakdown
`region`) and the national "Ensemble RCA" row: pupils (girls, boys, total)
and the pupil-teacher ratio counting part-time ("vacataire") teachers.

Typography: thousands are printed with a space in some cells and without in
others ("30 630 ... 2011"), so a row's tokens are grouped by the table's own
identities -- girls + boys = total pupils and men + women = total teachers --
and a row is read only when exactly one grouping satisfies both. The eight IA
rows are then checked to sum to the national row (girls, boys, total).
NOT READ / WITHHELD: the fondamental 1 tables 68-69 bis -- their national
"Ensemble RCA" rows are corrupt (2018-19: "2973 4852 622974 1107976" with
digits missing; 2020-21: a national pupil total, 442.601, smaller than the
sum of the IA totals printed above it); repeaters (counts) and teacher grades.
"""
from __future__ import annotations

import itertools
import re

import pdfplumber
import pandas as pd

SURVEY = "Central African Republic Education Statistics (ICASEES Annuaire)"
_POP = "Pupils enrolled in fondamental 2 and general secondary education"
_PTR = ("Pupils per teacher, fondamental 2 and general secondary education "
        "(teachers including part-time vacataires)")
_IA = {"IAB": "IA Bangui", "IAC": "IA Centre", "IACE": "IA Centre-Est", "IACS": "IA Centre-Sud",
       "IAN": "IA Nord", "IANE": "IA Nord-Est", "IAO": "IA Ouest", "IASE": "IA Sud-Est"}


def _groupings(tokens, n):
    """All ways to read `tokens` as n integers of 1 or 2 tokens each (a 2-token
    integer is "d{1,3} ddd")."""
    if n == 0:
        if not tokens:
            yield []
        return
    if tokens:
        for rest in _groupings(tokens[1:], n - 1):
            yield [int(tokens[0])] + rest
    if len(tokens) >= 2 and re.fullmatch(r"\d{3}", tokens[1]) and len(tokens[0]) <= 3:
        for rest in _groupings(tokens[2:], n - 1):
            yield [int(tokens[0] + tokens[1])] + rest


def _read(nums_text):
    """schools, girls, boys, total, teachers M, F, T, ratio, ratio2, rooms --
    the grouping satisfying g+b=t and m+f=T, unique or None."""
    toks = nums_text.split()
    ok = []
    for g in _groupings(toks, 10):
        _, gi, bo, to, m, f, tt, *_ = g
        if gi + bo == to and m + f == tt:
            ok.append(g)
    uniq = {tuple(g[:8]) for g in ok}
    return ok[0] if len(uniq) == 1 else None


def _rec(sex, geo, ay, topic, measure, value, unit, table):
    nat = geo == "Total country"
    return {
        "survey": SURVEY, "survey_type": "admin", "data_owner": "nso",
        "topic": topic, "level": "secondary", "category": "Total",
        "population": _POP if topic == "enrolment" else _PTR, "sex": sex, "age_group": "Total",
        "breakdown": "total" if nat else "region",
        "breakdown_label": "Total" if nat else "Inspection académique",
        "characteristic": "Total" if nat else geo, "geography": geo, "locality": "all",
        "period": ay[:4], "reference_period": ay, "frequency": "annual", "measure": measure,
        "value": value, "unit": unit, "base_n": "", "flag": "", "table_ref": table, "series_code": "",
    }


def parse(local_path: str) -> pd.DataFrame:
    with pdfplumber.open(local_path) as pdf:
        texts = [p.extract_text() or "" for p in pdf.pages[70:90]]
    rows = []
    for tab, ay in (("Tableau 70", "2017-2018"), ("Tableau 71", "2018-2019")):
        t = next(x for x in texts if re.search(rf"^{tab}\s*:", x, re.M))
        lines = [l.strip() for l in t.splitlines()]
        got = {}
        for k, l in enumerate(lines):
            m = re.match(r"^\((IA[A-Z]*)\) ([\d ]+?) \d+,\d+% ", l)
            if m:
                got[_IA[m.group(1)]] = _read(m.group(2))
            elif l == "Ensemble" and k + 1 < len(lines):
                m2 = re.match(r"^([\d ]+?) \d+,\d+% ", lines[k + 1])
                if m2:
                    got["Total country"] = _read(m2.group(1))
            elif l.startswith("Ensemble RCA "):
                m3 = re.match(r"^Ensemble RCA ([\d ]+?) \d+,\d+% ", l)
                if m3:
                    got["Total country"] = _read(m3.group(1))
        if set(got) != set(_IA.values()) | {"Total country"} or any(v is None for v in got.values()):
            raise ValueError(f"{tab}: rows {sorted(k for k, v in got.items() if v)} "
                             f"unreadable {sorted(k for k, v in got.items() if v is None)}")
        nat = got["Total country"]
        for j in (1, 2, 3):
            if sum(v[j] for g, v in got.items() if g != "Total country") != nat[j]:
                raise ValueError(f"{tab}: IA rows do not sum to the national row (col {j})")
        for geo, v in got.items():
            _, gi, bo, to, _m, _f, _t, ratio, *_ = v
            for sex, val in (("female", gi), ("male", bo), ("total", to)):
                rows.append(_rec(sex, geo, ay, "enrolment", "count", val, "persons", tab))
            rows.append(_rec("total", geo, ay, "pupil_teacher_ratio", "ratio", ratio, "ratio", tab))
    return pd.DataFrame(rows)


PARSERS = {"central_african_republic_annuaire_2018_2021_edu": parse}
SOURCE_FILE = ("indicators/education/source_data/Central_African_Republic/"
               "central_african_republic_annuaire_statistique_2018_2021.pdf")
CHECKS = {
    ("enrolment", "secondary", _POP, "total", "Total", "2017"): 165286,
    ("enrolment", "secondary", _POP, "female", "Total", "2018"): 62840,
    ("pupil_teacher_ratio", "secondary", _PTR, "total", "Total", "2018"): 34,
}
