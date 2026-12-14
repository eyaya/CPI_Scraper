"""Benin, INSAE (now INStaD) "Indicateurs scolaires au niveau de l'enseignement
primaire au Bénin de 2003 à 2012" (one-page sheet, source line "INSAE, TBS
2012") -> education rows, years 2003-2012 as printed.

Same survey label as the Tableau de Bord Social round ("Benin Education
Statistics (INStaD Tableau de Bord Social)"; admin, data_owner nso). Read,
total / boys / girls: pupils enrolled (spaced thousands split under boys +
girls = total -- NOT read, see below), gross enrolment ratio, completion rate, promotion,
repetition and dropout rates, and the pupil-teacher ratio (total only).
Added 2026-12-12: the gross intake ratio to CI (same consistency rule; 2005
withheld -- total 99.0 outside boys 101.9 / girls 109.0). New entrants to CI
are NOT read: in 2009 the girls' figure (394,347) exceeds the printed total
(206,493). Teachers and seats are not read. Pupil
counts are not read either: the spaced digits ("1 259 537 1 319 648 ...",
boys' row crossing 1,000,000 within the row) admit more than one reading
under boys + girls = total.

WITHHELD (self-contradictory cells): any year whose total lies outside the
boys / girls range (e.g. repetition 2003: total 26.7 vs 20.4 / 21.8;
completion 2009: total 72.58 vs 56.83 / 65; dropout 2006: total 11.08 vs
11.53 / 11.88), and the 2010 promotion / repetition / dropout columns, which
repeat the 2009 column digit for digit for all three sexes.
"""
from __future__ import annotations

import re

import pdfplumber
import pandas as pd

SURVEY = "Benin Education Statistics (INStaD Tableau de Bord Social)"
_RATES = {
    "Taux brut de scolarisation": ("gross_enrolment_ratio", "Primary school-age population (6-11)"),
    "Taux brut d’admission": ("gross_intake_ratio_first_grade", "Primary entry-age population (CI)"),
    "Taux d’achèvement": ("completion_rate", "Primary completion (taux d'achèvement)"),
    "Taux de promotion (%)": ("promotion_rate", "Primary pupils"),
    "Taux de redoublement (%)": ("repetition_rate", "Primary pupils"),
    "Taux d’abandon (%)": ("dropout_rate", "Primary pupils"),
}
_NUM = re.compile(r"^\d+(?:,\d+)?$")


def _rec(topic, pop, sex, year, measure, value, unit):
    return {
        "survey": SURVEY, "survey_type": "admin", "data_owner": "nso",
        "topic": topic, "level": "primary", "category": "Total", "population": pop,
        "sex": sex, "age_group": "Total", "breakdown": "total", "breakdown_label": "Total",
        "characteristic": "Total", "geography": "Total country", "locality": "all",
        "period": year, "reference_period": year, "frequency": "annual",
        "measure": measure, "value": value, "unit": unit, "base_n": "", "flag": "",
        "table_ref": "Indicateurs scolaires primaire 2003-2012", "series_code": "",
    }


def parse(local_path: str) -> pd.DataFrame:
    with pdfplumber.open(local_path) as pdf:
        lines = [l.strip() for l in (pdf.pages[0].extract_text() or "").splitlines()]
    years = re.findall(r"\b20\d\d\b", next(l for l in lines if l.startswith("Catégorie")))
    n = len(years)
    rows = []
    for i, l in enumerate(lines):
        head = next((k for k in _RATES if l.startswith(k)), None)
        if head:
            vals = {}
            for sex, line in (("total", l), ("male", lines[i + 1]), ("female", lines[i + 2])):
                toks = line.split()[-n:]
                if not all(_NUM.match(t) for t in toks):
                    raise ValueError(f"{head}: {line!r}")
                vals[sex] = [float(t.replace(",", ".")) for t in toks]
            topic, pop = _RATES[head]
            for j, y in enumerate(years):
                t, m, f = vals["total"][j], vals["male"][j], vals["female"][j]
                if not min(m, f) - 0.15 <= t <= max(m, f) + 0.15:
                    continue
                if topic in ("promotion_rate", "repetition_rate", "dropout_rate") and j > 0 \
                        and all(vals[s][j] == vals[s][j - 1] for s in vals):
                    continue
                for sex, v in (("total", t), ("male", m), ("female", f)):
                    rows.append(_rec(topic, pop, sex, y, "rate", v, "percent"))
        if l.startswith("Ratio élèves/ maître"):
            toks = l.split()[-n:]
            for y, t in zip(years, toks):
                rows.append(_rec("pupil_teacher_ratio", "Pupils per teacher, primary", "total", y,
                                 "ratio", float(t.replace(",", ".")), "ratio"))
    return pd.DataFrame(rows)


PARSERS = {"benin_ind_2003_2012_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Benin/benin_indicateurs_scolaires_primaire_2003_2012.pdf"
CHECKS = {
    ("gross_enrolment_ratio", "primary", "Primary school-age population (6-11)", "total", "Total", "2003"): 94.1,
    ("gross_enrolment_ratio", "primary", "Primary school-age population (6-11)", "female", "Total", "2012"): 116.78,
    ("pupil_teacher_ratio", "primary", "Pupils per teacher, primary", "total", "Total", "2012"): 44.1,
    ("gross_intake_ratio_first_grade", "primary", "Primary entry-age population (CI)", "total", "Total", "2003"): 104.2,
}
