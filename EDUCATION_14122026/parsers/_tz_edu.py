"""Tanzania NBS Statistical Abstract education tables (helper, not a round).

NBS publishes the Statistical Abstract; its education tables cite the Ministry
of Education (mainland: PO-RALG / MoEST "BEST"; Zanzibar: MoEVT). NSO-published:
data_owner nso, survey_type admin, one survey label for every edition so the
years join. Each edition re-prints ~10 years; a module keeps only the years no
LATER edition prints (latest published figure per year), so editions never
overlap in the output.

Geography: the abstract prints Tanzania Mainland and Zanzibar separately and
no United Republic total, so both are region rows ("Tanzania Mainland",
"Zanzibar").

Layouts read:
  * year_blocks: "Year Form I ... Form VI Total" with Male/Boys, Female/Girls,
    Total blocks of "YYYY n n n n n n N" rows (mainland secondary, public +
    private, and private only);
  * sex_by_year: "Form/Class" rows with Male Female Total triples per year and
    a Total row (Zanzibar secondary / primary).
Checks: forms sum to the printed Total on every year row; male + female =
total. A year that fails either, or is printed as all zeros, is withheld.
"""
from __future__ import annotations

import io
import re
import zipfile

import pdfplumber

from indicators.education.parsers import _eaf_edu as E

SURVEY = "Tanzania Education Statistics (NBS Statistical Abstract)"
MAINLAND, ZANZIBAR = "Tanzania Mainland", "Zanzibar"
POP = {
    "sec": "Students enrolled in public and private secondary schools (Forms I-VI)",
    "sec_pvt": "Students enrolled in private secondary schools (Forms I-VI)",
    "sec_o": "Students enrolled in public and private secondary schools (Forms I-IV)",
    "pri": "Pupils enrolled in public and private primary schools (Standards I-VII)",
}
_SEXHEAD = {"male": "male", "boys": "male", "female": "female", "girls": "female", "total": "total"}


def open_pdf(path):
    if path.lower().endswith(".zip"):
        zf = zipfile.ZipFile(path)
        name = next(n for n in zf.namelist() if n.lower().endswith(".pdf"))
        return pdfplumber.open(io.BytesIO(zf.read(name)))
    return pdfplumber.open(path)


def page_texts(path, first=0, last=None):
    with open_pdf(path) as pdf:
        n = len(pdf.pages)
        return [pdf.pages[i].extract_text() or "" for i in range(first, min(last or n, n))]


def year_blocks(lines):
    """{sex: {year: [6 forms..., total]}} from a Male/Female/Total year-block table."""
    out, sex = {}, None
    for l in lines:
        head = l.strip().rstrip(":").lower()
        if head in _SEXHEAD:
            sex = _SEXHEAD[head]
            out.setdefault(sex, {})
            continue
        m = re.match(r"^(\d{4})\s+(.*)$", l)
        if sex and m:
            _, v = E.split(m.group(2))
            if len(v) == 7:
                out[sex][int(m.group(1))] = v
    return out


def valid_years(blocks):
    """Years where every sex row's forms sum to its total, M + F = T, not all zero."""
    good = []
    for y in blocks.get("total", {}):
        rows = [blocks.get(s, {}).get(y) for s in ("male", "female", "total")]
        if any(r is None for r in rows):
            continue
        if any(sum(r[:6]) != r[6] for r in rows):
            continue
        if rows[0][6] + rows[1][6] != rows[2][6] or rows[2][6] == 0:
            continue
        good.append(y)
    return sorted(good)


def sex_by_year(lines, years):
    """{year: (m, f, t)} from the Total row of a Form/Class x (M F T per year) table."""
    tot = next((E.split(l)[1] for l in lines if l.startswith("Total ")), None)
    out = {}
    if tot is None:
        return out
    for j, y in enumerate(years):
        if len(tot) >= 3 * j + 3:
            m, f, t = tot[3 * j:3 * j + 3]
            if m + f == t:
                out[y] = (m, f, t)
    return out


def rec(key, level, sex, geo, year, value, table):
    return E.rec(SURVEY, "enrolment", level, POP[key], sex, year, year, "count", value,
                 "persons", table, geo=geo)
