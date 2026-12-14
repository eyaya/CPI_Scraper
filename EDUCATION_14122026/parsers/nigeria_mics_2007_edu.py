"""Nigeria MICS 2007 (MICS3) final report (NBS) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Nigeria/
nigeria_mics_2007_final_report.pdf -- UNICEF's MICS copy, labelled as the
fallback in the health round), read in place through `discover: shared_copy`.
Fieldwork 2007 -> period 2007.

MICS3 prints each group heading beside its first row, sometimes broken over
two or three lines ("State Abia ...", "Age at" / "beginning of 13 ..." /
"school year 14 ...", "Wealth index Poorest ..." / "quintiles Second ..."), so
rows are rebuilt with the health indicator's row matcher (indicators.health.
parsers._mics_rows.rebuild_vocab, as the health round does): every printed row
label must be one of the labels declared below for its table, in contiguous
groups; an undeclared label or a group printed twice raises. Values below 1
printed without the leading zero are read as decimals; "(*)" (fewer than 25
unweighted cases) is suppressed. No figure is changed.

School system (report): primary ages 6-11, secondary 12-17.
Tables (MICS3 Education chapter), all background characteristics as printed
(36 states + Abuja FCT as `region`, six geopolitical zones as `zone`):
  ED.3   primary NAR by sex -- printed as "NAR" but defined as children of
         primary school age attending primary OR SECONDARY school (the later
         "adjusted" NAR); filed as net_attendance_ratio with that definition in
         the population
  ED.4   secondary NAR by sex (children of secondary age attending secondary or
         higher)
  ED.4w  % of secondary-school-age children attending primary school, by sex
  ED.5   survival to grade 6 (the last grade of government primary schools)
  ED.5a  survival to grade 5 (the last grade of private primary schools)
  ED.6   net primary school completion rate and transition rate to secondary
  ED.7   gender parity indices of the primary / secondary NARs
  ED.8   literacy of women 15-24 ("Adult literacy" in this report)

ROWS NOT EMITTED: the "Missing/DK" rows of ED.4, ED.4w, ED.6 and ED.7 print "."
in place of cells ("Missing/DK (*) 2 . 0 (*) 2"), so they never form a full
row and are not read (ED.7's is also misprinted across two lines).

NOT IN THIS ROUND: ED.1 early childhood education and ED.2 primary entry (no
schema topic for these definitions).
"""
from __future__ import annotations

import re

import pandas as pd

from indicators.education.parsers._survey_edu import TableSpec, _records, ecol, to_education
from indicators.health.parsers import nigeria_mics_2007 as _h
from indicators.health.parsers._mics_rows import rebuild_vocab, table_parts
from indicators.health.parsers.mics_report import read_mics_pages

SURVEY = "Nigeria MICS 2007"
PERIOD = "2007"
REFERENCE_PERIOD = "2007"

_EDU = ["None", "Primary", "Secondary +", "Non-standard curriculum", "Missing/DK"]
_AREA = {"Area: Sector": ["Rural", "Urban"]}
_STATE = {"State": _h._STATES}
_ZONE = {"Geopolitical zones": _h._ZONES}
_WQ = {"Wealth index quintiles": _h._WQ}
_SEX = {"Sex": ["Male", "Female"]}


def _v(*parts, age=None, edu="Mother's education"):
    v = {}
    for p in parts:
        v.update(p)
    if age:
        v["Age at beginning of school year"] = age
    v[edu] = _EDU
    v.update(_WQ)
    return v


_PRI_AGES = ["6", "7", "8", "9", "10", "11"]
_SEC_AGES = ["12", "13", "14", "15", "16", "17"]
VOCAB = {
    "ED.3": _v(_STATE, _AREA, _ZONE, age=_PRI_AGES),
    "ED.4": _v(_STATE, _AREA, _ZONE, age=_SEC_AGES),
    "ED.4w": _v(_STATE, _AREA, _ZONE, age=_SEC_AGES),
    "ED.5": _v(_SEX, _STATE, _AREA, _ZONE),
    "ED.5a": _v(_SEX, _STATE, _AREA, _ZONE),
    "ED.6": _v(_SEX, _STATE, _AREA, _ZONE),
    "ED.7": _v(_STATE, _ZONE, _AREA),
    "ED.8": {**_STATE, **_AREA, **_ZONE, "Education": _EDU, "Age": ["15-19", "20-24"], **_WQ},
}

HEADINGS = {**_h.HEADINGS, "age at beginning of school year": "age"}
FRAG = _h.FRAG | set("at beginning of school year Wealth index quintiles".split())

