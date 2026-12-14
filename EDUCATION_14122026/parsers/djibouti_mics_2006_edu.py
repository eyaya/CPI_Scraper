"""Djibouti EDIM 2006 (MICS3, Ministère de la Santé with DISED -- now INSTAD) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/
Djibouti/djibouti_edim_2006_final_report.pdf, the IPUMS-MICS archive copy --
labelled fallback in the health descriptor; DISED is the named technical
partner), read in place through `discover: shared_copy`. Fieldwork 2006 ->
period 2006.

LAYOUT: MICS3 tables numbered "Tableau B.III.n :" (roman chapter numbers the
shared MICS finder does not read). Lines are rebuilt from PyMuPDF word boxes
with the health module's own line builder (`_lines`, `_find`); this module
reads the rows: label words first, then exactly the table's number of cells
(decimal commas; "na" not applicable; "*" suppressed; "(x)" kept with the
report's caution in `flag`; a stray "%" after a figure is typography).

Tables (all background characteristics as printed: sex, district -- the capital
"Djibouti" vs "Autres districts" --, residence, age, mother's education):
  B.III.1  % of children 36-59 months attending any pre-school programme
  B.III.3  net primary attendance ratio ("scolarisation nette"), children of
           primary school age (6-11), by sex (Garçons | Filles | Ensemble blocks)
  B.III.6  net secondary attendance ratio, children of secondary school age
           (12-18, the age rows printed), by sex
  B.III.8  gender parity indices of the net primary / secondary ratios (printed
           by district only -- no national row; its sex rows are "na")
  B.III.9  % literate, women 15-24 (MICS3 indicator 60)

NOT IN THIS ROUND: B.III.1's "% of grade-1 entrants who attended pre-school"
(no schema topic); B.III.4/B.III.7 (promotion, secondary-age children in
primary); QD.8 (attendance by single year of age, a data-quality appendix).
"""
from __future__ import annotations

import re

import pandas as pd

from indicators.health.parsers.djibouti_mics_2006 import _lines

from ._survey_edu import to_education

SURVEY = "Djibouti MICS 2006"
PERIOD = "2006"
REFERENCE_PERIOD = "2006"
_FLAG = "() Pourcentage basé sur moins de 50 cas non pondérés"

_HEADINGS = {
    "sexe": ("sex", "Sexe"), "district": ("district", "District"),
    "districts": ("district", "District"), "milieu": ("residence", "Milieu"),
    "résidence": ("residence", "Résidence"), "lieu de résidence": ("residence", "Lieu de résidence"),
    "âge": ("age", "Âge"), "age": ("age", "Âge"), "âge de l'enfant": ("age", "Âge de l'enfant"),
    "instruction de la mère": ("education", "Instruction de la mère"),
}
_SEX = {"garçon": "male", "garçons": "male", "fille": "female", "filles": "female"}
_NUM = re.compile(r"^\(?\d+(?:[.,]\d+)?\)?%?$|^\*$|^na$")

_ECE = "Children age 36-59 months"
_PRI = "Children of primary school age (6-11 years)"
_SEC = "Children of secondary school age (12-18 years)"
_GPI = "Ratio of girls' to boys' net {lvl} attendance ratio"
_LIT = "Women age 15-24"

# tid: (ncols, [(col, topic, level, population, sex, base_col)], age_group)
_SPECS = {
    "B.III.1": (4, [(0, "early_learning_participation", "pre_primary", _ECE, None, 1)], "36-59 months"),
    "B.III.3": (6, [(0, "net_attendance_ratio", "primary", _PRI, "male", 1),
                    (2, "net_attendance_ratio", "primary", _PRI, "female", 3),
                    (4, "net_attendance_ratio", "primary", _PRI, None, 5)], "6-11"),
    "B.III.6": (6, [(0, "net_attendance_ratio", "secondary", _SEC, "male", 1),
                    (2, "net_attendance_ratio", "secondary", _SEC, "female", 3),
                    (4, "net_attendance_ratio", "secondary", _SEC, None, 5)], "12-18"),
    "B.III.8": (6, [(2, "gender_parity_index", "primary", _GPI.format(lvl="primary"), None, None),
                    (5, "gender_parity_index", "secondary", _GPI.format(lvl="secondary"), None, None)],
                "Total"),
    "B.III.9": (3, [(0, "literacy_rate", "all", _LIT, "female", 2)], "15-24"),
}


# B.III.8 prints sex and district rows only (no national row): it ends at its footnote.
_NO_TOTAL = {"B.III.8"}


