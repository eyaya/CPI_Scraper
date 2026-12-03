"""Liberia MIS 2009 final report (NMCP with LISGIS, and ICF Macro) -> tidy health rows.

Official name: "Liberia Malaria Indicator Survey 2009" (2009 LMIS), carried
out by the National Malaria Control Program (NMCP) of the Ministry of Health
and Social Welfare in collaboration with the Liberia Institute of Statistics
and Geo-Information Services (LISGIS); ICF Macro (MEASURE DHS) technical
assistance. Source: LISGIS's own file (lisgis.gov.lr/admin_area/surveys/pdf/
2024062562077572009 MIS4.pdf, via its Wayback `id_` capture; see
sources/liberia_mis_2008.yaml). Data collection 15 December 2008 - March
2009, so by the house convention (first fieldwork year, as in
tanzania_dhs_2009) SURVEY = "Liberia MIS 2008", period = "2008",
reference_period = "2008/09"; survey_type "mis".

Geography: this MIS prints the 6 statistical regions (Monrovia, North
Western, South Central, South Eastern A, South Eastern B, North Central),
groups of counties -> breakdown `zone`, as in the Liberia DHS modules.

In-scope topics: prenatal care from a skilled provider (Table 3.8, most
recent birth in the 5 years); neonatal mortality (3.9 by 5-year window, 3.10
socioeconomic and 3.11 demographic for the 10-year period); ITN household
ownership (4.8); children under an ITN (4.11); anaemia (Hb < 11 g/dl) in
children 6-59 months (4.18).

NOT IN THIS ROUND: everything outside the MIS questionnaire (contraception,
delivery care, immunisation, nutrition, HIV, maternal mortality); anaemia in
women (not tested).
"""
from __future__ import annotations

import re

from .dhs_report import Col, TableSpec, parse_table, to_frame

SURVEY = "Liberia MIS 2008"
REFERENCE_PERIOD = "2008/09"
PERIOD = "2008"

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
_W5 = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_F = dict(sex="female", age_group="15-49")
_AN = "Children age 6-59 months tested for anaemia"

SPECS = [
    # Doctor, nurse/midwife, PA, trad. midwife, other, no one, missing, Total, % skilled, N
    TableSpec("3.8", "Prenatal care", 10, [Col(8, "anc_skilled_provider", 9)],
              population=_W5, **_F),
    # NN, PNN, 1q0, 4q1, 5q0
    TableSpec("3.9", "Early childhood mortality rates", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 5-year period indicated", header_end=r"^the survey\b",
              default_breakdown=("years_preceding_survey", "Years preceding the survey")),
    TableSpec("3.10", "Early childhood mortality rates by socioeconomic", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 10-year period preceding the survey",
              paren_flag="based on 250-499 unweighted cases"),
    TableSpec("3.11", "Early childhood mortality rates by demographic", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 10-year period preceding the survey",
              paren_flag="based on 250-499 unweighted cases"),
    # Any net: %1+, %>1, avg | ever-treated: %1+, %>1, avg | ITN: %1+, %>1, avg | N hh
    TableSpec("4.8", "Ownership of mosquito nets", 10,
              [Col(6, "itn_household_ownership", 9)], population=_HH),
    # any net, ever-treated, ITN, N | in hh with ITN: ITN, N
    TableSpec("4.11", "Use of mosquito nets by children", 6, [Col(2, "itn_use_children", 3)],
              population=_CH, age_group="0-59 months"),
    # Mild, moderate, severe (<8), any (<11), N
    TableSpec("4.18", "Prevalence of anemia in children", 5, [Col(3, "anaemia_children", 4)],
              population=_AN, age_group="6-59 months"),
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


PARSERS = {"liberia_mis_2008": parse}
SOURCE_FILE = ("Liberia", "liberia_mis_2009_final_report.pdf")
CHECKS = {
    ("anc_skilled_provider", _W5): 95.3,
    ("itn_household_ownership", _HH): 47.2,
    ("itn_use_children", _CH): 26.4,
    ("anaemia_children", _AN): 62.7,
}
