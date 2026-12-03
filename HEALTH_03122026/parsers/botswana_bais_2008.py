"""Botswana AIDS Impact Survey III (BAIS III) 2008 Statistical Report -> tidy
HIV prevalence rows.

Official name: "Botswana AIDS Impact Survey III (BAIS III) Statistical Report"
(Central Statistics Office in collaboration with NACA, November 2009). The
survey was "conducted under the auspices of the Central Statistics Office's
Programme of Household Surveys" (preface); CSO is now Statistics Botswana.
Fieldwork 15 July - 22 October 2008 -> period 2008, survey_type "ais".

Tables 72-98: "Distribution of population aged 18 months and above by HIV
Test Result (Prevalence) by Sex and Age - <district>, 2008", one table per
district (72-97) and "ALL Districts" (98). Each row prints, for Male, Female
and Both Sexes: Negative, Positive, Total tested, Percent infected
(prevalence). The figures are WEIGHTED counts.

LAYOUT: every cell is its own text line, so a row is the run of number tokens
after an age label ("1.5-04", "5-9" ... "95-98", "Total"). Rows with an
empty sex block print fewer cells, so each row is decoded by trying every way
of dropping blocks / prevalence cells and keeping the parse that is
arithmetically consistent: negative + positive = total tested (+-3, the
counts are rounded) and the printed prevalence = positive / tested (+-0.6).
Rows with no consistent parse, or more than one, are not emitted (named in
SKIPPED and asserted). Malformed thousands in counts ("3,,254", "47,0145")
are read by dropping the commas; prevalence is never recomputed, the printed
figure is the value (Gaborone's female total prints "20.45866" and is kept as
printed). A prevalence over 0 tested persons is not a figure and is dropped.

Rows: breakdown `age` (age_group = the row band) for each district (geography
= the district: Botswana's districts and towns are its first-level units) and
for the nation; each district's Total row is breakdown `region`; the
national Total row is breakdown `total`. Male / female / both sexes are three
populations.

NOT IN THIS ROUND: no other in-scope topic (BAIS is an HIV survey; the
behavioural tables -- condom use, testing uptake -- are outside the topic list).
"""
from __future__ import annotations

import itertools
import re

from .dhs_report import to_frame

SURVEY = "Botswana BAIS 2008"
SURVEY_TYPE = "ais"
PERIOD = "2008"
REFERENCE_PERIOD = "2008"

_POP = {"male": "Men age 18 months and over tested for HIV",
        "female": "Women age 18 months and over tested for HIV",
        "total": "Women and men age 18 months and over tested for HIV"}
_AGE_ALL = "1.5+"

_TITLE = re.compile(r"Table\s+(\d+)\.\s+Distribution of population aged 18 months and above by HIV "
                    r"Test Result \(Prevalence\) by\s+Sex and\s+Age\s*[-–�]?\s*(.*?),?\s*2008", re.S)
_AGE = re.compile(r"^(?:1\.5-0?4|\d{1,2}-\d{1,2}|9-May|14-Oct|Total)$")
# Table 81 prints two age bands as spreadsheet dates ("9-May" = 5-9, "14-Oct" =
# 10-14): the label is kept as printed, age_group carries the band.
_DATE_BANDS = {"9-May": "5-9", "14-Oct": "10-14"}
_TOK = re.compile(r"^\d[\d,]*(?:\.\d+)?$")

# (table, row label) left out because no unique consistent decoding exists
SKIPPED = {
    ("72", "75-79"),        # 8 cells: one sex block missing, male or female cannot be told apart
    ("86", "80-84"),        # 11 cells: both-sexes block prints no Negative
    ("95", "45-49"),        # 11 cells: both-sexes block prints no Total tested
}


def _n(t: str) -> float:
    return float(t.replace(",", ""))


