"""Shared reader for older Seychelles NBS Statistical Abstract editions (PDF),
education chapter "school enrolment by level" table (helper, not a round).

Same survey label and population wording as seychelles_abstract_2024_edu, so
the years join one series. Editions REVISE earlier years (2012 secondary is
7,123 in the 2014-15 edition's chart but 7,076 in its own Table 85 and in the
2024 edition), so each older edition is read ONLY for the years no later
edition prints -- never for an overlapping year.

The table prints one line per cell (PyMuPDF text): a label, then one number per
year. The levels' sum is checked against the printed TOTAL every year.
"""
from __future__ import annotations

import re

import fitz
import pandas as pd

SURVEY = "Seychelles Education Statistics (NBS Statistical Abstract)"
POP = {
    "creche": ("pre_primary", "Pupils enrolled in creches"),
    "primary": ("primary", "Pupils enrolled in primary schools"),
    "special": ("other", "Pupils enrolled in special education"),
    "secondary": ("secondary", "Pupils enrolled in secondary schools (S1-S5)"),
    "tnu": ("tertiary", "Students enrolled in tertiary non-university education"),
    "univ": ("tertiary", "Students enrolled in university education"),
    "postsec": ("post_secondary", "Students enrolled in post-secondary (non-tertiary) education"),
}
_NUM = re.compile(r"^\d{1,3}(?:,\d{3})*$|^\d+$")


def rec(key, year, value, table):
    level, pop = POP[key]
    return {
        "survey": SURVEY, "survey_type": "admin", "data_owner": "nso",
        "topic": "enrolment", "level": level, "category": "Total", "population": pop,
        "sex": "total", "age_group": "Total", "breakdown": "total", "breakdown_label": "Total",
        "characteristic": "Total", "geography": "Total country", "locality": "all",
        "period": year, "reference_period": year, "frequency": "annual",
        "measure": "count", "value": value, "unit": "persons",
        "base_n": "", "flag": "", "table_ref": table, "series_code": "",
    }


def read_table(path, table_label, labels, keep_years):
    """labels: {key: printed row label (case-insensitive prefix)}; 'total' required.
    Returns rows for keep_years only, after checking the level sum each year."""
    fitz.TOOLS.mupdf_display_errors(False)
    doc = fitz.open(path, filetype="pdf")
    for page in doc:
        tok = [l.strip() for l in page.get_text().splitlines() if l.strip()]
        if table_label in tok and any(t.upper().startswith("TOTAL") for t in tok):
            break
    else:
        raise ValueError(f"{table_label} not found")
    i = tok.index(table_label)
    years = []
    j = i + 1
    while re.fullmatch(r"(19|20)\d\d", tok[j]):
        years.append(tok[j]); j += 1
    got = {}
    for key, lab in labels.items():
        k = next(n for n in range(j, len(tok)) if tok[n].upper().startswith(lab.upper()))
        vals = tok[k + 1:k + 1 + len(years)]
        out = []
        for v in vals:
            if v in ("-", "–", "−"):
                out.append(None)
            elif _NUM.match(v):
                out.append(int(v.replace(",", "")))
            else:
                raise ValueError(f"{table_label} {lab}: unexpected cell {v!r}")
        got[key] = out
    parts = [k for k in labels if k != "total"]
    for y, yr in enumerate(years):
        s = sum(got[k][y] or 0 for k in parts)
        if s != got["total"][y]:
            raise ValueError(f"{table_label} {yr}: levels sum {s} != TOTAL {got['total'][y]}")
    rows = []
    for y, yr in enumerate(years):
        if yr not in keep_years:
            continue
        for k in parts:
            if got[k][y] is not None:
                rows.append(rec(k, yr, got[k][y], table_label))
    return pd.DataFrame(rows)


