"""Sierra Leone MICS 2010 (MICS4) final report (Stats SL) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/
Sierra_Leone/sierra_leone_mics_2010_final_report.pdf -- UNICEF's MICS copy,
labelled as the fallback in the health round), read in place through
`discover: shared_copy`. Fieldwork 2010 -> period 2010.

The group headings are printed beside (or in the middle of) their groups and
some labels wrap ("Western" / "Rural"), so rows are rebuilt with the health
indicator's row matcher (indicators.health.parsers._mics_rows.rebuild_vocab,
with the health round's district / wealth vocabulary): every printed label must
be one of the declared labels, in contiguous groups; an undeclared label or a
group printed twice raises. Typography: values below 1 printed without the
leading zero are read as decimals; a standalone "." cell (no cases, e.g. the
"Missing" sex column) and "(*)" are read as suppressed. No figure is changed.

School system (report): primary ages 6-11 (6 grades), secondary 12-17.
Tables (MICS4 Education chapter), all background characteristics as printed (4
regions as `region`, 14 districts as `district`; school-year ages printed
"6.00", "7.00", ... kept as printed):
  ED.1   literacy of young women 15-24 (% literate)
  ED.4   primary (6-11) adjusted NAR by sex (the "Missing" sex column is not
         emitted)
  ED.5   secondary (12-17) adjusted NAR and % attending primary, by sex
  ED.6   survival rate to grade 6 of those who enter grade 1
  ED.7   primary school completion rate (MICS4 definition: pupils in the last
         grade, excluding repeaters, over children of completion age -- 116.6
         nationally) and transition rate to secondary
  ED.8   gender parity indices of the primary / secondary adjusted NARs

ROW REPAIRS (FIXES): "Mother not in household" is printed over three lines in
ED.4 and ED.8 and is rejoined. In ED.8 its primary-school cells print ".0 .0 ."
where ED.4 shows the same group suppressed ("*", fewer than 25 cases), so they
are read as suppressed; its secondary cells (42.9, 49.8, .86) agree with ED.5
and are kept.

NOT IN THIS ROUND: ED.2 school readiness and ED.3 primary school entry (no
schema topic); ED.1's "% not known".
"""
from __future__ import annotations

import re

import pandas as pd

from indicators.education.parsers._survey_edu import TableSpec, _records, ecol, to_education
from indicators.health.parsers import sierra_leone_mics_2010 as _h
from indicators.health.parsers._mics_rows import rebuild_vocab, table_parts
from indicators.health.parsers.mics_report import read_mics_pages

SURVEY = "Sierra Leone MICS 2010"
PERIOD = "2010"
REFERENCE_PERIOD = "2010"

_EDU = ["None", "Primary", "Secondary +", "Mother not in household", "Missing/DK"]
_PRI_AGES = ["6.00", "7.00", "8.00", "9.00", "10.00", "11.00"]
_SEC_AGES = ["12.00", "13.00", "14.00", "15.00", "16.00", "17.00"]


def _v(sex=False, age=None, edu="Mother's education"):
    v = {"Sex": ["Male", "Female", "Missing"]} if sex else {}
    v.update({"Region": ["East", "North", "South", "West"], "District": _h._DIST,
              "Area": ["Urban", "Rural"]})
    if age:
        v["Age at beginning of school year"] = age
    v[edu] = _EDU if edu == "Mother's education" else ["None", "Primary", "Secondary +"]
    v["Wealth index quintiles"] = _h._WQ
    return v


VOCAB = {
    "ED.1": {**_v(edu="Education"), "Age": ["15-19", "20-24"]},
    "ED.4": _v(age=_PRI_AGES),
    "ED.5": _v(age=_SEC_AGES),
    "ED.6": _v(sex=True),
    "ED.7": _v(sex=True),
    "ED.8": _v(),
}
# ED.1 prints Age after Education: keep the vocabulary in that order
VOCAB["ED.2"] = _v(sex=True)   # added 2026-12-12: same row set as ED.6
VOCAB["ED.3"] = _v(sex=True)
VOCAB["ED.1"] = {k: VOCAB["ED.1"][k] for k in
                 ("Region", "District", "Area", "Education", "Age", "Wealth index quintiles")}

HEADINGS = {**_h.HEADINGS, "age at beginning of school year": "age"}
FRAG = _h.FRAG | set("at beginning of school year".split())

_PRI = "Children of primary school age (6-11 years)"
_SEC = "Children of secondary school age (12-17 years)"
_SURV = "Children entering the first grade of primary school (survival to the last grade, grade 6)"
_COMP = "Children of primary school completion age (MICS4 definition)"
_TR = "Simple transition: children in the last grade of primary school the previous year"
_GPI = "Ratio of girls' to boys' adjusted net attendance ratio, {lvl} school age"