def _decode(toks: list[str]):
    """All consistent ways to read toks as 3 blocks [neg, pos, tot, (prev)]."""
    sols = []
    n = len(toks)
    # per block: 0 = absent, 3 = counts only, 4 = counts + prevalence
    for shape in itertools.product((0, 3, 4), repeat=3):
        if sum(shape) != n:
            continue
        i, blocks, ok = 0, [], True
        for k in shape:
            b = toks[i:i + k]
            i += k
            if k == 0:
                blocks.append(None)
                continue
            neg, pos, tot = (_n(x) for x in b[:3])
            if abs(neg + pos - tot) > 3:
                ok = False
                break
            prev = b[3] if k == 4 else None
            if prev is not None and tot > 0 and abs(_n(prev) - 100 * pos / tot) > 0.6:
                ok = False
                break
            if k == 3 and tot > 0:          # tested persons but no prevalence printed
                ok = False
                break
            blocks.append((neg, pos, tot, prev))
        if not ok:
            continue
        m, f, b = blocks
        z = (0, 0, 0, None)
        mm, ff, bb = m or z, f or z, b or z
        if b is not None and abs(mm[2] + ff[2] - bb[2]) > 3:
            continue
        sols.append(blocks)
    return sols


def _tables(doc):
    for pi in range(len(doc)):
        t = doc[pi].get_text()
        m = _TITLE.search(t)
        if not m or "Negative" not in t[m.end():]:      # the list of tables prints no column headings
            continue
        yield m.group(1), re.sub(r"\s+", " ", m.group(2)).strip(" -"), pi, t[m.end():]


def parse(local_path: str):
    import pymupdf
    pymupdf.TOOLS.mupdf_display_errors(False)
    doc = pymupdf.open(local_path)
    recs, seen, skipped = [], set(), set()
    for table, place, pi, text in _tables(doc):
        if table in seen:
            continue                                      # list of tables matched first? never twice
        seen.add(table)
        body = text[text.rfind("Prevalence"):]
        toks = body.split()[1:]
        rows, cur = [], None
        for t in toks:
            if _AGE.match(t):
                cur = [t, []]
                rows.append(cur)
            elif cur is not None and _TOK.match(t):
                cur[1].append(t)
        national = place.upper().startswith("ALL")
        for label, cells in rows:
            if not cells:
                continue                                  # age band printed with no figures
            sols = _decode(cells)
            if len(sols) != 1:
                skipped.add((table, label))
                continue
            for sex, blk in zip(("male", "female", "total"), sols[0]):
                if blk is None or blk[3] is None or blk[2] == 0:
                    continue
                if label == "Total":
                    slug, blabel, bval = ("total", "Total", "Total") if national else ("region", "District", place)
                    age = _AGE_ALL
                else:
                    slug, blabel, bval, age = "age", "Age Group", label, _DATE_BANDS.get(label, label.replace("1.5-04", "1.5-4"))
                recs.append({
                    "topic": "hiv_prevalence",
                    "population": _POP[sex],
                    "sex": sex,
                    "age_group": age,
                    "breakdown": slug,
                    "breakdown_label": blabel,
                    "breakdown_value": bval,
                    "geography": "Total country" if national else place,
                    "value": _n(blk[3]),
                    "unit": "percent",
                    "ci_low": None, "ci_high": None,
                    "base_n": blk[2],
                    "flag": "",
                    "table_ref": f"Table {table}",
                    "series_code": f"T{table}:{sex}",
                })
    if len(seen) != 27:
        raise ValueError(f"expected Tables 72-98, found {sorted(seen, key=int)}")
    if skipped != SKIPPED:
        raise ValueError(f"undecodable rows changed: {sorted(skipped)} (expected {sorted(SKIPPED)})")
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD, survey_type=SURVEY_TYPE)


PARSERS = {"botswana_bais_2008": parse}
SOURCE_FILE = ("Botswana", "botswana_bais_iii_2008_statistical_report.pdf")
CHECKS = {
    ("hiv_prevalence", _POP["male"]): 14.2,
    ("hiv_prevalence", _POP["female"]): 20.4,
    ("hiv_prevalence", _POP["total"]): 17.6,
}
