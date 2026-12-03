"""Botswana AIDS Impact Survey V (BAIS V) 2021 report -> tidy HIV prevalence rows.

Official name: "The Fifth Botswana AIDS Impact Survey 2021 (BAIS V) Report"
(August 2023). Implemented by the University of Maryland, Baltimore "in
collaboration with Government of Botswana institutions, including the NAHPA,
MOH, Statistics Botswana, ..." (report p23); Statistics Botswana is a named
collaborating institution (p2) and the Statistician General co-signs the
foreword. Fieldwork 2021 -> period 2021, survey_type "ais".

LAYOUT (why this module reads word boxes, not lines): the tables are typeset
so that PyMuPDF's text stream returns each COLUMN as a block (all labels, then
all male percentages, ...), and a row's cells sit up to ~2pt apart vertically.
So rows are rebuilt from word coordinates: a label in the left column, each
number assigned to the nearest label line (by y) and to the nearest of the six
column headings (Percentage / Number for Males, Females, Total; by x). The
dhs_report / mics_report line readers cannot see these rows at all.

Tables read (all background characteristics as printed):
  6.1 HIV prevalence, adults 15-49, by residence, district, marital status,
      education, wealth quintile, pregnancy status (pp53-54);
  6.2 the same for adults 15-64 (pp55-56);
  6.3 HIV prevalence by age, 0-64 (p58).
Male / female / total are three populations (the house convention: "Women age
15-49 tested for HIV" ...). Districts are Botswana's first-level units, so
they are breakdown `region` with geography = district. "*" (denominator < 25)
is suppressed and not emitted; "NA" (pregnancy for men) is not emitted; a
figure in parentheses keeps the table's caution in `flag`.

NOT IN THIS ROUND: no other in-scope topic (no ANC, delivery, vaccination,
nutrition tables -- BAIS is an HIV survey). Viral load suppression / 90-90-90
are outside the topic list.
"""
from __future__ import annotations

import re

from .dhs_report import to_frame

SURVEY = "Botswana BAIS 2021"
SURVEY_TYPE = "ais"
PERIOD = "2021"
REFERENCE_PERIOD = "2021"

_SEXES = (("male", "Men"), ("female", "Women"), ("total", "Women and men"))

# group headings as printed -> breakdown slug
_HEADINGS = {
    "Residence": "residence",
    "District": "region",
    "Marital status": "marital_status",
    "Education": "education",
    "Wealth quintile": "wealth_quintile",
    "Pregnancy status": "maternity_status",
}

_FLAG = "( ) Estimates based on a denominator less than 25 have been suppressed."   # as printed (6.2)

# table -> (pages 0-based, population age band, table title)
_TABLES = {
    "6.1": ((52, 53), "15-49", "HIV prevalence by demographic characteristics: Adults aged 15-49 years"),
    "6.2": ((54, 55), "15-64", "Prevalence of HIV among adults aged 15-64 years by sex and selected demographic characteristics"),
    "6.3": ((57,), "0-64", "HIV prevalence by age"),
}

_NUM = re.compile(r"^\(?[\d,]+(?:\.\d+)?\)?$|^\*$|^NA$")


def _rows(page):
    """[(label, [6 cells or None])] in page order, plus the group headings."""
    words = page.get_text("words")
    hdr_y = [w[1] for w in words if w[4] == "Characteristic" or (w[4] == "Age" and w[0] < 100)]
    if not hdr_y:
        raise ValueError(f"p{page.number + 1}: no 'Characteristic'/'Age' header")
    top = max(hdr_y) + 5
    # column anchors: the three 'Percentage' and three 'Number' headings
    pct = sorted(w[0] for w in words if w[4] == "Percentage" and w[1] < top)
    num = sorted(w[0] for w in words if w[4] == "Number" and w[1] < top)
    if len(pct) != 3 or len(num) != 3:
        raise ValueError(f"p{page.number + 1}: expected 3+3 column headings, got {pct} {num}")
    anchors = sorted([(x, "p") for x in pct] + [(x, "n") for x in num])
    # body words, above the footnotes
    stop = min([w[1] for w in words if w[1] > top and w[0] < 60
                and w[4] in ("*Estimates", "Note:", "(")] + [1e9])
    body = [w for w in words if top < w[1] < stop - 1]
    lab_words = [w for w in body if not _NUM.match(w[4])]
    lines: dict[int, list] = {}
    for w in lab_words:
        k = next((y for y in lines if abs(y - w[1]) < 3), None)
        lines.setdefault(k if k is not None else round(w[1]), []).append(w)
    labels = sorted((y, " ".join(x[4] for x in sorted(ws, key=lambda x: x[0]))) for y, ws in lines.items())
    cells = {y: [None] * 6 for y, _ in labels}
    for w in body:
        if not _NUM.match(w[4]):
            continue
        y = min(labels, key=lambda L: abs(L[0] - w[1]))[0]
        if abs(y - w[1]) > 16:       # a two-word Total label sits ~12pt above its numbers
            raise ValueError(f"p{page.number + 1}: number {w[4]!r} at y={w[1]:.0f} has no row")
        xc = w[2]                                         # right edge: numbers are right-aligned
        col = min(range(6), key=lambda i: abs(anchors[i][0] + 28 - xc))
        if cells[y][col] is not None:
            raise ValueError(f"p{page.number + 1}: two numbers in one cell at {w[4]!r}")
        cells[y][col] = w[4]
    return labels, cells


