"""Djibouti EDIM 2006 (Enquête Djiboutienne à Indicateurs Multiples, MICS3)
final report -> tidy health rows.

Official name: "EDIM - Enquête Djiboutienne à Indicateurs Multiples, Rapport
Final" (Ministère de la Santé, Ligue des Etats Arabes / PAPFAM, December
2007). An adaptation of MICS3, "réalisée en 2006 par le Ministère de la Santé,
avec la collaboration de la Direction de la Statistique" (introduction); the
preface credits the Direction de la Statistique et des Etudes Démographiques
(DISED, now INSTAD) as the institution "qui a pris en charge l'aspect
technique" -- a named implementing partner. Fieldwork 2006 -> period 2006,
survey_type "mics". Report in French: labels kept as printed.

LAYOUT: MICS3 tables numbered "Tableau C.III.1 :" (roman chapter numbers,
which mics_report's finder does not read); rows are rebuilt from PyMuPDF word
boxes grouped by line (y), label words first, then the numbers. A label split
around its numbers ("Autres" / numbers / "districts") is joined. Decimal
commas (and the odd decimal point, "Non-formel (77.1)") are read; a figure in
parentheses keeps the table's caution in `flag`; "*" (fewer than 25 cases) is
suppressed and not emitted.

Breakdowns: Sexe (sex), District ("Djibouti" / "Autres districts": the
capital district vs the rest -- breakdown `district`), Milieu / Lieu de
résidence (residence), Age (child's age in months, or woman's age), Instruction
(de la mère) (education), Nombre d'enfants vivants (living_children).

NOT IN THIS ROUND: ARI care seeking (C.IV.3 prints antibiotic treatment of
suspected pneumonia, a different quantity); zinc (not asked); ANC 4+ (not
tabulated); postnatal care, MMR, anaemia, HIV prevalence (not measured);
neonatal mortality (C.II.1 prints infant / under-5 only); vaccination by
background characteristics (C.IV.1 prints the national figures only).
"""
from __future__ import annotations

import re

from .dhs_report import to_frame

SURVEY = "Djibouti MICS 2006"
SURVEY_TYPE = "mics"
PERIOD = "2006"
REFERENCE_PERIOD = "2006"

_FLAG = "() Pourcentage basé sur moins de 50 cas non pondérés"

_HEADINGS = {
    "sexe": ("sex", "Sexe"),
    "district": ("district", "District"),
    "districts": ("district", "District"),
    "milieu": ("residence", "Milieu"),
    "lieu de résidence": ("residence", "Lieu de résidence"),
    "résidence": ("residence", "Résidence"),
    "age": ("age", "Age"),
    "instruction de la mère": ("education", "Instruction de la mère"),
    "instruction": ("education", "Instruction"),
    "nombre d'enfants vivants": ("living_children", "Nombre d'enfants vivants"),
}
_SEX = {"masculin": "male", "garçon": "male", "féminin": "female", "fille": "female"}

_NUMTOK = re.compile(r"^\(?\d+(?:[.,]\d+)?\)?$|^\*$")

_U5 = "Children age 0-59 months"
_WOMEN_BIRTH = "Women age 15-49 with a live birth in the 2 years preceding the survey"

# table id -> (ncols, [(col, topic, population, age_group)], base col)
_SPECS = {
    "C.III.1": (8, [(0, "underweight", _U5, "0-59 months"), (2, "stunting", _U5, "0-59 months"),
                    (4, "wasting", _U5, "0-59 months"), (6, "overweight", _U5, "0-59 months")], 7),
    "C.III.3": (10, [(2, "exclusive_breastfeeding", "Children age 0-5 months", "0-5 months")], 3),   # cols: 0-3 m EBF, n, 0-5 m EBF, n, ...
    "C.III.6": (3, [(0, "low_birth_weight", "Live births in the 2 years preceding the survey", "all")], 2),
    "C.IV.2": (8, [(2, "diarrhoea_ors", "Children age 0-59 months with diarrhoea in the 2 weeks preceding the survey", "0-59 months")], 7),
    "C.IV.4": (6, [(1, "itn_use_children", _U5, "0-59 months")], 5),
    "D.III.1": (12, [(10, "contraceptive_prevalence_any", "Currently married or in union women age 15-49", "15-49"),
                     (8, "contraceptive_prevalence_modern", "Currently married or in union women age 15-49", "15-49")], 11),
    "D.IV.2": (9, [(7, "anc_skilled_provider", _WOMEN_BIRTH, "15-49")], 8),
    "D.IV.3": (10, [(7, "skilled_birth_attendance", _WOMEN_BIRTH, "15-49"),
                    (8, "facility_delivery", _WOMEN_BIRTH, "15-49")], 9),
}

# Tableau C.IV.1 (national only): rows = vaccines, "Total enfants vaccinés avant l'enquête" = col 2
_VACC = {"DPT 3": "vaccination_dtp3", "Rougeoles": "vaccination_mcv1", "Tous": "fully_vaccinated_basic"}
_VACC_POP = "Children age 12-23 months"


def _lines(page):
    ws = sorted(page.get_text("words"), key=lambda w: (w[1], w[0]))
    rows = []
    for w in ws:
        if rows and abs(rows[-1][0] - w[1]) < 3:
            rows[-1][1].append(w)
        else:
            rows.append([w[1], [w]])
    return [[x[4] for x in sorted(r, key=lambda x: x[0])] for _, r in rows]


def _num(tok):
    if tok == "*":
        return None, False
    paren = tok.startswith("(")
    return float(tok.strip("()").replace(",", ".")), paren


