"""Reader for UNICEF MICS final-report tables, beside the DHS engine.

MICS reports (MICS3 2006, MICS4 2011, MICS6 2017-18, ...) print the same kind
of "according to background characteristics" tables as DHS, but:

    Table TC.1.2: Vaccinations by background characteristics   <- chapter-code id + colon
    <caption, column headings>                                 <- no fixed last word
    Total 89.0 ... 1,808                                       <- Total often FIRST
    Area                                                       <- MICS group headings
    Urban ...
    ...
    1 MICS indicator TC.3 ...                                  <- footnotes end it
    ( ) Figures that are based on 25-49 unweighted cases

and the title is printed again on every continuation page (MICS6), or the
page says only "Table RH.4 (cont'd)" (MICS4); many wide MICS6 tables are
printed ROTATED inside an upright page (the text runs bottom-to-top, /Rotate
stays 0); MICS3/MICS4 print the Total row LAST, often followed directly by
running text; MICS6 centres a wrapped row label on its numbers line.

WHAT IS REUSED from dhs_report (imported, never edited): TableSpec / Col, the
line grouping (_group_lines), the decimal-comma handling, the row splitting,
heading normalisation, glued-number / unknown-heading / wrong-ncols checks,
sections, record building (dhs_report.parse_table itself) and to_frame.

WHAT IS MICS-SPECIFIC (here):
* read_mics_pages: per-page text direction from PyMuPDF; a page whose text is
  mostly vertical is turned upright word by word, so a rotated table's rows
  come back as lines (DHS landscape pages carry /Rotate and need none of this).
  A round may declare spreads=True (two printed pages per PDF sheet, MICS4) or
  split={page: x} (a narrow table beside a text column, MICS3 p67);
* finding a table (find_table): "Table <ID>: <title>" (id with chapter code,
  colon), skipping the list of tables and text references; the table is the
  run of consecutive pages printing the same title line or "(cont'd)"; a
  table split by COLUMNS ("..., Cont'd" with its own title) is a separate run
  read with its own spec;
* header end (table_body): there is no fixed last header word in MICS, so the
  body starts at the first data row below the "Background characteristics"
  line, together with the group heading(s) printed just above it; rows that
  extract inside the header block are kept;
* table end: MICS footnotes ("1 MICS indicator TC.3", "[1] MICS indicator",
  "A Sexually active ...", "( ) Figures that are based ...", "na: ...") and
  the running report footer end the table; with Total printed LAST the table
  ends at the Total row;
* wrapped labels (join_wrapped): centred labels split around their numbers,
  hyphen-broken labels and headings, headings over 2-3 lines or carrying a
  footnote letter ("Previous birth intervalB"), labels wrapped downwards
  after a known prefix ("Greater" + "Accra") or a trailing "/";
* typography: a "-" cell is not applicable, ".4" reads 0.4; a round's
  `fixes` repair a misprinted row (each fix must be used, or it raises);
* the MICS heading vocabulary (MICS_HEADINGS: "area" -> residence, "wealth
  index quintile" -> wealth_quintile, "ethnicity of household head" ->
  ethnicity, ...).

Each located table is handed to dhs_report.parse_table as a normalised
mini-report (DHS-style title, a "characteristic" header marker, the body,
"Note:"), so every fail-loud check of the DHS engine applies unchanged: an
unknown label-only line, a wrong column count or a number glued to a label
raises.

This module is shared, not a survey round: it defines no PARSERS.
"""
from __future__ import annotations

import dataclasses
import re

from .dhs_report import (Col, TableSpec, _FR_DECIMAL, _group_lines, _is_section,  # noqa: F401
                         _norm_heading, _split_row, parse_table as _dhs_parse_table,
                         to_frame, HEADINGS, WRAPPED_PREFIXES)

