"""Shared helper: EDUCATION tables from DHS / MICS final reports.

The health indicator already retains ~240 DHS/MICS reports and owns the table
engines (indicators/health/parsers/dhs_report.py and mics_report.py). Those
reports print the education tables too, so an education round module reuses
the SAME engines, unchanged, and only declares its table specs. This module is
a helper (leading "_"), not a round: it defines no PARSERS.

WHAT A ROUND MODULE DEFINES
---------------------------
    from ._survey_edu import Col, TableSpec, ecol, parse_dhs, parse_mics

    SURVEY, PERIOD, REFERENCE_PERIOD = "Ghana DHS 2022", "2022", "2022/23"
    SPECS = [
        TableSpec("2.12", "School attendance ratios", 8,
                  [ecol(0, "net_attendance_ratio", "primary", sex="male"), ...],
                  sections={"PRIMARY SCHOOL": "<population>"},
                  skip_sections=("SECONDARY SCHOOL",)),
        ...
    ]
    def parse(path):
        return parse_dhs(path, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD)
    PARSERS = {"ghana_dhs_2022_edu": parse}
    SOURCE_FILE = "indicators/health/source_data/Ghana/ghana_dhs_2022_final_report.pdf"
    CHECKS = {("net_attendance_ratio", "primary", "<population>"): 81.7, ...}

`ecol(index, topic, level, category, base=, sex=, population=, age_group=,
measure=, unit=)` describes ONE printed column: its 0-based position among the
row's numbers, the education topic/level, the category (for a distribution
column, e.g. "No education"; "Total" for a plain rate), and -- where the table
splits by sex or population ACROSS COLUMNS (Male | Female | Total blocks,
LN.2.7's six populations) -- that column's own sex / population / age band.
`measure`/`unit` default from the topic (distributions -> share/percent, GPI ->
index, median years -> median/years, else rate/percent).

TableSpec / Col and all engine behaviour (sections, skip_sections, headings,
wrapped prefixes, loud failures on unknown lines or wrong column counts) are
exactly those of the health engines -- see their docstrings.

CHECKS keys: (topic, level, population) for the national Total row with sex
total and category "Total"; add sex and/or category as a 4th/5th element
((topic, level, population, sex) or (topic, level, population, sex, category)).

`subs` (parse_dhs / parse_mics): [(regex, replacement)] applied to every page
line before the tables are read; a replacement may contain "\\n" to split a
line in two (to insert a section or heading the engine needs). Use it only for
typography (e.g. DHS's "a" = omitted median, mapped to "na"), never to change
a figure. Every sub must match at least once, or the parse raises.

`relabel` (parse_dhs / parse_mics): {table id: {label as read: label as
printed}} for row labels the engine cannot clean: a footnote digit glued to an
age range ("15-241" -> "15-24") or a grade the engine's footnote rule ate
("P1" read as "P"). Applied to `characteristic` (and `age_group` for an age
row); every entry must be used. Two cleanups are generic: a trailing footnote
CAPITAL after a lower-case word ("No informationB" -> "No information") and a
space after "/" ("SSS/SHS/ Secondary" -> "SSS/SHS/Secondary").
"""
from __future__ import annotations

import re

import pandas as pd

from indicators.health.parsers import dhs_report as _dhs
from indicators.health.parsers import mics_report as _mics
from indicators.health.parsers.dhs_report import Col, TableSpec  # noqa: F401  (re-exported)

_SEP = "\x1f"

DISTRIBUTIONS = {"attainment", "school_attendance", "current_attendance", "literacy_status"}
_MEASURE = {"gender_parity_index": "index", "pupil_teacher_ratio": "ratio",
            "pupil_trained_teacher_ratio": "ratio", "median_years_schooling": "median"}
_UNIT = {"rate": "percent", "share": "percent", "index": "index", "ratio": "ratio",
         "median": "years", "count": "persons"}

# DHS prints "a" for a median omitted because >50% completed 0 years.
OMITTED_A = (r"(?<=\s)a(?=(?:\s+[\d,()*]+)*$)", "na")

# Group headings the education tables print beyond the shared health vocabulary.
EDU_HEADINGS = {
    "age at beginning of school year": "age",
    "age at the beginning of the school year": "age",
    "school attendance": "school_attendance",
    # a table can print BOTH the child's and the mother's (MICS6 LN.4.x): distinct cuts
    "mother's functional difficulties": "mother_functional_difficulty",
    "child's functional difficulties": "child_functional_difficulty",
    "functional difficulties": "functional_difficulty",
    "functional difficulties (age 5-17 years)": "functional_difficulty",
    "mother's education": "education",
    "education": "education",
    "ethnicity of household head": "ethnicity",
    "religion of household head": "religion",
    "sex of household head": "household_head_sex",
    "age (in months)": "age",
    "age in years": "age",
    "wealth index quintile": "wealth_quintile",
    "area": "residence",
    "level of education": "education",
    "level of schooling": "education",
    "grade": "grade",
    "language of book": "language",
    "language spoken at home": "language",
    "attended early childhood education in the previous year": "ece_previous_year",
    "attendance to early childhood education": "ece_previous_year",
}


def ecol(index: int, topic: str, level: str = "all", category: str = "Total", *,
         base: int | None = None, sex: str | None = None, population: str | None = None,
         age_group: str | None = None, measure: str | None = None,
         unit: str | None = None) -> Col:
    """One printed column of an education table (see the module docstring)."""
    if measure is None:
        measure = "share" if topic in DISTRIBUTIONS else _MEASURE.get(topic, "rate")
    unit = unit or _UNIT[measure]
    packed = _SEP.join([topic, level, category, measure, unit, sex or "", population or "",
                        age_group or ""])
    return Col(index, packed, base, unit)


