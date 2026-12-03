"""Reader for national household-survey and census REPORT tables (living
standards / integrated household surveys, census thematic reports), beside
the DHS engine and the MICS reader.

NSO household-survey reports (Malawi IHS2-IHS5, Ghana GLSS 5-7, census
thematic reports ...) print "by background characteristics" tables much like
DHS/MICS, but:

    Table 4.1 Proportion of persons reporting illness/ injury ...   <- "4.1", "4. 1", "4-1:", "Annex Table 4.1:"
    <column headings>                                             <- no fixed last word
    Malawi 26.1 39.2 16.0 ...                                     <- the national row carries the COUNTRY name
    Sex of household head                                         <- group headings (some missing)
    ...
    Northern Region 23.8 ...                                      <- region rows printed with NO heading,
    Chitipa 20.5 ...                                                 each followed by its districts
    Source: National Statistical Office, IHS5 2019-2020            <- source line / bare page number ends it

WHAT IS REUSED (imported, never edited): mics_report's table finder
(find_table: title runs, list-of-tables skipping, continuation pages) and
table_body (body from the first data row, wrapped / centred labels, "-"
cells, line fixes), and dhs_report.parse_table for every record and every
fail-loud check (unknown heading, wrong ncols, glued numbers), plus to_frame.

WHAT IS HOUSEHOLD-SURVEY-SPECIFIC (here):
* titles are normalised before the MICS finder sees them: "Table 4. 1 X",
  "Table 4-1: X", "Table 4.1 X" -> "Table 4.1: X"; "Annex Table 4.1: X" ->
  "Table A4.1: X" (annex = district tables, its own id);
* the national row's label (`total_labels`, e.g. "Malawi", "Ghana") is read
  as the Total row;
* `regions`: row labels that are first-level regions. A region row printed
  without a heading gets a "Region" heading; rows that follow a region row
  without a heading are its districts ("District" heading, slug district) -
  so "Northern Region / Chitipa / Karonga ... / Central Region / ..." reads as
  regions and districts, never as one unlabelled run;
* extra table ends: "Source:" lines, bare page numbers, the next numeric
  "Table n.n", and a long running-text line after the rows;
* lead=k (Malawi IHS6): reports that leave empty cells BLANK print rows with
  a varying count of numbers; only the label and the first k numbers (columns
  that are never blank) are read;
* spill (Malawi IHS6): the table's last rows sit on the next page with no
  title or "continued" line; that page is read up to its "Source:" line.

CROSS-TABULATIONS (GridSpec / parse_grid, second half of this module): GLSS
and census reports print rows = age group (or place) and columns = locality x
sex (or age x sex), often in two "(Cont'd)" blocks. Every printed cell becomes
one row; the column defines place / sex / age, the row the age group or place.
Block count, numbers per row and expected row labels are checked; a census
table that prints a percent column for the nation only (Ghana PHC 2021) is
read with context lines ("Urban", "Male", ...) and `repeat`.

Both readers emit records in dhs_report.parse_table's format, so to_frame,
the schema and the offline replay test apply unchanged. Nothing is summed or
derived: a table that prints only components (severe / moderate stunting,
doctor / nurse attendance) yields nothing for the total.

Similar publication families this should extend to with specs only: IHS-type
reports (Malawi IHS, Gambia IHS, Sierra Leone SLIHS, Uganda UNHS, Kenya KIHBS,
Zambia LCMS, Rwanda EICV, Tanzania HBS) and census thematic reports.

This module is shared, not a survey round: it defines no PARSERS.
"""
from __future__ import annotations

import re

from .dhs_report import (Col, TableSpec, HEADINGS, WRAPPED_PREFIXES,  # noqa: F401
                         _split_row, _norm_heading, parse_table as _dhs_parse_table, to_frame)
from . import mics_report as _mr