# ---------------------------------------------------------------- headings
# MICS group headings (lower-cased as _norm_heading leaves them) -> breakdown
# slug. Added to dhs_report.HEADINGS; a round's own `headings=` adds more.
MICS_HEADINGS = {
    "area": "residence",
    "area of residence": "residence",
    "wealth index quintile": "wealth_quintile",
    "wealth index quintiles": "wealth_quintile",
    "mother's education": "education",
    "education of household head": "household_head_education",
    "ethnicity of household head": "ethnicity",
    "ethnicity": "ethnicity",
    "religion of household head": "religion",
    "religion": "religion",
    "sex of household head": "household_head_sex",
    "age in months": "age",
    "age (in months)": "age",
    "age group": "age",
    "mother's age at birth": "mother_age",
    "functional difficulties (age 18-49 years)": "functional_difficulty",
    "mother's functional difficulties": "functional_difficulty",
    "child's functional difficulties": "functional_difficulty",
    "functional difficulties": "functional_difficulty",
    "mother's functional difficulties (age 18-49 years)": "functional_difficulty",
    "child's functional difficulties (age 2-4 years)": "functional_difficulty",
    "child's functional difficulties (age 5-17 years)": "functional_difficulty",
    "child's functional difficulties (age 2-17 years)": "functional_difficulty",
    "functional difficulties (age 2-17 years)": "functional_difficulty",
    "previous birth interval": "birth_interval",
    "marital/union status": "marital_status",
    "marital status": "marital_status",
    "number of living children": "living_children",
    "birth order": "birth_order",
    "place of delivery": "place_of_delivery",
    "type of delivery": "delivery_type",
    "mode of delivery": "delivery_type",
    "number of household members": "household_size",
    "household size": "household_size",
    "health insurance coverage": "health_insurance",
    "mother's age": "mother_age",
}

# ---------------------------------------------------------------- reading
_VERTICAL_SHARE = 0.5   # a page is "rotated" when more than half its characters run vertically


def _upright(w, d, W, H):
    """Word bbox on a page whose text runs vertically -> the coordinates it would
    have if the table were turned upright. dir (0,-1): text runs bottom-to-top
    (turn the page clockwise); dir (0,1): top-to-bottom (turn it anticlockwise)."""
    x0, y0, x1, y1 = w[:4]
    if d[1] < 0:
        return (H - y1, x0, H - y0, x1, w[4])
    return (y0, W - x1, y1, W - x0, w[4])


def page_words_upright(page, xrange: tuple | None = None) -> tuple[list, list]:
    """(horizontal words, upright-turned vertical words) of one PyMuPDF page,
    or of the words whose centre lies in `xrange` (one half of a spread).
    The vertical list is empty unless vertical text dominates."""
    import pymupdf
    d = page.get_text("dict", flags=pymupdf.TEXTFLAGS_WORDS)
    dirs = {}
    for bi, b in enumerate(d["blocks"]):
        for li, l in enumerate(b.get("lines", [])):
            dx, dy = l["dir"]
            dirs[(bi, li)] = (dx, dy) if abs(dy) > abs(dx) else None
    words = page.get_text("words")
    if xrange:
        words = [w for w in words if xrange[0] <= (w[0] + w[2]) / 2 < xrange[1]]
    n_v = sum(len(w[4]) for w in words if dirs.get((w[5], w[6])))
    n_all = sum(len(w[4]) for w in words)
    if n_v <= _VERTICAL_SHARE * n_all:
        return words, []
    W, H = page.rect.width, page.rect.height
    hor, ver = [], []
    for w in words:
        dd = dirs.get((w[5], w[6]))
        if dd is None:
            hor.append(w)
        else:
            ver.append(_upright(w, dd, W, H))
    return hor, ver


