"""Central African Republic ICASEES, Annuaire statistique de la RCA 2016,
education chapter -> education rows (school year 2015-2016 -> period 2015).

ICASEES (the NSO) publishes the tables; source lines: MEN "Annuaire des
Statistiques Scolaires" (primary) and the university's planning directorate
(higher education). data_owner nso, survey_type admin, same survey label as
the 2018-2021 yearbook round.

Read:
  Tableau 83  fondamental 1 (primary, CI-CM2), public + private "Total
              général" rows: pupils by sex and the printed percentage of
              repeaters by sex (repetition_rate, as published); girls + boys =
              total checked for pupils and repeaters;
  Tableau 95  higher education (public + private institutions), TOTAL row by
              sex; male + female = total checked.
Grade columns and the separate public / private blocks are not emitted.
"""
from __future__ import annotations

import re

import pdfplumber
import pandas as pd

SURVEY = "Central African Republic Education Statistics (ICASEES Annuaire)"
_PRI = "Pupils enrolled in fondamental 1 (primary, CI-CM2), public and private"
_REP = "Pupils of fondamental 1 (primary), public and private: percentage repeating their grade"
_TER = "Students enrolled in higher education, public and private institutions"
AY = "2015-2016"


def _rec(topic, level, pop, sex, measure, value, unit, table):
    return {
        "survey": SURVEY, "survey_type": "admin", "data_owner": "nso",
        "topic": topic, "level": level, "category": "Total", "population": pop, "sex": sex,
        "age_group": "Total", "breakdown": "total", "breakdown_label": "Total",
        "characteristic": "Total", "geography": "Total country", "locality": "all",
        "period": AY[:4], "reference_period": AY, "frequency": "annual", "measure": measure,
        "value": value, "unit": unit, "base_n": "", "flag": "", "table_ref": table, "series_code": "",
    }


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


def _last_int(line):
    """The row's total column. Thousands are space-grouped, so the row's
    tokens are read as 6 grade cells + total, the grouping whose grades sum to
    the total (it must be unique)."""
    toks = re.findall(r"\d+", line)
    ok = {tuple(g) for g in _groupings(toks, 7) if sum(g[:6]) == g[6]}
    if len(ok) != 1:
        raise ValueError(f"cannot read row {line!r}: {len(ok)} groupings")
    return ok.pop()[6]


def parse(local_path: str) -> pd.DataFrame:
    with pdfplumber.open(local_path) as pdf:
        texts = [p.extract_text() or "" for p in pdf.pages[80:115]]
    rows = []
    t = next(x for x in texts if x.lstrip().startswith("Tableau 83: Effectif des élèves, des redoublants"))
    lines = [l.strip() for l in t.splitlines()]

    def find(prefix):
        hit = [l for l in lines if l.startswith(prefix)]
        if len(hit) != 1:
            raise ValueError(f"Tableau 83: {prefix!r} found {len(hit)} times")
        return hit[0]

    # "Total Filles" / "Total Garçons" print their figures on the next line
    k = lines.index("Total Filles")
    fil = _last_int(lines[k + 1])
    k = lines.index("Total Garçons")
    gar = _last_int(lines[k + 1])
    tot = _last_int(find("Total Général élèves"))
    if fil + gar != tot:
        raise ValueError(f"Tableau 83: {fil}+{gar} != {tot}")
    rf = _last_int(find("Total Redoublants Filles"))
    rg = _last_int(find("Total Redoublants Garçons"))
    rt = _last_int(find("Total Général Redoublants"))
    if rf + rg != rt:
        raise ValueError("Tableau 83: repeaters do not add up")
    for sex, v in (("female", fil), ("male", gar), ("total", tot)):
        rows.append(_rec("enrolment", "primary", _PRI, sex, "count", v, "persons", "Tableau 83"))
    for sex, lab in (("female", "Total % Redoublants Filles"), ("male", "Total % Redoublants Garçons"),
                     ("total", "Total % Redoublants Total")):
        v = float(find(lab).split()[-1].replace(",", "."))
        rows.append(_rec("repetition_rate", "primary", _REP, sex, "rate", v, "percent", "Tableau 83"))
    t = next(x for x in texts if x.lstrip().startswith("Tableau 95: Répartition des étudiants"))
    m = re.search(r"^TOTAL (\d+) (\d+) (\d+)$", t, re.M)
    if not m or int(m.group(1)) + int(m.group(2)) != int(m.group(3)):
        raise ValueError("Tableau 95: TOTAL row missing or inconsistent")
    for sex, v in (("male", m.group(1)), ("female", m.group(2)), ("total", m.group(3))):
        rows.append(_rec("enrolment", "tertiary", _TER, sex, "count", int(v), "persons", "Tableau 95"))
    return pd.DataFrame(rows)


PARSERS = {"central_african_republic_annuaire_2016_edu": parse}
SOURCE_FILE = ("indicators/education/source_data/Central_African_Republic/"
               "central_african_republic_annuaire_statistique_2016.pdf")
CHECKS = {
    ("enrolment", "primary", _PRI, "total", "Total", "2015"): 813767,
    ("repetition_rate", "primary", _REP, "total", "Total", "2015"): 22.6,
    ("enrolment", "tertiary", _TER, "female", "Total", "2015"): 4893,
}