# Household-survey group headings -> breakdown slug (added to the DHS and MICS ones).
HHS_HEADINGS = {
    "place of residence": "residence",
    "residence": "residence",
    "locality": "residence",
    "sex of household head": "household_head_sex",
    "gender of household head": "household_head_sex",
    "gender of head of household": "household_head_sex",
    "sex of head of household": "household_head_sex",
    "sex of household": "household_head_sex",
    "education of household head": "household_head_education",
    "education of the household head": "household_head_education",
    "per capita expenditure quintile": "wealth_quintile",
    "per capita expenditure quintiles": "wealth_quintile",
    "consumption quintile": "wealth_quintile",
    "consumption quintiles": "wealth_quintile",
    "expenditure quintile": "wealth_quintile",
    "welfare quintile": "wealth_quintile",
    "wealth quintile": "wealth_quintile",
    "quintile": "wealth_quintile",
    "region": "region",
    "district": "district",
    "sex": "sex",
    "sex of child": "sex",
    "child's sex": "sex",
    "education": "education",
    "education levels": "education",
    "education of the woman": "education",
    "education of woman": "education",
    "mother's education": "education",
    "mothers education": "education",
    "mothers/guardian education": "education",
    "mother/guardian education": "education",
    "age group": "age",
    "age": "age",
    "child's age in months": "age",
    "age of child (months)": "age",
    "age of a child (months)": "age",
}

_TITLE = re.compile(r"^(Annex\s+)?Table\s?(\d{1,2})\s?[.\-]\s?(\d{1,2}[a-zA-Z]?)\s*[:.]?\s*(.*)$")
_NUMTOK = re.compile(r"^\(?[−–-]?\d[\d,]*(?:\.\d+)?\)?$|^[-*]$")

END_PATTERNS = [
    r"^Source\s*:", r"^Sources?\b", r"^\d{1,4}$", r"^Table\s+A?\d{1,2}\.\d",
    r"^Figure\s", r"^.{75,}$",
]


def normalise_titles(pages: list[list[str]]) -> list[list[str]]:
    """'Table 4. 1 X' / 'Table 4-1: X' / 'Annex Table 4.1: X' -> 'Table 4.1: X' /
    'Table A4.1: X', so mics_report.find_table locates them by id."""
    out = []
    for lines in pages:
        new = []
        for l in lines:
            m = _TITLE.match(l.strip())
            if m:
                tid = f"{'A' if m.group(1) else ''}{m.group(2)}.{m.group(3)}"
                l = f"Table {tid}: {m.group(4)}".rstrip()
            new.append(l)
        if sum("...." in l or ". . . ." in l for l in new) >= 3:
            new.insert(0, "LIST OF TABLES")     # dotted leaders: a contents page (skipped by find_table)
        out.append(new)
    return out


def _data_label(line: str):
    """(label, n numbers) for a line ending in numbers, else None."""
    toks = line.split()
    k = len(toks)
    while k > 0 and _NUMTOK.match(toks[k - 1]):
        k -= 1
    if k == len(toks) or k == 0:
        return None
    return " ".join(toks[:k]), len(toks) - k


def relabel_body(body: list[str], spec: TableSpec, hmap: dict, total_labels=(), regions=()) -> list[str]:
    """National row -> 'Total'; region rows get a 'Region' heading when none is
    printed, and rows after a region row (with no heading in between) get a
    'District' heading."""
    tl = {t.lower() for t in total_labels}
    rg = {r.lower() for r in regions}
    out: list[str] = []
    prev_region = False
    for line in body:
        row = _split_row(line, spec)
        if row is None:
            out.append(line)
            prev_region = False
            continue
        label = row[0].strip()
        rest = line.strip()[len(label):].strip() if line.strip().startswith(label) else None
        if label.lower() in tl and rest is not None:
            out.append(f"Total {rest}")
            prev_region = False
            continue
        if label.lower() in rg:
            last = out[-1] if out else ""
            last_is_region_row = (_split_row(last, spec) is not None
                                  and _split_row(last, spec)[0].strip().lower() in rg)
            if not last_is_region_row and hmap.get(_norm_heading(last)) != "region":
                out.append("Region")
            out.append(line)
            prev_region = True
            continue
        if prev_region and rg:
            out.append("District")
        out.append(line)
        prev_region = False
    return out


