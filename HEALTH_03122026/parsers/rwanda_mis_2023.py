"""Rwanda MIS 2023 final report (MOPDD/RBC with NISR, ICF) -> tidy health rows.

Official name: "Rwanda Malaria Indicator Survey 2023" (2023 RMIS). Implemented by
the Malaria and Other Parasitic Diseases Division (MOPDD) of the Rwanda
Biomedical Center, Ministry of Health, "in collaboration with the National
Institute of Statistics of Rwanda (NISR)" (report, section 1: NISR provided the
master sampling frame and took part in training and implementation); technical
assistance from ICF (The DHS Program). The recommended citation names MOPDD and
ICF only. Fieldwork October - December 2023 -> period 2023, reference_period
"2023", survey_type "mis".

Source: THE DHS PROGRAM (ICF) COPY, AS A FALLBACK (MIS46): NISR's website lists
no RMIS report and the Wayback CDX for statistics.gov.rw holds none; the RBC /
MOH hosts are not the NSO. See sources/rwanda_mis_2023.yaml.

Breakdowns as printed: residence, 5 provinces (-> region), the 30 districts
(slug `district`), education, wealth quintile, age, ...

COVERS: ITN household ownership (Table 3.1), children under 5 who slept under an
ITN (3.6), ANC from a skilled provider (3.9), ANC 4+ and 8+ visits (3.10); ANC
is for the most recent live birth in the 2 years preceding the survey.

NOT IN THIS REPORT: every other in-scope topic (an MIS has no anthropometry,
vaccination, family planning, HIV or mortality module; anaemia is not tabulated
as "any anaemia").

Module-level workarounds (no engine change): rotated pages are read in the
text's own direction; space-separated thousands are rejoined; headings with a
spaced footnote marker lose it; a footnote marker on a line of its own starts the
notes; the ITN-campaign and IRS district sections of Tables 3.1 / 3.6 end in
their own subtotal row, kept as a district row "All ITN campaign districts" /
"All IRS districts" (the NATIONAL section's Total is the Total); every table is closed after its Total row (the last row); continuation pages that repeat the title with "(continued)" are renamed
"Table X—Continued".
"""
from __future__ import annotations

import collections
import re

from .dhs_report import HEADINGS as _BASE_HEADINGS
from .dhs_report import Col, TableSpec, _norm_heading, page_lines, parse_table, to_frame

SURVEY = "Rwanda MIS 2023"
SURVEY_TYPE = "mis"
PERIOD = "2023"
REFERENCE_PERIOD = "2023"

HEADINGS = {
    "province": "region",
    "district": "district",
    "age (in months)": "age",
    "age at birth": "mother_age",
}
WRAPPED = {"secondary and", "secondary"}

_WOMEN_LB2 = "Women age 15-49 with a live birth in the 2 years preceding the survey (most recent birth)"
_ITNC = "Children under age 5 who stayed in the household the night before the survey"

def _sec(pop):
    """Tables are split into ITN-campaign districts, IRS districts and NATIONAL
    sections (one population); without a section heading the population still applies."""
    return {"ITN CAMPAIGN DISTRICTS": pop, "IRS DISTRICTS": pop, "NATIONAL": pop}


SPECS = [
    # % any net, % ITN, avg any, avg ITN, N households | % de facto pop. with access: any,
    # ITN, N de facto population
    TableSpec("3.1", "Household possession of mosquito nets", 8,
              [Col(1, "itn_household_ownership", 4)], population="Households", sections=_sec("Households")),
    # % any net, % ITN, N children | in households with an ITN: % ITN, N children
    TableSpec("3.6", "Use of mosquito nets by children", 5,
              [Col(1, "itn_use_children", 2)], population=_ITNC, sections=_sec(_ITNC), age_group="0-59 months"),
    # Doctor, Nurse/midwife, Aux. midwife, CHW, No ANC, Total, % skilled, N women
    TableSpec("3.9", "Antenatal care", 8, [Col(6, "anc_skilled_provider", 7)],
              population=_WOMEN_LB2, sections=_sec(_WOMEN_LB2), sex="female", age_group="15-49"),
    # None, 1, 2-3, 4-7, 8+, Total, 4+ visits | No ANC, <4, 4-6, 7+, Total | N women |
    # median months | N with ANC
    TableSpec("3.10", "Number of antenatal care visits", 15,
              [Col(6, "anc_4plus_visits", 12), Col(4, "anc_8plus_visits", 12)],
              population=_WOMEN_LB2, sections=_sec(_WOMEN_LB2), sex="female", age_group="15-49"),
]
_NCOLS = {s.table: s.ncols for s in SPECS}
# subtotal rows of the district sections: kept as district rows, not as the Total
_SUBTOTAL = {"ITN CAMPAIGN DISTRICTS": "All ITN campaign districts",
             "IRS DISTRICTS": "All IRS districts"}
_NUMTOK = re.compile(r"^\(?[\d.,]+\)?$|^\*$|^na$")


