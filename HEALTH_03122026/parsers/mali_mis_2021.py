"""Mali MIS 2021 final report (INSTAT, with PNLP and ICF) -> tidy health rows.

Official name: "Enquête sur les Indicateurs du Paludisme au Mali 2021" (EIP
Mali 2021), implemented by the Institut National de la Statistique (INSTAT)
in close collaboration with the Programme National de Lutte contre le
Paludisme (PNLP); ICF (The DHS Program) technical assistance. Source:
INSTAT's own file (instat-mali.org/laravel-filemanager/files/shares/eq/
rap-eipm21_eq.pdf; see sources/mali_mis_2021.yaml). French. Fieldwork
1 September - 12 November 2021 -> period 2021, reference_period "2021";
survey_type "mis".

Geography: 9 region rows (Kayes, Koulikoro, Sikasso, Ségou, Mopti,
Tombouctou, Gao, Kidal, Bamako) -> breakdown `region`. Residence is printed
Ensemble urbain / Bamako / Autres villes / Rural.

In-scope topics: ITN household ownership (Table 3.1, "MII" column);
children under five who slept under an ITN (3.6); ANC from a trained
provider (3.9, most recent live birth in the 2 years; "prestataire formé"
includes the matrone, as the report defines it); ANC 4+ and 8+ visits
(3.10).

NOT IN THIS ROUND: anaemia (Table 4.5 prints haemoglobin < 8.0 g/dl only,
not any anaemia); everything outside the MIS questionnaire (contraception,
delivery care, immunisation, nutrition, mortality, HIV). In Table 3.10 the
"Total" of the month-of-first-visit distribution is misprinted (e.g.
"146.3"); it is not read.
"""
from __future__ import annotations

import collections
import dataclasses
import re

from .dhs_report import HEADINGS as _BASE_HEADINGS
from .dhs_report import (_FR_DECIMAL, Col, TableSpec, _group_lines, _norm_heading, _table_pages,
                         parse_table, read_pdf_lines, to_frame)

SURVEY = "Mali MIS 2021"
REFERENCE_PERIOD = "2021"
PERIOD = "2021"

HEADINGS = {
    "quintiles de bien-être économique": "wealth_quintile",
    "âge à la naissance": "mother_age",
    "âge en mois": "age",
    "sexe": "sex",
    "état matrimonial": "marital_status",
}
WRAPPED = {"actuellement en"}

_HH = "Households"
_ITN_CH = "Children under age 5 who stayed in the household the night before the survey"
_W2 = "Women age 15-49 with a live birth in the 2 years preceding the survey (most recent birth)"
_F = dict(sex="female", age_group="15-49")

SPECS = [
    # % any net, % ITN, avg any, avg ITN, N hh, per 2 persons: any, ITN, N hh
    TableSpec("3.1", "Possession de moustiquaires par les ménages", 8,
              [Col(1, "itn_household_ownership", 4)], population=_HH,
              header_end=r"^Caractéristique quelconque"),
    # % any net, % ITN, N children | in hh with ITN: % ITN, N
    TableSpec("3.6", "Utilisation des moustiquaires par les enfants", 5,
              [Col(1, "itn_use_children", 2)], population=_ITN_CH, age_group="0-59 months"),
    # Doctor, nurse/midwife, matrone, trained TBA, CHW, TBA, other, no ANC, Total, % trained, N
    TableSpec("3.9", "Soins prénatals", 11, [Col(9, "anc_skilled_provider", 10)], population=_W2,
              **_F),
    # None, 1, 2, 3, 4-7, 8+, DK, Total, 4+, | month: no ANC, <4, 4-6, 7+, Total, N, median, N
    TableSpec("3.10", "Nombre de visites", 17,
              [Col(8, "anc_4plus_visits", 14), Col(5, "anc_8plus_visits", 14)], population=_W2,
              **_F),
]
_NO_TOTAL: set = set()
_DROP: dict = {}


# ------------------------------------------------------------ page reading
def _n_rows(lines: list[str]) -> int:
    """Lines that look like table rows (a label and at least four numbers)."""
    return sum(bool(re.search(r"\D (?:\(?-?\d[\d.]*\)? ){3}\(?-?\d[\d.]*\)?$", s)) for s in lines)


