"""Shared reader for the Congo INS "Annuaire statistique du Congo" education
chapter (helper, not a round).

INS (the NSO) publishes the tables; source line DEP/MEPSA (the education
ministry's planning directorate). data_owner nso, survey_type admin, one
survey label for every edition ("Congo Education Statistics (INS Annuaire)").
Successive editions print overlapping school years with identical figures
(2009/10-2011/12 checked between the 2012 and 2014 editions), so overlapping
keys merge.

Tables read (numbers differ by edition):
  * taux brut de scolarisation by cycle (préscolaire, primaire, collège,
    lycée) and sex (Total / Garçon / Fille), five school years;
  * taux de rétention, primaire and collège (share of a cohort reaching the
    last grade of the cycle, as published -> survival_rate).
A row printing fewer cells than the table has years ("Préscolaire Garçon
11,87 … 14,73" under five years) cannot be placed in its columns and is
withheld; "…" / "..." (not available) is skipped.
NOT READ: the indice de parité table (its values do not reproduce the girls /
boys rates printed beside it, e.g. préscolaire 2009/10 1,05 against 11,82 /
11,87 -- withheld as self-contradictory); "Effectifs scolaires" counts (space-
grouped thousands with no identity to resolve them); public / private ratios.
"""
from __future__ import annotations

import re

import pdfplumber
import pandas as pd

SURVEY = "Congo Education Statistics (INS Annuaire)"
_CYCLES = ("pre_primary", "primary", "lower_secondary", "upper_secondary")
_NAMES = {"pre_primary": "préscolaire", "primary": "primaire", "lower_secondary": "collège",
          "upper_secondary": "lycée"}
_SEX = {"Total": "total", "Garçon": "male", "Fille": "female"}
_NA = ("…", "...")


def _rec(topic, level, pop, sex, ay, value, table):
    return {
        "survey": SURVEY, "survey_type": "admin", "data_owner": "nso",
        "topic": topic, "level": level, "category": "Total", "population": pop, "sex": sex,
        "age_group": "Total", "breakdown": "total", "breakdown_label": "Total",
        "characteristic": "Total", "geography": "Total country", "locality": "all",
        "period": ay[:4], "reference_period": ay, "frequency": "annual", "measure": "rate",
        "value": value, "unit": "percent", "base_n": "", "flag": "", "table_ref": table,
        "series_code": "",
    }


def _table(texts, title_rx):
    for t in texts:
        lines = [l.strip() for l in t.splitlines()]
        for i, l in enumerate(lines):
            if re.match(title_rx, l):
                out = []
                for m in lines[i + 1:]:
                    if m.startswith("Source"):
                        return out
                    out.append(m)
    raise ValueError(f"Congo annuaire: table {title_rx!r} not found")


def _years(lines):
    hdr = next(l for l in lines if re.match(r"^(?:Unité: %\s*)?(\d{4}/\d{4} ?){3,}$", l))
    return re.findall(r"\d{4}/\d{4}", hdr)


def _cells(s):
    return [c for c in s.split()]


def parse(local_path, ger_title, ret_title, table_ger, table_ret, page_range):
    with pdfplumber.open(local_path) as pdf:
        texts = [pdf.pages[i].extract_text() or "" for i in range(*page_range)]
    rows = []
    lines = _table(texts, ger_title)
    years = _years(lines)
    k = -1
    for l in lines:
        m = re.match(r"^(?:\S+ )?(Total|Garçon|Fille) (.+)$", l)
        if not m:
            continue
        if m.group(1) == "Total":
            k += 1
        if k < 0 or k >= len(_CYCLES):
            raise ValueError(f"{table_ger}: unexpected row {l!r}")
        cells = _cells(m.group(2))
        if len(cells) != len(years):
            continue           # cannot be placed in its columns (see docstring)
        level = _CYCLES[k]
        for ay, c in zip(years, cells):
            if c in _NA:
                continue
            rows.append(_rec("gross_enrolment_ratio", level,
                             f"Population of official {_NAMES[level]} school age", _SEX[m.group(1)],
                             ay, float(c.replace(",", ".")), table_ger))
    if k != len(_CYCLES) - 1:
        raise ValueError(f"{table_ger}: {k + 1} cycles read")
    lines = _table(texts, ret_title)
    years = _years(lines)
    for l in lines:
        m = re.match(r"^(Primaire|Collège) (.+)$", l)
        if not m:
            continue
        cells = _cells(m.group(2))
        if len(cells) != len(years):
            raise ValueError(f"{table_ret}: row {l!r}")
        level = "primary" if m.group(1) == "Primaire" else "lower_secondary"
        for ay, c in zip(years, cells):
            if c in _NA:
                continue
            rows.append(_rec("survival_rate", level,
                             f"Pupils of a {_NAMES[level]} cohort (taux de rétention to the last grade)",
                             "total", ay, float(c.replace(",", ".")), table_ret))
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- exams / TBA
# Exams in table order. General education (DEP/MEPSA) and technical education
# (DEP/METP) both print a "BACCALAUREAT" block -- kept apart by level and
# population.
EXAMS_GENERAL = [("CEPE", "primary"), ("BEPC", "lower_secondary"), ("BACCALAUREAT", "upper_secondary")]
EXAMS_TECH = [("Examens de sortie des écoles professionnelles", "tvet"), ("BET", "tvet"),
              ("BACCALAUREAT", "tvet")]