# --- enrolment by sex from the per-school tables (2016-2022 editions) -------
# Each edition prints three tables -- creches (Year 1-2), primary (P1-P6),
# secondary (S1-S5) -- one row per school and a "Grand Total" row: for every
# grade Male | Female | Total | Classes, then the level's Male | Female | Total |
# Classes and the pupil/class ratio. Only the level's Male and Female are
# emitted (the both-sexes total is already in the series from the 2024
# edition's chart); Male + Female is checked against the printed Total and the
# Total against the sum of the grade totals.
_LEVEL_GRADES = (("creche", r"(?i)cr[eè]ches?", 2), ("primary", r"(?i)primary", 6),
                 ("secondary", r"(?i)secondary", 5))


def read_sex_totals(path, table_ids):
    """{key: (year, male, female, total)} for the three per-school tables."""
    fitz.TOOLS.mupdf_display_errors(False)
    doc = fitz.open(path, filetype="pdf")
    out = {}
    for page in doc:
        tok = [l.strip() for l in page.get_text().splitlines() if l.strip()]
        tid = next((t for t in tok[:8] if t in table_ids), None)
        if tid is None or not any(re.match(r"(?i)^grand total", t) for t in tok):
            continue
        head = " ".join(tok[:8])
        # the three tables come in the order creches, primary, secondary
        key = ("creche", "primary", "secondary")[table_ids.index(tid)]
        if key in out:
            continue
        grades = dict((k, g) for k, _, g in _LEVEL_GRADES)[key]
        years = re.findall(r"\b(20\d\d)\b", head)
        j = max(i for i, t in enumerate(tok) if re.match(r"(?i)^grand total", t))   # "GRAND TOTAL (State + Private)"
        nums = []
        for t in tok[j + 1:]:
            if re.fullmatch(r"\d{1,3}(?:,\d{3})*|\d+(?:\.\d+)?", t):
                nums.append(t)
            else:
                break
        need = 4 * grades + 3
        if len(nums) < need:
            raise ValueError(f"{tid} Grand Total: {nums}")
        ints = [int(t.replace(",", "")) for t in nums[:need]]
        m, f, tot = ints[4 * grades:4 * grades + 3]
        if m + f != tot:
            raise ValueError(f"{tid}: {m}+{f} != {tot}")
        if sum(ints[4 * g + 2] for g in range(grades)) != tot:
            raise ValueError(f"{tid}: grade totals do not sum to {tot}")
        out[key] = (years[-1] if years else None, m, f, tot)
    if set(out) != {"creche", "primary", "secondary"}:
        raise ValueError(f"per-school tables found: {sorted(out)}")
    return out


# Level totals printed by the LATEST edition (2024 edition, enrolment chart) --
# the series' both-sexes figures. An older edition's male / female split is
# emitted only when its own level total equals this figure: a revised total
# would leave male + female != total in the series (withheld, reported).
LATEST_TOTAL = {
    "2016": {"creche": 3102, "primary": 9007, "secondary": 6994},
    "2017": {"creche": 3091, "primary": 9037, "secondary": 6920},
    "2018": {"creche": 3065, "primary": 9260, "secondary": 6996},
    "2019": {"creche": 3066, "primary": 9383, "secondary": 7003},
    "2020": {"creche": 3108, "primary": 9509, "secondary": 7174},
    "2021": {"creche": 3354, "primary": 9441, "secondary": 7282},
    "2022": {"creche": 3325, "primary": 9538, "secondary": 7622},
}


def sex_rows(path, table_ids, edition, year=None):
    got = read_sex_totals(path, table_ids)
    if year is None:
        ys = [y for y, *_ in got.values() if y]
        year = max(set(ys), key=ys.count)      # the edition's year (one title may misprint it)
    rows, withheld = [], []
    for key, (_, m, f, t) in got.items():
        if LATEST_TOTAL[year][key] != t:
            withheld.append((key, year, t, LATEST_TOTAL[year][key]))
            continue
        for sex, v in (("male", m), ("female", f)):
            r = rec(key, year, v, f"{edition}: {table_ids[0]}-{table_ids[-1]}")
            r["sex"] = sex
            rows.append(r)
    return pd.DataFrame(rows), year, withheld
