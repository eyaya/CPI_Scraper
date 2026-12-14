"""South Sudan MICS7 2025 Key Findings Report (NBS South Sudan, April 2026)
-> education rows (round "South Sudan MICS 2025", period 2025, survey_type
mics). The survey was carried out by the National Bureau of Statistics; the
report is NBS's own file.

Read: the SDG / MICS indicator summary table, LEARN AND ACQUIRE SKILLS block
(pages 13-14), National / Urban / Rural, one decimal:
  LN.1    early childhood education attendance, age 36-59 months
  LN.2    participation in organised learning one year before primary entry
  LN.SS5-SS9  national education system (8-grade primary 6-13, 4-grade
          secondary 14-17): adjusted net attendance, out-of-school rate, gross
          intake ratio to the last grade, completion rate, effective
          transition to secondary
  LN.5-LN.8   the same indicators under the ISCED-based classification
          (primary / lower secondary / upper secondary)
The two classifications give different values for "primary" (ANAR 42.1 vs
37.7) and are kept apart in `population`.
  LN.3    school readiness (grade-1 pupils who attended ECE the previous year)
  LN.4    net intake rate in primary education (added 2026-12-12)
NOT READ: parental
involvement and books (not education-system indicators), the snapshot pages
(charts with integer-rounded copies of the same indicators).
Values are matched by position: each indicator block holds exactly
3 x (number of sub-indicators) one-decimal values; SDG codes ("4.2.2") are
excluded by pattern.
"""
from __future__ import annotations

import re

import fitz
import pandas as pd

from indicators.education.parsers import _eaf_edu as E

SURVEY, PERIOD = "South Sudan MICS 2025", "2025"
_NAT = "national system"
_ISC = "ISCED classification"
POP = {
    "ece": "Children age 36-59 months",
    "olp": "Children one year younger than the official primary entry age (adjusted)",
    "rdy": "Children attending the first grade of primary school",
    "nir": "Children of primary school entry age",
    "pri_n": f"Children of primary school age (6-13, {_NAT})",
    "sec_n": f"Children of secondary school age (14-17, {_NAT})",
    "lastpri_n": f"Children of the intended age for the last grade of primary ({_NAT})",
    "lastsec_n": f"Children of the intended age for the last grade of secondary ({_NAT})",
    "cmp_pri_n": f"Children 3-5 years above the intended age for the last grade of primary ({_NAT})",
    "cmp_sec_n": f"Children 3-5 years above the intended age for the last grade of secondary ({_NAT})",
    "tr_n": f"Children in the last grade of primary in the previous school year ({_NAT})",
    "pri_i": f"Children of primary school age ({_ISC})",
    "lsec_i": f"Children of lower secondary school age ({_ISC})",
    "usec_i": f"Children of upper secondary school age ({_ISC})",
    "lastpri_i": f"Children of the intended age for the last grade of primary ({_ISC})",
    "lastlsec_i": f"Children of the intended age for the last grade of lower secondary ({_ISC})",
    "cmp_pri_i": f"Children 3-5 years above the intended age for the last grade of primary ({_ISC})",
    "cmp_lsec_i": f"Children 3-5 years above the intended age for the last grade of lower secondary ({_ISC})",
    "cmp_usec_i": f"Children 3-5 years above the intended age for the last grade of upper secondary ({_ISC})",
}
# code -> [(topic, level, pop key), ...] in sub-indicator order a, b, c
SPEC = {
    "LN.1": [("early_learning_participation", "pre_primary", "ece")],
    "LN.2": [("early_learning_participation", "pre_primary", "olp")],
    "LN.3": [("school_readiness", "primary", "rdy")],
    "LN.4": [("net_intake_rate_first_grade", "primary", "nir")],
    "LN.SS5": [("adjusted_net_attendance_rate", "primary", "pri_n"),
               ("adjusted_net_attendance_rate", "secondary", "sec_n")],
    "LN.SS6": [("out_of_school_rate", "primary", "pri_n"), ("out_of_school_rate", "secondary", "sec_n")],
    "LN.SS7": [("gross_intake_ratio_last_grade", "primary", "lastpri_n"),
               ("gross_intake_ratio_last_grade", "secondary", "lastsec_n")],
    "LN.SS8": [("completion_rate", "primary", "cmp_pri_n"), ("completion_rate", "secondary", "cmp_sec_n")],
    "LN.SS9": [("transition_rate", "primary", "tr_n")],
    "LN.5": [("adjusted_net_attendance_rate", "primary", "pri_i"),
             ("adjusted_net_attendance_rate", "lower_secondary", "lsec_i"),
             ("adjusted_net_attendance_rate", "upper_secondary", "usec_i")],
    "LN.6": [("out_of_school_rate", "primary", "pri_i"), ("out_of_school_rate", "lower_secondary", "lsec_i"),
             ("out_of_school_rate", "upper_secondary", "usec_i")],
    "LN.7": [("gross_intake_ratio_last_grade", "primary", "lastpri_i"),
             ("gross_intake_ratio_last_grade", "lower_secondary", "lastlsec_i")],
    "LN.8": [("completion_rate", "primary", "cmp_pri_i"), ("completion_rate", "lower_secondary", "cmp_lsec_i"),
             ("completion_rate", "upper_secondary", "cmp_usec_i")],
}
_VAL = re.compile(r"(?<![\d.])\d{1,3}\.\d(?![\d.])")
_CODE = re.compile(r"^(LN\.(?:SS)?\d+)[a-c]?\s*$")