def _apply_subs(pages: list[list[str]], subs) -> list[list[str]]:
    if not subs:
        return pages
    rx = [(re.compile(p), r) for p, r in subs]
    used = [0] * len(rx)
    out = []
    for pg in pages:
        lines = []
        for line in pg:
            for k, (p, r) in enumerate(rx):
                new = p.sub(r, line)
                if new != line:
                    used[k] += 1
                    line = new
            lines.extend(line.split("\n"))
        out.append(lines)
    unused = [subs[k][0] for k, n in enumerate(used) if n == 0]
    if unused:
        raise ValueError(f"line substitution(s) never applied: {unused}")
    return out


_FOOT_CAP = re.compile(r"(?<=[a-z])[A-Z]$")


def _relabel(recs: list[dict], relabel: dict | None) -> list[dict]:
    used = set()
    for r in recs:
        lab = re.sub(r"/\s+", "/", _FOOT_CAP.sub("", r["breakdown_value"]))
        tid = r["table_ref"].replace("Table ", "", 1)
        new = (relabel or {}).get(tid, {}).get(lab)
        if new is not None:
            used.add((tid, lab))
            lab = new
        if r["breakdown"] == "age" and r["age_group"] == r["breakdown_value"]:
            r["age_group"] = lab
        if r["breakdown"] == "region":
            r["geography"] = lab
        r["breakdown_value"] = lab
    want = {(t, l) for t, m in (relabel or {}).items() for l in m}
    if want - used:
        raise ValueError(f"relabel entries never applied: {sorted(want - used)}")
    return recs


def _records(pages, specs, kind, headings, wrapped, fixes, end_patterns):
    hmap = {**EDU_HEADINGS, **(headings or {})}
    recs = []
    for spec in specs:
        if kind == "dhs":
            recs.extend(_dhs.parse_table(pages, spec, hmap, wrapped))
        else:
            recs.extend(_mics.parse_table(pages, spec, hmap, wrapped,
                                          (fixes or {}).get(spec.table), end_patterns))
    return recs


def parse_dhs(path: str, specs: list, survey: str, period: str, reference_period: str, *,
              survey_type: str = "dhs", data_owner: str = "nso", lang: str = "en",
              headings: dict | None = None, wrapped: set | None = None,
              subs: list | None = None, relabel: dict | None = None) -> pd.DataFrame:
    pages = _apply_subs(_dhs.read_pdf_lines(path, lang=lang), subs)
    recs = _relabel(_records(pages, specs, "dhs", headings, wrapped, None, None), relabel)
    return to_education(recs, survey, period, reference_period, survey_type, data_owner)


def parse_mics(path: str, specs: list, survey: str, period: str, reference_period: str, *,
               survey_type: str = "mics", data_owner: str = "nso", lang: str = "en",
               headings: dict | None = None, wrapped: set | None = None,
               fixes: dict | None = None, end_patterns: list | None = None,
               spreads: bool = False, split: dict | None = None,
               subs: list | None = None, relabel: dict | None = None) -> pd.DataFrame:
    pages = _apply_subs(_mics.read_mics_pages(path, lang=lang, spreads=spreads, split=split), subs)
    recs = _relabel(_records(pages, specs, "mics", headings, wrapped, fixes, end_patterns), relabel)
    return to_education(recs, survey, period, reference_period, survey_type, data_owner)


def to_education(recs: list[dict], survey: str, period: str, reference_period: str,
                 survey_type: str, data_owner: str = "nso") -> pd.DataFrame:
    """Engine records -> education rows (schema EDUCATION_COLUMNS)."""
    rows = []
    for r in recs:
        topic, level, category, measure, unit, csex, cpop, cage = r["topic"].split(_SEP)
        sex = r["sex"]
        if csex:
            if r["breakdown"] == "sex" and sex != csex:
                raise ValueError(f"{r['table_ref']}: column sex {csex!r} conflicts with "
                                 f"row {r['breakdown_value']!r}")
            sex = csex
        age = r["age_group"] if r["breakdown"] == "age" or not cage else cage
        res = r["breakdown"] == "residence"
        rows.append({
            "survey": survey, "survey_type": survey_type, "data_owner": data_owner,
            "topic": topic, "level": level, "category": category,
            "population": cpop or r["population"],
            "sex": sex, "age_group": age,
            "breakdown": r["breakdown"], "breakdown_label": r["breakdown_label"],
            "characteristic": r["breakdown_value"],
            "geography": r["geography"],
            "locality": _dhs._locality(r["breakdown_value"]) if res else "all",
            "period": period, "reference_period": reference_period, "frequency": "ad_hoc",
            "measure": measure, "value": r["value"], "unit": unit,
            "base_n": "" if r["base_n"] is None else r["base_n"],
            "flag": r["flag"], "table_ref": r["table_ref"], "series_code": r["series_code"],
        })
    if not rows:
        raise ValueError(f"{survey}: no education rows read")
    return pd.DataFrame(rows)


def national(df: pd.DataFrame, key: tuple) -> list[float]:
    """Values of the national Total row(s) matching a CHECKS key."""
    topic, level, pop, *rest = key
    sex = rest[0] if rest else "total"
    cat = rest[1] if len(rest) > 1 else "Total"
    m = ((df["topic"] == topic) & (df["level"] == level) & (df["population"] == pop)
         & (df["sex"] == sex) & (df["category"] == cat) & (df["breakdown"] == "total"))
    if len(rest) > 2:   # optional period, for multi-year admin series
        m &= df["period"].astype(str) == str(rest[2])
    return sorted(pd.to_numeric(df.loc[m, "value"]).tolist())
