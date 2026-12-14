"""Shared reader for Mali's EMOP reports (Enquête Modulaire et Permanente
auprès des Ménages, INSTAT), passage 1 -- helper, not a round.

EMOP is INSTAT's own continuous household survey; passage 1 carries the
education module. Each report is its own round ("Mali EMOP 2024 (passage 1)",
period = the survey year printed in the tables' source line "Source :
EMOP-2024, passage 1 (...)"), survey_type household_survey, data_owner nso.

Tables read: gross and net school enrolment rates ("taux brut / net de
scolarisation") of the enseignement fondamental, first cycle (fondamental 1,
the primary cycle -> level primary) and second cycle (fondamental 2 -> level
lower_secondary), by region, milieu (Urbain / Rural) and sex (Masculin /
Féminin / Ensemble). Three layouts occur:
  2 numbers per row  -- TBS, TNS (2020, 2022, 2023);
  2 numbers per row  -- TBS fondamental 1, TBS fondamental 2 (2021, one table
                        for both cycles, no net rate);
  8 numbers per row  -- TBS, its 95 % interval and CV, TNS, its interval and CV
                        (2024-2026; the intervals and CVs are not stored).
The 2014-2019 reports print these rates only as charts and are not read.
WITHHELD: rows whose every printed rate is 0 (regions with no sampled pupils,
e.g. Taoudenit 2022 fondamental 2 "0,0 0,00"; Ménaka 2024 TNS with a 0,0-0,0
interval), and sex triplets whose Ensemble lies outside Masculin / Féminin.
"""
from __future__ import annotations

import re

import fitz
import pdfplumber

_NUM = re.compile(r"^-?\d+(?:,\d+)?$")
POP = {"primary": "Fondamental 1 (primary) school-age population",
       "lower_secondary": "Fondamental 2 (lower secondary) school-age population"}


def _rows(block):
    """(section, label, [numbers]) for the Région / Milieu / Sexe rows."""
    out, sec = [], None
    for l in block.splitlines():
        l = l.strip()
        if l in ("Région", "Milieu", "Sexe", "Milieu de résidence", "Région/Milieu/Sexe"):
            sec = "Milieu" if l.startswith("Milieu") else l if l in ("Région", "Sexe") else sec
            continue
        toks = l.split()
        k = len(toks)
        while k > 0 and _NUM.match(toks[k - 1]):
            k -= 1
        if k == 0 or k == len(toks) or sec is None:
            continue
        label = re.sub(r"\s*-\s*", "-", " ".join(toks[:k]))   # "Gao -Ménaka" -> "Gao-Ménaka"
        out.append((sec, label, [float(t.replace(",", ".")) for t in toks[k:]]))
    return out


def _rec(survey, period, topic, level, sex, br, char, geo, value, tref):
    return {
        "survey": survey, "survey_type": "household_survey", "data_owner": "nso",
        "topic": topic, "level": level, "category": "Total", "population": POP[level],
        "sex": sex, "age_group": "Total", "breakdown": br,
        "breakdown_label": {"total": "Total", "region": "Région", "residence": "Milieu"}[br],
        "characteristic": char, "geography": geo,
        "locality": {"Urbain": "urban", "Rural": "rural"}.get(char, "all") if br == "residence" else "all",
        "period": period, "reference_period": period, "frequency": "ad_hoc",
        "measure": "rate", "value": value, "unit": "percent",
        "base_n": "", "flag": "", "table_ref": tref, "series_code": "",
    }


def parse_report(path):
    fitz.TOOLS.mupdf_display_errors(False)
    doc = fitz.open(path)
    pages = [i for i, p in enumerate(doc)
             if re.search(r"(?i)Tableau[^:]{0,14}:[\s\S]{0,160}scolarisation[\s\S]{0,140}fondamental",
                          p.get_text())
             and re.search(r"Source\s*:\s*EMOP", p.get_text())]
    rows, survey = [], None
    with pdfplumber.open(path) as pdf:
        for i in pages:
            text = pdf.pages[i].extract_text() or ""
            for block in re.split(r"(?=Tableau\s*[\d.\- ]+\s*:)", text):
                head = " ".join(block.splitlines()[:3])
                if not re.search(r"(?i)scolarisation", head) or not re.search(r"(?i)fondamental", head):
                    continue
                if re.search(r"(?i)primaire et du secondaire", head):
                    continue                      # NER-by-sex x region table, not read
                m = re.search(r"Source\s*:\s*EMOP[- ]?(\d{4}),?\s*passage\s*1", block)
                if not m:
                    continue
                period = m.group(1)
                survey = f"Mali EMOP {period} (passage 1)"
                tref = re.match(r"Tableau\s*[\d.\- ]+", block).group(0).strip()
                both = re.search(r"(?i)fondamental\s*1\s*et\s*2", head)
                level = ("primary" if both or re.search(r"(?i)fondamental\s*-?\s*(1|I\b|-\s*\n?\s*1)", head)
                         and not re.search(r"(?i)fondamental\s*2", head) else "lower_secondary")
                data = _rows(block)
                got = {}
                for sec, lab, nums in data:
                    if len(nums) == 8:
                        pair = (nums[0], nums[4])
                    elif len(nums) == 2:
                        pair = (nums[0], nums[1])
                    else:
                        continue
                    if all(v == 0 for v in pair):
                        continue
                    got[(sec, lab)] = pair
                if not got:
                    continue
                if both:
                    specs = [("gross_enrolment_ratio", "primary", 0),
                             ("gross_enrolment_ratio", "lower_secondary", 1)]
                else:
                    specs = [("gross_enrolment_ratio", level, 0), ("net_enrolment_ratio", level, 1)]
                for topic, lvl, k in specs:
                    sx = {lab: v[k] for (sec, lab), v in got.items() if sec == "Sexe"}
                    if {"Masculin", "Féminin", "Ensemble"} <= set(sx):
                        m_, f_, t_ = sx["Masculin"], sx["Féminin"], sx["Ensemble"]
                        if not min(m_, f_) - 0.15 <= t_ <= max(m_, f_) + 0.15:
                            sx = {}
                    for (sec, lab), v in got.items():
                        val = v[k]
                        if sec == "Sexe":
                            if lab not in sx:
                                continue
                            sex = {"Masculin": "male", "Féminin": "female", "Ensemble": "total"}.get(lab)
                            if sex is None:
                                continue
                            rows.append(_rec(survey, period, topic, lvl, sex, "total", "Total",
                                             "Total country", val, tref))
                        elif sec == "Milieu":
                            if lab in ("Urbain", "Rural"):
                                rows.append(_rec(survey, period, topic, lvl, "total", "residence",
                                                 lab, "Total country", val, tref))
                        elif sec == "Région":
                            if val == 0 and topic == "net_enrolment_ratio":
                                continue
                            rows.append(_rec(survey, period, topic, lvl, "total", "region",
                                             lab, lab, val, tref))
    return rows