def lead_columns(line: str, k: int) -> str:
    """'Chitipa 20.7 40.5 0.2 15.1' -> 'Chitipa 20.7' (k=1): keep a data row's
    label and its first k numbers. For reports that leave EMPTY cells blank
    (IHS6), so rows print a varying count of numbers: only the leading
    column(s), which are never blank, are then read by position."""
    toks = line.split()
    n = len(toks)
    while n > 0 and _NUMTOK.match(toks[n - 1]):
        n -= 1
    if n == 0 or len(toks) - n < k:
        return line
    return " ".join(toks[:n + k])


def mini_report(pages: list[list[str]], spec: TableSpec, hmap: dict, fixes: dict | None,
                wrapped: set, ends: list, total_labels, regions,
                lead: int | None = None, spill: bool = False) -> list[list[str]]:
    out = []
    prefixes = WRAPPED_PREFIXES | set(wrapped or ())
    for k, (pi, li) in enumerate(_mr.find_table(pages, spec)):
        head = f"Table {spec.table} {spec.title}" if k == 0 else f"Table {spec.table} Continued"
        page = pages[pi]
        if spill and pi + 1 < len(pages):
            # the table runs onto the next page with no title or "continued"
            # line: read that page up to its "Source:" line as well
            nxt = pages[pi + 1]
            end = next((i for i, l in enumerate(nxt) if re.match(r"^Source\s*:", l.strip())), None)
            if end is None:
                raise ValueError(f"Table {spec.table}: spill page {pi + 2} has no 'Source:' line")
            page = page + nxt[:end + 1]
        if lead:
            page = [lead_columns(l, lead) for l in page if not re.fullmatch(r"\d{1,4}", l.strip())]
        body = _mr.table_body(page, li, spec, hmap, fixes, k > 0, prefixes, ends)
        body = relabel_body(body, spec, hmap, total_labels, regions)
        out.append([head, "characteristic", *body, "Note: end of table"])
    return out


def parse_table(pages: list[list[str]], spec: TableSpec, headings: dict | None = None,
                wrapped: set | None = None, fixes: dict | None = None,
                total_labels=(), regions=(), end_patterns: list | None = None,
                lead: int | None = None, spill: bool = False) -> list[dict]:
    """Tidy records for one household-survey table (pages already title-
    normalised). fixes: {printed line: corrected line or None (drop)}, each
    must be applied or it raises (as in mics_report). lead=k: read only each
    row's label and first k numbers (spec.ncols must then be k), for tables
    printing blank cells as nothing (see lead_columns). spill=True: the
    table's last rows run onto the next page with no title (read up to that
    page's "Source:" line)."""
    if lead and spec.ncols != lead:
        raise ValueError(f"Table {spec.table}: lead={lead} needs ncols={lead}")
    if spec.header_end != TableSpec.header_end:
        raise ValueError(f"Table {spec.table}: header_end is not used by the household-survey reader")
    hmap = {**HEADINGS, **_mr.MICS_HEADINGS, **HHS_HEADINGS, **(headings or {})}
    ends = _mr._END + [re.compile(p) for p in END_PATTERNS + list(end_patterns or ())]
    fx = None
    if fixes:
        fx = dict(fixes)
        fx["__used__"] = set()
        fx["__seen__"] = {}
    pages_ = mini_report(pages, spec, hmap, fx, wrapped, ends, total_labels, regions, lead, spill)
    recs = _dhs_parse_table(pages_, spec, {**_mr.MICS_HEADINGS, **HHS_HEADINGS, **(headings or {})},
                            wrapped)
    if fx:
        unused = set(fixes) - fx["__used__"]
        if unused:
            raise ValueError(f"Table {spec.table}: line fix(es) never applied: {sorted(unused)}")
    return recs


def read_pages(path: str) -> list[list[str]]:
    """Page lines (PyMuPDF words grouped by baseline, as dhs_report reads
    them; rotated table pages turned upright, as mics_report reads them),
    titles normalised."""
    return normalise_titles(_mr.read_mics_pages(path))


