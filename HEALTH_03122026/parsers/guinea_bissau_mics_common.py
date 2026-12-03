"""Page preparation shared by the Guinea-Bissau MICS rounds (INE).

Not a survey round: defines no PARSERS. The INE Guinea-Bissau MICS reports
are in Portuguese (MICS4 2010, MICS5 2014, MICS6 2018-19) and their tables
are titled "TABELA CS.2: ..." / "QUADRO CH.2:" / "Tabela TC.1.2: ...". Before
the shared MICS reader locates the tables, the pages are prepared here:

* titles are normalised to the reader's "Table <ID>: <title>" form, with any
  layout debris printed in front of the title word ("4BTABELA TC.1.2") dropped;
* "(*)" (suppressed, fewer than 25 unweighted cases) becomes "*" and "--" /
  "(--)" (no unweighted case) becomes "na": neither is emitted;
* list-of-tables pages (dotted leaders) are blanked;
* a row label printed over 2-4 lines around its numbers ("Pré-escolar ou" /
  numbers / "Nenhum", "Não Tem" / "Dificuldades" numbers / "Funcionais") is
  put back together when the pieces spell one of the round's FULL labels;
* in the tables a round lists as LABEL_BELOW, each row label is printed one
  line BELOW its numbers; it is moved back in front of them;
* a group heading printed on the same line as the first row under it
  ("Ordem do nascimento vivo mais recente 1 48.4 ...") is split off;
* a counts cell printed alone on the line below its row ("0-11 28.5 ... 16.8" /
  "139") is joined back onto that row;
* a numbers-only line takes the label printed on the line above it, and a
  label tail printed below ("Bolama" / numbers / "/Bijagós") is joined back.

No figure is changed.
"""
from __future__ import annotations

import re

from .mics_report import HEADINGS as _SHARED_HEADINGS, MICS_HEADINGS

TITLE = re.compile(r"^\S{0,3}?(?:TABELA|Tabela|QUADRO|Quadro|TABLEAU|Tableau)\s+([A-Z]{1,3})\s?\.\s?(\d[\d.]*?\d|\d)"
                   r"\s?([WM])?\s*(\((?:cont|CONT|Cont|continua|CONTINUA|suite|SUITE)[^)]*\))?\s*[:.\-–]\s*(.*)$")
_LEADER = re.compile(r"\.{5,}")
NUM = r"\(?-?(?:\d[\d.,]*|\.\d+)\)?|\*|na|-"
_BARE = re.compile(rf"^(?:{NUM})(?:\s+(?:{NUM}))+$")
_ROW = re.compile(rf"(?:\s(?:{NUM})){{3,}}$")
_SUPP = re.compile(r"(?<=\s)\(\s?\*\s?\)(?=\s|$)")
_NOCASE = re.compile(r"(?<=\s)\(?--\)?(?=\s|$)")
_TAIL = re.compile(rf"((?:\s+(?:{NUM}))+)$")


def norm_title(l: str) -> str:
    m = TITLE.match(l)
    if not m:
        return l
    code, num, sfx, cont, rest = m.groups()
    if cont:                      # an untitled continuation joins the run of its table
        return f"Table {code}.{num}{sfx or ''} (cont'd): {rest.strip()}"
    return f"Table {code}.{num}{sfx or ''}: {rest.strip()}"


def norm_cells(l: str) -> str:
    return _NOCASE.sub("na", _SUPP.sub("*", " " + l)).strip()


def split_label(l: str) -> tuple[str, str]:
    """("label", " n1 n2 ...") - the label and its trailing numeric cells."""
    s = " " + l.strip()
    m = _TAIL.search(s)
    if not m:
        return l.strip(), ""
    return s[:m.start()].strip(), m.group(1)


def _key(s: str) -> str:
    return re.sub(r"\s+", " ", s.replace(" /", "/").replace("/ ", "/")).strip().lower()


def _is_label(l: str, hmap: dict) -> bool:
    return (bool(l) and not _ROW.search(l) and not _BARE.match(l) and not l.startswith("Table ")
            and l.lower() not in hmap and not re.match(r"^\[|^\(?\*|^Nota|^na:", l)
            and len(l) <= 40)


def join_fragments(lines: list[str], full: set) -> list[str]:
    """Rebuild a label printed over 2-4 lines around its (single) numbers line."""
    want = {_key(f) for f in full}
    out, i = [], 0
    while i < len(lines):
        for w in (4, 3, 2):
            grp = lines[i:i + w]
            if len(grp) < w:
                continue
            parts = [split_label(g) for g in grp]
            nums = [n for _, n in parts if n]
            text = " ".join(lab for lab, _ in parts if lab)
            if len(nums) <= 1 and _key(text) in want:
                out.append(re.sub(r"\s+", " ", text) + (nums[0] if nums else ""))
                i += w
                break
        else:
            out.append(lines[i])
            i += 1
    return out