def read_mics_pages(path: str, lang: str = "en", spreads: bool = False,
                    split: dict | None = None) -> list[list[str]]:
    """Page lines for a whole MICS report, rotated tables turned upright.
    On a rotated page the (few) horizontal lines - running header, page
    number, footer - come first, then the table's lines in reading order.

    spreads=True: the PDF holds two printed pages side by side on each
    landscape sheet (Ghana MICS4 2011 is A3 spreads of A4 pages); each sheet
    is read as its left and right halves, so a table is not merged with the
    text beside it. Declared by the round (a spread has the same aspect ratio
    as a landscape table page, so it is not guessed).

    split={page number: x}: read those PDF pages (1-based) as the part left
    of x and the part right of x - for a narrow table printed beside a column
    of running text (Ghana MICS3 2006, p67), whose lines would otherwise be
    interleaved with the table's rows.

    lang="fr"/"pt": decimal commas -> points, space-separated thousands joined
    (as dhs_report.read_pdf_lines)."""
    import pymupdf
    pymupdf.TOOLS.mupdf_display_errors(False)
    fr = lang in ("fr", "pt")
    pages: list[list[str]] = []
    with pymupdf.open(path) as doc:
        for pno, p in enumerate(doc, 1):
            W, H = p.rect.width, p.rect.height
            if split and pno in split:
                halves = [(0, split[pno]), (split[pno], W + 1)]
            elif spreads and W > H:
                halves = [(0, W / 2), (W / 2, W + 1)]
            else:
                halves = [None]
            for xr in halves:
                hor, ver = page_words_upright(p, xr)
                lines = _group_lines(hor, merge_thousands=fr)
                if ver:
                    lines += _group_lines(ver, merge_thousands=fr)
                pages.append(lines)
    if fr:
        pages = [[_FR_DECIMAL.sub(r"\1.\2", l) for l in pg] for pg in pages]
    return pages


# ---------------------------------------------------------------- locating
# Lines that end a MICS table body (checked only on lines that are not data rows).
END_PATTERNS = [
    r"^\d{1,3}\s?[A-Z]",                             # "1 MICS indicator TC.3", "1MICS ...", "47 WHO. ..."
    r"^[¹²³]",                                       # superscript footnote marks
    r"^[A-Z]\s?[“\"‘'(]",                            # "A “Sexually active” is defined ..."
    r"^\[[A-Z0-9]{1,2}\]\s",                         # "[A] Post-neonatal mortality rates are ..."
    r"^[A-Z]\s+[A-Z][a-z]",                          # "A Only the most qualified ...", "B Skilled ..."
    r"^\(\s?\*?\s?\)\s?[A-Z]",                       # "( ) Figures ...", "(*) Figures ...", "() Figures"
    r"^\*\s?(?:Figures?|Chiffres?|Valores?|N[úu]meros?)\b",   # "* Figures that are based on fewer ..." (en/fr/pt)
    r"^(?:Notes?|Notas?|na|Na|NA|nd|Source)\s?[:=]",  # "Note:", "na: not applicable"
    # running footer, any country: "GHANA MULTIPLE INDICATOR CLUSTER SURVEY",
    # "MULTIPLE INDICATOR CLUSTER SURVEY 2017", "ENQUÊTE PAR GRAPPES À INDICATEURS
    # MULTIPLES", "INQUÉRITO DE INDICADORES MÚLTIPLOS"
    r"^(?:[A-ZÀ-Ý'’ .-]+\s+)?MULTIPLE\s+INDICATOR\b",
    r"^(?:[A-ZÀ-Ý'’ .-]+\s+)?(?:ENQU[ÊE]TE|INDICATEURS\s+MULTIPLES)\b.*\bMULTIPLES?\b",
    r"^(?:[A-ZÀ-Ý'’ .-]+\s+)?INQU[ÉE]RITO\b.*\bM[ÚU]LTIPLOS\b",
    r"^(?:Table(?:au)?|Tabela|Quadro|Figure|Graphique|Gr[áa]fico|Chart)\s+[A-Z]{1,3}\.?\s?\d",  # next table / figure
]
_END = [re.compile(p) for p in END_PATTERNS]
_DASH = re.compile(r"(?<=\s)[-–—](?=\s|$)")          # a "-" cell (not applicable)
_NOLEAD = re.compile(r"(?<=\s)(\(?)\.(\d)")             # ".4", "(.0)": a decimal without its leading zero
_HEADER_MAX = 40   # the "Background characteristics" line is looked for this far below the title


_TABLE = r"(?:Table(?:au)?|Tabela|Quadro)"     # en / fr / pt table title word