def parse_report(path: str, specs: list[TableSpec], headings: dict | None = None,
                 wrapped: set | None = None, fixes: dict | None = None,
                 total_labels=(), regions=(), end_patterns: list | None = None,
                 pages: list[list[str]] | None = None, leads: dict | None = None,
                 spills: tuple = ()) -> list[dict]:
    """fixes: {table id: {printed line: corrected line}}; leads: {table id: k},
    spills: table ids (see parse_table)."""
    pages = pages if pages is not None else read_pages(path)
    out: list[dict] = []
    for spec in specs:
        out.extend(parse_table(pages, spec, headings, wrapped, (fixes or {}).get(spec.table),
                               total_labels, regions, end_patterns, (leads or {}).get(spec.table),
                               spec.table in spills))
    return out


# ====================================================================== grids
# Living-standards reports (GLSS) and census reports print CROSS-TABULATIONS:
# rows are age groups (or regions / localities), columns are locality x sex,
# often split into two blocks ("(Cont'd)") on one page:
#
#     Table 3.3: Proportion of persons who reported ill and consulted ...
#     Age      Accra (GAMA)        Other Urban         Rural Coastal
#     group    Male Female All     Male Female All     Male Female All
#     0 - 5    73.7 58.1 66.1      69.7 72.3 70.9      72.4 55.1 64.6
#     Total    63.1 62.0 62.5      ...
#     (Cont'd)
#              Rural Forest        Rural Savannah      Ghana
#     0 - 5    64.7 62.9 63.8      ...
#
# Each printed cell is one observation: its column gives the place and sex,
# its row the age group (or place). A GridSpec names every column of every
# block; the reader checks the block count, the numbers per row and the
# expected row labels, and raises on anything else. Rows are never summed.

import dataclasses as _dc


@_dc.dataclass
class GCol:
    index: int                    # 0-based among the row's numbers
    sex: str = "total"
    place: str | None = None      # the column's place as printed; None = national
    slug: str = "residence"       # breakdown of `place` (residence | region | ...)
    topic: str | None = None      # override the spec's topic / population for this column
    population: str | None = None
    base: int | None = None       # index of the column holding this cell's base
    age: str | None = None        # the column's age group as printed (age x sex column layouts)


@_dc.dataclass
class GridSpec:
    table: str                    # "3.3" (title-normalised id)
    title: str                    # start of the printed title
    ncols: int                    # numbers per data row
    blocks: list                  # [[GCol, ...], ...] one list per printed block
    topic: str = ""
    population: str = ""
    rows: str = "age"             # "age" | "place"
    row_slugs: dict = _dc.field(default_factory=dict)   # place rows: label -> slug
    row_default: str = "district" # place rows not in row_slugs and not regions
    region_rx: str = r"(?i)\bregion$"   # place rows matching this are regions
    total_labels: tuple = ("Total", "All age groups", "All ages")
    keep: tuple | None = None     # row labels to emit (others are read, then dropped)
    expect: tuple = ()            # row labels that must be printed
    context: dict = _dc.field(default_factory=dict)  # label-only line -> {"sex": .., "place": ..}
    sex: str = "total"
    age_group: str = "Total"
    pages: int = 2                # pages read from the title page on
    paren_flag: str = ""
    unit: str = "percent"
    fixes: dict = _dc.field(default_factory=dict)    # {printed line: corrected line or None}
    stop: str | None = None       # regex: a line that ends the table (else blocks are counted)
    nest_residence: bool = False  # urban / rural rows printed under a region row are that region's
    repeat: bool = False          # every block uses blocks[0]; read all blocks up to `stop`
    row_populations: dict = _dc.field(default_factory=dict)  # row label -> its own population


_CONT = re.compile(r"^\(?\s*Cont[’'.]?d\b|^\(?continued\b", re.I)
_WRAP_TAIL = ("region", "savannah", "city", "accra", "rural", "urban")