def join_label_below(lines: list[str], hmap: dict) -> list[str]:
    """Label printed one line below its numbers: "n..." / "Masculino n..." /
    "Feminino" -> "Masculino n..." / "Feminino n..."."""
    out: list[str] = []
    carry = None
    for l in lines:
        if carry is None:
            if _BARE.match(l):
                carry = " " + l
            else:
                out.append(l)
            continue
        lab, nums = split_label(l)
        if lab and not nums and lab.lower() in hmap:      # a heading in between: carry stays
            out.append(l)
            continue
        if lab and not lab.startswith(("[", "(")) and not l.startswith("Table "):
            out.append(lab + carry)
            carry = nums or None
            continue
        out.append(carry.strip())
        carry = None
        out.append(l)
    if carry:
        out.append(carry.strip())
    return out


def join_bare_rows(lines: list[str], hmap: dict, regions: set) -> list[str]:
    """A numbers-only line takes the label line above it; the label line below
    is added too when above+below make a known region ("Bolama" / "/Bijagós")."""
    out: list[str] = []
    i = 0
    while i < len(lines):
        l = lines[i]
        if _BARE.match(l) and out and _is_label(out[-1], hmap):
            above = out.pop()
            below = lines[i + 1] if i + 1 < len(lines) else ""
            if below and _is_label(below, hmap):
                two = f"{above} {below}"
                if two in regions or above.endswith(("/", "-")) or below.startswith("/") or below[:1].islower():
                    out.append(f"{two} {l}")
                    i += 2
                    continue
            out.append(f"{above} {l}")
        else:
            out.append(l)
        i += 1
    return out


def split_glued_heading(lines: list[str], headings: dict) -> list[str]:
    """"<heading> <row label> <numbers>" -> "<heading>" / "<row label> <numbers>"."""
    keys = sorted((k for k in headings if len(k) >= 15), key=len, reverse=True)
    out: list[str] = []
    for l in lines:
        lab, nums = split_label(l)
        k = next((k for k in keys if nums and lab.lower().startswith(k + " ")), None)
        if k:
            out += [lab[:len(k)], lab[len(k):].strip() + nums]
        else:
            out.append(l)
    return out


def join_lone_count(lines: list[str]) -> list[str]:
    """A row whose last cell (the count) dropped to the next line gets it back."""
    out: list[str] = []
    for l in lines:
        if re.fullmatch(r"\d[\d,]*", l) and out:
            lab, nums = split_label(out[-1])
            if lab and nums and not out[-1].startswith("Table "):
                out[-1] = f"{out[-1]} {l}"
                continue
        out.append(l)
    return out


def join_headings(lines: list[str], headings: dict) -> list[str]:
    """A group heading printed over 2-4 short lines becomes one line."""
    out, i = [], 0
    while i < len(lines):
        for w in (4, 3, 2):
            grp = lines[i:i + w]
            if len(grp) == w and not any(_ROW.search(g) or _BARE.match(g) for g in grp):
                text = re.sub(r"(?<=[^\W\d_])(?:-\s+-|-\s+|\s+-)(?=[^\W\d_])", "-", re.sub(r"\s+", " ", " ".join(grp)))
                if text.lower() in headings:
                    out.append(text)
                    i += w
                    break
        else:
            out.append(lines[i])
            i += 1
    return out


def prepare(raw: list[list[str]], headings: dict, regions: set = frozenset(),
            typo: dict | None = None, full: set = frozenset(),
            label_below: set = frozenset()) -> list[list[str]]:
    hmap = {**_SHARED_HEADINGS, **MICS_HEADINGS, **headings}
    out: list[list[str]] = []
    for lines in raw:
        if sum(1 for l in lines if _LEADER.search(l)) >= 5:
            out.append([])                  # list of tables / contents
            continue
        new = []
        for l in lines:
            l = norm_title(l)
            if not l.startswith("Table "):
                l = norm_cells(l)
            for a, b in (typo or {}).items():
                l = re.sub(a, b, l)
            new.append(l)
        new = join_fragments(split_glued_heading(join_headings(join_lone_count(new), headings), headings), full)
        if any(l.startswith(f"Table {t}:") for t in label_below for l in new[:3]):
            new = join_label_below(new, hmap)
        new = join_bare_rows(new, hmap, regions)
        page: list[str] = []
        for l in new:                       # one table title per page for the shared reader
            if l.startswith("Table ") and any(x.startswith("Table ") for x in page):
                out.append(page)
                page = []
            page.append(l)
        out.append(page)
    return out
