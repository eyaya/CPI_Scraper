"""Togo, Annuaire statistique du Togo 2010-2013 (INSEED), section 2.4
"Statistiques de l'éducation et de la formation" -> education rows.

INSEED republishes the education ministry's school statistics (source line
MEPSA / DPEE, Annuaire statistique de l'éducation): data_owner nso, survey_type
admin, school years 2010-2011 to 2012-2013 (period = first year).

Read (pupils by sex -- Masculin / Féminin / Total -- for the six regions and
TOGO):
  Tableau 2.39  pre-school;
  Tableau 2.50  general secondary, first cycle (lower secondary);
  Tableau 2.58  general secondary, second cycle (upper secondary).
Thousands are printed with spaces ("4 572 4 365 8 937"), so each row's
digit groups are split into numbers under the constraint Masculin + Féminin =
Total for every year; a row that admits no such split is an error. The six
regions must sum to TOGO in every column.

WITHHELD: the PRIMARY tables (2.44 / 2.45) contradict each other -- Plateaux
2011-12 pupils 326,730 in the region table vs 297,019 in the prefecture table,
and the prefecture table prints 1,610,572 pupils for Lomé-Golfe in 2012-13
against 282,967 in the region table. Added 2026-12-12: examination pass rates by region and sex, 2010-2011 to
2012-2013 -- CEPD (2.48), BEPC (2.56), baccalauréat 1ère partie séries A / C /
D (2.64-2.66) and 2ème partie séries A / C / D (2.67, 2.69, 2.71); category =
the exam as printed; triplets whose Total lies outside the two sexes are
withheld (listed in WITHHELD). Teachers (no ratio printed, none derived),
establishments, prefecture tables, technical education and higher education
are not read.
"""
from __future__ import annotations

import re

import pdfplumber
import pandas as pd

SURVEY = "Togo Education Statistics (INSEED Annuaire statistique)"
_REGIONS = ("Lomé-Golfe", "Maritime", "Plateaux", "Centrale", "Kara", "Savanes")
_TABLES = {
    "2.39": ("pre_primary", "Pupils enrolled in pre-school"),
    "2.50": ("lower_secondary", "Pupils enrolled in general secondary, first cycle"),
    "2.58": ("upper_secondary", "Pupils enrolled in general secondary, second cycle"),
}
_YEARS = ("2010-2011", "2011-2012", "2012-2013")


def _split(groups, k):
    """All ways to read the digit groups as k numbers (first group 1-3 digits,
    following groups exactly 3 digits)."""
    out = []

    def rec(i, acc):
        if len(acc) == k:
            if i == len(groups):
                out.append(acc)
            return
        if i >= len(groups):
            return
        g = groups[i]
        if len(g) > 3:                     # unspaced number ("53472")
            rec(i + 1, acc + [int(g)])
            return
        num = g
        j = i + 1
        rec(j, acc + [int(num)])
        while j < len(groups) and len(groups[j]) == 3:
            num += groups[j]
            j += 1
            rec(j, acc + [int(num)])

    rec(0, [])
    return out


def _row(groups):
    cands = [c for c in _split(groups, 9)
             if all(c[3 * y] + c[3 * y + 1] == c[3 * y + 2] for y in range(3))]
    if len(cands) != 1:
        raise ValueError(f"cannot split {groups}: {len(cands)} readings")
    return cands[0]


def parse(local_path: str) -> pd.DataFrame:
    with pdfplumber.open(local_path) as pdf:
        lines = []
        for p in pdf.pages[40:70]:
            lines += (p.extract_text() or "").splitlines()
    rows = []
    for tab, (level, pop) in _TABLES.items():
        start = next(i for i, l in enumerate(lines) if l.startswith(f"Tableau {tab} "))
        got = {}
        for l in lines[start + 1:]:
            if l.startswith("Source"):
                break
            m = re.match(r"^(Lomé-Golfe|Maritime|Plateaux|Centrale|Kara|Savanes|TOGO)\s+([\d ]+)$", l.strip())
            if m:
                got[m.group(1)] = _row(m.group(2).split())
        if set(got) != set(_REGIONS) | {"TOGO"}:
            raise ValueError(f"Tableau {tab}: rows {sorted(got)}")
        for c in range(9):
            if sum(got[r][c] for r in _REGIONS) != got["TOGO"][c]:
                raise ValueError(f"Tableau {tab} column {c}: regions do not sum to TOGO")
        for name, vals in got.items():
            nat = name == "TOGO"
            for y, ay in enumerate(_YEARS):
                for s, sex in enumerate(("male", "female", "total")):
                    rows.append({
                        "survey": SURVEY, "survey_type": "admin", "data_owner": "nso",
                        "topic": "enrolment", "level": level, "category": "Total",
                        "population": pop, "sex": sex, "age_group": "Total",
                        "breakdown": "total" if nat else "region",
                        "breakdown_label": "Total" if nat else "Région",
                        "characteristic": "Total" if nat else name,
                        "geography": "Total country" if nat else name, "locality": "all",
                        "period": ay[:4], "reference_period": ay, "frequency": "annual",
                        "measure": "count", "value": vals[3 * y + s], "unit": "persons",
                        "base_n": "", "flag": "", "table_ref": f"Tableau {tab}", "series_code": "",
                    })
    return pd.DataFrame(rows)