def _grid_row(line: str, ncols: int):
    toks = line.split()
    if len(toks) < ncols:
        return None
    tail = toks[-ncols:]
    if not all(_NUMTOK.match(t) for t in tail):
        return None
    return " ".join(toks[:-ncols]).strip(), tail


def _find_title(pages: list[list[str]], table: str, title: str) -> tuple[int, int]:
    rx = re.compile(rf"^Table\s+{re.escape(table)}:\s*{re.escape(title)}", re.I)
    hits = [(pi, li) for pi, lines in enumerate(pages) if not _mr._is_toc(lines)
            for li, l in enumerate(lines) if rx.match(l.strip())]
    if not hits:
        raise ValueError(f"Table {table} '{title}' not found")
    return hits[-1]


def grid_blocks(pages: list[list[str]], spec: GridSpec) -> list[list[tuple]]:
    """[(label, numbers, context), ...] per printed block."""
    pi, li = _find_title(pages, spec.table, spec.title)
    # bare page numbers are dropped, so a table running onto the next page
    # stays one block
    lines = [l.strip() for p in range(pi, min(pi + spec.pages, len(pages)))
             for l in (pages[p][li + 1:] if p == pi else pages[p])
             if not re.fullmatch(r"\d{1,4}", l.strip())]
    used = set()
    L: list[str] = []
    for l in lines:
        if l in spec.fixes:
            used.add(l)
            if spec.fixes[l] is None:
                continue
            l = spec.fixes[l]
        L.append(l)
    unused = set(spec.fixes) - used
    if unused:
        raise ValueError(f"Table {spec.table}: line fix(es) never applied: {sorted(unused)}")
    if spec.stop:
        srx = re.compile(spec.stop)
        k = next((i for i, l in enumerate(L) if srx.search(l)), len(L))
        L = L[:k]
    # rejoin wrapped labels: "Urban" / numbers-only row / "Savannah";
    # "Northern" / "Region 1,679,491 ..."
    joined: list[str] = []
    i = 0
    while i < len(L):
        r = _grid_row(L[i], spec.ncols)
        prev_label_only = bool(joined) and _grid_row(joined[-1], spec.ncols) is None \
            and joined[-1] not in spec.context and len(joined[-1].split()) <= 2
        if (r and r[0] == "" and prev_label_only and i + 1 < len(L)
                and _grid_row(L[i + 1], spec.ncols) is None and len(L[i + 1].split()) <= 2
                and L[i + 1] not in spec.context):
            joined[-1] = f"{joined[-1]} {L[i + 1]} {' '.join(r[1])}"
            i += 2
            continue
        if r and r[0] and prev_label_only and r[0].split()[0].lower() in _WRAP_TAIL \
                and len(r[0].split()) == 1:
            joined[-1] = f"{joined[-1]} {L[i]}"
            i += 1
            continue
        joined.append(L[i])
        i += 1
    blocks: list[list[tuple]] = []
    cur: list[tuple] = []
    ctx: dict = {}
    for l in joined:
        r = _grid_row(l, spec.ncols)
        if r is not None and r[0]:
            cur.append((r[0], r[1], dict(ctx)))
            continue
        if l in spec.context:
            ctx.update(spec.context[l])
            continue
        if cur:                     # any other line closes a block of rows
            blocks.append(cur)
            cur = []
            if len(blocks) >= len(spec.blocks) and not spec.repeat:
                break
    if cur and (spec.repeat or len(blocks) < len(spec.blocks)):
        blocks.append(cur)
    if spec.repeat:
        if not spec.stop:
            raise ValueError(f"Table {spec.table}: repeat=True needs a stop pattern")
        if not blocks:
            raise ValueError(f"Table {spec.table}: no rows of {spec.ncols} numbers")
    elif len(blocks) != len(spec.blocks):
        raise ValueError(f"Table {spec.table}: {len(blocks)} block(s) of {spec.ncols}-number rows "
                         f"found, spec has {len(spec.blocks)}: "
                         f"{[[b[0] for b in blk][:4] for blk in blocks]}")
    for lab in spec.expect:
        if not any(any(b[0] == lab for b in blk) for blk in blocks):
            raise ValueError(f"Table {spec.table}: expected row {lab!r} not printed; rows: "
                             f"{[[b[0] for b in blk] for blk in blocks]}")
    return blocks


