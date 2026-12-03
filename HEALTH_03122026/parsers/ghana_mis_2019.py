"""Ghana MIS 2019 final report (GSS, with GHS / NMCP and ICF) -> tidy health rows.

Official name: "Ghana Malaria Indicator Survey 2019" (2019 GMIS), implemented
by the Ghana Statistical Service (GSS) in close collaboration with the
National Malaria Control Programme (NMCP) and the National Public Health and
Reference Laboratory (NPHRL) of the Ghana Health Service; ICF (The DHS
Program) technical assistance. Source: GSS's own file
(statsghana.gov.gh/gssmain/fileUpload/pressrelease/MIS35.pdf, via its Wayback
`id_` capture; see sources/ghana_mis_2019.yaml). Fieldwork September -
November 2019 -> period 2019, reference_period "2019". survey_type "mis".

Geography: the 10 (pre-2019) regions -> breakdown `region`.

In-scope topics: health insurance, women registered and covered by any
health insurance (Table 2.11); ITN household ownership (3.1); children under
an ITN (3.7); ANC from a skilled provider (3.11); 8+ ANC visits by residence
(Table 3.12, read by `_visits`; the table prints 4, 5, 6, 7 and 8+ visits as
separate rows, so no "4+" figure is printed and none is derived). ANC is for
the most recent live birth in the 5 years preceding the survey.

NOT IN THIS ROUND: anaemia (Table 4.5 prints haemoglobin <8.0 g/dl only);
ANC 4+ visits (not printed as a figure); no delivery, immunisation,
nutrition, mortality or HIV module in this MIS.
"""
from __future__ import annotations

import re

from .dhs_report import Col, TableSpec, parse_table, to_frame

SURVEY = "Ghana MIS 2019"
REFERENCE_PERIOD = "2019"
PERIOD = "2019"

HEADINGS = {
    "age (in months)": "age",
    "age in months": "age",
    "age at birth": "mother_age",
}
WRAPPED = {"brong", "upper", "greater", "secondary or", "more than", "secondary/sss/shs", "secondary/sss/"}

_HH = "Households"
_CH = "Children under age 5 who stayed in the household the night before the survey"
_W5 = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_F = dict(sex="female", age_group="15-49")

SPECS = [
    # % aware malaria care covered by NHIS, % covered by any health insurance, N women |
    # among covered: NHIS, employer, mutual/community, other private, N covered
    TableSpec("2.11", "Women", 8, [Col(1, "health_insurance_coverage", 2)],
              population="Women age 15-49", **_F),
    # % any net, % ITN, avg any, avg ITN, N hh, per 2 persons: any, ITN, N hh
    TableSpec("3.1", "Household possession of mosquito nets", 8,
              [Col(1, "itn_household_ownership", 4)], population=_HH),
    # % any net, % ITN, N children | in hh with ITN: % ITN, N
    TableSpec("3.7", "Use of mosquito nets by children", 5, [Col(1, "itn_use_children", 2)],
              population=_CH, age_group="0-59 months"),
    # Doctor, nurse/midwife, CHO/nurse, CHW, traditional practitioner, no ANC, Total,
    # % skilled, N women
    TableSpec("3.11", "Antenatal care", 9, [Col(7, "anc_skilled_provider", 8)],
              population=_W5, **_F),
]
VISITS = [("3.12", "8+", "anc_8plus_visits", _W5)]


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


PARSERS = {"ghana_mis_2019": parse}
SOURCE_FILE = ("Ghana", "ghana_mis_2019_final_report.pdf")
CHECKS = {
    ("health_insurance_coverage", "Women age 15-49"): 49.6,
    ("itn_household_ownership", _HH): 73.7,
    ("itn_use_children", _CH): 54.1,
    ("anc_skilled_provider", _W5): 97.4,
    ("anc_8plus_visits", _W5): 42.6,
}