def _cell(c):
    """(value or None, partial flag) for a printed cell ("51620**", "…")."""
    partial = c.endswith("**")
    c = c.rstrip("*")
    if c in _NA:
        return None, partial
    return float(c.replace(",", ".")), partial


def parse_exams(texts, title_rx, table, exams, keep_years, sector):
    """Pass rates ("Taux d'admission", %) of each exam, as printed, for the
    school years in keep_years. A rate is emitted only when its own printed
    counts agree with it (admitted / presented x 100 within 0.6 points) -- a
    consistency check, the rate itself is never computed. Columns whose header
    or cell carries "**" ("données partielles") are flagged."""
    lines = _table(texts, title_rx)
    hdr = next(l for l in lines if l.startswith("Unités"))
    years = re.findall(r"\d{4}/\d{4}\*{0,2}", hdr)
    part_col = [y.endswith("**") for y in years]
    years = [y.rstrip("*") for y in years]
    pres = [l for l in lines if re.search(r"Présentés \S+ ", l)]
    adm = [l for l in lines if re.search(r"Admis \S+ ", l)]
    rates = [l for l in lines if re.match(r"^(?:d’admission )?% ", l)]
    if not (len(pres) == len(adm) == len(rates) == len(exams)):
        raise ValueError(f"{table}: {len(pres)}/{len(adm)}/{len(rates)} blocks for {len(exams)} exams")
    joined = " ".join(lines)
    rows, withheld = [], []
    for (exam, level), p, a, r in zip(exams, pres, adm, rates):
        if exam.split()[0] not in joined:
            raise ValueError(f"{table}: exam {exam!r} not printed")
        pc = p.split("Présentés", 1)[1].split()[1:]
        ac = a.split("Admis", 1)[1].split()[1:]
        rc = r.split("%", 1)[1].split()
        if not (len(pc) == len(ac) == len(rc) == len(years)):
            raise ValueError(f"{table} {exam}: cell counts {len(pc)}/{len(ac)}/{len(rc)}")
        for j, ay in enumerate(years):
            if ay not in keep_years:
                continue
            rate, rp = _cell(rc[j])
            npres, pp = _cell(pc[j])
            nadm, ap = _cell(ac[j])
            if rate is None:
                continue
            if npres and nadm is not None and abs(nadm / npres * 100 - rate) > 0.6:
                withheld.append((exam, ay))
                continue
            rec = _rec("exam_pass_rate", level, f"Candidates sitting the {exam} ({sector})", "total",
                       ay, rate, table)
            rec["category"] = exam
            if part_col[j] or rp or pp or ap:
                rec["flag"] = "données partielles"
            rows.append(rec)
    return rows, withheld


def parse_tba(texts, title_rx, table):
    """Taux brut d'admission (gross intake ratio to the first grade of each
    level), as printed."""
    lines = _table(texts, title_rx)
    hdr = next(l for l in lines if re.match(r"^(\d{4}/\d{4} ?){2,}$", l))   # may print 2 years only
    years = re.findall(r"\d{4}/\d{4}", hdr)
    rows = []
    for l in lines:
        m = re.match(r"^(Primaire|Collège|Lycée) (.+)$", l)
        if not m:
            continue
        cells = m.group(2).split()
        if len(cells) != len(years):
            raise ValueError(f"{table}: row {l!r}")
        level = {"Primaire": "primary", "Collège": "lower_secondary", "Lycée": "upper_secondary"}[m.group(1)]
        for ay, c in zip(years, cells):
            if c in _NA:
                continue
            rows.append(_rec("gross_intake_ratio_first_grade", level,
                             f"Children of the official entry age for the first grade of {_NAMES[level]}",
                             "total", ay, float(c.replace(",", ".")), table))
    return rows


def texts_of(local_path, page_range):
    with pdfplumber.open(local_path) as pdf:
        return [pdf.pages[i].extract_text() or "" for i in range(*page_range)]
