"""Gambia MICS 2005/06 report (GBoS) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Gambia/
gambia_mics_2005_final_report.pdf, GBoS's own file), read in place through
`discover: shared_copy`. Pages are read with the health module's own page
normaliser (gambia_mics_2005._pages) and handed to the shared MICS engine
(MICS3: Total row printed LAST). Fieldwork 2005-06 -> period 2005,
reference_period "2005/06" (as the health round). The 8 Local Government
Areas are `region`.

Tables (MICS3), every background characteristic as printed:
  ED.1     attendance to organised early childhood education, 36-59 months (the
           "% of first-graders who attended pre-school" columns -- school
           readiness -- are not a schema topic and are not emitted)
  ED.3     primary (7-12) net attendance ratio by sex -- "attending primary or
           secondary school", the adjusted definition, filed as
           adjusted_net_attendance_rate
  ED.4     secondary (13-18) net attendance ratio by sex ("attending secondary
           school or higher")
  ED.5     survival to grade 5 (% of grade-1 entrants who reach grade 5)
  ED.6     the MICS3 "primary school completion rate" -- entrants to the last
           grade over the primary-completion-age population, i.e. a gross intake
           ratio to the last grade, filed as such -- and the transition rate
  ED.7     gender parity indices of the primary and secondary NARs
  ED.8     literacy of young women 15-24 (women only in this round; the "% not
           known" column is not emitted)

Typography (no figure changed): a lone "." cell is not applicable.

NOT IN THIS ROUND: ED.2 (primary entry -- not a schema topic); CD.1 / CD.3
(family support, children left alone -- not schema topics).
"""
from __future__ import annotations

from indicators.health.parsers.gambia_mics_2005 import HEADINGS as _H_HEADINGS, _pages

from ._survey_edu import TableSpec, _apply_subs, _records, _relabel, ecol, to_education

SURVEY = "Gambia MICS 2005"
PERIOD = "2005"
REFERENCE_PERIOD = "2005/06"

HEADINGS = {**_H_HEADINGS,
            "age of child": "age",
            "age**": "age",
            "mother's education": "education",
            "area": "residence"}
WRAPPED: set = set()

_ECE36 = "Children age 36-59 months"
_PRI = "Children of primary school age at the beginning of the school year (7-12 years)"
_SEC = "Children of secondary school age at the beginning of the school year (13-18 years)"
_GPI = "Ratio of girls' to boys' net attendance ratio, {lvl} school age"
_GRADE1 = "Children entering the first grade of primary school (reaching grade 5)"
_GRAD = "Children of primary school completion age"
_TRANS = "Children who were in the last grade of primary school the previous year"

SPECS = [
    TableSpec("ED.1", "Early childhood education", 4,
              [ecol(0, "early_learning_participation", "pre_primary", base=1)],
              population=_ECE36, age_group="36-59 months"),
    TableSpec("ED.3", "Primary school net attendance ratio", 6,
              [ecol(0, "adjusted_net_attendance_rate", "primary", base=1, sex="male"),
               ecol(2, "adjusted_net_attendance_rate", "primary", base=3, sex="female"),
               ecol(4, "adjusted_net_attendance_rate", "primary", base=5)],
              population=_PRI, age_group="7-12"),
    TableSpec("ED.4", "Secondary school net attendance ratio", 6,
              [ecol(0, "net_attendance_ratio", "secondary", base=1, sex="male"),
               ecol(2, "net_attendance_ratio", "secondary", base=3, sex="female"),
               ecol(4, "net_attendance_ratio", "secondary", base=5)],
              population=_SEC, age_group="13-18"),
    TableSpec("ED.5", "Children reaching Grade 5", 5,
              [ecol(4, "survival_rate", "primary")], population=_GRADE1),
    TableSpec("ED.6", "Primary school completion and transition", 4,
              [ecol(0, "gross_intake_ratio_last_grade", "primary", base=1, population=_GRAD),
               ecol(2, "transition_rate", "secondary", base=3, population=_TRANS)],
              population="(per column)"),
    TableSpec("ED.7", "Education gender parity", 6,
              [ecol(2, "gender_parity_index", "primary", population=_GPI.format(lvl="primary")),
               ecol(5, "gender_parity_index", "secondary", population=_GPI.format(lvl="secondary"))],
              population="(per column)"),
    TableSpec("ED.8", "Adult literacy", 3,
              [ecol(0, "literacy_rate", base=2)],
              population="Women age 15-24", sex="female", age_group="15-24"),
]

SUBS = [(r"(?<=\s)\.(?=\s|$)", "na")]


def parse(local_path: str):
    pages = _apply_subs(_pages(local_path), SUBS)
    recs = _relabel(_records(pages, SPECS, "mics", HEADINGS, WRAPPED, None, None), None)
    return to_education(recs, SURVEY, PERIOD, REFERENCE_PERIOD, "mics")


PARSERS = {"gambia_mics_2005_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Gambia/gambia_mics_2005_final_report.pdf"
CHECKS = {
    ("early_learning_participation", "pre_primary", _ECE36): 19.7,
    ("adjusted_net_attendance_rate", "primary", _PRI): 61.0,
    ("adjusted_net_attendance_rate", "primary", _PRI, "male"): 60.0,
    ("net_attendance_ratio", "secondary", _SEC): 36.5,
    ("survival_rate", "primary", _GRADE1): 96.6,
    ("gross_intake_ratio_last_grade", "primary", _GRAD): 73.6,
    ("transition_rate", "secondary", _TRANS): 56.2,
    ("gender_parity_index", "primary", _GPI.format(lvl="primary")): 1.03,
    ("gender_parity_index", "secondary", _GPI.format(lvl="secondary")): 0.87,
    ("literacy_rate", "all", "Women age 15-24", "female"): 43.1,
}
