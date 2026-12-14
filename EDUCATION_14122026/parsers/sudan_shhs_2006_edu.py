"""Sudan Household Health Survey (SHHS) 2006, national report -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Sudan/
sudan_shhs_2006_final_report.pdf -- UNICEF's childinfo.org copy via Wayback,
labelled as the fallback: no CBS copy survives), read in place through
`discover: shared_copy`. Fieldwork 2006 -> period 2006.

PRE-SECESSION SCOPE: SHHS 2006 covered Sudan before South Sudan's secession --
all 25 states, including the ten southern states (Jonglei, Upper Nile, Unity,
Warap, NBG, WBG, Lakes, W./C./E. Equatoria). Its national figure is for the old
country and is NOT comparable with Sudan MICS 2014 as it stands.

The report is typeset outside the MICS template. As in the health round
(indicators.health.parsers.sudan_shhs_2006._pages, re-implemented here for this
module's table ids), the national row "SUDAN" -- printed between the states and
the next group -- is moved to the top of the body as "Total". Tables end at the
page number or the running text below them (the health round's END_PATTERNS).

Tables (chapter 8), all background characteristics as printed:
  8.2  primary NAR by sex -- children of primary school age attending primary
       or secondary school (the later "adjusted" definition), filed as
       net_attendance_ratio with that definition in the population; ages 7-14
       as tabulated
  8.3  gender parity index of the primary NAR
  8.4  secondary NAR by sex (children of secondary age attending secondary or
       higher), ages 15-17 as tabulated
  8.5  % of secondary-school-age children attending primary school, by sex
  8.6  survival to grade 5 of those who enter grade 1
  8.7  net primary school completion rate (children of completion age, 13,
       attending the last grade)
  8.8  transition rate to secondary education

STATE ROWS WITHHELD in 8.5 and 8.7: the state block is printed one row out of
step -- each state's label sits on the NEXT state's figures (8.5's "Northern"
row carries the counts 8.4 gives for River Nile), the first state's figures
are printed on the "State" heading line, and "E. Equatoria" repeats them -- so
no state figure can be attributed. Their national, age, education and wealth
rows are read.

NOT IN THIS ROUND: 8.1 net intake rate (no schema topic); 9.4 attendance of
orphans (no schema topic); no literacy table in this report's education
chapter.
"""
from __future__ import annotations

import re

import pandas as pd

from indicators.education.parsers._survey_edu import TableSpec, _records, ecol, to_education
from indicators.health.parsers import mics_report as _mr
from indicators.health.parsers import sudan_shhs_2006 as _h

SURVEY = "Sudan SHHS 2006"
PERIOD = "2006"
REFERENCE_PERIOD = "2006"

HEADINGS = {**_h.HEADINGS, "wealth index quintiles": "wealth_quintile", "age": "age",
            "sex": "sex"}

_PRI = ("Children of primary school age (7-14 years as tabulated), attending primary or "
        "secondary school")
_SEC = "Children of secondary school age (15-17 years as tabulated), attending secondary school or higher"
_SECP = "Children of secondary school age (15-17 years as tabulated)"
_GPI = "Ratio of girls' to boys' net attendance ratio, primary school age"
_S5 = "Children entering the first grade of primary school (survival to grade 5)"
_COMP = "Children of primary school completion age (13), net primary completion rate"
_TR = "Simple transition: children in the last grade of primary school the previous year"
_SEXES = (("male", 0), ("female", 1), (None, 2))


def _by_sex(topic, level, cat="Total"):
    return [ecol(b * 2, topic, level, cat, base=b * 2 + 1, sex=sex) for sex, b in _SEXES]


SPECS = [
    TableSpec("8.2", "Net attendance rate of primary school-age children", 6,
              _by_sex("net_attendance_ratio", "primary"), population=_PRI, age_group="7-14"),
    # girls NAR, boys NAR, GPI
    TableSpec("8.3", "Gender parity in primary education", 3,
              [ecol(2, "gender_parity_index", "primary", population=_GPI)], population="(per column)"),
    TableSpec("8.4", "Secondary school net attendance rate", 6,
              _by_sex("net_attendance_ratio", "secondary"), population=_SEC, age_group="15-17"),
    TableSpec("8.5", "Secondary school age children attending primary school", 6,
              _by_sex("current_attendance", "all", "Primary school"), population=_SECP,
              age_group="15-17"),
    # promotion 1->2 .. 4->5 (4 columns), % reaching grade 5
    TableSpec("8.6", "Children reaching grade 5", 5,
              [ecol(4, "survival_rate", "primary", population=_S5)], population="(per column)"),
    TableSpec("8.7", "Net primary school completion rate", 2,
              [ecol(0, "completion_rate", "primary", base=1, population=_COMP)],
              population="(per column)"),
    TableSpec("8.8", "Transition rate to secondary education", 2,
              [ecol(0, "transition_rate", "secondary", base=1, population=_TR)],
              population="(per column)"),
]

_SHIFTED = {"8.5", "8.7"}      # state block one row out of step: withheld
_TITLE = re.compile(r"^Table\s+(\d+\.\d+)\s*:")
_NATIONAL = re.compile(r"^SUDAN(?= [\d(.*-])")
_HMAP = {**_mr.HEADINGS, **_mr.MICS_HEADINGS, **HEADINGS}


def _pages(path: str) -> list[list[str]]:
    ids = {s.table for s in SPECS}
    out = []
    for lines in _mr.read_mics_pages(path):
        lines = [l.replace("’", "'").replace("‘", "'") for l in lines]
        tid = next((m.group(1) for m in (_TITLE.match(l) for l in lines) if m), None)
        if tid in ids:
            nat = [i for i, l in enumerate(lines) if _NATIONAL.match(l)]
            if len(nat) != 1:
                raise ValueError(f"Table {tid}: {len(nat)} national rows on its page")
            n = nat[0]
            if tid in _SHIFTED:
                st = next(i for i, l in enumerate(lines) if re.match(r"^State\b", l))
                if not st < n:
                    raise ValueError(f"Table {tid}: state block not above the national row")
                lines = lines[:st] + lines[n:]          # drop "State ..." .. last state
                n = st
            row = _NATIONAL.sub("Total", lines.pop(n))
            start = next(i for i, l in enumerate(lines) if _TITLE.match(l))
            head = next((i for i in range(start + 1, len(lines))
                         if _mr._norm_heading(lines[i]) in _HMAP), None)
            if head is None or head > n:
                raise ValueError(f"Table {tid}: no group heading above the national row")
            lines.insert(head, row)
        out.append(lines)
    return out


def parse(local_path: str) -> pd.DataFrame:
    pages = _pages(local_path)
    recs = _records(pages, SPECS, "mics", HEADINGS, _h.WRAPPED, None, _h.END_PATTERNS)
    return to_education(recs, SURVEY, PERIOD, REFERENCE_PERIOD, "mics")


PARSERS = {"sudan_shhs_2006_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Sudan/sudan_shhs_2006_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 53.7,
    ("net_attendance_ratio", "primary", _PRI, "male"): 55.7,
    ("gender_parity_index", "primary", _GPI): 0.93,
    ("net_attendance_ratio", "secondary", _SEC): 18.9,
    ("current_attendance", "all", _SECP, "total", "Primary school"): 35.5,
    ("survival_rate", "primary", _S5): 90.3,
    ("completion_rate", "primary", _COMP): 19.4,
    ("transition_rate", "secondary", _TR): 64.5,
}
