"""Benin, INStaD "Tableau de Bord Social 2019-2020", section 3.5 (education)
-> education rows.

INStaD republishes the education ministry's statistics (source lines DPP /
MEMP, DPP / MESTFP): data_owner nso, survey_type admin, survey "Benin
Education Statistics (INStaD Tableau de Bord Social)". Years are printed as
single years 2015 ... 2020 and kept as printed.

Tables read (12 departments + "Ensemble" = national; M / F / T rows, the
department name printed on the F row):
  3.5.1  pre-school gross enrolment ratio     3.5.3  primary GER
  3.5.5  primary promotion rate                3.5.6  primary repetition rate
  3.5.7  primary dropout rate                  3.5.8  primary completion rate
  3.5.10 primary pupil-teacher ratio (one row per department, no sex)
  3.5.15 lower-secondary (premier cycle) GER   3.5.16 upper-secondary GER
Added 2026-12-12 (new schema topics):
  3.5.2  gross intake ratio to CI (primary first grade)
  3.5.9  CEP pass rate (category CEP; years are exam sessions)
  3.5.11 primary pupils per class ("groupe pédagogique")
  3.5.12 primary pupils per classroom ("salle de classe")
  3.5.21 / 3.5.22 general-secondary first / second cycle pupils per class
WITHHELD: any M / F / T triplet whose T lies outside [M, F] (e.g. Littoral
2017 primary GER: M 135.3, F 152.0, T 158.4).

NOTE: the INStaD Annuaire statistique 2021 (Tableau 05.01) prints different
primary GERs for the same years (2017-2018 110.05 vs 113.3 here) and repeats
its 2016-2017 column under 2015-2016; it is not used.
"""
from __future__ import annotations

import re

import fitz
import pdfplumber
import pandas as pd

SURVEY = "Benin Education Statistics (INStaD Tableau de Bord Social)"
_TABLES = {
    "3.5.1": ("gross_enrolment_ratio", "pre_primary", "Pre-school age population", "rate", "percent"),
    "3.5.3": ("gross_enrolment_ratio", "primary", "Primary school-age population (6-11)", "rate", "percent"),
    "3.5.5": ("promotion_rate", "primary", "Primary pupils", "rate", "percent"),
    "3.5.6": ("repetition_rate", "primary", "Primary pupils", "rate", "percent"),
    "3.5.7": ("dropout_rate", "primary", "Primary pupils", "rate", "percent"),
    "3.5.8": ("completion_rate", "primary", "Primary completion (taux d'achèvement)", "rate", "percent"),
    "3.5.10": ("pupil_teacher_ratio", "primary", "Pupils per teacher, primary", "ratio", "ratio"),
    "3.5.15": ("gross_enrolment_ratio", "lower_secondary", "General secondary first-cycle school-age population", "rate", "percent"),
    "3.5.16": ("gross_enrolment_ratio", "upper_secondary", "General secondary second-cycle school-age population", "rate", "percent"),
    # added 2026-12-12 (new schema topics)
    "3.5.2": ("gross_intake_ratio_first_grade", "primary", "Primary entry-age population (CI)", "rate", "percent"),
    "3.5.9": ("exam_pass_rate", "all", "Candidates sitting the CEP", "rate", "percent"),
    "3.5.11": ("pupils_per_class", "primary", "Pupils per class (groupe pédagogique), primary", "ratio", "ratio"),
    "3.5.12": ("pupils_per_classroom", "primary", "Pupils per classroom, primary", "ratio", "ratio"),
    "3.5.21": ("pupils_per_class", "lower_secondary", "Pupils per class (groupe pédagogique), general secondary first cycle", "ratio", "ratio"),
    "3.5.22": ("pupils_per_class", "upper_secondary", "Pupils per class (groupe pédagogique), general secondary second cycle", "ratio", "ratio"),
}
_DEPTS = ("Alibori", "Atacora", "Atlantique", "Borgou", "Collines", "Couffo", "Donga", "Littoral",
          "Mono", "Ouémé", "Plateau", "Zou", "Ensemble")
_NUM = re.compile(r"^\d+(?:[,.]\d+)?$")   # one cell prints a decimal point ("149.8")


def _f(t):
    return float(t.replace(",", "."))


