"""Row rebuilding for MICS reports whose group headings are scattered.

Older MICS reports (MICS2-MICS4) were typeset from SPSS/Excel output with the
group headings ("Sexe", "Niveau d'éducation de la mère", "Indice de
bien-être") printed vertically, beside the first row, or broken over several
lines, so in the text layer heading words land INSIDE the rows ("Région
Kasserine 13.5 ...", "du économique Moyen 2.5 ...", "Primaire et" / numbers
/ "la 1er cycle"). The shared MICS reader needs each group heading on its own
line above its group. For such a round the module declares, per table, the
groups and row labels AS PRINTED (`rows`), and this helper

  1. takes the table's data rows (lines ending in at least `ncols` numeric
     cells; a numeric label such as "0" living children stays in the label),
     from the title line to the Total row;
  2. pairs them IN ORDER with the declared labels, and checks that every word
     of the row's own extracted label that is not a heading fragment (`frag`)
     belongs to the declared label -- a missing, extra or re-ordered row
     raises, so a transcription can never be silently misaligned;
  3. returns clean lines for mics_report.parse_table: title, a
     "Caractéristiques" header marker, each group heading followed by its rows
     ("<label> <cells>"), Total last.

Cells: SPSS prints values below 1 without the leading zero (",9", ".9",
"-,3"); they are written as decimals ("0.9", "-0.3"). No figure is changed.

Not a survey round: defines no PARSERS (and the leading underscore keeps the
registry from importing it as one).
"""
from __future__ import annotations

import re

NUM = re.compile(r"^\(?(?:-?\d+(?:[.,]\d+)?|-?[.,]\d+|\*)\)?$")


def cell(tok: str) -> str:
    """',9' / '.9' -> '0.9', '-,3' -> '-0.3', '(,0)' -> '(0.0)', '12,5' -> '12.5'."""
    tok = re.sub(r"(^|\(|-)[.,](\d)", r"\g<1>0.\2", tok)
    return re.sub(r"(\d),(\d)", r"\1.\2", tok)


def split(line: str, ncols: int) -> tuple[str, list[str]] | None:
    toks = line.split()
    n = 0
    while n < len(toks) and NUM.match(toks[-1 - n]):
        n += 1
    if n < ncols:
        return None
    return " ".join(toks[:len(toks) - ncols]), [cell(t) for t in toks[len(toks) - ncols:]]


def words(s: str) -> list[str]:
    return [w for w in re.split(r"[\s/]+", s.replace("’", "'").lower()) if w]


def table_lines(pages: list[list[str]], tid: str, title_rx: str | None = None,
                occurrence: int = -1) -> list[str]:
    """Lines from the table's title line to the end of its page (plus the next
    page, for a table running over). The title is "Table(au) <tid>:" followed
    by text and not ending in a page number (that is the list of tables);
    `occurrence` picks among several (default: the last)."""
    rx = re.compile(title_rx or rf"^(?:Table(?:au)?|TABLEAU|Quadro|Tabela)\s+{re.escape(tid)}\s*[:.]\s*\S")
    hits = []
    for pi, lines in enumerate(pages):
        if sum("...." in l for l in lines) >= 3:
            continue
        for i, l in enumerate(lines):
            if rx.match(l) and not re.search(r"\s\d{1,3}$", l):
                hits.append((pi, i))
                break
    if not hits:
        raise ValueError(f"Table {tid} not found")
    pi, i = hits[occurrence]
    return pages[pi][i:] + (pages[pi + 1] if pi + 1 < len(pages) else [])


