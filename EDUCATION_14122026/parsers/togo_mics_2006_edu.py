"""Togo MICS3 2006 final report (DGSCN, now INSEED) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Togo/
togo_mics_2006_final_report.pdf, UNICEF's MICS copy via a Wayback capture --
the labelled UNICEF fallback, see indicators/health/sources/togo_mics_2006.yaml),
read in place through `discover: shared_copy`. Fieldwork 2006 -> period 2006.
French report: read with lang="fr" and the health round's page preparation
(indicators/health/parsers/togo_mics_2006.py _prep / ROUND_LINES, French
headings and end patterns, imported unchanged). MICS3 prints the Total row LAST.

Tables (MICS3, all background characteristics as printed: sex, 6 regions,
residence, age, mother's / woman's education, wealth quintile, ethnicity of
the household head):
  ED.1   attendance of pre-school, children 36-59 months
  ED.3   primary NET attendance (primary-age children attending primary or
         secondary = the MICS adjusted NAR), age 6-11, by sex
  ED.4   secondary NET attendance (secondary or higher = adjusted NAR), 12-18, by sex
  ED.4W  % of secondary-age children attending primary, by sex
  ED.5   % of first-grade entrants reaching the 5th grade (survival rate)
  ED.6   NET primary completion rate (children of completion age attending the
         last grade, MICS3 indicator 59; not the SDG cohort rate and not a gross
         intake ratio) and transition rate to secondary
  ED.7   gender parity indices of the NARs (the NARs restate ED.3/ED.4)
  ED.8   % literate, women 15-24

NOT EMITTED, deliberately (corrupt in the publication itself):
* ED.4 "Missing/DK" -- its two "number of children" cells print 0.7 and 4.0;
* ED.7 "Programme non-formel" and "Mère pas dans le ménage" -- the two rows are
  shifted: the first carries ED.4's "Mère pas dans le ménage" secondary rates
  (30.0 / 48.7) and the second ED.4's corrupt "Missing/DK" rates (20.4 / 100.0).
"." is no case (na).
NOT IN THIS ROUND: ED.1's share of first graders who attended pre-school, ED.2
(admission), ED.5's grade-to-grade columns.
"""
from __future__ import annotations

from indicators.health.parsers.mics_report import read_mics_pages
from indicators.health.parsers.togo_mics_2006 import END_PATTERNS as _TG_ENDS
from indicators.health.parsers.togo_mics_2006 import FR_END_PATTERNS, FR_HEADINGS
from indicators.health.parsers.togo_mics_2006 import HEADINGS as _TG_HEADINGS
from indicators.health.parsers.togo_mics_2006 import ROUND_LINES, _prep

from . import _survey_edu as E
from ._survey_edu import TableSpec, ecol

SURVEY = "Togo MICS 2006"
PERIOD = "2006"
REFERENCE_PERIOD = "2006"

HEADINGS = {**FR_HEADINGS, **_TG_HEADINGS,
            "age de l'enfant": "age",
            "mileu": "residence"}           # sic (ED.5)
END_PATTERNS = FR_END_PATTERNS + _TG_ENDS

_ECE36 = "Children age 36-59 months"
_W1524 = "Women age 15-24"
_PRI = "Children of primary school age (6-11 years)"
_SEC = "Children of secondary school age (12-18 years)"
_SURV = "Children who entered the first grade of primary school (reaching the 5th grade)"
_COMPL = ("Children of primary school completion age: net rate (attending the last grade "
          "of primary school)")
_TRANS = "Children who were in the last grade of primary school the previous year"
_GPI = "Ratio of girls' to boys' net attendance ratio, {lvl} school age"
_SEXES = (("male", 0), ("female", 1), (None, 2))


def _by_sex(width, fields):
    cols = []
    for sex, b in _SEXES:
        for off, topic, level, cat in fields:
            cols.append(ecol(b * width + off, topic, level, cat, base=b * width + width - 1, sex=sex))
    return cols