# ---------------------------------------------------------------- reading
def _text_dir(page):
    """(dominant text direction, bboxes of lines running in any other direction)."""
    c = collections.Counter()
    lines = []
    for b in page.get_text("dict")["blocks"]:
        for ln in b.get("lines", []):
            d = tuple(round(x) for x in ln["dir"])
            c[d] += sum(len(s["text"]) for s in ln["spans"])
            lines.append((d, ln["bbox"]))
    dom = c.most_common(1)[0][0] if c else (1, 0)
    return dom, [bb for d, bb in lines if d != dom]


def _page_lines(page, tol: float = 2.5) -> list[str]:
    """The engine's page_lines, plus pages whose text is drawn rotated 90 degrees."""
    d, other = _text_dir(page)
    if d == (0, -1):
        axis, pos = (lambda w: (w[0] + w[2]) / 2), (lambda w: -w[3])
    elif d == (0, 1):
        axis, pos = (lambda w: -(w[0] + w[2]) / 2), (lambda w: w[1])
    else:
        return page_lines(page, tol)

    def stray(w):
        xc, yc = (w[0] + w[2]) / 2, (w[1] + w[3]) / 2
        return any(b[0] <= xc <= b[2] and b[1] <= yc <= b[3] for b in other)

    ws = sorted((w for w in page.get_text("words") if not stray(w)), key=lambda w: (axis(w), pos(w)))
    lines: list[list] = []
    ref: list[float] = []
    for w in ws:
        if lines and abs(ref[-1] - axis(w)) <= tol:
            lines[-1].append(w)
        else:
            lines.append([w])
            ref.append(axis(w))
    return [" ".join(w[4] for w in sorted(ln, key=pos)) for ln in lines]


def read_pages(local_path: str) -> list[list[str]]:
    import pymupdf
    pymupdf.TOOLS.mupdf_display_errors(False)
    with pymupdf.open(local_path) as doc:
        return [_page_lines(p) for p in doc]


def _join_thousands(s: str, ncols: int) -> str:
    """'Urban 68.4 1 148 89.1 ...' -> 'Urban 68.4 1,148 89.1 ...' while the row has
    more trailing numbers than the table has columns."""
    toks = s.split()
    while True:
        n = 0
        while n < len(toks) and _NUMTOK.match(toks[-1 - n]):
            n += 1
        if n <= ncols or (n == len(toks) == ncols + 1):   # numeric row label ("1")
            return " ".join(toks)
        tail0 = max(len(toks) - n, 1)
        pairs = [i for i in range(tail0, len(toks) - 1)
                 if re.fullmatch(r"\(?\d{1,3}", toks[i]) and re.fullmatch(r"\d{3}\)?", toks[i + 1])]
        if not pairs:
            return " ".join(toks)
        i = pairs[-1]
        toks[i:i + 2] = [toks[i] + "," + toks[i + 1]]


def _prep(pages: list[list[str]]) -> list[list[str]]:
    out = []
    for lines in pages:
        toc = sum("...." in l for l in lines) >= 3
        new, tid, sec = [], None, None
        for s in lines:
            s = re.sub(r"^Notes:", "Note:", s)
            s = re.sub(r"^(Table [\d.]*\d) .*\((?:c|C)ontinued\)$", "\\1\u2014Continued", s)
            m = re.match(r"^(\D*[A-Za-z)]) (\d)$", s)
            if m and _norm_heading(m.group(1)) in {**_BASE_HEADINGS, **HEADINGS}:
                s = m.group(1)            # heading with a spaced footnote marker
            if not toc and re.match(r"^Table \d", s):
                m = re.match(r"^Table ([\d.]*\d)", s)
                tid = m.group(1) if m else None
                new.append(s)
                continue
            if tid in _NCOLS and re.fullmatch(r"[1-9a-c]", s):
                s = "Note: (footnote)"        # footnote marker printed on its own line
            if tid in _NCOLS:
                s = _join_thousands(s.replace("\u2013", "-"), _NCOLS[tid])
            if tid in _NCOLS and s.strip() in _SUBTOTAL:
                sec = s.strip()
            elif tid in _NCOLS and s.strip() == "NATIONAL":
                sec = None
            if sec and re.match(r"^Total [\d.(]", s):     # a section's own subtotal
                s = _SUBTOTAL[sec] + s[len("Total"):]
            new.append(s)
            if tid in _NCOLS and not sec and re.match(r"^Total [\d.(]", s):
                new.append("Note: (end of table)")   # the national row is the last row
                tid = None
        out.append(new)
    return out


def parse(local_path: str):
    pages = _prep(read_pages(local_path))
    recs: list[dict] = []
    for spec in SPECS:
        recs.extend(parse_table(pages, spec, HEADINGS, WRAPPED))
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD, SURVEY_TYPE)


PARSERS = {"rwanda_mis_2023": parse}
SOURCE_FILE = ("Rwanda", "rwanda_mis_2023_final_report.pdf")
CHECKS = {
    ("itn_household_ownership", "Households"): 62.3,
    ("itn_use_children", _ITNC): 56.8,
    ("anc_skilled_provider", _WOMEN_LB2): 97.8,
    ("anc_4plus_visits", _WOMEN_LB2): 62.4,
    ("anc_8plus_visits", _WOMEN_LB2): 1.7,
}