def _id_rx(tid: str) -> str:
    """Table id as a regex; a space may follow a dot ("NU. 15" prints for NU.15)."""
    return re.escape(tid).replace(r"\.", r"\.\s?")


def _title_re(tid: str, title: str = "") -> re.Pattern:
    t = rf"\s*{re.escape(title)}" if title else ""
    return re.compile(rf"^{_TABLE}\s+{_id_rx(tid)}\s*:{t}", re.I)


def _is_toc(lines: list[str]) -> bool:
    """List of tables / figures: many 'Table X.n: ... <page>' lines."""
    n = sum(1 for l in lines if re.match(rf"^{_TABLE}\s+\S+\s*:.*\s\d{{1,3}}$", l))
    return n >= 5 or any(l.strip().upper() in ("LIST OF TABLES", "TABLE OF CONTENTS", "LISTE DES TABLEAUX",
                                               "TABLE DES MATIÈRES", "LISTA DE TABELAS", "ÍNDICE")
                         for l in lines[:5])


def find_table(pages: list[list[str]], spec: TableSpec) -> list[tuple[int, int]]:
    """(page index, title line index) of every page of the table.

    A table is a RUN of consecutive pages printing the same title line
    ("Table TC.1.2: Vaccinations by background characteristics"), or an
    untitled continuation line ("Table RH.4 (cont'd)", MICS4). A table
    split by columns prints its second part as a separate run ("..., Cont'd")
    and is read with its own spec, whose `title` names that part. The run
    chosen is the one whose title line starts with "Table <ID>: <title>"; if
    several runs do, the one whose title line is exactly that text wins, and
    anything else is ambiguous and raises. The list of tables is skipped."""
    first = _title_re(spec.table, spec.title)
    anyt = _title_re(spec.table)
    cont = re.compile(rf"^Table\s+{_id_rx(spec.table)}\s*\(?\s*(?:cont[’'.]?d|continued)\b", re.I)
    hits = []          # (page, line index, title line, untitled continuation?)
    for pi, lines in enumerate(pages):
        if _is_toc(lines):
            continue
        for li, line in enumerate(lines):
            if anyt.match(line) or cont.match(line):
                hits.append((pi, li, re.sub(r"\s+", " ", line.strip()), bool(cont.match(line))))
                break
    runs: list[list] = []
    for h in hits:
        if runs and runs[-1][-1][0] == h[0] - 1 and (h[3] or runs[-1][0][2] == h[2]):
            runs[-1].append(h)
        elif not h[3]:
            runs.append([h])
    match = [r for r in runs if first.match(r[0][2])]
    if len(match) > 1:
        want = re.sub(r"\s+", " ", f"Table {spec.table}: {spec.title}").lower()
        exact = [r for r in match if r[0][2].lower().rstrip(" .") == want]
        if len(exact) != 1:
            raise ValueError(f"Table {spec.table}: '{spec.title}' is ambiguous: titled runs on pages "
                             f"{[r[0][0] + 1 for r in match]}")
        match = exact
    if not match:
        raise ValueError(f"Table {spec.table}: '{spec.title}' not found")
    return [(pi, li) for pi, li, _, _ in match[0]]


def _label_only(s: str, spec: TableSpec) -> bool:
    return bool(s) and _split_row(s, spec) is None


def _join(a: str, b: str) -> str:
    """Join two lines of one wrapped label: "Has no func-" + "tional" ->
    "Has no functional", "SSS/SHS/" + "Secondary" -> "SSS/SHS/Secondary"."""
    if re.search(r"[^\W\d_]-$", a) and re.match(r"[a-z]", b):
        return a[:-1] + b
    if a.endswith("/"):
        return a + b
    return f"{a} {b}"


def _row_label(line: str, spec: TableSpec) -> str:
    return _split_row(line, spec)[0]