_EXAMS = {
    "2.48": "CEPD", "2.56": "BEPC",
    "2.64": "Baccalauréat 1ère partie (Série A)", "2.65": "Baccalauréat 1ère partie (Série C)",
    "2.66": "Baccalauréat 1ère partie (Série D)", "2.67": "Baccalauréat 2ème partie (Série A)",
    "2.69": "Baccalauréat 2ème partie (Série C)", "2.71": "Baccalauréat 2ème partie (Série D)",
}


def exam_rows(lines, withheld):
    """Pass rates by region and sex (Masculin / Féminin / Total x 3 school
    years). A triplet whose Total lies outside [Masculin, Féminin] is withheld."""
    rows = []
    for tab, exam in _EXAMS.items():
        try:
            start = next(i for i, l in enumerate(lines) if l.startswith(f"Tableau {tab} "))
        except StopIteration:
            withheld.append(f"Tableau {tab}: not found")
            continue
        for l in lines[start + 1:]:
            if l.startswith("Source") or l.startswith("Tableau"):
                break
            m = re.match(r"^(Lomé-Golfe|Maritime|Plateaux|Centrale|Kara|Savanes|TOGO)\s+((?:\d+(?:,\d+)?\s+){8}\d+(?:,\d+)?)$",
                         l.strip())
            if not m:
                continue
            name = m.group(1)
            vals = [float(x.replace(",", ".")) for x in m.group(2).split()]
            nat = name == "TOGO"
            for y, ay in enumerate(_YEARS):
                mv, fv, tv = vals[3 * y:3 * y + 3]
                if not min(mv, fv) - 0.15 <= tv <= max(mv, fv) + 0.15:
                    withheld.append(f"Tableau {tab} {name} {ay}: total {tv} outside {mv} / {fv}")
                    continue
                for sex, v in (("male", mv), ("female", fv), ("total", tv)):
                    rows.append({
                        "survey": SURVEY, "survey_type": "admin", "data_owner": "nso",
                        "topic": "exam_pass_rate", "level": "all", "category": exam,
                        "population": f"Candidates sitting the {exam}", "sex": sex, "age_group": "Total",
                        "breakdown": "total" if nat else "region",
                        "breakdown_label": "Total" if nat else "Région",
                        "characteristic": "Total" if nat else name,
                        "geography": "Total country" if nat else name, "locality": "all",
                        "period": ay[:4], "reference_period": ay, "frequency": "annual",
                        "measure": "rate", "value": v, "unit": "percent",
                        "base_n": "", "flag": "", "table_ref": f"Tableau {tab}", "series_code": "",
                    })
    return rows


WITHHELD: list = []


def parse_all(local_path: str) -> pd.DataFrame:
    df = parse(local_path)
    with pdfplumber.open(local_path) as pdf:
        lines = []
        for p in pdf.pages[40:80]:
            lines += (p.extract_text() or "").splitlines()
    WITHHELD.clear()
    ex = pd.DataFrame(exam_rows(lines, WITHHELD))
    return pd.concat([df, ex], ignore_index=True)


PARSERS = {"togo_annuaire_2010_2013_edu": parse_all}
SOURCE_FILE = "indicators/education/source_data/Togo/togo_annuaire_statistique_2010_2013.pdf"
CHECKS = {
    ("enrolment", "pre_primary", "Pupils enrolled in pre-school", "total", "Total", "2012"): 86680,
    ("enrolment", "lower_secondary", "Pupils enrolled in general secondary, first cycle",
     "female", "Total", "2010"): 153151,
    ("enrolment", "upper_secondary", "Pupils enrolled in general secondary, second cycle",
     "total", "Total", "2011"): 126795,
    ("exam_pass_rate", "all", "Candidates sitting the CEPD", "total", "CEPD", "2010"): 83.0,
}