def _split(toks, ncols):
    """(label, numbers) when the line ends in exactly ncols number tokens."""
    k = len(toks)
    while k > 0 and _NUMTOK.match(toks[k - 1]):
        k -= 1
    nums = toks[k:]
    if len(nums) == ncols + 1 and k == 0:          # numeric row label ("0", "1", ... "4+")
        return nums[0], nums[1:]
    if len(nums) != ncols:
        return None
    return " ".join(toks[:k]), nums


def _find(doc, tid):
    pat = re.compile(r"^Tabl(?:e|eau)\s+" + re.escape(tid) + r"\.?\s*:?\s+[A-Z]")
    for p in doc:
        for i, toks in enumerate(_lines(p)):
            line = " ".join(toks)
            if pat.match(line) and "...." not in line:      # skip the list of tables
                return p, i
    raise ValueError(f"Tableau {tid} not found")


def _table(doc, tid):
    ncols, cols, base_col = _SPECS[tid]
    page, start = _find(doc, tid)
    lines = _lines(page)[start + 1:]
    recs, group, pending, started = [], None, [], False
    i = 0
    while i < len(lines):
        toks = lines[i]
        s = " ".join(toks)
        key = s.strip().lower()
        if key in _HEADINGS:
            group, pending, started = _HEADINGS[key], [], True
            i += 1
            continue
        if not started:
            i += 1
            continue
        row = _split(toks, ncols)
        if row is None:
            if re.match(r"^(\(\)|\*|\d+\s+[A-Z])", s):
                raise ValueError(f"Tableau {tid}: footnote {s!r} before the Total row")
            pending.append(s)
            i += 1
            continue
        label, nums = row
        if not label:                              # label split around its numbers
            nxt = " ".join(lines[i + 1]) if i + 1 < len(lines) else ""
            label = " ".join(pending + [nxt]).strip()
            i += 1
        elif pending:
            raise ValueError(f"Tableau {tid}: unexplained line(s) {pending!r} before {label!r}")
        pending = []
        i += 1
        if label == "Total":
            slug, blabel, bval = "total", "Total", "Total"
        else:
            if group is None:
                raise ValueError(f"Tableau {tid}: row {label!r} before any heading")
            slug, blabel, bval = group[0], group[1], label
        base = _num(nums[base_col])[0]
        for c, topic, pop, age in cols:
            v, paren = _num(nums[c])
            if v is None:
                continue
            sex = _SEX.get(bval.lower(), "total") if slug == "sex" else (
                "female" if pop.startswith(("Women", "Currently")) else "total")
            recs.append({
                "topic": topic, "population": pop, "sex": sex,
                "age_group": bval if slug == "age" else age,
                "breakdown": slug, "breakdown_label": blabel, "breakdown_value": bval,
                "geography": "Total country", "value": v, "unit": "percent",
                "ci_low": None, "ci_high": None, "base_n": base,
                "flag": _FLAG if paren else "", "table_ref": f"Tableau {tid}",
                "series_code": f"T{tid}:c{c}",
            })
        if slug == "total":
            return recs
    raise ValueError(f"Tableau {tid}: no Total row")


def _vaccination(doc):
    page, start = _find(doc, "C.IV.1")
    recs = []
    for toks in _lines(page)[start + 1:]:
        s = " ".join(toks)
        m = re.match(r"^(DPT 3|Rougeoles|Tous)\s*\d*\s+(\S+)\s+(\S+)\s+(\S+)\s+(\S+)$", s)
        if not m:
            continue
        recs.append({
            "topic": _VACC[m.group(1)], "population": _VACC_POP, "sex": "total",
            "age_group": "12-23 months", "breakdown": "total", "breakdown_label": "Total",
            "breakdown_value": "Total", "geography": "Total country",
            "value": _num(m.group(4))[0], "unit": "percent", "ci_low": None, "ci_high": None,
            "base_n": 450.0, "flag": "", "table_ref": "Tableau C.IV.1",
            "series_code": "TC.IV.1:c2",
        })
    if len(recs) != 3:
        raise ValueError(f"Tableau C.IV.1: expected DPT 3 / Rougeoles / Tous, got {len(recs)} rows")
    if not any("Nombre d'enfants de 12-23 mois 450" in " ".join(t) for t in _lines(page)):
        raise ValueError("Tableau C.IV.1: base 'Nombre d'enfants de 12-23 mois 450' not found")
    return recs


def parse(local_path: str):
    import pymupdf
    pymupdf.TOOLS.mupdf_display_errors(False)
    doc = pymupdf.open(local_path)
    recs = []
    for tid in _SPECS:
        recs.extend(_table(doc, tid))
    recs.extend(_vaccination(doc))
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD, survey_type=SURVEY_TYPE)


PARSERS = {"djibouti_mics_2006": parse}
SOURCE_FILE = ("Djibouti", "djibouti_edim_2006_final_report.pdf")
CHECKS = {
    ("underweight", _U5): 28.9,
    ("stunting", _U5): 32.6,
    ("wasting", _U5): 20.7,
    ("overweight", _U5): 10.2,
    ("exclusive_breastfeeding", "Children age 0-5 months"): 1.3,
    ("low_birth_weight", "Live births in the 2 years preceding the survey"): 10.2,
    ("itn_use_children", _U5): 1.3,
    ("contraceptive_prevalence_any", "Currently married or in union women age 15-49"): 17.8,
    ("contraceptive_prevalence_modern", "Currently married or in union women age 15-49"): 17.1,
    ("anc_skilled_provider", _WOMEN_BIRTH): 92.3,
    ("skilled_birth_attendance", _WOMEN_BIRTH): 92.9,
    ("facility_delivery", _WOMEN_BIRTH): 87.4,
    ("vaccination_dtp3", _VACC_POP): 61.2,
    ("vaccination_mcv1", _VACC_POP): 73.5,
    ("fully_vaccinated_basic", _VACC_POP): 39.0,
}
