"""Gambia MICS 2010 final report (GBoS) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Gambia/
gambia_mics_2010_final_report.pdf, GBoS's own file), read in place through
`discover: shared_copy`. Pages are read with the health module's own page
normaliser (gambia_mics_2010._pages: shared MICS reader + wrapped-label joins)
and handed to the shared MICS engine (MICS4: Total row printed LAST).
Fieldwork 2010 -> period 2010. The 8 Local Government Areas are `region`.

Tables (MICS4), every background characteristic as printed:
  CD.1     attendance to organised early childhood education, 36-59 months
  ED.1     literacy of young women 15-24 (women only in this round; the "% not
           known" column is not emitted)
  ED.4     primary (7-12) adjusted NAR by sex
  ED.5     secondary (13-18) adjusted NAR and % attending primary, by sex
  ED.6     survival to the last grade of primary (% of grade-1 entrants reaching
           grade 6; the grade-to-grade columns are not emitted)
  ED.7     the MICS4 "primary school completion rate" -- entrants to the last
           grade over the primary-graduation-age population, i.e. a gross intake
           ratio to the last grade, filed as such -- and the transition rate
  ED.8     gender parity indices of the adjusted NARs (the girls / boys ANAR
           columns restate ED.4 / ED.5 and are not emitted)

Typography (no figure changed): a lone "." cell is not applicable.
WITHHELD: ED.7's "Mother not in household" row prints "." for the completion
cell and 239.8 as a transition rate (a rate of entrants who were in the last
grade the previous year cannot exceed 100) -- misprinted, not emitted.

NOT IN THIS ROUND: CD.2-CD.5 (support for learning, learning materials,
inadequate care, ECDI: not schema topics); ED.2 readiness, ED.3 entry; ED.9
orphan attendance.
"""
from __future__ import annotations

from indicators.health.parsers.gambia_mics_2010 import HEADINGS as _H_HEADINGS, _pages

from ._survey_edu import TableSpec, _apply_subs, _records, _relabel, ecol, to_education

SURVEY = "Gambia MICS 2010"
PERIOD = "2010"
REFERENCE_PERIOD = "2010"

HEADINGS = {**_H_HEADINGS,
            "age of child": "age",
            "ethnicity of household head": "ethnicity"}
WRAPPED: set = set()

_ECE36 = "Children age 36-59 months"
_PRI = "Children of primary school age at the beginning of the school year (7-12 years)"
_SEC = "Children of secondary school age at the beginning of the school year (13-18 years)"
_GPI = "Ratio of girls' to boys' adjusted net attendance ratio, {lvl} school age"
_GRADE1 = "Children entering the first grade of primary school"
_GRAD = "Children of primary school completion age"
_TRANS = "Children who were in the last grade of primary school the previous year"

SPECS = [
    TableSpec("CD.1", "Early childhood education", 2,
              [ecol(0, "early_learning_participation", "pre_primary", base=1)],
              population=_ECE36, age_group="36-59 months"),
    TableSpec("ED.1", "Literacy among young women", 3,
              [ecol(0, "literacy_rate", base=2)],
              population="Women age 15-24", sex="female", age_group="15-24"),
    TableSpec("ED.4", "Primary school attendance", 6,
              [ecol(0, "adjusted_net_attendance_rate", "primary", base=1, sex="male"),
               ecol(2, "adjusted_net_attendance_rate", "primary", base=3, sex="female"),
               ecol(4, "adjusted_net_attendance_rate", "primary", base=5)],
              population=_PRI, age_group="7-12"),
    TableSpec("ED.5", "Secondary school attendance", 9,
              [ecol(0, "adjusted_net_attendance_rate", "secondary", base=2, sex="male"),
               ecol(1, "current_attendance", "all", "Primary school", base=2, sex="male"),
               ecol(3, "adjusted_net_attendance_rate", "secondary", base=5, sex="female"),
               ecol(4, "current_attendance", "all", "Primary school", base=5, sex="female"),
               ecol(6, "adjusted_net_attendance_rate", "secondary", base=8),
               ecol(7, "current_attendance", "all", "Primary school", base=8)],
              population=_SEC, age_group="13-18"),
    TableSpec("ED.6", "Children reaching last grade of primary school", 6,
              [ecol(5, "survival_rate", "primary")], population=_GRADE1),
    TableSpec("ED.7", "Primary school completion and transition to secondary school", 4,
              [ecol(0, "gross_intake_ratio_last_grade", "primary", base=1, population=_GRAD),
               ecol(2, "transition_rate", "secondary", base=3, population=_TRANS)],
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

SUBS = [(r"(?<=\s)\.(?=\s|$)", "na")]
_WITHHELD = {("Table ED.7", "Mother not in household")}


def parse(local_path: str):
    pages = _apply_subs(_pages(local_path), SUBS)
    recs = _relabel(_records(pages, SPECS, "mics", HEADINGS, WRAPPED, None, None), None)
    recs = [r for r in recs if (r["table_ref"], r["breakdown_value"]) not in _WITHHELD]
    return to_education(recs, SURVEY, PERIOD, REFERENCE_PERIOD, "mics")


PARSERS = {"gambia_mics_2010_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Gambia/gambia_mics_2010_final_report.pdf"
CHECKS = {
    ("early_learning_participation", "pre_primary", _ECE36): 18.1,
    ("literacy_rate", "all", "Women age 15-24", "female"): 48.2,
    ("adjusted_net_attendance_rate", "primary", _PRI): 62.6,
    ("adjusted_net_attendance_rate", "primary", _PRI, "female"): 64.1,
    ("adjusted_net_attendance_rate", "secondary", _SEC): 34.2,
    ("current_attendance", "all", _SEC, "total", "Primary school"): 19.3,
    ("survival_rate", "primary", _GRADE1): 95.3,
    ("gross_intake_ratio_last_grade", "primary", _GRAD): 74.5,
    ("transition_rate", "secondary", _TRANS): 56.8,
    ("gender_parity_index", "primary", _GPI.format(lvl="primary")): 1.05,
    ("gender_parity_index", "secondary", _GPI.format(lvl="secondary")): 1.00,
    ("school_readiness", "primary", _READY): 37.2,
    ("net_intake_rate_first_grade", "primary", _ENTRY): 35.0,
}
