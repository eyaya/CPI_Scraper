"""Ghana MICS 2011 final report (GSS) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Ghana/
ghana_mics_2011_final_report.pdf, GSS's own file via its Wayback `id_`
capture), read in place through `discover: shared_copy` with the shared MICS
reader (two printed pages per A3 sheet -> spreads=True; MICS4 prints the Total
row LAST). Fieldwork Sep-Dec 2011 -> period 2011. The 10 regions are
breakdown `region`.

Tables (MICS4), every background characteristic as printed:
  ED.1     literacy of young women and men 15-24 (side by side; the "% not
           known" columns are not emitted)
  ED.4     primary (6-11) net attendance ratio (adjusted: attending primary or
           secondary) by sex
  ED.5     secondary (12-17) adjusted NAR and % attending primary, by sex
  ED.6     survival to the last grade of primary (% of grade-1 entrants reaching
           grade 6; the grade-to-grade columns are not emitted)
  ED.7     the MICS4 "primary school completion rate" -- by the MICS4 definition
           entrants to the last grade over the primary-graduation-age population,
           i.e. a gross intake ratio to the last grade (it exceeds 100 in four
           regions), filed as such -- and the transition rate to secondary
  ED.8     gender parity indices of the adjusted NARs (the girls / boys ANAR
           columns restate ED.4 / ED.5 and are not emitted)
  ED.11 / ED.12  primary / secondary gross attendance ratios by sex
  ED.13    grade repetition rate, primary grades 1-6 (one category per grade)

NOT IN THIS ROUND: ED.2 readiness and ED.3 entry (not schema topics); ED.9 /
ED.9M attainment by single age group (no background characteristics and no
"Background characteristics" header the reader can anchor on); ED.10
attendance age 5-24 by single year (urban/rural across columns on age rows,
no national column).
"""
from __future__ import annotations

from indicators.health.parsers.ghana_mics_2011 import HEADINGS as _H_HEADINGS

from ._survey_edu import TableSpec, ecol, parse_mics

SURVEY = "Ghana MICS 2011"
PERIOD = "2011"
REFERENCE_PERIOD = "2011"

HEADINGS = {**_H_HEADINGS,
            "age of child": "age",
            "wealth index quintiles": "wealth_quintile",
            "mother’s education": "education",
            "mother's education": "education"}
WRAPPED = {"brong", "secondary", "not in the", "cannot be", "middle/", "mother not in", "mother's education", "no information"}

_PRI = "Children of primary school age at the beginning of the school year (6-11 years)"
_SEC = "Children of secondary school age at the beginning of the school year (12-17 years)"
_GPI = "Ratio of girls' to boys' adjusted net attendance ratio, {lvl} school age"
_GRADE1 = "Children entering the first grade of primary school"
_GRAD = "Children of primary school completion age"
_TRANS = "Children who were in the last grade of primary school the previous year"
_REP = "Children attending primary school, grade {g}"

SPECS = [
    TableSpec("ED.1", "Literacy among young women and men", 6,
              [ecol(0, "literacy_rate", base=2, sex="female", population="Women age 15-24"),
               ecol(3, "literacy_rate", base=5, sex="male", population="Men age 15-24")],
              population="(per column)", age_group="15-24"),
    TableSpec("ED.4", "Primary school attendance", 6,
              [ecol(0, "adjusted_net_attendance_rate", "primary", base=1, sex="male"),
               ecol(2, "adjusted_net_attendance_rate", "primary", base=3, sex="female"),
               ecol(4, "adjusted_net_attendance_rate", "primary", base=5)],
              population=_PRI, age_group="6-11"),
    TableSpec("ED.5", "Secondary school attendance", 9,
              [ecol(0, "adjusted_net_attendance_rate", "secondary", base=2, sex="male"),
               ecol(1, "current_attendance", "all", "Primary school", base=2, sex="male"),
               ecol(3, "adjusted_net_attendance_rate", "secondary", base=5, sex="female"),
               ecol(4, "current_attendance", "all", "Primary school", base=5, sex="female"),
               ecol(6, "adjusted_net_attendance_rate", "secondary", base=8),
               ecol(7, "current_attendance", "all", "Primary school", base=8)],
              population=_SEC, age_group="12-17"),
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
    TableSpec("ED.11", "Gross attendance ratios: Primary school", 6,
              [ecol(0, "gross_attendance_ratio", "primary", base=1, sex="female"),
               ecol(2, "gross_attendance_ratio", "primary", base=3, sex="male"),
               ecol(4, "gross_attendance_ratio", "primary", base=5)],
              population=_PRI, age_group="6-11"),
    TableSpec("ED.12", "Gross attendance ratios: Secondary school", 6,
              [ecol(0, "gross_attendance_ratio", "secondary", base=1, sex="female"),
               ecol(2, "gross_attendance_ratio", "secondary", base=3, sex="male"),
               ecol(4, "gross_attendance_ratio", "secondary", base=5)],
              population=_SEC, age_group="12-17"),
    TableSpec("ED.13", "Grade repetition rate", 6,
              [ecol(g - 1, "repetition_rate", "primary", population=_REP.format(g=g))
               for g in range(1, 7)],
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


# Typography only: ED.13's header prints the grade numbers "1 2 3 4 5 6" on the
# "Characteristics" line, which the reader would take for a data row.
SUBS = [(r"^Characteristics 1 2 3 4 5 6$", "Characteristics grade one to six")]


def parse(local_path: str):
    return parse_mics(local_path, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD, headings=HEADINGS,
                      wrapped=WRAPPED, spreads=True, subs=SUBS)


PARSERS = {"ghana_mics_2011_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Ghana/ghana_mics_2011_final_report.pdf"
CHECKS = {
    ("literacy_rate", "all", "Women age 15-24", "female"): 61.4,
    ("literacy_rate", "all", "Men age 15-24", "male"): 71.3,
    ("adjusted_net_attendance_rate", "primary", _PRI): 73.0,
    ("adjusted_net_attendance_rate", "primary", _PRI, "female"): 73.8,
    ("adjusted_net_attendance_rate", "secondary", _SEC): 41.6,
    ("survival_rate", "primary", _GRADE1): 95.4,
    ("gross_intake_ratio_last_grade", "primary", _GRAD): 89.9,
    ("transition_rate", "secondary", _TRANS): 75.0,
    ("gender_parity_index", "primary", _GPI.format(lvl="primary")): 1.02,
    ("gender_parity_index", "secondary", _GPI.format(lvl="secondary")): 1.10,
    ("gross_attendance_ratio", "primary", _PRI): 149.0,
    ("gross_attendance_ratio", "secondary", _SEC): 58.7,
    ("gross_attendance_ratio", "secondary", _SEC, "male"): 62.1,
    ("repetition_rate", "primary", _REP.format(g=1)): 11.2,
    ("repetition_rate", "primary", _REP.format(g=6)): 22.4,
    ("school_readiness", "primary", _READY): 80.3,
    ("net_intake_rate_first_grade", "primary", _ENTRY): 31.8,
}
