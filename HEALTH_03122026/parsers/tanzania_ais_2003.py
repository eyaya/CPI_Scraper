"""Tanzania AIS 2003-04 (THIS) final report (TACAIDS, NBS, with ORC Macro) -> tidy health rows.

Official name: "Tanzania HIV/AIDS Indicator Survey 2003-04" (THIS 2003-04),
implemented by the National Bureau of Statistics (NBS) for the Tanzania
Commission for AIDS (TACAIDS), with the National AIDS Control Programme
(blood-sample testing); ORC Macro (MEASURE DHS+) technical assistance.
survey_type "ais", SURVEY "Tanzania AIS 2003". Coverage: TANZANIA MAINLAND
only (Zanzibar was not sampled). SOURCE IS THE DHS PROGRAM (ICF) COPY, AIS1 -
a fallback: the file NBS serves under this survey's name
(nbs.go.tz/nbs/takwimu/this2003-04/Tanzania HIVAIDS Indicator Survey
2003-2004.pdf) is the NADA data-catalogue metadata (variable lists), not the
report, and no other NBS / OCGS copy is archived. See
sources/tanzania_ais_2003.yaml. Fieldwork December 2003 - March 2004 ->
period 2003, reference_period "2003/04".

Layout: table numbers and titles are printed on separate lines ("Table 8.2" /
"HIV prevalence by age, ...") and are joined here; Table 8.2 is set beside
running text and is clipped to its column.

COVERS: HIV prevalence, women / men / total 15-49 as three populations (Table
8.2 by age, 8.3 by background characteristics incl. the 21 Mainland regions,
8.4 by socio-demographic characteristics); the national total kept once,
from 8.3.

NOT IN THIS ROUND: every other topic - the THIS has no ANC, delivery,
immunisation, nutrition, anaemia, mosquito-net or family-planning tables.
"""
from __future__ import annotations

import collections
import re

from .dhs_report import Col, TableSpec, parse_table, to_frame

SURVEY = "Tanzania AIS 2003"
SURVEY_TYPE = "ais"
REFERENCE_PERIOD = "2003/04"
PERIOD = "2003"

HEADINGS = {
    "polygyny": "union_type",
    "currently pregnant": "maternity_status",
    "religion": "religion",
    "zone": "zone",
}
WRAPPED = {"dar es", "secondary"}

_HIV_W = "Women age 15-49 tested for HIV"
_HIV_M = "Men age 15-49 tested for HIV"
_HIV_T = "Women and men age 15-49 tested for HIV"


def _hiv(table, title, **kw):
    """Women / Men / Total columns are three populations: one spec each."""
    return [TableSpec(table, title, 6, [Col(i, "hiv_prevalence", i + 1)], population=pop,
                      sex=sex, age_group="15-49", **kw)
            for i, pop, sex in ((0, _HIV_W, "female"), (2, _HIV_M, "male"), (4, _HIV_T, "total"))]


SPECS = [
    *_hiv("8.2", "HIV prevalence by age", header_end=r"^Age\b", default_breakdown=("age", "Age")),
    *_hiv("8.3", "HIV prevalence by background"),
    *_hiv("8.4", "HIV prevalence by socio-demographic"),
]

_CLIP = ("8.2",)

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

def _join_titles(lines: list[str]) -> list[str]:
    """'Table 8.2' on its own line + the title line below -> one title line."""
    out: list[str] = []
    i = 0
    while i < len(lines):
        l = lines[i]
        if re.fullmatch(r"Table \d+\.\d+", l) and i + 1 < len(lines):
            out.append(l + " " + lines[i + 1].replace("Note: ", ""))
            i += 2
            continue
        if (out and re.match(r"^Total [\d.]+ ", out[-1]) and not re.search(r"\d$", l)
                and not l.startswith("Note")):
            l = "Note: " + l                  # running text right under a table's Total row
        out.append(l)
        i += 1
    return out


def _fix(spec, rows):
    out = []
    for r in rows:
        if r["breakdown"] == "total" and spec.table != "8.3":
            continue                          # national total kept once, from 8.3
        if r["breakdown_value"] == "Dar Es Salaam":
            r["breakdown_value"] = r["geography"] = "Dar es Salaam"
        out.append(r)
    return out


def parse(local_path: str):
    pages = [_join_titles(p) for p in _pages(local_path)]
    recs = []
    for spec in SPECS:
        recs.extend(_fix(spec, parse_table(pages, spec, HEADINGS, WRAPPED)))
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD, survey_type=SURVEY_TYPE)


PARSERS = {"tanzania_ais_2003": parse}
SOURCE_FILE = ("Tanzania", "tanzania_ais_2003_04_final_report.pdf")
CHECKS = {
    ("hiv_prevalence", _HIV_W): 7.7,
    ("hiv_prevalence", _HIV_M): 6.3,
    ("hiv_prevalence", _HIV_T): 7.0,
}