def rebuild(lines: list[str], tid: str, title: str, ncols: int, rows: list, frag: set,
            total: str = "Total", drop_total: bool = False, fixes: dict | None = None,
            total_first: bool = False, repeat_total: list | None = None) -> list[str]:
    """Clean lines of one table. `rows` = [(heading, [label, ...]), ...] in
    printed order; the Total row (label `total`) closes the table.
    drop_total: the Total row is read (it closes the table) but not emitted
    (a misprinted national figure, documented in the round module).
    fixes: {printed line: corrected line}, each must be used.
    total_first: the Total row is printed FIRST (MICS3 Portuguese/English
    layout); the table then ends after the last declared row.
    repeat_total: the cells of the Total row already read from the table's
    first page; on a continuation page that reprints the Total, the reprint
    must carry exactly these cells (else it raises) and is not emitted again."""
    fx = dict(fixes or {})
    expected = [(h, lab) for h, labs in rows for lab in labs]
    expected = [(None, total)] + expected if total_first else expected + [(None, total)]
    got = []
    for l in lines[1:]:
        s = l.strip()
        if s in fx:
            s = fx.pop(s)
        r = split(s, ncols)
        if r:
            got.append(r)
            if (not total_first and r[0].split()[-1:] == [total]) or (total_first and len(got) == len(expected)):
                break
    if fx:
        raise ValueError(f"Table {tid}: fix(es) never applied: {sorted(fx)}")
    if len(got) != len(expected):
        raise ValueError(f"Table {tid}: {len(got)} rows printed, {len(expected)} declared: "
                         f"{[g[0] for g in got]}")
    frag = {w.lower() for w in frag}
    out = [f"Table {tid}: {title}", "Caractéristiques"]
    prev = None
    for (label, cells), (head, want) in zip(got, expected):
        want_w = set(words(want))
        stray = [w for w in words(label) if w not in frag and w not in want_w
                 and not any(w.rstrip("-") and x.startswith(w.rstrip("-")) for x in want_w)
                 and not any(x.startswith(w.rstrip("-")) or w.startswith(x) for x in want_w if len(x) > 2)]
        if stray:
            raise ValueError(f"Table {tid}: row {label!r} does not match {want!r} ({stray})")
        if head is None and repeat_total is not None:
            if cells != list(repeat_total):
                raise ValueError(f"Table {tid}: Total reprinted with different cells: {cells} vs {repeat_total}")
            continue
        if head is None and drop_total:
            continue
        if head and head != prev:
            out.append(head)
            prev = head
        out.append(f"{want} {' '.join(cells)}")
    return out


def total_cells(clean: list[str], ncols: int, total: str = "Total") -> list[str]:
    """The cells of the Total row in lines returned by rebuild()."""
    for l in clean:
        if l.startswith(total + " "):
            return l.split()[-ncols:]
    raise ValueError("no Total row")


def table_parts(pages: list[list[str]], tid: str, title_rx: str | None = None,
                cont_rx: str | None = None) -> list[list[str]]:
    """The table's first page (from its title line) and every following page
    that prints its continuation title ("Table X (cont'd)", "Tableau X (suite)",
    "Table X: ... (continued)"), each from its title line to the page end."""
    rx = re.compile(title_rx or rf"^\s*(?:Table(?:au)?|TABLEAU|Quadro|Tabela)\s+{re.escape(tid)}\s*[:.]\s*\S")
    crx = re.compile(cont_rx or rf"^\s*(?:Table(?:au)?|TABLEAU|Quadro|Tabela)\s+{re.escape(tid)}"
                                rf"(?:\s*\(\s*(?:cont|suite|continu)|\s*[:.].*\((?:cont|suite|continu)[^)]*\)\s*$)", re.I)
    first = None
    for pi, lines in enumerate(pages):
        if sum("...." in l or "…" in l for l in lines) >= 3:
            continue
        for i, l in enumerate(lines):
            if rx.match(l) and not crx.match(l) and not re.search(r"\s\d{1,3}$", l):
                first = (pi, i)
                break
    if first is None:
        raise ValueError(f"Table {tid} not found")
    pi, i = first
    parts = [pages[pi][i:]]
    while pi + 1 < len(pages):
        pi += 1
        hit = next((k for k, l in enumerate(pages[pi]) if crx.match(l)), None)
        if hit is None:
            break
        parts.append(pages[pi][hit:])
    return parts


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s.replace("’", "'").replace("‘", "'")).strip().lower()


