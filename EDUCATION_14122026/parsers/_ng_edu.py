"""Shared helpers for Nigeria NBS education publications (helper, not a round).

Rows are read from pdfplumber text lines "<label> v1 v2 ... vk". Labels are
NIGERIA / Overall / Total (national), Urban / Rural (residence) or a state
name (state cut, geography = state). A row whose values are missing (Borno in
NLSS 2018/19, not surveyed) is skipped.
"""
from __future__ import annotations

import re

STATES = {
    "Abia", "Adamawa", "Akwa Ibom", "Anambra", "Bauchi", "Bayelsa", "Benue", "Borno",
    "Cross River", "Delta", "Ebonyi", "Edo", "Ekiti", "Enugu", "Gombe", "Imo", "Jigawa",
    "Kaduna", "Kano", "Katsina", "Kebbi", "Kogi", "Kwara", "Lagos", "Nasarawa", "Niger",
    "Ogun", "Ondo", "Osun", "Oyo", "Plateau", "Rivers", "Sokoto", "Taraba", "Yobe",
    "Zamfara", "FCT",
}
NATIONAL = {"NIGERIA", "Nigeria", "Overall", "OVERALL", "Total", "TOTAL"}
_NUM = r"-?\d[\d,]*(?:\.\d+)?"


def num(s):
    return float(s.replace(",", ""))


def rows(lines, k):
    """[(label, [k floats])] for lines ending in exactly k numbers."""
    pat = re.compile(rf"^(.*?)\s+((?:{_NUM}\s+){{{k - 1}}}{_NUM})$")
    out = []
    for l in lines:
        m = pat.match(l.strip())
        if m:
            out.append((m.group(1).strip(), [num(x) for x in m.group(2).split()]))
    return out


def table_lines(texts, title_rx, stop_rx=r"^(Table \d|TABLE \d|Source|Note)"):
    """Lines after the first line matching title_rx, up to the next table/source."""
    for t in texts:
        lines = [l.strip() for l in t.splitlines()]
        for i, l in enumerate(lines):
            if re.search(title_rx, l):
                out = []
                for m in lines[i + 1:]:
                    if re.match(stop_rx, m):
                        break
                    out.append(m)
                return out
    raise ValueError(f"table {title_rx!r} not found")


def cut(label):
    """(breakdown, breakdown_label, characteristic, geography, locality)."""
    if label in NATIONAL:
        return "total", "Total", "Total", "Total country", "all"
    if label.upper() in ("URBAN", "RURAL"):
        lab = label.capitalize()
        return "residence", "Place of residence", lab, "Total country", lab.lower()
    if label in STATES:
        return "region", "State", label, label, "all"
    return None


def rec(survey, stype, period, ref, topic, level, pop, sex, age, label, measure, value, unit,
        table, category="Total", freq="ad_hoc"):
    c = cut(label)
    if c is None:
        raise ValueError(f"unknown row label {label!r}")
    br, bl, ch, geo, loc = c
    return {
        "survey": survey, "survey_type": stype, "data_owner": "nso",
        "topic": topic, "level": level, "category": category, "population": pop,
        "sex": sex, "age_group": age, "breakdown": br, "breakdown_label": bl,
        "characteristic": ch, "geography": geo, "locality": loc,
        "period": str(period), "reference_period": ref, "frequency": freq,
        "measure": measure, "value": value, "unit": unit,
        "base_n": "", "flag": "", "table_ref": table, "series_code": "",
    }