def _rotated_pages(path: str, pages: list[list[str]]) -> None:
    """Re-read landscape pages: /Rotate pages (word boxes turned by the page's
    rotation matrix; MuPDF's own order reads them column by column here), and
    pages whose text runs bottom-to-top / top-to-bottom on an unrotated page
    (only words on the dominant rotated lines are kept, so horizontal running
    titles and page footers do not interleave with the rows)."""
    import pymupdf
    with pymupdf.open(path) as doc:
        for i, p in enumerate(doc):
            if p.rotation:
                # /Rotate pages: word boxes turned into the page's display orientation
                m = p.rotation_matrix
                ws = []
                for w in p.get_text("words"):
                    r = pymupdf.Rect(w[:4]) * m
                    ws.append((r.x0, r.y0, r.x1, r.y1, w[4]))
                turned = [_FR_DECIMAL.sub(r"\1.\2", s) for s in _group_lines(ws, merge_thousands=True)]
                # MuPDF's own order is right for some reports and column by column for
                # others: keep the reading in which a table title is a line of its own,
                # else the one with more table rows
                titled = [any(re.match(r"^Tableau \d+\.\d", s) for s in pg)
                          for pg in (pages[i], turned)]
                if titled == [False, True] or (titled[0] == titled[1]
                                               and _n_rows(turned) > _n_rows(pages[i])):
                    pages[i] = turned
                continue
            tp = p.get_textpage()
            dirs = {}
            for b in p.get_text("dict", textpage=tp)["blocks"]:
                for li, ln in enumerate(b.get("lines", [])):
                    dirs[(b["number"], li)] = tuple(round(v) for v in ln["dir"])
            words = p.get_text("words", textpage=tp)
            n = collections.Counter(dirs.get((w[5], w[6])) for w in words)
            d = n.most_common(1)[0][0] if n else None
            if d not in ((0, -1), (0, 1)):
                continue
            h, wd = p.rect.height, p.rect.width
            if d == (0, -1):
                ws = [(h - w[3], w[0], h - w[1], w[2], w[4]) for w in words
                      if dirs.get((w[5], w[6])) == d]
            else:
                ws = [(w[1], wd - w[2], w[3], wd - w[0], w[4]) for w in words
                      if dirs.get((w[5], w[6])) == d]
            pages[i] = [_FR_DECIMAL.sub(r"\1.\2", s) for s in _group_lines(ws, merge_thousands=True)]


def _column_pages(path: str, pages: list[list[str]], titles) -> None:
    """Half-width tables printed beside a column of running text: re-read the
    page keeping only the words right of the table title's left edge."""
    import pymupdf
    with pymupdf.open(path) as doc:
        for title in titles:
            hit = None
            for i, pg in enumerate(pages):
                if sum(". . . ." in s or "...." in s for s in pg) < 3 and any(title in s for s in pg):
                    hit = i
            if hit is None:
                raise ValueError(f"{title!r} not found")
            p = doc[hit]
            words = p.get_text("words")
            toks = title.split()
            x0 = next(w[0] for k, w in enumerate(words)
                      if w[4] == toks[0] and k + 1 < len(words) and words[k + 1][4] == toks[1])
            ws = [w[:5] for w in words if w[0] >= x0 - 2]
            pages[hit] = [_FR_DECIMAL.sub(r"\1.\2", s) for s in _group_lines(ws, merge_thousands=True)]


_RULE = re.compile(r"^[_\s—–-]{5,}$")
_TOK = r"(?:\(?-?\d[\d.,]*\)?|NA|na|\*|-)"
_ENDS_NUM = re.compile(rf"(?:^|\s){_TOK} {_TOK}$")   # a data row ends in two numbers


def _clean(lines: list[str]) -> list[str]:
    """Drop rule lines ("_____") and lone footnote markers; a rule right after
    a data row is the table's closing rule, and running text right after a
    data row ends the table: both become a Note line."""
    out: list[str] = []
    for s in lines:
        if _RULE.match(s):
            if out and _ENDS_NUM.search(out[-1]):
                out.append("Note : (fin du tableau)")
            continue
        if re.fullmatch(r"\d{1,2}|[a-z]", s.strip()):
            continue
        m = re.fullmatch(r"(\D+?)((?: (?:[\d.]+|-))+)", s)
        if m and " -" in m.group(2) and re.search(r"\d", m.group(2)):
            # "-" = not applicable / not computed, among a row's figures
            s = m.group(1) + re.sub(r" -(?= |$)", " na", m.group(2))
        if (s.startswith("Graphique ") or re.match(r"^[A-Za-z]{2,6} ?= [A-Z]", s)
                or re.match(r"^(\( ?\)|\*) ?=? ?[A-Z]", s)):   # "( ) Basé sur ..." legends
            out.append("Note : (fin du tableau)")   # a chart title or an abbreviation legend
        if out and _ENDS_NUM.search(out[-1]) and len(s) > 75 and not _ENDS_NUM.search(s):
            out.append("Note : (fin du tableau)")
        out.append(s)
    return out


def _suite(pages: list[list[str]]) -> None:
    """A continuation page that repeats the table title verbatim (no "suite")
    would be taken for the table itself: mark it as a continuation."""
    for i in range(1, len(pages)):
        prev = {s for s in pages[i - 1] if re.match(r"^Tableau \d+\.\d+(\.\d+)? \S", s)}
        for k, s in enumerate(pages[i]):
            if s in prev:
                tid = s.split()[1]
                pages[i][k] = f"Tableau {tid} (suite)"


