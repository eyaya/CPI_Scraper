"""Rwanda EICV3 2010/11 Main Indicators Report (NISR) -> education rows.

Same PDF the poverty indicator retains (indicators/poverty/source_data/Rwanda/
EICV3_Main_Report.pdf), read in place. Annex tables (estimate, confidence
interval, observations, for EICV2 and EICV3):
  2.1.2a / 2.1.2b  net / gross primary rate (ages 7-12)
  2.1.3a / 2.1.3b  net / gross secondary rate (ages 13-18)
  2.2.1a / 2.2.1b  literacy rate, ages 15-24 / 15+
by sex, urban/rural, province and consumption quintile. Only the EICV3
estimates are emitted (period 2010, round "Rwanda EICV3 2010/11"): the EICV2
columns of the annex DISAGREE with the same EICV2 figures in the report's text
tables (primary NAR 85.9 vs 86.6, GAR 108.0 vs 107.7), so EICV2 is withheld
as self-contradictory. Every emitted EICV3 national figure is checked against
the text tables 2.1.2 / 2.1.3 where they print it.
See _rw_eicv for naming and quintile rules.
"""
from __future__ import annotations

import re

import pdfplumber
import pandas as pd

from indicators.education.parsers import _eaf_edu as E
from indicators.education.parsers import _rw_eicv as W

SURVEY, PERIOD, REF = "Rwanda EICV3 2010/11", "2010", "2010/11"
_TABLES = (("nar_pri", r"^Table 2\.1\.2a\."), ("gar_pri", r"^Table 2\.1\.2b\."),
           ("nar_sec", r"^Table 2\.1\.3a\."), ("gar_sec", r"^Table 2\.1\.3b\."),
           ("lit_1524", r"^Table 2\.2\.1a\."), ("lit_15p", r"^Table 2\.2\.1b\."))
_TEXT = {"nar_pri": 91.7, "gar_pri": 148.4, "nar_sec": 20.9, "gar_sec": 40.9}
_HEADS = {"SEX", "URBAN/RURAL", "PROVINCE", "QUINTILE"}


def _block(texts, title):
    """Rows of one annex table: concatenated across a page break, stopping at
    the next 'Table' title."""
    joined = "\n".join(texts)
    lines = joined.splitlines()
    i = next(k for k, l in enumerate(lines) if re.match(title, l.strip()))
    out = []
    for l in lines[i + 1:]:
        if re.match(r"^\s*Table \d", l):
            break
        out.append(l.strip())
    return out


def parse(local_path: str) -> pd.DataFrame:
    with pdfplumber.open(local_path) as pdf:
        texts = [pdf.pages[i].extract_text() or "" for i in range(145, 152)]
    rows = []
    for key, title in _TABLES:
        head = None
        for l in _block(texts, title):
            if l in _HEADS:
                head = l
                continue
            lab, v = E.split(l)
            if len(v) != 8 or not lab:
                continue
            est = v[4]
            if lab == "RWANDA":
                if key in _TEXT and est != _TEXT[key]:
                    raise ValueError(f"{key}: annex {est} != text {_TEXT[key]}")
                rows.append(W.rec(SURVEY, PERIOD, REF, key, est, title[1:16].replace("\\", "")))
            elif head == "SEX":
                rows.append(W.rec(SURVEY, PERIOD, REF, key, est, title[1:16].replace("\\", ""),
                                  sex=lab.lower()))
            elif head == "URBAN/RURAL":
                rows.append(W.rec(SURVEY, PERIOD, REF, key, est, title[1:16].replace("\\", ""), "residence", lab))
            elif head == "PROVINCE":
                rows.append(W.rec(SURVEY, PERIOD, REF, key, est, title[1:16].replace("\\", ""), "region", lab))
            elif head == "QUINTILE":
                rows.append(W.rec(SURVEY, PERIOD, REF, key, est, title[1:16].replace("\\", ""),
                                  "consumption_quintile", lab))
    df = pd.DataFrame(rows)
    if df["population"].nunique() != 6:
        raise ValueError("EICV3: not all six annex tables read")
    return df


PARSERS = {"rwanda_eicv3_edu": parse}
SOURCE_FILE = "indicators/poverty/source_data/Rwanda/EICV3_Main_Report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", W.POP["nar_pri"]): 91.7,
    ("gross_attendance_ratio", "secondary", W.POP["gar_sec"]): 40.9,
    ("literacy_rate", "all", W.POP["lit_1524"]): 83.7,
    ("literacy_rate", "all", W.POP["lit_15p"], "female"): 64.7,
}
