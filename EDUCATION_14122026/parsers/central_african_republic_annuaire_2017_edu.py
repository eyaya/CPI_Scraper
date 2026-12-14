"""Central African Republic ICASEES, Annuaire statistique de la RCA 2017,
education chapter -> education rows (school year 2016-2017 -> period 2016).

ICASEES publishes the table; source line MEN "Annuaire statistique de
l'éducation nationale 2016-2017". data_owner nso, survey_type admin, same
survey label as the other ICASEES yearbook rounds.

Read: Tableau 81 -- pre-school pupils (crèche, garderie, petite / moyenne /
grande section), national rows "Total F", "Total G" and "Ensemble": the total
column by sex. Thousands are space-grouped, so each row is read as 5 level
cells + total, the unique grouping whose levels sum to the total; girls +
boys = Ensemble checked.
NOT READ: the fondamental 1 / 2 tables of this edition (rotated headers with
no national row that can be read unambiguously); per-IA rows.
"""
from __future__ import annotations

import re

import pdfplumber
import pandas as pd

SURVEY = "Central African Republic Education Statistics (ICASEES Annuaire)"
_POP = "Children enrolled in pre-school (crèche to grande section), public and private"
AY = "2016-2017"


def _groupings(tokens, n):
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


def _total(line):
    toks = re.findall(r"\d+", line)
    ok = {tuple(g) for g in _groupings(toks, 6) if sum(g[:5]) == g[5]}
    if len(ok) != 1:
        raise ValueError(f"cannot read row {line!r}: {len(ok)} groupings")
    return ok.pop()[5]


def _rec(sex, value):
    return {
        "survey": SURVEY, "survey_type": "admin", "data_owner": "nso",
        "topic": "enrolment", "level": "pre_primary", "category": "Total", "population": _POP,
        "sex": sex, "age_group": "Total", "breakdown": "total", "breakdown_label": "Total",
        "characteristic": "Total", "geography": "Total country", "locality": "all",
        "period": AY[:4], "reference_period": AY, "frequency": "annual", "measure": "count",
        "value": value, "unit": "persons", "base_n": "", "flag": "", "table_ref": "Tableau 81",
        "series_code": "",
    }


def parse(local_path: str) -> pd.DataFrame:
    with pdfplumber.open(local_path) as pdf:
        texts = [p.extract_text() or "" for p in pdf.pages[75:90]]
    t = next(x for x in texts if x.lstrip().startswith("Tableau 81: Effectif d’élèves du préscolaire"))
    lines = [l.strip() for l in t.splitlines()]
    f = _total(next(l for l in lines if l.startswith("Total F ")))
    g = _total(next(l for l in lines if l.startswith("Total G ")))
    e = _total(next(l for l in lines if l.startswith("Ensemble ")))
    if f + g != e:
        raise ValueError(f"Tableau 81: {f}+{g} != {e}")
    return pd.DataFrame([_rec("female", f), _rec("male", g), _rec("total", e)])


PARSERS = {"central_african_republic_annuaire_2017_edu": parse}
SOURCE_FILE = ("indicators/education/source_data/Central_African_Republic/"
               "central_african_republic_annuaire_statistique_2017.pdf")
CHECKS = {("enrolment", "pre_primary", _POP, "total", "Total", "2016"): 31689}