def _num(tok):
    if tok in ("*", "na"):
        return None, False
    paren = tok.startswith("(")
    return float(tok.strip("()%").replace(",", ".")), paren


def _split(toks, ncols):
    k = len(toks)
    while k > 0 and _NUM.match(toks[k - 1]):
        k -= 1
    nums = toks[k:]
    if len(nums) == ncols + 1 and k == 0:          # numeric row label (single-year ages)
        return nums[0], nums[1:]
    if len(nums) != ncols or k == 0:
        return None
    return " ".join(toks[:k]), nums


def _find(doc, tid):
    """The table's title line, skipping the list of tables (dot leaders + page)."""
    pat = re.compile(r"^Tabl(?:e|eau)\s+" + re.escape(tid) + r"\s*:?\s+[A-Z]")
    for p in doc:
        for i, toks in enumerate(_lines(p)):
            line = " ".join(toks)
            if pat.match(line) and not re.search(r"\.{2,}\s*\d+\s*$", line):
                return p, i
    raise ValueError(f"Tableau {tid} not found")


def _table(doc, tid):
    ncols, cols, age = _SPECS[tid]
    page, start = _find(doc, tid)
    recs, group, started = [], None, False
    for toks in _lines(page)[start + 1:]:
        s = " ".join(toks).strip()
        key = re.sub(r"\s*\*+$", "", s).lower()     # heading footnote stars ("... mère **")
        if key in _HEADINGS:
            group, started = _HEADINGS[key], True
            continue
        if not started:
            continue
        row = _split(toks, ncols)
        if row is None:
            # a row with every figure suppressed and a cell missing ("ND/Manquant 0 * 1 * 1"):
            # it carries no figure to emit
            tail = [t for t in toks if _NUM.match(t)]
            if tail and all(re.fullmatch(r"\*|\d+", t) for t in tail) and "*" in tail:
                continue
            if re.match(r"^(\*|\d+\s+[A-ZL]|\(\))", s):
                if tid in _NO_TOTAL and recs:
                    return recs
                raise ValueError(f"Tableau {tid}: footnote {s!r} before the Total row")
            raise ValueError(f"Tableau {tid}: unread line {s!r}")
        label, nums = row
        label = re.sub(r"\*+$", "", label).strip()
        if label == "Total":
            slug, blabel, bval = "total", "Total", "Total"
        else:
            if group is None:
                raise ValueError(f"Tableau {tid}: row {label!r} before any heading")
            slug, blabel, bval = group[0], group[1], label
        for c, topic, level, pop, csex, bcol in cols:
            v, paren = _num(nums[c])
            if v is None:
                continue
            rsex = _SEX.get(bval.lower()) if slug == "sex" else None
            if csex and rsex and csex != rsex:
                continue
            base = _num(nums[bcol])[0] if bcol is not None else None
            recs.append({
                "topic": "\x1f".join([topic, level, "Total",
                                      "index" if topic == "gender_parity_index" else "rate",
                                      "index" if topic == "gender_parity_index" else "percent",
                                      csex or rsex or "", pop, ""]),
                "population": pop, "sex": csex or rsex or "total",
                "age_group": bval if slug == "age" else age,
                "breakdown": slug, "breakdown_label": blabel, "breakdown_value": bval,
                "geography": "Total country", "value": v, "unit": "percent",
                "base_n": base, "flag": _FLAG if paren else "",
                "table_ref": f"Tableau {tid}", "series_code": f"T{tid}:c{c}",
            })
        if slug == "total":
            return recs
    raise ValueError(f"Tableau {tid}: no Total row")


def parse(local_path: str) -> pd.DataFrame:
    import pymupdf
    pymupdf.TOOLS.mupdf_display_errors(False)
    doc = pymupdf.open(local_path)
    recs = []
    for tid in _SPECS:
        recs.extend(_table(doc, tid))
    return to_education(recs, SURVEY, PERIOD, REFERENCE_PERIOD, "mics")


PARSERS = {"djibouti_mics_2006_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Djibouti/djibouti_edim_2006_final_report.pdf"
CHECKS = {
    ("early_learning_participation", "pre_primary", _ECE): 13.5,
    ("net_attendance_ratio", "primary", _PRI): 66.2,
    ("net_attendance_ratio", "primary", _PRI, "female"): 65.7,
    ("net_attendance_ratio", "secondary", _SEC): 40.9,
    ("net_attendance_ratio", "secondary", _SEC, "female"): 36.8,
    ("literacy_rate", "all", _LIT, "female"): 47.5,
}
