"""Liberia MIS 2022 final report (NMCP with LISGIS, and ICF) -> tidy health rows.

Official name: "Liberia Malaria Indicator Survey 2022" (2022 LMIS),
implemented by the National Malaria Control Program (NMCP) of the Ministry of
Health in collaboration with the Liberia Institute of Statistics and
Geo-Information Services (LISGIS); ICF (The DHS Program) technical
assistance. Source: LISGIS's own file (lisgis.gov.lr/admin_area/surveys/pdf/
202406268325381mi2022MIS44.pdf, via its Wayback `id_` capture; see
sources/liberia_mis_2022.yaml). Data collection 4 October - 12 December 2022
-> period 2022, reference_period "2022"; survey_type "mis".

Geography: the 6 statistical regions (Greater Monrovia, North Western, South
Central, South Eastern A/B, North Central; groups of counties) -> breakdown
`zone`, as in the Liberia DHS modules.

In-scope topics: ITN household ownership (Table 3.1); children under an ITN
(3.6); ANC from a skilled provider (3.9) and 4+ / 8+ ANC visits (3.10, by
background characteristics, DHS-8 layout) for the most recent live birth in
the 2 years preceding the survey.

NOT IN THIS ROUND: anaemia (Table 4.5 prints haemoglobin <8.0 g/dl only);
everything outside the MIS questionnaire (no contraception, delivery,
postnatal, immunisation or nutrition tables in the 2022 LMIS).
"""
from __future__ import annotations

import re

from .dhs_report import Col, TableSpec, parse_table, to_frame

SURVEY = "Liberia MIS 2022"
REFERENCE_PERIOD = "2022"
PERIOD = "2022"

HEADINGS = {
    "region": "zone",
    "region (continued)": "zone",
    "age (in months)": "age",
    "age in months": "age",
    "child's sex": "sex",
    "sex of child": "sex",
}
WRAPPED = {"south eastern", "south", "north", "secondary or", "secondary and"}

_HH = "Households"
_CH = "Children under age 5 who stayed in the household the night before the survey"
_W2 = "Women age 15-49 with a live birth in the 2 years preceding the survey (most recent birth)"
_F = dict(sex="female", age_group="15-49")

SPECS = [
    # % any net, % ITN, avg any, avg ITN, N hh, per 2 persons: any, ITN, N hh
    TableSpec("3.1", "Household possession of mosquito nets", 8,
              [Col(1, "itn_household_ownership", 4)], population=_HH),
    # % any net, % ITN, N children | in hh with ITN: % ITN, N
    TableSpec("3.6", "Use of mosquito nets by children", 5, [Col(1, "itn_use_children", 2)],
              population=_CH, age_group="0-59 months"),
    # Doctor, nurse/midwife, PA, trained trad. midwife, other, no ANC, Total, % skilled, N
    TableSpec("3.9", "Antenatal care", 9, [Col(7, "anc_skilled_provider", 8)],
              population=_W2, **_F),
    # Visits: none, 1, 2-3, 4-7, 8+, DK, Total, % 4+ | timing: no ANC, <4, 4-6, 7+, DK, Total |
    # N women, median months, N women with ANC
    TableSpec("3.10", "Number of antenatal care visits and timing of first visit", 17,
              [Col(7, "anc_4plus_visits", 14), Col(4, "anc_8plus_visits", 14)],
              population=_W2, **_F),
]
VISITS: list = []


# ------------------------------------------------------------ page reading
def _xform(d, b):
    x0, y0, x1, y1 = b
    if d == (1, 0):
        return x0, y0, x1, y1
    if d == (0, -1):
        return -y1, x0, -y0, x1
    if d == (0, 1):
        return y0, -x1, y1, -x0
    return None


def _page_lines(page, tol: float = 2.5) -> list[str]:
    """Lines in the page's dominant text direction (rotated tables read upright)."""
    lines = [(tuple(round(v) for v in l["dir"]), l)
             for b in page.get_text("rawdict")["blocks"] for l in b.get("lines", [])]
    if not lines:
        return []
    counts: dict = {}
    for d, _ in lines:
        counts[d] = counts.get(d, 0) + 1
    dom = max(counts, key=counts.get)
    words = []
    for d, l in lines:
        if d != dom or _xform(d, (0, 0, 0, 0)) is None:
            continue
        cur: list = []

        def flush():
            if cur:
                bs = [_xform(d, c["bbox"]) for c in cur]
                words.append((min(b[0] for b in bs), min(b[1] for b in bs),
                              max(b[2] for b in bs), max(b[3] for b in bs),
                              "".join(c["c"] for c in cur)))
                cur.clear()
        for s in l["spans"]:
            for c in s["chars"]:
                if c["c"].isspace():
                    flush()
                else:
                    cur.append(c)
        flush()
    words.sort(key=lambda w: ((w[1] + w[3]) / 2, w[0]))
    out: list[list] = []
    ys: list[float] = []
    for w in words:
        yc = (w[1] + w[3]) / 2
        if out and abs(ys[-1] - yc) <= tol:
            out[-1].append(w)
        else:
            out.append([w])
            ys.append(yc)
    return [" ".join(w[4] for w in sorted(l, key=lambda w: w[0])) for l in out]