def _num(tok):
    if tok is None or tok in ("*", "NA"):
        return None, False
    paren = tok.startswith("(")
    return float(tok.strip("()").replace(",", "")), paren


def _records(doc, table, pages, band, title):
    recs = []
    group = None
    for pi in pages:
        page = doc[pi]
        if f"Table {table}" not in page.get_text():
            raise ValueError(f"Table {table} not on p{pi + 1}")
        labels, cells = _rows(page)
        for y, label in labels:
            row = cells[y]
            if all(c is None for c in row):
                if label in _HEADINGS:
                    group = (_HEADINGS[label], label)
                    continue
                if table == "6.3" and label in ("Males", "Females", "Total"):
                    continue
                raise ValueError(f"Table {table} p{pi + 1}: unknown label-only line {label!r}")
            if label in ("Males", "Females", "Total"):
                continue
            if any(c is None for c in row) and not any(c in ("*", "NA") for c in row if c):
                # every printed row has 6 cells ('*' / 'NA' fill the gaps)
                raise ValueError(f"Table {table} p{pi + 1}: row {label!r} has empty cells {row}")
            if table == "6.3":
                age = re.sub(r"^Total\s+", "", label)
                slug, blabel, bval, ag = "age", "Age", label, age
            elif label.startswith("Total "):
                slug, blabel, bval, ag = "total", "Total", "Total", band
            else:
                if group is None:
                    raise ValueError(f"Table {table}: row {label!r} before any heading")
                slug, blabel, bval, ag = group[0], group[1], label, band
            for si, (sex, who) in enumerate(_SEXES):
                v, paren = _num(row[2 * si])
                if v is None:
                    continue
                base, _ = _num(row[2 * si + 1])
                recs.append({
                    "topic": "hiv_prevalence",
                    "population": f"{who} age {band} tested for HIV",
                    "sex": sex,
                    "age_group": ag,
                    "breakdown": slug,
                    "breakdown_label": blabel,
                    "breakdown_value": bval,
                    "geography": bval if slug == "region" else "Total country",
                    "value": v,
                    "unit": "percent",
                    "ci_low": None, "ci_high": None,
                    "base_n": base,
                    "flag": _FLAG if paren else "",
                    "table_ref": f"Table {table}",
                    "series_code": f"T{table}:c{2 * si}",
                })
    return recs


def parse(local_path: str):
    import pymupdf
    pymupdf.TOOLS.mupdf_display_errors(False)
    doc = pymupdf.open(local_path)
    recs = []
    for table, (pages, band, title) in _TABLES.items():
        recs.extend(_records(doc, table, pages, band, title))
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD, survey_type=SURVEY_TYPE)


PARSERS = {"botswana_bais_2021": parse}
SOURCE_FILE = ("Botswana", "botswana_bais_v_2021_report.pdf")
CHECKS = {
    ("hiv_prevalence", "Women age 15-49 tested for HIV"): 23.8,
    ("hiv_prevalence", "Men age 15-49 tested for HIV"): 11.8,
    ("hiv_prevalence", "Women and men age 15-49 tested for HIV"): 17.9,
    ("hiv_prevalence", "Women and men age 15-64 tested for HIV"): 20.8,
}
