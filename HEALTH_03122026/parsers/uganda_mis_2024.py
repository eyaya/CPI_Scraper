"""Uganda MIS 2024-25 final report (UBOS, NMCD, with ICF) -> tidy health rows.

Official name: "Uganda Malaria Indicator Survey 2024-25" (2024-25 UMIS),
implemented by the Uganda Bureau of Statistics (UBOS) and the National Malaria
Control Division (NMCD) of the Ministry of Health; ICF (The DHS Program)
technical assistance. Source: UBOS's own file (ubos.org/wp-content/uploads/
publications/03_2026Uganda_Malaria_Indicator_Survey_2024-25_Report.pdf, live
Nov 2026; see sources/uganda_mis_2024.yaml). Fieldwork November 2024 -
January 2025 -> period 2024, reference_period "2024/25". survey_type "mis".

Geography: the 15 subregions (heading "Subregion") -> `region`, as in
uganda_dhs_2022, plus the printed "Buganda" aggregate row (South + North
Buganda); "Special areas" (IRS, SMC and high-altitude districts, overlapping
groupings) -> `special_area`. Refugee-settlement tables (chapter 6) are a separate sample
and are not read.

In-scope topics: ITN household ownership (Table 3.1), children under an ITN
(3.6), ANC from a skilled provider (3.14), ANC 4+ and 8+ visits (3.15), for
the most recent live birth in the 2 years before the survey.

NOT IN THIS ROUND: anaemia (no haemoglobin testing in this round); no
delivery, immunisation, nutrition, mortality or HIV module in this MIS.
"""
from __future__ import annotations

import collections
import re

from .dhs_report import Col, TableSpec, parse_table, to_frame

SURVEY = "Uganda MIS 2024"
SURVEY_TYPE = "mis"
REFERENCE_PERIOD = "2024/25"
PERIOD = "2024"

HEADINGS = {
    "age (in years)": "age",
    "age in months": "age",
    "mother's age at birth": "mother_age",
    "age (in months)": "age",
    "age at birth": "mother_age",
    "subregion": "region",
    "sub-region": "region",
    "special areas": "special_area",
}
WRAPPED = {"more than", "secondary", "high altitude", "north", "south", "low altitude"}

_HH = "Households"
_CH = "Children under age 5 who stayed in the household the night before the survey"
_W2 = "Women age 15-49 with a live birth in the 2 years preceding the survey (most recent birth)"

SPECS = [
    # % >=1 any, ITN; avg any, ITN; N hh | per 2 persons any, ITN; N hh
    TableSpec("3.1", "Household possession of mosquito nets", 8,
              [Col(1, "itn_household_ownership", 4)], population=_HH),
    # % any, % ITN, N | in hh with ITN: %, N
    TableSpec("3.6", "Use of mosquito nets by children", 5, [Col(1, "itn_use_children", 2)],
              population=_CH, age_group="0-59 months"),
    # Doctor, Nurse/midwife, Auxiliary nurse/midwife, CHW/fieldworker, Other HW, TBA, Other,
    # No ANC, Total, % skilled, N
    TableSpec("3.14", "Antenatal care", 11, [Col(9, "anc_skilled_provider", 10)],
              population=_W2, sex="female", age_group="15-49"),
    # Visits: None, 1, 2-3, 4-7, 8+, DK, Total, 4+ | months at 1st: No ANC, <4, 4-6, 7+, DK,
    # Total | N women, median, N with ANC
    TableSpec("3.15", "Number of antenatal care visits", 17,
              [Col(7, "anc_4plus_visits", 14), Col(4, "anc_8plus_visits", 14)],
              population=_W2, sex="female", age_group="15-49"),
]

_CLIP: tuple = ()

# ------------------------------------------------------------ page reading
def _words(page):
    """(x0, y0, x1, y1, text, dir) per word, built from character boxes."""
    out = []
    for b in page.get_text("rawdict")["blocks"]:
        for ln in b.get("lines", []):
            d = (round(ln["dir"][0]), round(ln["dir"][1]))
            chars = [ch for sp in ln["spans"] for ch in sp["chars"]]
            cur: list = []
            for ch in chars + [None]:
                if ch is None or ch["c"].isspace():
                    if cur:
                        out.append((min(c["bbox"][0] for c in cur), min(c["bbox"][1] for c in cur),
                                    max(c["bbox"][2] for c in cur), max(c["bbox"][3] for c in cur),
                                    "".join(c["c"] for c in cur), d))
                    cur = []
                else:
                    cur.append(ch)
    return out


def _group(ws, tol: float = 2.5) -> list[str]:
    ws = sorted(ws, key=lambda w: ((w[1] + w[3]) / 2, w[0]))
    lines: list[list] = []
    ys: list[float] = []
    for w in ws:
        yc = (w[1] + w[3]) / 2
        if lines and abs(ys[-1] - yc) <= tol:
            lines[-1].append(w)
        else:
            lines.append([w])
            ys.append(yc)
    return [" ".join(w[4] for w in sorted(l, key=lambda w: w[0])) for l in lines]


