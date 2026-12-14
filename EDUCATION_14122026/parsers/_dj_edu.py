"""Djibouti INSTAD (ex-DISED) Annuaire Statistique, chapter 2.5 Education
(helper, not a round).

The NSO publishes the yearbook; its education tables cite the Ministry of
Education's own yearbook (MENFOP / DP): data_owner nso, survey_type admin,
one survey label for every edition. Each edition prints ~5 school years; a
module keeps only the years no LATER edition prints (latest published figure
per year). School year "2018-2019" -> period 2018.

Numbers are printed with SPACE thousands separators ("56 427"), so a row is
split into exactly the expected number of values: each value is a 1-3 digit
group followed by 3-digit groups. If several groupings fit, the one whose
values are all within x3 of their median is kept; if that is not unique the
row fails (never guessed).
"""
from __future__ import annotations

import re
from functools import lru_cache

import pdfplumber

from indicators.education.parsers import _eaf_edu as E

SURVEY = "Djibouti Education Statistics (INSTAD Annuaire Statistique)"
POP = {
    "pri_all": "Pupils enrolled in primary education (public and private)",
    "pri_pub": "Pupils enrolled in public primary education",
    "pri_pvt": "Pupils enrolled in private primary education",
    "moy_all": "Pupils enrolled in middle education (enseignement moyen, public and private)",
    "moy_pub": "Pupils enrolled in public middle education (enseignement moyen)",
    "moy_pvt": "Pupils enrolled in private middle education (enseignement moyen)",
    "moysec_pvt": "Pupils enrolled in private middle and secondary education",
    "sec_all": "Students enrolled in general secondary education (public and private)",
    "sec_pub": "Students enrolled in public general secondary education",
    "tech_pub": "Students enrolled in public technical and vocational secondary education",
    "tfp_all": "Students enrolled in technical education and vocational training (public and private)",
    "tfp_pub": "Students enrolled in public technical education and vocational training",
}
LEVEL = {"pri": "primary", "moy": "lower_secondary", "sec": "upper_secondary", "moysec": "secondary",
         "tech": "tvet", "tfp": "tvet"}


def level(key):
    return LEVEL[key.split("_")[0]]