_SLUG_LABEL = {"residence": "Locality", "region": "Region", "district": "District",
               "age": "Age group", "sex": "Sex"}


def _num_tok(tok: str):
    paren = tok.startswith("(") and tok.endswith(")")
    return float(tok.strip("()").replace(",", "").replace("−", "-").replace("–", "-")), paren


def parse_grid(pages: list[list[str]], spec: GridSpec) -> list[dict]:
    """Records (in dhs_report.parse_table's format) for one cross-tabulation."""
    recs: list[dict] = []
    tl = {t.lower() for t in spec.total_labels}
    region_rx = re.compile(spec.region_rx)
    blocks = grid_blocks(pages, spec)
    layouts = [spec.blocks[0]] * len(blocks) if spec.repeat else spec.blocks
    for bi, (blk, cols) in enumerate(zip(blocks, layouts)):
        parent_region = None
        for label, nums, ctx in blk:
            label = re.sub(r"\s+", " ", label).strip()
            is_total = label.lower() in tl
            row_slug = None
            if spec.rows == "place" and not is_total:
                row_slug = spec.row_slugs.get(label) or (
                    "region" if region_rx.search(label) else spec.row_default)
                if row_slug == "region":
                    parent_region = label
                elif row_slug != "residence":
                    parent_region = None
            else:
                parent_region = None
            if spec.keep is not None and label not in spec.keep:
                continue
            for c in cols:
                tok = nums[c.index]
                if tok in ("-", "*"):
                    continue
                v, paren = _num_tok(tok)
                sex = ctx.get("sex", c.sex if c.sex != "total" else spec.sex)
                place = ctx.get("place", c.place)
                pslug = ctx.get("slug", c.slug)
                geography = "Total country"
                age_group = spec.age_group
                if spec.rows == "age":
                    if not is_total:
                        age_group = label
                    if place is None:
                        slug, blabel, bval = (("total", "Total", "Total") if is_total
                                              else ("age", "Age group", label))
                    else:
                        slug, blabel, bval = pslug, _SLUG_LABEL.get(pslug, pslug), place
                elif is_total:
                    slug, blabel, bval = (("total", "Total", "Total") if place is None
                                          else (pslug, _SLUG_LABEL.get(pslug, pslug), place))
                    if c.age is not None:
                        age_group = c.age
                        if place is None:
                            slug, blabel, bval = "age", "Age group", c.age
                elif place is None:
                    slug, blabel, bval = row_slug, _SLUG_LABEL.get(row_slug, row_slug), label
                    if row_slug == "residence" and parent_region and spec.nest_residence:
                        geography = parent_region
                    if c.age is not None:
                        age_group = c.age
                else:
                    raise ValueError(f"Table {spec.table}: place row {label!r} in place column {place!r}")
                if slug == "total" and ctx.get("sex", c.sex) != "total":
                    # a national figure for one sex is the sex breakdown, as a
                    # DHS "Sex / Male" row is
                    slug, blabel, bval = "sex", "Sex", sex.capitalize()
                if slug == "region":
                    geography = bval
                recs.append({
                    "topic": c.topic or spec.topic,
                    "population": spec.row_populations.get(label) or c.population or spec.population,
                    "sex": sex,
                    "age_group": age_group,
                    "breakdown": slug,
                    "breakdown_label": blabel,
                    "breakdown_value": bval,
                    "geography": geography,
                    "value": v,
                    "unit": spec.unit,
                    "ci_low": None, "ci_high": None,
                    "base_n": _num_tok(nums[c.base])[0] if c.base is not None else None,
                    "flag": spec.paren_flag if paren else "",
                    "table_ref": f"Table {spec.table}",
                    "series_code": f"T{spec.table}:b{bi}c{c.index}",
                })
    if not recs:
        raise ValueError(f"Table {spec.table}: no rows read")
    return recs