def _page_text(page) -> list[str]:
    """Lines in the page's dominant text direction (rotated tables read
    upright); on a horizontal page holding a table listed in _CLIP, only the
    table's column (right of and below its title) is kept."""
    ws = _words(page)
    dirs = collections.Counter(w[5] for w in ws)
    d = dirs.most_common(1)[0][0] if dirs else (1, 0)
    if d == (1, 0):
        hw = [w for w in ws if w[5] == (1, 0)]
        lines = _group(hw)
        for tid in _CLIP:
            rx = re.compile(rf"(?:^|\s)Table {re.escape(tid)}(?:\s+[A-Z]|$)")
            if any(rx.search(l) for l in lines):
                pairs = [hw[k] for k in range(len(hw) - 1)
                         if hw[k][4] == "Table" and hw[k + 1][4] == tid
                         and abs(hw[k][1] - hw[k + 1][1]) < 2]
                if pairs:
                    t = max(pairs, key=lambda w: (round(w[0]), -w[1]))
                    lines = _group([w for w in hw if w[0] >= t[0] - 1.0 and w[1] >= t[1] - 1.0])
        return lines
    H, W = page.rect.height, page.rect.width
    ws = [w for w in ws if w[5] == d]
    if d == (0, -1):                        # text runs bottom-to-top
        ws = [(H - w[3], w[0], H - w[1], w[2], w[4]) for w in ws]
    elif d == (0, 1):                       # text runs top-to-bottom
        ws = [(w[1], W - w[2], w[3], W - w[0], w[4]) for w in ws]
    else:
        return _group([w for w in ws if w[5] == (1, 0)])
    return _group(ws)


_STOP = {"the", "of", "and", "in", "to", "is", "a", "that", "for", "with", "are", "was", "by",
         "than", "as", "were", "who", "have", "has", "this", "from"}


def _prose(s: str) -> bool:
    """A running-text line: 9+ words, 4+ distinct stop words, no trailing figures."""
    w = s.split()
    return (len(w) >= 9 and not s.startswith("Table ")
            and len({t.lower().strip(",.;:()") for t in w} & _STOP) >= 4
            and not re.search(r"\d\s+[\d.,()*]+$", s))


def _prep(lines: list[str]) -> list[str]:
    """Rule lines, lone footnote digits and margin bars dropped; "(Continued)"
    and "Table x.y, continued:" normalised; a "(in months)" line joined to its
    heading; "Total includes ...", abbreviation legends ("ORS = ..."),
    numbered all-caps section headings and running text end a table."""
    new: list[str] = []
    foot = False
    for s in lines:
        s = s.strip().replace("–", "-").replace("’", "'")
        if re.fullmatch(r"\d", s):
            foot = True                       # a footnote's marker printed on its own line
            continue
        if not s or re.fullmatch(r"[_\-—�│|•\s]+", s):
            continue
        if foot and re.match(r"[A-Z][a-z]", s) and not re.search(r"\d\s+[\d.,()*]+$", s):
            s = "Note: " + s
        foot = False
        if re.search(r"\d$", s):
            s = re.sub(r"(?<=[\d)*] )-(?= )", "na", s)   # "-" = not applicable, in a data row
        s = re.sub(r"^(Table \d+(?:\.\d+)+):", r"\1", s)
        s = re.sub(r"\s+\)", ")", s)
        if re.fullmatch(r"\(?Continued\W*\)?", s, re.I):
            s = "Continued..."
        s = re.sub(r"^(Table \d+(?:\.\d+)+),? [Cc]ontinued:?", r"\1 Continued", s)
        if re.fullmatch(r"\([a-z ]+\)", s) and new and not re.search(r"\d", new[-1]):
            new[-1] += " " + s
            continue
        if (re.match(r"^\d+\.\d+(\.\d+)? [A-Z][A-Z ,]{3,}$", s) or s.startswith("Total includes ")
                or re.match(r"^[A-Z][A-Za-z]{1,5} = \S", s) or _prose(s)):
            s = "Note: " + s
        if (re.match(r"^\d+\.\d+(?: [\d.,()*na]+)+$", s) and new
                and not re.search(r"\d", new[-1]) and len(new[-1].split()) <= 4
                and not new[-1].startswith(("Note", "Table"))):
            new[-1] += " " + s            # figures printed a line below their label
            continue
        new.append(s)
    return new


def _pages(path: str) -> list[list[str]]:
    import pymupdf
    pymupdf.TOOLS.mupdf_display_errors(False)
    with pymupdf.open(path) as doc:
        return [_prep(_page_text(p)) for p in doc]


# ------------------------------------------------------------ helpers
def _rec(topic, population, value, table, code, slug="total", label="Total", bval="Total",
         unit="percent", lo=None, hi=None, base=None, sex="female", age="15-49") -> dict:
    return {"topic": topic, "population": population, "sex": sex, "age_group": age,
            "breakdown": slug, "breakdown_label": label, "breakdown_value": bval,
            "geography": "Total country", "value": value, "unit": unit, "ci_low": lo,
            "ci_high": hi, "base_n": base, "flag": "", "table_ref": f"Table {table}",
            "series_code": f"T{table}:{code}"}


def _table_page(pages, table: str, title: str) -> list[str]:
    rx = re.compile(rf"(?:^|\s)Table {re.escape(table)}\s+{re.escape(title)}")
    hits = [p for p in pages if sum(("...." in l or ". . . ." in l) for l in p) < 3
            and any(rx.search(l) for l in p)]
    if not hits:
        raise ValueError(f"Table {table} '{title}' not found")
    p = hits[-1]
    return p[next(k for k, l in enumerate(p) if rx.search(l)):]

def _fix(spec, rows):
    return rows


def parse(local_path: str):
    pages = _pages(local_path)
    recs = []
    for spec in SPECS:
        recs.extend(_fix(spec, parse_table(pages, spec, HEADINGS, WRAPPED)))
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD, survey_type=SURVEY_TYPE)


PARSERS = {"uganda_mis_2024": parse}
SOURCE_FILE = ("Uganda", "uganda_mis_2024_25_final_report.pdf")
CHECKS = {
    ("itn_household_ownership", _HH): 83.6,
    ("itn_use_children", _CH): 68.6,
    ("anc_skilled_provider", _W2): 97.3,
    ("anc_4plus_visits", _W2): 77.8,
    ("anc_8plus_visits", _W2): 7.3,
}