def split_k(text, k):
    toks = text.split()

    @lru_cache(None)
    def go(i, left):
        if i == len(toks):
            return [[]] if left == 0 else []
        if left == 0 or not re.fullmatch(r"\d{1,6}", toks[i]):
            return []
        out = []
        j = i + 1
        while True:
            for rest in go(j, left - 1):
                out.append([int("".join(toks[i:j]))] + rest)
            if j < len(toks) and re.fullmatch(r"\d{3}", toks[j]) and len(toks[i]) <= 3:
                j += 1
            else:
                break
        return out

    sols = go(0, k)
    if len(sols) > 1:
        # several groupings fit: keep the one whose values are all of one
        # magnitude (within x3 of their median) -- a time series of counts
        def tight(v):
            med = sorted(v)[len(v) // 2]
            return med > 0 and all(med / 3 <= x <= med * 3 for x in v)
        sols = [s for s in sols if tight(s)]
    if len(sols) != 1:
        raise ValueError(f"cannot split {text!r} into {k} values uniquely ({len(sols)} ways)")
    return sols[0]


def texts(path, first, last):
    with pdfplumber.open(path) as pdf:
        return [pdf.pages[i].extract_text() or "" for i in range(first, min(last, len(pdf.pages)))]


def years_of(line):
    return [int(a) for a, _ in re.findall(r"(20\d\d)-(20\d\d)", line)]


def values(lines, label_re, k, start=0):
    pat = re.compile(label_re)
    for i in range(start, len(lines)):
        m = pat.match(lines[i])
        if m:
            return split_k(lines[i][m.end():].strip(), k), i
    raise ValueError(f"row {label_re!r} not found")


def rec(key, year, value, table):
    return E.rec(SURVEY, "enrolment", level(key), POP[key], "total", year, f"{year}-{year + 1}",
                 "count", value, "persons", table)


# --- examination results (table 2.5.6 "Résultats des examens en <year>") -----
# Each exam block: the exam name, a header "Genre|Série Inscrit Présent Admis
# % Admis", then Filles / Garçons / Total rows (or one row per BEP / BAC PRO
# series). "% Admis" is admitted per candidates PRESENT; it is the published
# pass rate and is emitted as printed. The space-separated counts are split by
# the one reading whose admitted / present agrees with the printed % (within
# 1.5 points) -- a consistency check on the printed figures, nothing derived.
# The exam's level is not stated in the yearbook for "OTI": level "other".
EXAM_LEVEL = {"OTI": "other", "BEF": "lower_secondary", "BEF Arabe": "lower_secondary",
              "BAC Série Générale": "upper_secondary", "BAC SG": "upper_secondary",
              "BAC ARABE (Série L et S)": "upper_secondary", "BAC ARABE": "upper_secondary",
              "BEP Industriel/Tertiaire": "tvet", "BAC PRO Industriel/Tertiaire": "tvet",
              "BEP-BAC PRO": "tvet"}
_SEXROW = {"Filles": "female", "Garçons": "male", "Total": "total"}


def _exam_split(rest):
    toks = rest.replace("%", "").split()
    pct = float(toks[-1].replace(",", "."))
    body = toks[:-1]
    inscrit = None
    if body and body[0] == "-":
        body = body[1:]
        k = 2
    else:
        k = 3
    text = " ".join(body)
    toks2 = text.split()

    @lru_cache(None)
    def go(i, left):
        if i == len(toks2):
            return [[]] if left == 0 else []
        if left == 0:
            return []
        out, j = [], i + 1
        while True:
            for r in go(j, left - 1):
                out.append([int("".join(toks2[i:j]))] + r)
            if j < len(toks2) and re.fullmatch(r"\d{3}", toks2[j]) and len(toks2[i]) <= 3:
                j += 1
            else:
                break
        return out

    sols = [s for s in go(0, k) if s[-2] > 0 and abs(s[-1] / s[-2] * 100 - pct) <= 1.5]
    if len(sols) != 1:
        raise ValueError(f"exam row {rest!r}: {len(sols)} consistent readings")
    vals = sols[0]
    return (vals if k == 3 else [inscrit] + vals), pct


def exam_rows(texts, table_ref, skip=()):
    """(year, [(exam, sex, year, pct)], withheld) from 'Résultats des examens
    en YYYY'. An exam block with ANY row whose printed % disagrees with its own
    counts (no consistent reading) is withheld whole and named in `withheld`."""
    joined = "\n".join(texts)
    # the title can also appear in a list of tables; take the occurrence that
    # is followed by the table's own header ("Inscrit")
    m = next((x for x in re.finditer(r"2\.5\.6\s*[-:]?\s*:?\s*Résultats des examens en (\d{4})", joined)
              if "Inscrit" in joined[x.end():x.end() + 300]), None)
    if not m:
        raise ValueError("table 2.5.6 not found")
    year = int(m.group(1))
    body = joined[m.end():].split("Source")[0]
    blocks, order, exam = {}, [], None
    bad = set()

    def take(name, sex, rest):
        try:
            _, pct = _exam_split(rest)
        except ValueError:
            bad.add(name)
            return
        if name not in blocks:
            blocks[name] = []
            order.append(name)
        blocks[name].append((name, sex, year, pct))

    for l in [x.strip() for x in body.splitlines() if x.strip()]:
        if l in EXAM_LEVEL:
            exam = l
            continue
        if l.startswith(("Genre", "Série", "Unité")):
            continue
        first = l.split()[0]
        if first in _SEXROW and exam:
            if l.split()[1:5] == ["-"] * 4:
                continue                                # nothing printed
            take(exam, _SEXROW[first], l[len(first):].strip())
            continue
        name = next((e for e in EXAM_LEVEL if l.startswith(e + " ")), None)
        if name and EXAM_LEVEL[name] == "tvet":
            take(name, "total", l[len(name):].strip())
    out = [r for n in order if n not in bad and n not in skip for r in blocks[n]]
    withheld = sorted(bad | (set(skip) & set(order)))
    return year, out, withheld


def exam_rec(exam, sex, year, pct, table_ref):
    return E.rec(SURVEY, "exam_pass_rate", EXAM_LEVEL[exam], f"Candidates sitting the {exam}", sex,
                 year, str(year), "rate", pct, "percent", table_ref, category=exam)