def _rec(table, area, sex, year, value):
    topic, level, pop, measure, unit = _TABLES[table]
    nat = area == "Ensemble"
    return {
        "survey": SURVEY, "survey_type": "admin", "data_owner": "nso",
        "topic": topic, "level": level, "category": "CEP" if topic == "exam_pass_rate" else "Total",
        "population": pop,
        "sex": sex, "age_group": "Total", "breakdown": "total" if nat else "region",
        "breakdown_label": "Total" if nat else "Département",
        "characteristic": "Total" if nat else area,
        "geography": "Total country" if nat else area, "locality": "all",
        "period": year, "reference_period": year, "frequency": "annual",
        "measure": measure, "value": value, "unit": unit,
        "base_n": "", "flag": "", "table_ref": f"Tableau de Bord Social 2019-2020, Tableau {table}",
        "series_code": "",
    }


def parse(local_path: str) -> pd.DataFrame:
    fitz.TOOLS.mupdf_display_errors(False)
    doc = fitz.open(local_path)
    pages = [i for i, p in enumerate(doc) if i > 6 and re.search(r"Tableau\s*3\.5\.\d+\s*:", p.get_text())]
    with pdfplumber.open(local_path) as pdf:
        lines = []
        for i in pages:
            lines += [l.strip() for l in (pdf.pages[i].extract_text() or "").splitlines()]
    rows = []
    for tab in _TABLES:
        start = next(k for k, l in enumerate(lines) if re.match(rf"^Tableau\s*{re.escape(tab)}\s*:", l))
        body = []
        for l in lines[start + 1:]:
            if l.startswith("Source") or l.startswith("Tableau"):
                break
            body.append(l)
        years = next(re.findall(r"\b(20\d\d)\b", l) for l in body if len(re.findall(r"\b20\d\d\b", l)) >= 5)
        n = len(years)
        # a row's last value is sometimes printed alone on the next line
        merged = []
        for l in body:
            if merged and _NUM.match(l) and len(merged[-1].split()) >= n \
                    and sum(bool(_NUM.match(t)) for t in merged[-1].split()) == n - 1:
                merged[-1] += " " + l
            else:
                merged.append(l)
        body = merged
        trip, got = {}, {}
        for l in body:
            toks = l.split()
            if len(toks) < n + 1 or not all(_NUM.match(t) for t in toks[-n:]):
                continue
            vals = [_f(t) for t in toks[-n:]]
            lab = toks[:-n]
            if lab and lab[-1] in ("M", "F", "T"):
                sx, name = lab[-1], " ".join(lab[:-1])
                if sx == "F" and name:
                    trip["name"] = name
                trip[sx] = vals
                if sx == "T":
                    if trip.get("name") in _DEPTS and {"M", "F"} <= set(trip):
                        got[trip["name"]] = (trip["M"], trip["F"], trip["T"])
                    trip = {}
            else:
                name = " ".join(lab)
                if name in _DEPTS:
                    got[name] = (None, None, vals)
        if "Ensemble" not in got or len(got) < 10:
            raise ValueError(f"Tableau {tab}: areas read {sorted(got)}")
        for area, (m, f, t) in got.items():
            for j, y in enumerate(years):
                if m is None:
                    rows.append(_rec(tab, area, "total", y, t[j]))
                    continue
                if not min(m[j], f[j]) - 0.15 <= t[j] <= max(m[j], f[j]) + 0.15:
                    continue
                for sex, v in (("male", m[j]), ("female", f[j]), ("total", t[j])):
                    rows.append(_rec(tab, area, sex, y, v))
    return pd.DataFrame(rows)


PARSERS = {"benin_tbs_2019_2020_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Benin/benin_tableau_de_bord_social_2019_2020.pdf"
CHECKS = {
    ("gross_enrolment_ratio", "primary", "Primary school-age population (6-11)", "total", "Total", "2020"): 107.8,
    ("gross_enrolment_ratio", "primary", "Primary school-age population (6-11)", "female", "Total", "2015"): 123.4,
    ("gross_intake_ratio_first_grade", "primary", "Primary entry-age population (CI)", "total", "Total", "2020"): 148.5,
    ("exam_pass_rate", "all", "Candidates sitting the CEP", "total", "CEP", "2016"): 57.7,
    ("pupils_per_classroom", "primary", "Pupils per classroom, primary", "total", "Total", "2020"): 38.4,
    ("pupils_per_class", "upper_secondary", "Pupils per class (groupe pédagogique), general secondary second cycle", "total", "Total", "2015"): 32,
}
