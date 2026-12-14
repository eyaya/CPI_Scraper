"""KNBS Statistical Abstract 2013, Education chapter -> education rows.

Same PDF the GDP indicator retains (indicators/gdp/source_data/Kenya/
KNBS_Statistical_Abstract_2013.pdf), read in place. Same survey label as the
2018 abstract. The 2018 edition REVISES 2009-2012 (e.g. primary 2011:
9,857,900 here, 9,561,100 there), so this edition is read only for years the
2018 one does not print -- the latest published figure is kept per year:
  Table 147  primary and secondary enrolment, teacher trainees, TIVET students,
             2004-2008
  Table 150  secondary enrolment by sex (Form totals), 2009-2012 -- the
             2018 edition prints no sex split for these years, and these
             totals equal its 15.16 figures (checked against Table 147)
  Table 160 (a) / (b)  public / private university enrolment, 2007/08-2010/11
SELF-CONTRADICTIONS WITHHELD: primary 2007 and 2008 (Table 147: 8,229,266 /
8,563,777 vs Table 149 county totals 8,330,151 / 8,577,618).
"""
from __future__ import annotations

import re

import pdfplumber
import pandas as pd

from indicators.education.parsers import _eaf_edu as E
from indicators.education.parsers.kenya_abstract_2018_edu import POP, SURVEY, _LEVEL

_Y9 = list(range(2004, 2013))
_KEEP = range(2004, 2009)
_WITHHOLD = {("pri", 2007), ("pri", 2008)}


def parse(local_path: str) -> pd.DataFrame:
    with pdfplumber.open(local_path) as pdf:
        texts = [pdf.pages[i].extract_text() or "" for i in range(207, 222)]
    rows = []

    def add(key, sex, y, v, tab, ref=None):
        rows.append(E.rec(SURVEY, "enrolment", _LEVEL[key], POP[key], sex, y, ref or y, "count", v,
                          "persons", tab))

    t = E.table(texts, r"^Table 147 By Type of School and Colleges")
    sec = None
    for key, lab in (("pri", "Primary Schools"), ("sec", "Secondary Schools"),
                     ("ttc", r"Teacher Training\**"), ("tivet", r"TIVET institutions\**")):
        v = E.row(t, lab)
        if len(v) != 9:
            raise ValueError(f"147 {lab}: {v}")
        if key == "sec":
            sec = dict(zip(_Y9, v))
        for y, x in zip(_Y9, v):
            if y in _KEEP and (key, y) not in _WITHHOLD:
                add(key, "total", y, x, "Table 147")

    t = E.table(texts, r"^Table 150 Number")
    v = next(E.split(l)[1] for l in t if l.startswith("Total "))
    for j, y in enumerate(range(2009, 2013)):
        m, f, tt = v[3 * j:3 * j + 3]
        if m + f != tt or tt != sec[y]:
            raise ValueError(f"Table 150 {y}: {m}+{f} != {tt} or != Table 147 {sec[y]}")
        add("sec", "male", y, m, "Table 150")
        add("sec", "female", y, f, "Table 150")

    for key, title, lab in (("pub", r"^Table 160 \(a\)", r"Total[. ]*"), ("pvt", r"^Table 160 \(b\)", "TOTAL")):
        t = E.table(texts, title)
        hdr = next(l for l in t if re.search(r"\d{4}/\d{2}", l))
        ays = re.findall(r"(\d{4})/(\d{2})", hdr)
        line = next(l for l in t if re.match(lab, l) and re.search(r"\d", l))
        vals = E.split(re.sub(r"(?<=[a-zA-Z])[. ]+(?=\d)", " ", line.replace(".. ", "")))[1]
        if len(vals) != len(ays):
            raise ValueError(f"{title}: {vals}")
        for (y, yy), x in zip(ays, vals):
            if int(y) < 2011:
                add(key, "total", int(y), x, title[1:].replace("\\", ""), ref=f"{y}/{yy}")
    return pd.DataFrame(rows)


PARSERS = {"kenya_abstract_2013_edu": parse}
SOURCE_FILE = "indicators/gdp/source_data/Kenya/KNBS_Statistical_Abstract_2013.pdf"
CHECKS = {
    ("enrolment", "primary", POP["pri"], "total", "Total", "2004"): 7394763,
    ("enrolment", "secondary", POP["sec"], "total", "Total", "2008"): 1335907,
    ("enrolment", "secondary", POP["sec"], "male", "Total", "2012"): 1019031,
    ("enrolment", "tertiary", POP["pub"], "total", "Total", "2010"): 150926,
    ("enrolment", "tertiary", POP["pvt"], "total", "Total", "2007"): 21132,
}