_PRI = "Children of primary school age (6-11 years), attending primary or secondary school"
_SEC = "Children of secondary school age (12-17 years), attending secondary school or higher"
_SECP = "Children of secondary school age (12-17 years)"
_S6 = "Children entering the first grade of primary school (survival to grade 6, last grade of government schools)"
_S5 = "Children entering the first grade of primary school (survival to grade 5, last grade of private schools)"
_COMP = "Children of primary school completion age (net primary completion rate, MICS3 definition)"
_TR = "Simple transition: children in the last grade of primary school the previous year"
_GPI = "Ratio of girls' to boys' net attendance ratio, {lvl} school age"
_SEXES = (("male", 0), ("female", 1), (None, 2))


def _by_sex(width, topic, level, cat="Total"):
    return [ecol(b * width, topic, level, cat, base=b * width + width - 1, sex=sex)
            for sex, b in _SEXES]


SPECS = [
    TableSpec("ED.3", "Primary school net attendance ratio", 6,
              _by_sex(2, "net_attendance_ratio", "primary"), population=_PRI, age_group="6-11"),
    TableSpec("ED.4", "Secondary school net attendance ratio", 6,
              _by_sex(2, "net_attendance_ratio", "secondary"), population=_SEC, age_group="12-17"),
    TableSpec("ED.4w", "Secondary school age children attending primary school", 6,
              _by_sex(2, "current_attendance", "all", "Primary school"), population=_SECP,
              age_group="12-17"),
    TableSpec("ED.5", "Children reaching grade 6", 6,
              [ecol(5, "survival_rate", "primary", population=_S6)], population="(per column)"),
    TableSpec("ED.5a", "Children reaching grade 5", 5,
              [ecol(4, "survival_rate", "primary", population=_S5)], population="(per column)"),
    TableSpec("ED.6", "Primary school completion and transition to secondary education", 4,
              [ecol(0, "completion_rate", "primary", base=1, population=_COMP),
               ecol(2, "transition_rate", "secondary", base=3, population=_TR)],
              population="(per column)"),
    TableSpec("ED.7", "Education gender parity", 6,
              [ecol(2, "gender_parity_index", "primary", population=_GPI.format(lvl="primary")),
               ecol(5, "gender_parity_index", "secondary", population=_GPI.format(lvl="secondary"))],
              population="(per column)"),
    TableSpec("ED.8", "Adult literacy", 3, [ecol(0, "literacy_rate", base=2)],
              population="Women age 15-24", sex="female", age_group="15-24"),
]

_COMMA = re.compile(r"(?<=\d),(?=\d{3}(?!\d))")
_SUPP = re.compile(r"(?<!\S)\(\*\)(?=\s|$)")


def _prep(lines: list[str]) -> list[str]:
    return [_SUPP.sub("*", _COMMA.sub("", l)) for l in lines]


_GRADE_TITLE = re.compile(r"^(Table ED\.5a?: Children reaching grade \d)$")


def parse(local_path: str) -> pd.DataFrame:
    # table_parts takes a title line ending in a number for a list-of-tables
    # entry (page number); ED.5/ED.5a titles end in the grade ("... grade 6"),
    # so a marker is appended to those two title lines (title text only).
    raw = [[_GRADE_TITLE.sub(r"\1 (survival)", l) for l in p]
           for p in read_mics_pages(local_path, lang="en")]
    recs: list[dict] = []
    for spec in SPECS:
        parts = [_prep(p) for p in table_parts(raw, spec.table)]
        if len(parts) != 1:
            raise ValueError(f"Table {spec.table}: expected one page, got {len(parts)}")
        page = rebuild_vocab(parts[0], spec.table, spec.title, spec.ncols, VOCAB[spec.table], FRAG)
        recs.extend(_records([page], [spec], "mics", HEADINGS, None, None, None))
    return to_education(recs, SURVEY, PERIOD, REFERENCE_PERIOD, "mics")


PARSERS = {"nigeria_mics_2007_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Nigeria/nigeria_mics_2007_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 64.4,
    ("net_attendance_ratio", "primary", _PRI, "male"): 66.2,
    ("net_attendance_ratio", "secondary", _SEC): 50.7,
    ("current_attendance", "all", _SECP, "total", "Primary school"): 14.1,
    ("survival_rate", "primary", _S6): 94.0,
    ("survival_rate", "primary", _S5): 95.7,
    ("completion_rate", "primary", _COMP): 36.0,
    ("transition_rate", "secondary", _TR): 92.8,
    ("gender_parity_index", "primary", _GPI.format(lvl="primary")): 0.94,
    ("gender_parity_index", "secondary", _GPI.format(lvl="secondary")): 0.98,
    ("literacy_rate", "all", "Women age 15-24", "female"): 56.3,
}