def join_wrapped(body: list[str], spec: TableSpec, hmap: dict, prefixes: set = frozenset()) -> list[str]:
    """MICS centres a wrapped row label on its numbers, so the label is split
    AROUND the numbers line:

        Pre-Primary/              Has                 Has no func-
        76.5 0.8 ... 2234         functional 74.0 ... 22.1 71.2 ... 3198
        None                      difficulty          tional difficulty

    Rejoin those, in this order: (1) a hyphen-broken label-only line with the
    next label-only line; (0) a group heading printed over two or three lines
    (or with a footnote letter) becomes one line; (2) a row WITHOUT a label takes the label-only line
    above and the one below; (3) a row whose line above and line below are
    both unclaimed label-only lines (neither a known heading) takes both;
    (4) a row whose label is itself a known wrapped PREFIX ("Greater",
    "Brong": dhs_report.WRAPPED_PREFIXES plus the round's `wrapped`) or ends
    in "/" ("Middle/") takes the label-only line below it ("Accra", "Ahafo",
    "JSS"), for labels wrapped downwards; (5) a label-only line ending in
    "/" or "-" ("Other/DK/") is the start of the next row's label.
    Anything left over is handled (or rejected) by the DHS engine as usual."""
    lines = list(body)
    i = 0
    while i + 1 < len(lines):           # (1) "Functional dif-" + "ficulties (age"
        a, b = lines[i], lines[i + 1]
        if (_label_only(a, spec) and _label_only(b, spec)
                and re.search(r"[^\W\d_]-$", a) and re.match(r"[a-z]", b)):
            lines[i:i + 2] = [_join(a, b)]
            continue
        i += 1
    for k, l in enumerate(lines):       # (0a) heading with a footnote LETTER: "Previous birth intervalB"
        if _label_only(l, spec) and _norm_heading(l) not in hmap:
            t = re.sub(r"(?<=[a-z)])[A-F]$", "", l)
            if t != l and _norm_heading(t) in hmap:
                lines[k] = t
    i = 0                               # (0b) a heading printed over 2-3 lines, longest match:
    while i < len(lines):               #      "Functional difficulties" + "(age 18-49 years)"
        for w in (3, 2):
            grp = lines[i:i + w]
            if (len(grp) == w and all(_label_only(g, spec) for g in grp)
                    and _norm_heading(" ".join(grp)) in hmap):
                lines[i:i + w] = [" ".join(grp)]
                break
        i += 1
    n = len(lines)
    is_row = [not _label_only(l, spec) for l in lines]
    bare = [is_row[k] and _row_label(l, spec) == "" for k, l in enumerate(lines)]
    heading = [(not is_row[k]) and _norm_heading(l) in hmap for k, l in enumerate(lines)]
    claimed = [False] * n
    merged: dict[int, tuple] = {}   # row -> (line above or None, line below or None)
    for k in range(1, n - 1):           # (2) numbers-only rows
        if (bare[k] and not is_row[k - 1] and not is_row[k + 1] and not claimed[k - 1]
                and not heading[k - 1] and not heading[k + 1]):
            claimed[k - 1] = claimed[k + 1] = True
            merged[k] = (k - 1, k + 1)
    for k in range(1, n - 1):           # (3) three-line labels around a labelled row
        a, b = k - 1, k + 1
        if (is_row[k] and not bare[k] and not is_row[a] and not is_row[b]
                and not claimed[a] and not claimed[b] and not heading[a] and not heading[b]
                and (not (b + 1 < n and is_row[b + 1]) or lines[b][:1].islower())):   # else b starts the next row
            claimed[a] = claimed[b] = True
            merged[k] = (a, b)
    for k in range(0, n - 1):           # (4) "Greater 0.6 1142 ..." + "Accra"
        b = k + 1
        nxt = _norm_heading(lines[b])
        starts_next = (b + 1 < n and is_row[b + 1]
                       and any(nxt == p or nxt.startswith(p + " ") for p in prefixes))
        lab = _row_label(lines[k], spec) if is_row[k] else ""
        if (is_row[k] and k not in merged and not bare[k] and not is_row[b] and not claimed[b]
                and not heading[b] and not starts_next
                and (_norm_heading(lab) in prefixes or lab.endswith("/"))):
            claimed[b] = True
            merged[k] = (None, b)
    for k in range(1, n):               # (5) "Other/DK/" + "Missing 1.2 ..."
        a = k - 1
        if (is_row[k] and k not in merged and not bare[k] and not is_row[a] and not claimed[a]
                and not heading[a] and re.search(r"[/-]$", lines[a])):
            claimed[a] = True
            merged[k] = (a, None)
    out = []
    for k, l in enumerate(lines):
        if k in merged:
            a, b = merged[k]
            label, nums = _split_row(l, spec)
            lab = label if a is None else _join(lines[a], label) if label else lines[a]
            if b is not None:
                lab = _join(lab, lines[b])
            out.append(" ".join([lab] + [t if isinstance(t, str) else t[0] for t in nums]))
        elif not claimed[k]:
            out.append(l)
    return out


