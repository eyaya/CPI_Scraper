"""Cameroon MICS 2014 (MICS5, INS with UNICEF) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/
Cameroon/cameroon_mics_2014_final_report.pdf, UNICEF's MICS copy -- labelled
fallback in the health descriptor), read in place through `discover:
shared_copy`. MICS5, French; pages prepared with the health module's own
clean-up (`_prepare`). Fieldwork 2014 -> period 2014.

MICS5 numbers the education chapter "ED". Tables (all background
characteristics as printed: 12 survey regions -- Douala and Yaoundé apart --,
residence, mother's education, wealth); Masculin | Féminin | Total blocks are
read as sex:
  ED.1 / ED.1M  % literate, young women / men 15-24
  ED.4   primary (6-11): adjusted NAR, % attending pre-school, out of school (the
         "not attending school or pre-school" column is not emitted)
  ED.5   secondary (12-18): adjusted NAR, % attending primary, out of school
  ED.7   MICS5 "primary completion rate" -- children (excluding repeaters) in the
         last grade of primary over children of the official completion age; it
         is a gross intake ratio to the last grade (it exceeds 100 in places,
         e.g. 128 in the Sud) and is filed as such, not as the SDG 4.1.2 cohort
         completion rate. Effective transition to secondary is emitted; the
         simple transition rate (no schema topic) is not.
  ED.8   gender parity indices of the adjusted primary / secondary NARs

NOT IN THIS ROUND: ED.2 school readiness, ED.3 net intake, ED.6 reaching the
last grade, ED.9 out-of-school parity, ED.10 orphans (no schema topic).
"""
from __future__ import annotations

from indicators.health.parsers.cameroon_mics_2014 import END_PATTERNS, HEADINGS, WRAPPED, _prepare
from indicators.health.parsers.mics_report import read_mics_pages

from ._edu_frc import TableSpec, ecol, parse_pages

SURVEY = "Cameroon MICS 2014"
PERIOD = "2014"
REFERENCE_PERIOD = "2014"

_H = {**HEADINGS, "région d’enquête": "region", "région d'enquête": "region",
      "groupe d’âge (ans)": "age", "groupe d'âge (ans)": "age",
      "niveau d'instruction": "education", "niveau d'instruction de la mère": "education",
      "age au début de l'année scolaire (en ans)": "age",
      "age au début de l'année scolaire (ans)": "age"}

# The age heading glued to its first row ("Age au début de l'année scolaire (en ans) 6 ...").
SUBS = [(r"^(Age au début de l'année scolaire \((?:en )?ans\)) (?=\d)", r"\1\n")]

_PRI = "Children of primary school age at the beginning of the school year (6-11 years)"
_SEC = "Children of secondary school age at the beginning of the school year (12-18 years)"
_GPI = "Ratio of girls' to boys' adjusted net attendance ratio, {lvl} school age"
_GIR = ("Children of the official primary school completion age (MICS5 primary completion "
        "rate: pupils in the last grade, excluding repeaters)")
_TR = ("Children who were in the last grade of primary school the previous year and are not "
       "repeating that grade in the current school year")
_SEXES = (("male", 0), ("female", 1), (None, 2))


def _by_sex(width, fields):
    cols = []
    for sex, b in _SEXES:
        for off, topic, level, cat in fields:
            cols.append(ecol(b * width + off, topic, level, cat, base=b * width + width - 1, sex=sex))
    return cols


SPECS = [
    TableSpec("ED.1", "Alphabétisation (jeunes femmes)", 3, [ecol(0, "literacy_rate", base=2)],
              population="Women age 15-24", sex="female", age_group="15-24"),
    TableSpec("ED.1M", "Alphabétisation (jeunes hommes)", 3, [ecol(0, "literacy_rate", base=2)],
              population="Men age 15-24", sex="male", age_group="15-24"),
    TableSpec("ED.4", "Fréquentation de l'école primaire et enfants hors de l'école", 15,
              _by_sex(5, [(0, "adjusted_net_attendance_rate", "primary", "Total"),
                          (2, "current_attendance", "all", "Préscolaire"),
                          (3, "out_of_school_rate", "primary", "Total")]),
              population=_PRI, age_group="6-11"),
    TableSpec("ED.5", "Fréquentation de l'enseignement secondaire et enfants non scolarisés", 12,
              _by_sex(4, [(0, "adjusted_net_attendance_rate", "secondary", "Total"),
                          (1, "current_attendance", "all", "École primaire"),
                          (2, "out_of_school_rate", "secondary", "Total")]),
              population=_SEC, age_group="12-18"),
    # completion (GIR-type), N | simple transition, N | effective transition, N
    TableSpec("ED.7", "Achèvement de l'école primaire et passage au secondaire", 6,
              [ecol(0, "gross_intake_ratio_last_grade", "primary", base=1, population=_GIR),
               ecol(4, "transition_rate", "secondary", base=5, population=_TR)],
              population="(per column)"),
    TableSpec("ED.8", "Parité entre les sexes en matière d'éducation", 6,
              [ecol(2, "gender_parity_index", "primary", population=_GPI.format(lvl="primary")),
               ecol(5, "gender_parity_index", "secondary", population=_GPI.format(lvl="secondary"))],
              population="(per column)"),
]


def parse(local_path: str):
    pages = _prepare(read_mics_pages(local_path, lang="fr"))
    return parse_pages(pages, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD, kind="mics",
                       headings=_H, wrapped=WRAPPED, end_patterns=list(END_PATTERNS),
                       subs=SUBS)


PARSERS = {"cameroon_mics_2014_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Cameroon/cameroon_mics_2014_final_report.pdf"
CHECKS = {
    ("literacy_rate", "all", "Women age 15-24", "female"): 67.9,
    ("literacy_rate", "all", "Men age 15-24", "male"): 82.6,
    ("adjusted_net_attendance_rate", "primary", _PRI): 85.4,
    ("out_of_school_rate", "primary", _PRI): 14.5,
    ("adjusted_net_attendance_rate", "secondary", _SEC): 52.7,
    ("out_of_school_rate", "secondary", _SEC): 26.9,
    ("gross_intake_ratio_last_grade", "primary", _GIR): 81.0,
    ("transition_rate", "secondary", _TR): 94.3,
    ("gender_parity_index", "primary", _GPI.format(lvl="primary")): 0.96,
    ("gender_parity_index", "secondary", _GPI.format(lvl="secondary")): 0.92,
}