def _rec(topic, population, value, table, code, breakdown="total", label="Total", bval="Total",
         sex="total", age_group="Total", unit="percent", base=None, flag="", lo=None, hi=None):
    return {"topic": topic, "population": population, "sex": sex, "age_group": age_group,
            "breakdown": breakdown, "breakdown_label": label, "breakdown_value": bval,
            "geography": bval if breakdown == "region" else "Total country", "value": value,
            "unit": unit, "ci_low": lo, "ci_high": hi, "base_n": base, "flag": flag,
            "table_ref": f"Table {table}", "series_code": code}


def _parse_specs(pages, specs, no_total=(), drop=None) -> list[dict]:
    """parse_table per spec, with a guard (every population a table emits must
    reach its Total row, unless the table prints none) and per-table row
    filters `drop` = {table: predicate(record) -> True to drop}."""
    recs = []
    for spec in specs:
        got = parse_table(pages, spec, HEADINGS, WRAPPED)
        if spec.table not in no_total:
            pops = {r["population"] for r in got}
            done = {r["population"] for r in got if r["breakdown"] == "total"}
            if pops - done:
                raise ValueError(f"Table {spec.table}: no Total row for {sorted(pops - done)}")
        if drop and spec.table in drop:
            got = [r for r in got if not drop[spec.table](r)]
        recs.extend(got)
    return recs


def _ebf_rows(recs, table, total_label, ages):
    """Breastfeeding-by-age table: keep the 0-5 month age rows; the "<6 mois"
    (or equivalent) row is the national figure."""
    out = []
    for r in recs:
        if r["table_ref"] != f"Table {table}":
            out.append(r)
        elif r["breakdown_value"] == total_label:
            r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total",
                     geography="Total country", age_group="0-5 months")
            out.append(r)
        elif r["breakdown_value"] in ages:
            out.append(r)
    return out


def _join_headings(lines: list[str]) -> list[str]:
    """A heading wrapped over lines whose leading part is itself a known
    heading ("Âge de la mère à la naissance" / "de l'enfant") would be taken
    as the short heading, leaving the rest as an unread line: join the parts
    (no numbers in any) when the joined text is a known heading too."""
    hmap = {**_BASE_HEADINGS, **HEADINGS}
    out: list[str] = []
    i = 0
    while i < len(lines):
        for n in (3, 2):
            part = lines[i:i + n]
            if (len(part) == n
                    and any(_norm_heading(" ".join(part[:k])) in hmap for k in range(1, n))
                    and not any(re.search(r"\s\d", p) for p in part)
                    and _norm_heading(" ".join(part)) in hmap):
                out.append(" ".join(part))
                i += n
                break
        else:
            out.append(lines[i])
            i += 1
    return out


def _fix_split_rows(lines: list[str]) -> list[str]:
    """A Total row whose label and last column(s) sit a little off its other
    figures comes out as two lines ("Ensemble 3689" / "21.4 49.8 10.0 81.2"):
    join them back in column order."""
    out: list[str] = []
    i = 0
    while i < len(lines):
        s = lines[i]
        m = re.fullmatch(r"(Ensemble) ((?:[\d.]+ )*\d+)", s)
        if m and i + 1 < len(lines) and re.fullmatch(r"[\d.]+(?: [\d.]+)+", lines[i + 1]):
            out.append(f"{m.group(1)} {lines[i + 1]} {m.group(2)}")
            i += 2
            continue
        out.append(s)
        i += 1
    return out


def _interview_heading(lines: list[str]) -> list[str]:
    """"Enfants des mères enquêtées <figures>" is a row printed without a
    heading of its own (it would fall under the previous group, e.g. the
    mother's age): give it the mother's-interview-status heading."""
    out: list[str] = []
    for k, s in enumerate(lines):
        nxt = lines[k + 1] if k + 1 < len(lines) else ""
        if (re.match(r"^Enfants? d(?:es|e) mères? enquêtées? [\d(]", s)
                or (re.fullmatch(r"Enfants? d(?:es|e) mères?", s) and re.match(r"^enquêtées? [\d(]", nxt))):
            out.append("Statut d'interview de la mère")
        out.append(s)
    return out


def read_pages(local_path: str) -> list[list[str]]:
    pages = read_pdf_lines(local_path, lang="fr")
    _rotated_pages(local_path, pages)
    pages = [_join_headings(_clean(p)) for p in pages]
    _suite(pages)
    return pages


def parse(local_path: str):
    pages = read_pages(local_path)
    recs = _parse_specs(pages, SPECS, _NO_TOTAL, _DROP)
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD, survey_type="mis")


PARSERS = {"mali_mis_2021": parse}
SOURCE_FILE = ("Mali", "mali_mis_2021_final_report.pdf")
CHECKS = {
    ("itn_household_ownership", _HH): 90.9,
    ("itn_use_children", _ITN_CH): 73.4,
    ("anc_skilled_provider", _W2): 84.2,
    ("anc_4plus_visits", _W2): 44.7,
    ("anc_8plus_visits", _W2): 2.1,
}