def parse(local_path: str) -> pd.DataFrame:
    fitz.TOOLS.mupdf_display_errors(False)
    doc = fitz.open(local_path)
    text = ""
    for p in doc:
        t = p.get_text()
        if "LEARN AND ACQUIRE SKILLS" in t and "MICS INDICATOR" in t:
            text += "\n" + t
    if not text:
        raise ValueError("MICS7 summary table not found")
    lines = text.splitlines()
    blocks, cur = {}, None
    for l in lines:
        m = _CODE.match(l.strip())
        if m:
            cur = m.group(1)
            blocks.setdefault(cur, [])
            continue
        if l.strip().startswith(("Indicators according", "MICS INDICATOR")) or re.match(r"^\d+ The national", l.strip()):
            cur = None
            continue
        if cur:
            blocks[cur].append(l)
    rows = []
    for code, subs in SPEC.items():
        vals = [float(v) for v in _VAL.findall("\n".join(blocks.get(code, [])))]
        n = len(subs)
        if len(vals) != 3 * n:
            raise ValueError(f"{code}: expected {3 * n} values, got {vals}")
        for a, cut in enumerate(("total", "urban", "rural")):
            for s, (topic, level, key) in enumerate(subs):
                v = vals[a * n + s]
                kw = {} if cut == "total" else dict(breakdown="residence", blabel="Area",
                                                     char=cut.title(), locality=cut)
                rows.append(E.rec(SURVEY, topic, level, POP[key], "total", PERIOD, PERIOD, "rate", v,
                                  "percent", f"Key Findings Report, {code}", survey_type="mics",
                                  frequency="ad_hoc", **kw))
    return pd.DataFrame(rows)


PARSERS = {"south_sudan_mics_2025_edu": parse}
SOURCE_FILE = "indicators/education/source_data/South_Sudan/south_sudan_mics7_2025_key_findings.pdf"
CHECKS = {
    ("adjusted_net_attendance_rate", "primary", POP["pri_n"]): 42.1,
    ("adjusted_net_attendance_rate", "primary", POP["pri_i"]): 37.7,
    ("out_of_school_rate", "secondary", POP["sec_n"]): 43.0,
    ("completion_rate", "primary", POP["cmp_pri_n"]): 15.3,
    ("early_learning_participation", "pre_primary", POP["ece"]): 12.0,
    ("transition_rate", "primary", POP["tr_n"]): 61.7,
    ("school_readiness", "primary", POP["rdy"]): 49.0,
    ("net_intake_rate_first_grade", "primary", POP["nir"]): 18.9,
}
