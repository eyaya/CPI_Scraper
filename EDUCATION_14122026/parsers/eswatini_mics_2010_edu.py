"""Eswatini (Swaziland) MICS 2010 final report (CSO) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Eswatini/
eswatini_mics_2010_final_report.pdf, the CSO's own file via its Wayback `id_`
capture), read in place through `discover: shared_copy` with the shared MICS
reader (MICS4: Total row printed LAST). Fieldwork 2010 -> period 2010. The
four regions are breakdown `region`.

Tables (MICS4), every background characteristic as printed:
  CD.1     attendance to organised early childhood education, 36-59 months (the
           reasons-for-not-attending distribution is not a schema topic)
  ED.1A    literacy of young women and men 15-24 (side by side; the "% not
           known" columns are not emitted)
  ED.4     primary (6-12) adjusted NAR by sex
  ED.5     secondary (13-17) adjusted NAR and % attending primary, by sex
  ED.6     survival rate to the last grade of primary (% of grade-1 entrants who
           reach grade 7; the grade-to-grade columns are not emitted)
  ED.7     the MICS4 "primary completion rate" -- by the report's definition the
           ratio of students, regardless of age, entering the last grade of
           primary for the first time to the children of primary graduation age,
           i.e. a gross intake ratio to the last grade, filed as such -- and the
           transition rate to secondary
  ED.8     gender parity indices of the adjusted NARs (the girls / boys ANAR
           columns restate ED.4 / ED.5 and are not emitted)

Typography in SUBS (no figure changed): "Na" and ". . ." cells are read as not
applicable; the page number printed under a table ends it; the label "Mother
not in household" wrapped over two lines in ED.5 is rejoined.

NOT IN THIS ROUND: ED.2 readiness, ED.3 entry; ED.8A (attendance age 5-24 by
single year of age, printed for Urban and Rural columns only -- residence
across columns on rows already cut by age, with no national column).
"""
from __future__ import annotations

from ._survey_edu import TableSpec, ecol, parse_mics

SURVEY = "Eswatini MICS 2010"
PERIOD = "2010"
REFERENCE_PERIOD = "2010"

HEADINGS = {
    "age of child": "age",
    "education": "education",
    "wealth index quintiles": "wealth_quintile",
    "education of household head": "household_head_education",
}

_ECE36 = "Children age 36-59 months"
_PRI = "Children of primary school age at the beginning of the school year (6-12 years)"
_SEC = "Children of secondary school age at the beginning of the school year (13-17 years)"
_GPI = "Ratio of girls' to boys' adjusted net attendance ratio, {lvl} school age"

SPECS = [
    TableSpec("CD.1", "Early childhood education", 13,
              [ecol(0, "early_learning_participation", "pre_primary", base=3)],
              population=_ECE36, age_group="36-59 months"),
    TableSpec("ED.1A", "Literacy among young women and men", 6,
              [ecol(0, "literacy_rate", base=2, sex="female", population="Women age 15-24"),
               ecol(3, "literacy_rate", base=5, sex="male", population="Men age 15-24")],
              population="(per column)", age_group="15-24"),
    TableSpec("ED.4", "Primary school attendance", 6,
              [ecol(0, "adjusted_net_attendance_rate", "primary", base=1, sex="male"),
               ecol(2, "adjusted_net_attendance_rate", "primary", base=3, sex="female"),
               ecol(4, "adjusted_net_attendance_rate", "primary", base=5)],
              population=_PRI, age_group="6-12"),
    TableSpec("ED.5", "Secondary school attendance", 9,
              [ecol(0, "adjusted_net_attendance_rate", "secondary", base=2, sex="male"),
               ecol(1, "current_attendance", "all", "Primary school", base=2, sex="male"),
               ecol(3, "adjusted_net_attendance_rate", "secondary", base=5, sex="female"),
               ecol(4, "current_attendance", "all", "Primary school", base=5, sex="female"),
               ecol(6, "adjusted_net_attendance_rate", "secondary", base=8),
               ecol(7, "current_attendance", "all", "Primary school", base=8)],
              population=_SEC, age_group="13-17"),
    TableSpec("ED.6", "Children reaching the last grade of primary school", 7,
              [ecol(6, "survival_rate", "primary")],
              population="Children entering the first grade of primary school"),
    TableSpec("ED.7", "Primary school completion and transition to secondary school", 4,
              [ecol(0, "gross_intake_ratio_last_grade", "primary", base=1,
                    population="Children of primary school graduation age"),
               ecol(2, "transition_rate", "secondary", base=3,
                    population="Children who were in the last grade of primary school the previous year")],
              population="(per column)"),
    TableSpec("ED.8", "Education gender parity", 6,
              [ecol(2, "gender_parity_index", "primary", population=_GPI.format(lvl="primary")),
               ecol(5, "gender_parity_index", "secondary", population=_GPI.format(lvl="secondary"))],
              population="(per column)"),
]

SUBS = [
    (r"(?<=\s)Na(?=\s|$)", "na"),
    (r"^(Mother not in household) \. \. \. ", r"\1 na na na "),
]
FIXES = {
    "ED.5": {"Mother not in 45.1 43.8 392 50.4 33.0 409 47.8 38.3 801":
             "Mother not in household 45.1 43.8 392 50.4 33.0 409 47.8 38.3 801",
             "household": None},
}
ENDS = [r"^\d{1,3}$"]          # the page number printed under a table


def parse(local_path: str):
    return parse_mics(local_path, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD, headings=HEADINGS,
                      fixes=FIXES, subs=SUBS, end_patterns=ENDS)


PARSERS = {"eswatini_mics_2010_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Eswatini/eswatini_mics_2010_final_report.pdf"
CHECKS = {
    ("early_learning_participation", "pre_primary", _ECE36): 33.0,
    ("literacy_rate", "all", "Women age 15-24", "female"): 94.2,
    ("literacy_rate", "all", "Men age 15-24", "male"): 90.9,
    ("adjusted_net_attendance_rate", "primary", _PRI): 96.5,
    ("adjusted_net_attendance_rate", "secondary", _SEC): 47.2,
    ("adjusted_net_attendance_rate", "secondary", _SEC, "male"): 42.0,
    ("survival_rate", "primary", "Children entering the first grade of primary school"): 92.7,
    ("gross_intake_ratio_last_grade", "primary", "Children of primary school graduation age"): 91.3,
    ("transition_rate", "secondary",
     "Children who were in the last grade of primary school the previous year"): 84.0,
    ("gender_parity_index", "primary", _GPI.format(lvl="primary")): 1.01,
    ("gender_parity_index", "secondary", _GPI.format(lvl="secondary")): 1.24,
}
