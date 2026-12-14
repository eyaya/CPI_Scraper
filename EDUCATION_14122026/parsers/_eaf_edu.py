"""Shared reader for East-African statistical-abstract education tables
(helper, not a round): UBOS / KNBS / NBS / INSD-type "Indicator 2013 2014 ..."
tables read from pdfplumber text.

* table(texts, title_re)  -> the lines of the first table whose title matches,
                             up to its "Source" line;
* values(line, label)     -> the numbers printed after `label` on that line
                             ("1,234", "9.74", "-" -> None, "(7.7)" -> -7.7);
* row(lines, label_re, k) -> the first line whose label matches, its numbers;
* rec(...)                -> one education-schema row.
Figures are taken as printed; nothing is summed or derived here.
"""
from __future__ import annotations

import re

_TOK = re.compile(r"^\(?-?\d[\d,]*(?:\.\d+)?\)?\*?$|^-$|^…$|^\.\.$")


def table(texts, title_re, stop=r"^Source"):
    pat = re.compile(title_re)
    for t in texts:
        lines = [l.strip() for l in t.splitlines()]
        for i, l in enumerate(lines):
            if pat.search(l):
                out = []
                for m in lines[i + 1:]:
                    if re.match(stop, m):
                        return out
                    out.append(m)
                return out
    raise ValueError(f"table {title_re!r} not found")


def _num(tok):
    tok = tok.rstrip("*")
    if tok in ("-", "…", ".."):
        return None
    neg = tok.startswith("(") and tok.endswith(")")
    v = float(tok.strip("()").replace(",", ""))
    v = -v if neg else v
    return int(v) if v == int(v) and "." not in tok else v


def split(line):
    """(label, [numbers]) -- trailing numeric tokens are the values."""
    toks = line.split()
    k = len(toks)
    while k > 0 and _TOK.match(toks[k - 1]):
        k -= 1
    return " ".join(toks[:k]), [_num(t) for t in toks[k:]]


def row(lines, label_re, start=0, end=None):
    pat = re.compile(label_re)
    for l in lines[start:end]:
        lab, vals = split(l)
        if pat.fullmatch(lab) and vals:
            return vals
    raise ValueError(f"row {label_re!r} not found")


def index(lines, label_re, start=0):
    pat = re.compile(label_re)
    for i in range(start, len(lines)):
        if pat.search(lines[i]):
            return i
    raise ValueError(f"line {label_re!r} not found")


def rec(survey, topic, level, pop, sex, period, ref, measure, value, unit, table_ref,
        survey_type="admin", geo="Total country", category="Total", age="Total",
        breakdown=None, blabel=None, char=None, locality="all", frequency="annual"):
    """Region rows: pass geo=<area> (breakdown defaults to region, char to geo).
    Other cuts: pass breakdown, blabel (heading) and char (row label)."""
    if breakdown is None:
        breakdown = "total" if geo == "Total country" else "region"
    if breakdown == "total":
        blabel, char = "Total", "Total"
    elif breakdown == "region":
        blabel, char = blabel or "Region", char or geo
    return {
        "survey": survey, "survey_type": survey_type, "data_owner": "nso",
        "topic": topic, "level": level, "category": category, "population": pop,
        "sex": sex, "age_group": age, "breakdown": breakdown,
        "breakdown_label": blabel, "characteristic": char,
        "geography": geo, "locality": locality, "period": str(period), "reference_period": str(ref),
        "frequency": frequency, "measure": measure, "value": value, "unit": unit,
        "base_n": "", "flag": "", "table_ref": table_ref, "series_code": "",
    }
