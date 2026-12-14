"""Shared reader for the MICS "Préparation à l'école" (school readiness) table
-- helper, not a round. Added 2026-12-12.

MICS indicator LN.3 / 7.2: percentage of children attending the first grade of
primary school who attended pre-school the previous year, with the weighted
number of first-grade children (base_n). French MICS reports (Tableau ED.2 /
LN.2.1) are read from the copy the health indicator retains (shared_copy),
under the SAME survey label as the round's existing education rows.

Rows read: Total (printed "Total", "Ensemble" or the country name), sex (Masculin / Féminin, Garçon / Fille), region /
département, milieu de résidence (Urbain / Rural only -- nested sub-areas such
as "Cotonou" / "Autre urbain" are not read), mother's education, wealth
quintile. Other cuts (religion, ethnicity, functional difficulty, Guinea's
"Région naturelle", which repeats Conakry) are not read.
Values printed in parentheses (25-49 unweighted cases) are kept and flagged;
"*" cells (fewer than 25 cases) carry no value and are skipped.
"""
from __future__ import annotations

import re

import fitz
import pdfplumber

POP = "Children attending the first grade of primary school"
_SECTIONS = [
    (r"^Sexe$", "sex", "Sexe"),
    (r"^(Région|Région de résidence|Département|Departement)$", "region", None),
    (r"^Milieu de r[ée]sidence$", "residence", "Milieu de résidence"),
    (r"(Niveau d.)?[Ii]nstruction de l?a? ?m[èe]re$", "education", "Instruction de la mère"),
    (r"^Quintile", "wealth_quintile", None),
    (r"^Indice de bien", "wealth_quintile", None),
]
_STOP = re.compile(r"^(Religion|Ethnie|Difficult|Groupe ethnique|Langue|Région naturelle)", re.I)
_TOTAL = {"Total", "Ensemble", "Guinée", "Bénin", "Togo", "Côte d'Ivoire"}
_ROW = re.compile(r"^(?P<lab>[^\d(*\[].*?)\s+(?P<open>\()?(?P<pct>\d+,\d)\)?\s+(?P<n>\d{1,3}(?: \d{3})*|\d+)$")


def _section(line):
    for pat, br, lab in _SECTIONS:
        m = re.search(pat, line.strip())
        if m:
            return br, (lab or line.strip())
    return None


def parse_report(path, survey, period, table_ref):
    fitz.TOOLS.mupdf_display_errors(False)
    doc = fitz.open(path)
    pages = [i for i, p in enumerate(doc)
             if i > 30 and re.search(r"Tableau\s*(ED\.2|LN\.2\.1)\s*:\s*Préparation", p.get_text())]
    if not pages:
        raise ValueError(f"{survey}: school-readiness table not found")
    rows, seen = [], set()
    with pdfplumber.open(path) as pdf:
        lines = []
        for i in sorted(set(pages + [pages[0] - 1])):
            lines += [l.strip() for l in (pdf.pages[i].extract_text() or "").splitlines()]
    br, blab, started = None, None, False
    for l in lines:
        if re.search(r"Tableau\s*(ED\.2|LN\.2\.1)", l):
            started = True
            continue
        if not started:
            continue
        if re.match(r"^(\d|\[1\])\s+Indicateur MICS", l):
            break
        sec = _section(l.split("  ")[-1]) or (_section(l) if len(l) < 60 else None)
        if sec:
            br, blab = sec
            continue
        if _STOP.search(l):
            br = "skip"
            continue
        m = _ROW.match(l)
        if not m:
            continue
        lab = m.group("lab").strip()
        if lab in _TOTAL:
            b, bl, ch = "total", "Total", "Total"
        elif br in (None, "skip"):
            continue
        else:
            if br == "residence" and lab not in ("Urbain", "Rural"):
                continue
            b, bl, ch = br, blab, lab
        key = (b, ch)
        if key in seen:
            continue
        seen.add(key)
        geo = ch if b == "region" else "Total country"
        rows.append({
            "survey": survey, "survey_type": "mics", "data_owner": "nso",
            "topic": "school_readiness", "level": "primary", "category": "Total", "population": POP,
            "sex": "total", "age_group": "Total", "breakdown": b, "breakdown_label": bl,
            "characteristic": ch, "geography": geo,
            "locality": {"Urbain": "urban", "Rural": "rural"}.get(ch, "all") if b == "residence" else "all",
            "period": period, "reference_period": period, "frequency": "ad_hoc",
            "measure": "rate", "value": float(m.group("pct").replace(",", ".")), "unit": "percent",
            "base_n": float(m.group("n").replace(" ", "")),
            "flag": "based on 25-49 unweighted cases" if m.group("open") else "",
            "table_ref": table_ref, "series_code": "",
        })
    if not any(r["breakdown"] == "total" for r in rows):
        raise ValueError(f"{survey}: no Total row")
    return rows
