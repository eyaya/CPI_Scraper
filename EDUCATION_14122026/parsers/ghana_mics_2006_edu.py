"""Ghana MICS 2006 final report (GSS) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Ghana/
ghana_mics_2006_final_report.pdf -- UNICEF's MICS copy, the labelled fallback
the health descriptor documents), read in place through `discover:
shared_copy` with the shared MICS reader (MICS3: Total row printed LAST).
Fieldwork 2006 -> period 2006. The 10 regions are breakdown `region`.

Tables (MICS3), every background characteristic as printed:
  ED.1     attendance to organised early childhood education, 36-59 months.
           Pages 99-100 print a column of running report text beside the
           tables, which the reader would merge into the rows; they are read
           split at x = 345 (as the health module splits p67), and the contents
           entry for ED.1 is neutralised so the title is unambiguous. The "% of
           first-graders who attended pre-school" column (school readiness) is
           not a schema topic and is not emitted.
  ED.3     primary school net attendance ratio (6-11), by sex
  ED.4     secondary school (JSS, SSS) net attendance ratio (12-17), by sex
  ED.4A    % of secondary-school-age children attending primary school, by sex
  ED.5     survival to grade 5 (% of grade-1 entrants who reach grade 5; the
           grade-to-grade columns are not emitted)
  ED.6     the MICS3 "primary school completion rate" -- by the MICS3 definition
           entrants to the last grade of primary over the population of
           primary-completion age, i.e. a gross intake ratio to the last grade,
           filed as such -- and the transition rate to secondary
  ED.7     gender parity indices of the primary and secondary NARs (the girls /
           boys NAR columns restate ED.3 / ED.4 and are not emitted)
  ED.8     literacy of young women and men 15-24 (side by side; the "% not
           known" columns are not emitted)

NOT IN THIS ROUND: ED.2 (primary entry -- not a schema topic).
"""
from __future__ import annotations

from indicators.health.parsers.ghana_mics_2006 import HEADINGS as _H_HEADINGS

from ._survey_edu import TableSpec, ecol, parse_mics

SURVEY = "Ghana MICS 2006"
PERIOD = "2006"
REFERENCE_PERIOD = "2006"

HEADINGS = {**_H_HEADINGS,
            "mother’s/caretaker’s education": "education",
            "age of child": "age",
            "wealth index quintiles": "wealth_quintile"}
WRAPPED: set = set()

_PRI = "Children of primary school age at the beginning of the school year (6-11 years)"
_SEC = "Children of secondary school age at the beginning of the school year (12-17 years)"
_GPI = "Ratio of girls' to boys' net attendance ratio, {lvl} school age"
_GRADE1 = "Children entering the first grade of primary school (reaching grade 5)"
_GRAD = "Children of primary school completion age"
_TRANS = "Children who were in the last grade of primary school the previous year"

_ECE36 = "Children age 36-59 months"

SPECS = [
    # p99 (and p100, ED.2) print running text beside the table: read with the pages split at
    # x = 345 (as the health module splits p67), which leaves ECE %, N and the
    # first-grader % on the table side; only the ECE column is emitted.
    TableSpec("ED.1", "Early childhood education", 3,
              [ecol(0, "early_learning_participation", "pre_primary", base=1)],
              population=_ECE36, age_group="36-59 months"),
    TableSpec("ED.3", "Primary school net attendance ratio", 6,
              [ecol(0, "net_attendance_ratio", "primary", base=1, sex="male"),
               ecol(2, "net_attendance_ratio", "primary", base=3, sex="female"),
               ecol(4, "net_attendance_ratio", "primary", base=5)],
              population=_PRI, age_group="6-11"),
    TableSpec("ED.4", "Secondary School (JSS, SSS) net attendance ratio", 6,
              [ecol(0, "net_attendance_ratio", "secondary", base=1, sex="male"),
               ecol(2, "net_attendance_ratio", "secondary", base=3, sex="female"),
               ecol(4, "net_attendance_ratio", "secondary", base=5)],
              population=_SEC, age_group="12-17"),
    TableSpec("ED.4A", "Secondary School (JSS, SSS) age children attending primary school", 6,
              [ecol(0, "current_attendance", "all", "Primary school", base=1, sex="male"),
               ecol(2, "current_attendance", "all", "Primary school", base=3, sex="female"),
               ecol(4, "current_attendance", "all", "Primary school", base=5)],
              population=_SEC, age_group="12-17"),
    TableSpec("ED.5", "Children reaching grade 5", 5,
              [ecol(4, "survival_rate", "primary")], population=_GRADE1),
    TableSpec("ED.6", "Primary school completion and transition to secondary education", 4,
              [ecol(0, "gross_intake_ratio_last_grade", "primary", base=1, population=_GRAD),
               ecol(2, "transition_rate", "secondary", base=3, population=_TRANS)],
              population="(per column)"),
    TableSpec("ED.7", "Education gender parity", 6,
              [ecol(2, "gender_parity_index", "primary", population=_GPI.format(lvl="primary")),
               ecol(5, "gender_parity_index", "secondary", population=_GPI.format(lvl="secondary"))],
              population="(per column)"),
    TableSpec("ED.8", "Adult literacy", 6,
              [ecol(0, "literacy_rate", base=2, sex="female", population="Women age 15-24"),
               ecol(3, "literacy_rate", base=5, sex="male", population="Men age 15-24")],
              population="(per column)", age_group="15-24"),
]


SPLIT = {99: 345, 100: 345}
# With the split, the contents-page entry for ED.1 is no longer recognised as a
# contents line and the title becomes ambiguous: neutralise that entry.
SUBS = [(r"^Table ED\.1: Early childhood education ?\.{5,}.*$", "Contents entry ED.1")]


def parse(local_path: str):
    return parse_mics(local_path, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD, headings=HEADINGS,
                      wrapped=WRAPPED, split=SPLIT, subs=SUBS)


PARSERS = {"ghana_mics_2006_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Ghana/ghana_mics_2006_final_report.pdf"
CHECKS = {
    ("early_learning_participation", "pre_primary", _ECE36): 51.6,
    ("net_attendance_ratio", "primary", _PRI): 75.3,
    ("net_attendance_ratio", "primary", _PRI, "male"): 75.4,
    ("net_attendance_ratio", "secondary", _SEC): 45.1,
    ("current_attendance", "all", _SEC, "total", "Primary school"): 28.9,
    ("survival_rate", "primary", _GRADE1): 90.1,
    ("gross_intake_ratio_last_grade", "primary", _GRAD): 24.2,
    ("transition_rate", "secondary", _TRANS): 97.5,
    ("gender_parity_index", "primary", _GPI.format(lvl="primary")): 1.00,
    ("gender_parity_index", "secondary", _GPI.format(lvl="secondary")): 0.99,
    ("literacy_rate", "all", "Women age 15-24", "female"): 67.9,
    ("literacy_rate", "all", "Men age 15-24", "male"): 75.4,
}