def _read_pages(path: str) -> list[list[str]]:
    import pymupdf
    pymupdf.TOOLS.mupdf_display_errors(False)
    with pymupdf.open(path) as doc:
        return [_page_lines(p) for p in doc]


def _prep(pages):
    """Numbered all-caps section headings, "Total includes ..." lines and an
    abbreviation legend ("JSS = ...") end a table; a lone footnote digit is
    joined to its text; "nc" / "<0.1" cells are suppressed."""
    out = []
    for p in pages:
        new = []
        i = 0
        while i < len(p):
            s = p[i]
            if re.fullmatch(r"\d", s) and i + 1 < len(p):
                s = s + " " + p[i + 1]
                i += 1
            if re.match(r"^\d+\.\d+(\.\d+)? [A-Z][A-Z ,]{3,}$", s) or s.startswith("Total includes ") \
                    or re.match(r"^[A-Z]{2,5} = [A-Z]", s):     # abbreviation legend
                s = "Note: " + s
            new.append(" ".join("*" if t in ("nc", "<0.1", "(<0.1)") else t for t in s.split()))
            i += 1
        out.append(new)
    return out


def _rec(topic, population, value, breakdown, label, bval, table, col, sex="total",
         age_group="Total", unit="percent", lo=None, hi=None, base=None):
    return {"topic": topic, "population": population, "sex": sex, "age_group": age_group,
            "breakdown": breakdown, "breakdown_label": label, "breakdown_value": bval,
            "geography": "Total country", "value": value, "unit": unit, "ci_low": lo,
            "ci_high": hi, "base_n": base, "flag": "", "table_ref": f"Table {table}",
            "series_code": f"T{table}:{col}"}


def _num(t):
    return float(t.replace(",", ""))


def _visits(pages, table, row, topic, population):
    """A residence-only ANC-visits cross-tab (Urban, Rural, Total columns):
    the figures of row `row` ("4+" / "8+") and the "Number of women" row,
    taken from the END of their lines (the table may share lines with text)."""
    title = f"Table {table} Number of antenatal care visits"
    rr = re.escape(row)
    for lines in reversed(pages):          # the table itself is the last occurrence
        hits = [i for i, l in enumerate(lines) if title in l]
        if hits and sum("...." in l for l in lines) < 3 and not lines[hits[0]].rstrip()[-1:].isdigit():
            sub = lines[hits[0]:]
            vals = next(re.search(rf"(?:^|\s){rr} (\d+\.\d) (\d+\.\d) (\d+\.\d)$", l).groups()
                        for l in sub if re.search(rf"(?:^|\s){rr} \d+\.\d \d+\.\d \d+\.\d$", l))
            n = next(re.search(r"Number of women ([\d,]+) ([\d,]+) ([\d,]+)$", l).groups()
                     for l in sub if re.search(r"Number of women [\d,]+ [\d,]+ [\d,]+$", l))
            out = []
            for v, b, lab in zip(vals, n, ("Urban", "Rural", "Total")):
                tot = lab == "Total"
                out.append(_rec(topic, population, _num(v),
                                "total" if tot else "residence", "Total" if tot else "Residence",
                                lab, table, row, sex="female", age_group="15-49", base=_num(b)))
            return out
    raise ValueError(f"{title} not found")


def parse(local_path: str):
    pages = _prep(_read_pages(local_path))
    recs = []
    for spec in SPECS:
        recs.extend(parse_table(pages, spec, HEADINGS, WRAPPED))
    for args in VISITS:
        recs.extend(_visits(pages, *args))
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD, survey_type="mis")


PARSERS = {"liberia_mis_2022": parse}
SOURCE_FILE = ("Liberia", "liberia_mis_2022_final_report.pdf")
CHECKS = {
    ("itn_household_ownership", _HH): 72.3,
    ("itn_use_children", _CH): 50.3,
    ("anc_skilled_provider", _W2): 97.8,
    ("anc_4plus_visits", _W2): 83.8,
    ("anc_8plus_visits", _W2): 20.7,
}