def _by_sex(width, fields, blocks=(("male", 0), ("female", 1), (None, 2))):
    cols = []
    for sex, b in blocks:
        for off, topic, level, cat in fields:
            cols.append(ecol(b * width + off, topic, level, cat, base=b * width + width - 1, sex=sex))
    return cols


SPECS = [
    TableSpec("ED.1", "Literacy among young women", 3, [ecol(0, "literacy_rate", base=2)],
              population="Women age 15-24", sex="female", age_group="15-24"),
    # male NAR, N | female NAR, N | missing NAR, N | total NAR, N
    TableSpec("ED.4", "Primary school attendance", 8,
              _by_sex(2, [(0, "adjusted_net_attendance_rate", "primary", "Total")],
                      (("male", 0), ("female", 1), (None, 3))),
              population=_PRI, age_group="6-11"),
    TableSpec("ED.5", "Secondary school attendance", 9,
              _by_sex(3, [(0, "adjusted_net_attendance_rate", "secondary", "Total"),
                          (1, "current_attendance", "all", "Primary school")]),
              population=_SEC, age_group="12-17"),
    TableSpec("ED.6", "Children reaching last grade of primary school", 6,
              [ecol(5, "survival_rate", "primary", population=_SURV)], population="(per column)"),
    TableSpec("ED.7", "Primary school completion and transition to secondary school", 4,
              [ecol(0, "completion_rate", "primary", base=1, population=_COMP),
               ecol(2, "transition_rate", "secondary", base=3, population=_TR)],
              population="(per column)"),
    TableSpec("ED.8", "Education gender parity", 6,
              [ecol(2, "gender_parity_index", "primary", population=_GPI.format(lvl="primary")),
               ecol(5, "gender_parity_index", "secondary", population=_GPI.format(lvl="secondary"))],
              population="(per column)"),
]

# Added 2026-12-12: school readiness (ED.2: % of children attending the first
# grade of primary school who attended pre-school the previous year) and
# primary school entry (ED.3: net intake rate to grade 1). Two columns each:
# the percentage and its N.
_READY = "Children attending the first grade of primary school"
_ENTRY = "Children of primary school entry age"
SPECS += [
    TableSpec("ED.2", "School readiness", 2,
              [ecol(0, "school_readiness", "primary", base=1)], population=_READY),
    TableSpec("ED.3", "Primary school entry", 2,
              [ecol(0, "net_intake_rate_first_grade", "primary", base=1)], population=_ENTRY),
]

FIXES = {
    "ED.4": {"Mother not * 1 * 1 * 0 * 2": "Mother not in household * 1 * 1 * 0 * 2",
             "in": None, "household": None},
    "ED.8": {"Mother not .0 .0 * 42.9 49.8 .86": "Mother not in household * * * 42.9 49.8 .86",
             "in household": None},
}

_COMMA = re.compile(r"(?<=\d),(?=\d{3}(?!\d))")
_SUPP = re.compile(r"(?<!\S)\(\*\)(?=\s|$)")
_DOT = re.compile(r"(?<!\S)\.(?!\S)")


def _prep(lines: list[str]) -> list[str]:
    return [_DOT.sub("*", _SUPP.sub("*", _COMMA.sub("", l))) for l in lines]


def parse(local_path: str) -> pd.DataFrame:
    raw = read_mics_pages(local_path, lang="en")
    recs: list[dict] = []
    for spec in SPECS:
        parts = [_prep(p) for p in table_parts(raw, spec.table)]
        if len(parts) != 1:
            raise ValueError(f"Table {spec.table}: expected one page, got {len(parts)}")
        page = rebuild_vocab(parts[0], spec.table, spec.title, spec.ncols, VOCAB[spec.table], FRAG,
                             fixes=FIXES.get(spec.table))
        recs.extend(_records([page], [spec], "mics", HEADINGS, None, None, None))
    return to_education(recs, SURVEY, PERIOD, REFERENCE_PERIOD, "mics")


PARSERS = {"sierra_leone_mics_2010_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Sierra_Leone/sierra_leone_mics_2010_final_report.pdf"
CHECKS = {
    ("literacy_rate", "all", "Women age 15-24", "female"): 48.3,
    ("adjusted_net_attendance_rate", "primary", _PRI): 74.3,
    ("adjusted_net_attendance_rate", "primary", _PRI, "female"): 75.6,
    ("adjusted_net_attendance_rate", "secondary", _SEC): 36.6,
    ("current_attendance", "all", _SEC, "total", "Primary school"): 36.7,
    ("survival_rate", "primary", _SURV): 92.5,
    ("completion_rate", "primary", _COMP): 116.6,
    ("transition_rate", "secondary", _TR): 25.0,
    ("gender_parity_index", "primary", _GPI.format(lvl="primary")): 1.04,
    ("gender_parity_index", "secondary", _GPI.format(lvl="secondary")): 0.83,
    ("school_readiness", "primary", _READY): 5.5,
    ("net_intake_rate_first_grade", "primary", _ENTRY): 45.3,
}