def _known(lines: list[str], hmap: dict, spec: TableSpec) -> bool:
    if not lines or any(not _label_only(l, spec) for l in lines):
        return False
    text = lines[0]
    for l in lines[1:]:
        text = _join(text, l)
    h = _norm_heading(re.sub(r"(?<=[a-z)])[A-F]$", "", text))
    sec = re.sub(r"\d+$", "", text).strip()
    return h in hmap or (_is_section(sec) and (sec in (spec.sections or {}) or sec in spec.skip_sections))


def table_body(lines: list[str], start: int, spec: TableSpec, hmap: dict,
               fixes: dict | None = None, continuation: bool = False,
               prefixes: set = frozenset(), ends: list | None = None) -> list[str]:
    """The body of one table page.

    MICS headers have no fixed last word, so the body is found from the rows:
    it starts at the first data row after the line naming the "Background
    characteristics" column (or after the title when no such line is printed),
    with the group heading printed just above it. Rows extracted from inside
    the header block (a tall header can sit beside the first row) are kept,
    ahead of the body. The body ends at the first MICS footnote or footer
    after its first row, or - when the Total row comes LAST (MICS3/MICS4
    layout, often followed by running text with no footnote) - right after
    the Total row; it never runs into the next "Table X.n" on the page.
    A "-" cell is read as not applicable, ".4" / "(.0)" as 0.4 / (0.0).
    A continuation page may hold only the table's footnotes (no rows)."""
    def norm(s):
        s = s.strip()
        if fixes:
            n = fixes["__seen__"][s] = fixes["__seen__"].get(s, 0) + 1
            key = (s, n) if (s, n) in fixes else s if s in fixes else None
            if key is not None:
                fixes["__used__"].add(key)
                s = fixes[key] or ""
        if _split_row(s, spec) is None:
            t = _NOLEAD.sub(r"\g<1>0.\2", _DASH.sub("na", s))
            if _split_row(t, spec) is not None:
                s = t
        return s

    lines = [t for t in (norm(l) for l in lines) if t]
    seg = lines[start + 1:]
    nxt = next((i for i, s in enumerate(seg) if re.match(rf"^{_TABLE}\s+[A-Z]{{1,4}}\.\s?\d", s)), len(seg))
    seg = seg[:nxt]
    hdr = next((i for i, s in enumerate(seg[:_HEADER_MAX])
                if re.search(r"characteris|character-$|caract[ée]ris|caracter[íi]sti", s, re.I)), -1)
    rows = [i for i in range(hdr + 1, len(seg)) if _split_row(seg[i], spec)]
    if rows:
        end = next((i for i in range(rows[0], len(seg))
                    if _split_row(seg[i], spec) is None and any(rx.match(seg[i]) for rx in (ends or _END))),
                   len(seg))
        seg = seg[:end]
        rows = [i for i in rows if i < end]
    if not rows:
        if not continuation:
            raise ValueError(f"Table {spec.table}: no data row with {spec.ncols} numbers after the header")
        if any(_split_row(s, spec) for s in seg):
            raise ValueError(f"Table {spec.table}: rows above the header but none below it")
        return []         # a continuation page holding only the table's footnotes
    first = rows[0]
    if _row_label(seg[first], spec) == "" and first - 1 > hdr:
        first -= 1        # a centred label starting on the line above its numbers
    b = first
    for k in (1, 2, 3):   # heading lines above the first row ("Functional difficulties", "(age 18-49 years)")
        if first - k > hdr and _known(seg[first - k:first], hmap, spec):
            b = first - k
    pre = [s for s in seg[:max(hdr, 0)] if _split_row(s, spec)]
    body = join_wrapped(pre + seg[b:], spec, hmap, prefixes)
    rows = [i for i, s in enumerate(body) if _split_row(s, spec)]
    tot = [i for i in rows if _row_label(body[i], spec).lower() in ("total", "ensemble")]
    if tot and tot[-1] != rows[0]:
        body = body[:tot[-1] + 1]      # Total printed last: nothing after it belongs to the table
    return body


