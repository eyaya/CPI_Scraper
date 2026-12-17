"""Shared helpers for civil registration tables (counts) printed in NSO yearbooks.

`lines(path, page)` gives each printed line as a label and its figures. Figures printed with a
space for thousands are rejoined by the distance between the digits, not by guessing: the gap
inside a number is a thin space, the gap between columns is not. Every table read through here
is then checked against its own totals (male + female = total, regions = national) by `add_up`;
a table that does not add up as printed must be named by the parser, and the rows are flagged.
"""
from __future__ import annotations

import re
from collections import namedtuple

import pandas as pd

BIRTHS, DEATHS = "registered_births", "registered_deaths"
INFANT, CAUSE, STILL = "registered_infant_deaths", "deaths_by_cause", "registered_still_births"
BIRTH_COV, DEATH_COV = "birth_registration_completeness", "death_registration_completeness"
MARRIAGES, DIVORCES = "registered_marriages", "registered_divorces"
RATES = {"crude_birth_rate", "crude_death_rate", "marriage_rate", "divorce_rate"}
NOT_ADDING = "parts do not add up to the total as printed"

Line = namedtuple("Line", "label cells text")
_FIG = re.compile(r"^\(?\d+(?:[,.]\d+)*\)?[*+¹²³]*$")
_GAP = re.compile(r"^(?:-+|–|…|\.\.+|N/A|NA|ND)[*]*$")
_FIG_OK = re.compile(r"\d+(?:\.\d+)?$")


def lines(path: str, page: int, gap: float = 0.42, ytol: float = 3.0, vertical: bool = False) -> list[Line]:
    """The lines of a 1-based page. gap: largest space inside a number, as a share of the text height."""
    import pymupdf
    from indicators.health.parsers.mics_report import page_words_upright
    pymupdf.TOOLS.mupdf_display_errors(False)
    with pymupdf.open(path) as doc:
        hor, ver = page_words_upright(doc[page - 1], None)
    words = ver if vertical else hor
    rows: list[list] = []
    last = None
    for w in sorted(words, key=lambda w: ((w[1] + w[3]) / 2, w[0])):
        y = (w[1] + w[3]) / 2
        if last is None or y - last > ytol:
            rows.append([])
            last = y
        rows[-1].append(w)
    return [line([w[:5] for w in sorted(r, key=lambda w: w[0])], gap) for r in rows]


def line(words, gap=0.42) -> Line:
    toks: list[list] = []
    for x0, y0, x1, y1, t in words:
        t = re.sub(r"[\u2009\u202f\u0bd7\xa0]", "", t).strip()
        if not t:
            continue
        if (toks and re.fullmatch(r"\d{3}[*]*", t) and re.fullmatch(r"\d{1,3}(?:\d{3})*", toks[-1][1])
                and toks[-1][2] and x0 - toks[-1][0] < gap * (y1 - y0)):
            toks[-1][0], toks[-1][1] = x1, toks[-1][1] + t
            continue
        toks.append([x1, t, bool(re.fullmatch(r"\d{1,3}", t))])
    ts = [t for _, t, _ in toks]
    k = len(ts)
    while k and (_FIG.match(ts[k - 1]) or _GAP.match(ts[k - 1])):
        k -= 1
    return Line(re.sub(r"[ .…]{2,}$|\.+$", "", " ".join(ts[:k])).strip(), [number(t) for t in ts[k:]], " ".join(ts))


def number(t):
    """int/float of a printed figure (comma or dot thousands, dot decimals), None for a gap."""
    if t is None or _GAP.match(t):
        return None
    t = re.sub(r"[()*+¹²³]", "", t)
    if re.fullmatch(r"\d{1,3}(?:[,.]\d{3})+", t):
        return int(re.sub(r"[,.]", "", t))
    t = t.replace(",", ".")
    if not _FIG_OK.match(t):            # "74,204.0": a comma thousand and a decimal point
        t = re.sub(r"\.(?=\d{3}(?:\.|$))", "", t)
    if not _FIG_OK.match(t):
        return None
    return float(t) if "." in t else int(t)


def between(ls, start, stop=None):
    """Lines after the first that matches `start`, up to one that matches `stop`."""
    i = next((k for k, l in enumerate(ls) if re.search(start, l.text)), None)
    if i is None:
        raise ValueError(f"heading not found: {start}")
    out = []
    for l in ls[i + 1:]:
        if stop and re.search(stop, l.text):
            return out
        out.append(l)
    if stop:
        raise ValueError(f"end of table not found: {stop}")
    return out


class Table:
    """Collects the rows of one published table with its fixed attributes."""

    def __init__(self, survey, table_ref, time_basis, data_owner="civil_registration_authority",
                 survey_type="civil_registration", **base):
        self.base = dict(survey=survey, survey_type=survey_type, data_owner=data_owner, category="Total",
                         population="", sex="total", age_group="Total", breakdown="total", breakdown_label="Total",
                         characteristic="Total", geography="Total country", locality="all", time_basis=time_basis,
                         frequency="annual", measure="count", unit="events", base_n="", flag="", table_ref=table_ref,
                         series_code="")
        self.base.update(base)
        self.rows = []

    def add(self, topic, period, value, **kw):
        if value is None:
            return
        pop = {BIRTHS: "Live births", DEATHS: "Deaths", INFANT: "Deaths under one year of age", CAUSE: "Deaths", STILL: "Still births",
               BIRTH_COV: "Estimated births in the year", DEATH_COV: "Estimated deaths in the year",
               MARRIAGES: "Marriages", DIVORCES: "Divorces", **{r: "Mid-year population" for r in RATES}}.get(topic) or kw.get("population") or self.base["population"]
        if topic in RATES:
            kw = {"measure": "rate", "unit": "per_1000_population", **kw}
        r = {**self.base, "topic": topic, "period": str(period), "reference_period": str(period), "value": value, **kw}
        r["population"] = r["population"] or pop
        self.rows.append(r)

    def place(self, name, label="Region"):
        """Attributes of a sub-national unit."""
        return dict(breakdown="region", breakdown_label=label, characteristic=name, geography=name)

    def area(self, name):
        """Attributes of the total of a table that covers only part of the country."""
        return dict(geography=name)

    def frame(self):
        return pd.DataFrame(self.rows)


def add_up(what, parts, total, known=()):
    """"" when the parts sum to the total, the flag when the mismatch is a known misprint, else raise."""
    if total is None or any(p is None for p in parts) or sum(parts) == total:
        return ""
    if what in known:
        return NOT_ADDING
    raise ValueError(f"{what}: parts {parts} sum to {sum(parts)}, printed total {total}")
