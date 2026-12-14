"""Rwanda NISR Statistical Yearbook, chapter 4 Education (helper, not a round).

NISR publishes the yearbook; its education tables cite the Ministry of
Education's school census (and NESA for examinations): data_owner nso,
survey_type admin, one survey label for every edition. Each edition reprints
~6 years and REVISES some (e.g. primary promotion 2021/22: 69.1 in the 2024
edition, 64.3 in 2025), so a module keeps only the years / populations no
LATER edition prints.

Years: "2017" (calendar school year) -> period 2017; "2020/21" (school year
after the 2020 calendar change) -> period 2020, reference_period "2020/21".
Gross / net enrolment rates are printed for two official age ranges (primary
7-12 up to 2022/23, 6-11 from 2021/22; secondary 13-18 / 12-17; higher
education 19-23 / 18-22): the age range is in `population`, so the two
definitions are separate series and never chained.
"""
from __future__ import annotations

import re

import pdfplumber

from indicators.education.parsers import _eaf_edu as E

SURVEY = "Rwanda Education Statistics (NISR Statistical Yearbook)"
_YR = re.compile(r"^(\d{4})(?:/(\d{2}))?$")
STOP = r"^(Source|School census|National Examination|Indicator/Year\s*$)"


def texts(path, first, last):
    with pdfplumber.open(path) as pdf:
        return [pdf.pages[i].extract_text() or "" for i in range(first, min(last, len(pdf.pages)))]


def clean(lines):
    return [l.replace("%", "").strip() for l in lines]


def years(lines):
    """Year tokens of the first header line that has >= 3 of them."""
    for l in lines:
        toks = [t for t in l.split() if _YR.match(t)]
        if len(toks) >= 3:
            return toks
    raise ValueError("no year header")


def period(tok):
    m = _YR.match(tok)
    return m.group(1), tok


def tbl(tx, title):
    """Table lines from the title to its source line, across page breaks
    (running heads and bare page numbers dropped)."""
    joined = "\n".join(tx)
    lines = E.table([joined], title, stop=r"^(Source|School census|National Examination and School)")
    lines = [l for l in lines if not l.startswith("STATISTICAL YEARBOOK") and not l.strip().isdigit()]
    return clean(lines)


def sexrows(lines, total_re, n, start=0):
    """(total, male, female) value lists: the total row then the next Male / Female."""
    i = E.index(lines, total_re, start)
    tot = E.split(lines[i])[1]
    m = E.row(lines, "Male", i + 1)
    f = E.row(lines, "Female", i + 1)
    if not (len(tot) == len(m) == len(f) == n):
        raise ValueError(f"{total_re}: lengths {len(tot)},{len(m)},{len(f)} != {n}")
    return tot, m, f, i


def rec(topic, level, pop, sex, tok, value, measure, unit, table, category="Total", age="Total"):
    per, ref = period(tok)
    return E.rec(SURVEY, topic, level, pop, sex, per, ref, measure, value, unit, table,
                 category=category, age=age)