SPECS = [
    # % 36-59m attending, N | % first graders who attended pre-school, N
    TableSpec("ED.1", "Education préscolaire", 4,
              [ecol(0, "early_learning_participation", "pre_primary", base=1)],
              population=_ECE36, age_group="36-59 months"),
    TableSpec("ED.3", "Taux net de scolarisation primaire", 6,
              _by_sex(2, [(0, "adjusted_net_attendance_rate", "primary", "Total")]),
              population=_PRI, age_group="6-11"),
    TableSpec("ED.4", "Taux net de scolarisation secondaire", 6,
              _by_sex(2, [(0, "adjusted_net_attendance_rate", "secondary", "Total")]),
              population=_SEC, age_group="12-18"),
    TableSpec("ED.4w", "Enfants ayant l'âge de fréquenter le cours secondaire", 6,
              _by_sex(2, [(0, "current_attendance", "all", "École primaire")]),
              population=_SEC, age_group="12-18"),
    TableSpec("ED.5", "Enfants atteignant la 5ème année", 5,
              [ecol(4, "survival_rate", "primary")], population=_SURV),
    TableSpec("ED.6", "Achèvement de l'école primaire", 4,
              [ecol(0, "completion_rate", "primary", base=1, population=_COMPL),
               ecol(2, "transition_rate", "secondary", base=3, population=_TRANS)],
              population="(per column)"),
    # girls, boys, GPI (primary) | girls, boys, GPI (secondary)
    TableSpec("ED.7", "Parité entre les sexes", 6,
              [ecol(2, "gender_parity_index", "primary", population=_GPI.format(lvl="primary")),
               ecol(5, "gender_parity_index", "secondary", population=_GPI.format(lvl="secondary"))],
              population="(per column)"),
    TableSpec("ED.8", "Alphabétisation des adultes", 3, [ecol(0, "literacy_rate", base=2)],
              population=_W1524, sex="female", age_group="15-24"),
]

SUBS = [
    (r"(?<=\s)\.(?=\s|$)", "na"),        # "." = no case
]
FIXES = {
    "ED.4": {"Missing/DK 100.0 0.7 20.4 4.0 32.4 5": None},
    "ED.7": {"Programme non-formel na na na 30.0 48.7 0.6": None,
             "Mère pas dans le ménage 100.0 100.0 1.0 20.4 100.0 0.2": None},
}


def read_raw(path: str):
    return read_mics_pages(path, lang="fr")


def parse_pages(raw):
    pages = [ROUND_LINES(p) for p in _prep(raw)]
    pages = E._apply_subs(pages, SUBS)
    recs = E._records(pages, SPECS, "mics", HEADINGS, set(), FIXES, END_PATTERNS)
    return E.to_education(E._relabel(recs, None), SURVEY, PERIOD, REFERENCE_PERIOD, "mics")


def parse(local_path: str):
    return parse_pages(read_raw(local_path))


PARSERS = {"togo_mics_2006_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Togo/togo_mics_2006_final_report.pdf"
CHECKS = {
    ("early_learning_participation", "pre_primary", _ECE36): 15.7,
    ("adjusted_net_attendance_rate", "primary", _PRI): 79.3,
    ("adjusted_net_attendance_rate", "primary", _PRI, "female"): 76.2,
    ("adjusted_net_attendance_rate", "secondary", _SEC): 38.8,
    ("current_attendance", "all", _SEC, "total", "École primaire"): 27.7,
    ("survival_rate", "primary", _SURV): 92.0,
    ("completion_rate", "primary", _COMPL): 22.6,
    ("transition_rate", "secondary", _TRANS): 44.9,
    ("gender_parity_index", "primary", _GPI.format(lvl="primary")): 0.9,
    ("gender_parity_index", "secondary", _GPI.format(lvl="secondary")): 0.7,
    ("literacy_rate", "all", _W1524, "female"): 55.5,
}