def mini_report(pages: list[list[str]], spec: TableSpec, headings: dict | None = None,
                fixes: dict | None = None, wrapped: set | None = None,
                end_patterns: list | None = None) -> list[list[str]]:
    """The located table as DHS-style pages for dhs_report.parse_table."""
    hmap = {**HEADINGS, **MICS_HEADINGS, **(headings or {})}
    prefixes = WRAPPED_PREFIXES | set(wrapped or ())
    ends = _END + [re.compile(p) for p in (end_patterns or ())]
    out = []
    for k, (pi, li) in enumerate(find_table(pages, spec)):
        head = f"Table {spec.table} {spec.title}" if k == 0 else f"Table {spec.table} Continued"
        out.append([head, "characteristic", *table_body(pages[pi], li, spec, hmap, fixes, k > 0, prefixes, ends),
                    "Note: end of table"])
    return out


def parse_table(pages: list[list[str]], spec: TableSpec, headings: dict | None = None,
                wrapped: set | None = None, fixes: dict | None = None,
                end_patterns: list | None = None) -> list[dict]:
    """Tidy records for one MICS table spec: dhs_report.parse_table on the
    located, normalised table. spec.table is the MICS id without the colon
    ("TC.1.2"), so table_ref comes out as "Table TC.1.2".

    fixes: {printed line: corrected line} for a misprinted row (a missing
    cell, a stray bracket), declared in the round module; None drops a
    printed row that has no figures at all. A key (line, n) fixes only the
    n-th occurrence of that line in the table (a heading misprinted once).
    A fix that is never applied
    raises, so a stale fix cannot linger.

    end_patterns: extra regexes (a country's own running footer, a footnote
    wording) that also end a table body, declared in the round module."""
    if spec.header_end != TableSpec.header_end:
        raise ValueError(f"Table {spec.table}: header_end is not used by the MICS reader")
    fx = None
    if fixes:
        fx = dict(fixes)
        fx["__used__"] = set()
        fx["__seen__"] = {}
    recs = _dhs_parse_table(mini_report(pages, spec, headings, fx, wrapped, end_patterns), spec,
                            {**MICS_HEADINGS, **(headings or {})}, wrapped)
    if fx:
        unused = set(fixes) - fx["__used__"]
        if unused:
            raise ValueError(f"Table {spec.table}: line fix(es) never applied: {sorted(unused)}")
    return recs


def parse_report(path: str, specs: list[TableSpec], headings: dict | None = None,
                 wrapped: set | None = None, lang: str = "en",
                 fixes: dict | None = None, spreads: bool = False,
                 split: dict | None = None, end_patterns: list | None = None) -> list[dict]:
    """fixes: {table id: {printed line: corrected line}}; spreads / split:
    see read_mics_pages; end_patterns: see parse_table. lang="fr"/"pt" also
    reads Tableau/Tabela titles, Caractéristiques headers and Ensemble totals."""
    pages = read_mics_pages(path, lang=lang, spreads=spreads, split=split)
    out: list[dict] = []
    for spec in specs:
        out.extend(parse_table(pages, spec, headings, wrapped, (fixes or {}).get(spec.table), end_patterns))
    return out
