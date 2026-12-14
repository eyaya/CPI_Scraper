"""Shared reader for Tunisia INS statistics pages (helper, not a round).

www.ins.tn/statistiques/<n> pages print each series as an HTML table: a title,
"Unité : Nombre", "Source : Ministère de ...", a row of years, then one row per
label (Masculin / Feminin, or a field of study) with one figure per year, closed
by the page's table2excel script. The INS publishes them (source line: the
ministry) -> data_owner nso, survey_type admin, as for Ghana/Seychelles/Algeria.

Only the figures printed are emitted: a series printed by sex only has NO
both-sexes total (none is summed); a series by field has no total row.
"""
from __future__ import annotations

import html
import re

import pandas as pd

SURVEY = "Tunisia Education Statistics (INS)"


def page_lines(path: str) -> list[str]:
    s = open(path, encoding="utf-8", errors="replace").read()
    t = html.unescape(re.sub(r"<script.*?</script>|<style.*?</style>", "", s, flags=re.S))
    t = re.sub(r"<[^>]+>", "\n", t)
    return [l.strip() for l in t.splitlines() if l.strip()]


def series(lines: list[str], title: str) -> tuple[list[str], dict[str, list[int]]]:
    """(years, {row label: values}) of the table whose block starts with `title`."""
    starts = [k for k, l in enumerate(lines) if l == title]
    if not starts:
        raise ValueError(f"INS series {title!r} not found")
    # the block: title, title, id, "Unité...", ..., "Source...", title, years..., rows..., jQuery(...)
    k = next(i for i in starts if i + 1 < len(lines) and lines[i + 1] == title)
    k = next(i for i in range(k + 2, len(lines)) if lines[i] == title)   # the table caption
    j = k + 1
    years = []
    while re.fullmatch(r"(19|20)\d\d", lines[j]):
        years.append(lines[j]); j += 1
    rows = {}
    while not lines[j].startswith("jQuery"):
        lab = lines[j]
        vals = lines[j + 1:j + 1 + len(years)]
        if not all(re.fullmatch(r"\d+", v) for v in vals):
            raise ValueError(f"INS series {title!r}, row {lab!r}: {vals}")
        rows[lab] = [int(v) for v in vals]
        j += 1 + len(years)
    if not years or not rows:
        raise ValueError(f"INS series {title!r}: empty")
    return years, rows


def rec(level, pop, sex, year, value, table, category="Total"):
    return {
        "survey": SURVEY, "survey_type": "admin", "data_owner": "nso",
        "topic": "enrolment", "level": level, "category": category, "population": pop,
        "sex": sex, "age_group": "Total", "breakdown": "total", "breakdown_label": "Total",
        "characteristic": "Total", "geography": "Total country", "locality": "all",
        "period": year, "reference_period": year, "frequency": "annual",
        "measure": "count", "value": value, "unit": "persons",
        "base_n": "", "flag": "", "table_ref": table, "series_code": "",
    }


def by_sex(path, title, level, pop, table):
    years, rows = series(page_lines(path), title)
    if set(rows) != {"Masculin", "Feminin"}:
        raise ValueError(f"{title}: rows {sorted(rows)}")
    out = []
    for lab, sex in (("Masculin", "male"), ("Feminin", "female")):
        for y, v in zip(years, rows[lab]):
            out.append(rec(level, pop, sex, y, v, table))
    return pd.DataFrame(out)
