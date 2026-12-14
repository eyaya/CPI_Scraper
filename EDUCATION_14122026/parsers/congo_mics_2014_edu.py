"""Congo MICS 2014-15 (MICS5, INS with UNICEF) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Congo/
congo_mics_2014_final_report.pdf, INS's own file via Wayback), read in place
through `discover: shared_copy`. MICS5, French; pages prepared with the health
module's own clean-up (`_prepare`). Fieldwork 2014-2015 -> period 2014,
reference_period "2014/15".

Tables (all background characteristics as printed: départements, residence,
mother's education, wealth); Masculin | Féminin | Total blocks read as sex:
  ED.5   secondary (12-18): adjusted NAR, % attending primary, out of school --
         total, residence, départements and age only: the mother's-education and
         wealth rows sit on a continuation page the reader does not attach
  ED.7   MICS5 "primary completion rate" -- pupils (excluding repeaters) in the
         last grade of primary over children of the official completion age; a
         gross intake ratio to the last grade, filed as such (not the SDG 4.1.2
         cohort completion rate). Effective transition to secondary is emitted;
         the simple transition rate (no schema topic) is not.
  ED.8   gender parity indices of the adjusted primary / secondary NARs

NOT IN THIS ROUND: ED.1/ED.1M youth literacy and ED.4 primary attendance --
ED.4 prints its sex blocks across separate pages and is not located as one
table; ED.2/3/6/9/10 (no schema topic).
"""
from __future__ import annotations

from indicators.health.parsers.congo_mics_2014 import END_PATTERNS, HEADINGS, WRAPPED, _prepare
from indicators.health.parsers.mics_report import read_mics_pages

from ._edu_frc import TableSpec, ecol, parse_pages

SURVEY = "Congo MICS 2014"
PERIOD = "2014"
REFERENCE_PERIOD = "2014/15"

_H = {**HEADINGS, "région d’enquête": "region", "région d'enquête": "region",
      "groupe d’âge (ans)": "age", "groupe d'âge (ans)": "age",
      "niveau d'instruction": "education", "niveau d'instruction de la mère": "education",
      "age au début de l'année scolaire (en ans)": "age",
      "age au début de l'année scolaire (ans)": "age"}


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
    TableSpec("ED.5", "Fréquentation de l'école secondaire et enfants non scolarisés", 12,
              _by_sex(4, [(0, "adjusted_net_attendance_rate", "secondary", "Total"),
                          (1, "current_attendance", "all", "École primaire"),
                          (2, "out_of_school_rate", "secondary", "Total")]),
              population=_SEC, age_group="12-18"),
    # completion (GIR-type), N | simple transition, N | effective transition, N
    TableSpec("ED.7", "Achèvement de l'école primaire et passage à l'école secondaire", 6,
              [ecol(0, "gross_intake_ratio_last_grade", "primary", base=1, population=_GIR),
               ecol(4, "transition_rate", "secondary", base=5, population=_TR)],
              population="(per column)"),
    TableSpec("ED.8", "Parité entre les sexes en matière d'éducation", 6,
              [ecol(2, "gender_parity_index", "primary", population=_GPI.format(lvl="primary")),
               ecol(5, "gender_parity_index", "secondary", population=_GPI.format(lvl="secondary"))],
              population="(per column)"),
]


# ED.7: two rows print no completion figure and no blank for it (a count of 0
# children of completion age): the empty cell is restored as "na".
FIXES = {"ED.7": {"Mère non membre du ménage 0 72.4 57 79.3 52":
                  "Mère non membre du ménage na 0 72.4 57 79.3 52",
                  "Non déclaré 0 * 1 * 1": "Non déclaré na 0 * 1 * 1"},
         # ED.8: two mother's-education rows print 3 and 4 of the 6 cells with no
         # blank to show which are missing: not read (their columns cannot be placed)
         "ED.8": {"Non déterminé [a] 63.3 75.3 0.84": None,
                  "Non déclaré 100.0 35.8 45.6 0.78": None}}


# ED.5's age heading is printed in a font whose text layer is garbled
# ("Aa_ [o ^é...m]if[cl_" = "Age au début de l'année scolaire") and glued to the
# age-12 row: restored and split. Typography only.
SUBS = [(r"^Aa_ \[o .*?m\]if\[cl_ (?=\d)", "Age au début de l'année scolaire (ans)\n")]


def parse(local_path: str):
    pages = _prepare(read_mics_pages(local_path, lang="fr"))
    return parse_pages(pages, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD, kind="mics",
                       headings=_H, wrapped=WRAPPED, end_patterns=list(END_PATTERNS), fixes=FIXES,
                       subs=SUBS)


PARSERS = {"congo_mics_2014_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Congo/congo_mics_2014_final_report.pdf"
CHECKS = {
    ("adjusted_net_attendance_rate", "secondary", _SEC): 67.4,
    ("out_of_school_rate", "secondary", _SEC): 13.6,
    ("adjusted_net_attendance_rate", "secondary", _SEC, "female"): 67.5,
    ("gross_intake_ratio_last_grade", "primary", _GIR): 91.0,
    ("transition_rate", "secondary", _TR): 97.1,
    ("gender_parity_index", "primary", _GPI.format(lvl="primary")): 1.0,
    ("gender_parity_index", "secondary", _GPI.format(lvl="secondary")): 1.0,
}