def rebuild_vocab(lines: list[str], tid: str, title: str, ncols: int, vocab: dict, frag: set,
                  total: str = "Total", total_first: bool = False, repeat_total: list | None = None,
                  fixes: dict | None = None, skip: set = frozenset(),
                  require_total: bool = True) -> list[str]:
    """Like rebuild(), but the groups are taken from a declared VOCABULARY
    {heading: [label as printed, ...]} instead of a per-table row list: each
    printed row's label (heading fragments `frag` stripped from its start, or
    rejoined with the label-only line just above / below when it is wrapped)
    must be one of the declared labels, the group is the one that holds it
    (the current group first, else the first group not yet closed), and a
    group's rows must be contiguous. An undeclared label, a group printed in
    two places or a row after the Total raises. Rows whose label is in `skip`
    are read and dropped (a row of figures that is not a breakdown).
    The national row closes the table (or opens it, total_first)."""
    fx = dict(fixes or {})
    frag = {w.lower() for w in frag}
    index: dict = {}
    for h, labs in vocab.items():
        for lab in labs:
            index.setdefault(_norm(lab), []).append(h)

    def strip_frag(s: str) -> str:
        w = s.split()
        while w and w[0].lower() in frag and _norm(" ".join(w)) not in index:
            w.pop(0)
        return " ".join(w)

    def prefix_of(label: str, lab: str) -> str:
        """The heading words printed in front of the label ("Education None" -> "education")."""
        n, m = _norm(label), _norm(lab)
        return n[:len(n) - len(m)].strip() if m and n.endswith(m) else ""

    body = []
    for l in lines[1:]:
        s = l.strip()
        if s in fx:
            s = fx.pop(s)
            if s is None:
                continue
        body.append(s)
    rows = []          # (label, cells)
    seen_total = False
    for i, s in enumerate(body):
        r = split(s, ncols)
        if not r:
            continue
        label, cells = r
        lab = strip_frag(label)
        if _norm(lab) == _norm(total) or _norm(label) == _norm(total):
            rows.append((total, cells, ""))
            seen_total = True
            if not total_first:
                break
            continue
        if _norm(lab) not in index and _norm(lab) not in {_norm(x) for x in skip}:
            above = strip_frag(body[i - 1]) if i and not split(body[i - 1], ncols) else ""
            below = strip_frag(body[i + 1]) if i + 1 < len(body) and not split(body[i + 1], ncols) else ""
            for cand in (f"{above} {lab}", f"{lab} {below}", f"{above} {below}", f"{above} {lab} {below}",
                         f"{above}{lab}", f"{lab}{below}", f"{above}{below}"):
                if _norm(cand) in index:
                    lab = cand
                    break
        rows.append((re.sub(r"\s+", " ", lab).strip(), cells, prefix_of(label, lab)))
    if fx:
        raise ValueError(f"Table {tid}: fix(es) never applied: {sorted(fx)}")
    if not seen_total and require_total:
        raise ValueError(f"Table {tid}: no {total} row")
    if total_first:
        k = next(i for i, (lab, _, _) in enumerate(rows) if lab == total)
        rows = rows[k:]
        # stop at the first row that belongs to no group (text below the table)
    out = [f"Table {tid}: {title}", "Caractéristiques"]
    cur, closed, tot = None, set(), None
    done: set = set()
    for lab, cells, pre in rows:
        if lab == total:
            tot = cells
            continue
        if _norm(lab) in {_norm(x) for x in skip}:
            continue
        heads = index.get(_norm(lab))
        if not heads:
            if total_first and tot is not None and cur is not None and not lab:
                break
            raise ValueError(f"Table {tid}: undeclared row label {lab!r} ({' '.join(cells)[:40]})")
        named = [x for x in heads if pre and x not in closed and _norm(x).startswith(pre)]
        h = named[0] if named else cur if cur in heads else next((x for x in heads if x not in closed), None)
        if h is None:
            raise ValueError(f"Table {tid}: group of {lab!r} printed twice ({heads})")
        if h != cur:
            if cur:
                closed.add(cur)
            out.append(h)
            cur = h
        printed = next(x for x in vocab[h] if _norm(x) == _norm(lab))
        if (h, _norm(printed)) in done:
            raise ValueError(f"Table {tid}: row {printed!r} printed twice in group {h!r}")
        done.add((h, _norm(printed)))
        out.append(f"{printed} {' '.join(cells)}")
    if tot is None:
        return out          # a first page printing no Total (require_total=False)
    if repeat_total is not None:
        if tot != list(repeat_total):
            raise ValueError(f"Table {tid}: Total reprinted with different cells: {tot} vs {repeat_total}")
    else:
        out.append(f"Total {' '.join(tot)}")
    return out
