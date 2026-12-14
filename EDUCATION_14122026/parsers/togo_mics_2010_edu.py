"""Togo MICS4 2010 final report (DGSCN, now INSEED) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Togo/
togo_mics_2010_final_report.pdf, a Wayback capture of INSEED's own copy),
read in place through `discover: shared_copy`. Fieldwork 2010 -> period 2010.
French report: read with lang="fr" and the health round's page preparation
(indicators/health/parsers/togo_mics_2010.py _prep / ROUND_LINES, French
headings and end patterns, all imported unchanged).

Tables (MICS4, all background characteristics as printed: sex, 6 regions,
residence, age, mother's / respondent's education, wealth quintile):
  CD.1   attendance of early childhood education, children 36-59 months
  ED.1   % literate, young women and young men 15-24 (one column each)
  ED.4   adjusted NAR (primary, 6-11) by sex
  ED.5   adjusted NAR (secondary, 12-18) and % attending primary, by sex
  ED.6   % of first-grade entrants reaching the last (6th) grade = survival rate
  ED.7   "taux d'achèvement" -- per the report's text a GROSS rate: first-time
         entrants to the last grade (CM2), any age, over the population of the
         official completion age (11) = GROSS INTAKE RATIO TO THE LAST GRADE,
         filed as such; transition rate to secondary
  ED.8   gender parity indices of the adjusted NARs (the NARs restate ED.4/ED.5)

Typography (no figure is changed): "." is no case (na); labels wrapped around
their cells ("Lomé" / cells / "Commune", "Mère pas dans" / cells / "le
ménage", "Secondaire" / cells / "et plus") are taken by WRAPPED.

NOT IN THIS ROUND: ED.2 (school readiness) and ED.3 (net intake) are not schema
topics; ED.6's grade-to-grade columns.
"""
from __future__ import annotations

from indicators.health.parsers.mics_report import read_mics_pages
from indicators.health.parsers.togo_mics_2010 import FR_END_PATTERNS, FR_HEADINGS
from indicators.health.parsers.togo_mics_2010 import HEADINGS as _TG_HEADINGS
from indicators.health.parsers.togo_mics_2010 import ROUND_LINES, _prep
from indicators.health.parsers.togo_mics_2010 import WRAPPED as _TG_WRAPPED

from . import _survey_edu as E
from ._survey_edu import TableSpec, ecol

SURVEY = "Togo MICS 2010"
PERIOD = "2010"
REFERENCE_PERIOD = "2010"

HEADINGS = {**FR_HEADINGS, **_TG_HEADINGS,
            "age en début d'année scolaire": "age",
            "âge en début d'année scolaire": "age",
            "age de l'enfant": "age",
            "âge de l'enfant": "age"}
WRAPPED = set(_TG_WRAPPED) | {"lomé", "mère pas dans", "secondaire"}

_ECE36 = "Children age 36-59 months"
_W1524 = "Women age 15-24"
_M1524 = "Men age 15-24"
_PRI = "Children of primary school age at the beginning of the school year (6-11 years)"
_SEC = "Children of secondary school age at the beginning of the school year (12-18 years)"
_SURV = "Children who entered the first grade of primary school"
_GIR = "Children of primary school completion age (11 years)"
_TRANS = "Children who were in the last grade of primary school the previous year"
_GPI = "Ratio of girls' to boys' adjusted net attendance ratio, {lvl} school age"
_SEXES = (("male", 0), ("female", 1), (None, 2))


def _by_sex(width, fields):
    cols = []
    for sex, b in _SEXES:
        for off, topic, level, cat in fields:
            cols.append(ecol(b * width + off, topic, level, cat, base=b * width + width - 1, sex=sex))
    return cols


SPECS = [
    TableSpec("CD.1", "Éducation du jeune enfant", 2,
              [ecol(0, "early_learning_participation", "pre_primary", base=1)],
              population=_ECE36, age_group="36-59 months"),
    # % literate F, M | % unknown F, M | N F, M
    TableSpec("ED.1", "Alphabétisation chez les jeunes femmes", 6,
              [ecol(0, "literacy_rate", base=4, sex="female", population=_W1524),
               ecol(1, "literacy_rate", base=5, sex="male", population=_M1524)],
              population="(per column)", age_group="15-24"),
    TableSpec("ED.4", "Fréquentation de l’école primaire", 6,
              _by_sex(2, [(0, "adjusted_net_attendance_rate", "primary", "Total")]),
              population=_PRI, age_group="6-11"),
    TableSpec("ED.5", "Fréquentation de l’école secondaire", 9,
              _by_sex(3, [(0, "adjusted_net_attendance_rate", "secondary", "Total"),
                          (1, "current_attendance", "all", "École primaire")]),
              population=_SEC, age_group="12-18"),
    TableSpec("ED.6", "Enfants ayant fait la dernière classe", 6,
              [ecol(5, "survival_rate", "primary")], population=_SURV),
    TableSpec("ED.7", "Achèvement de l’école primaire", 4,
              [ecol(0, "gross_intake_ratio_last_grade", "primary", base=1, population=_GIR,
                    age_group="11"),
               ecol(2, "transition_rate", "secondary", base=3, population=_TRANS)],
              population="(per column)"),
    TableSpec("ED.8", "Parité entre les sexes", 6,
              [ecol(2, "gender_parity_index", "primary", population=_GPI.format(lvl="primary")),
               ecol(5, "gender_parity_index", "secondary", population=_GPI.format(lvl="secondary"))],
              population="(per column)"),
]

SUBS = [
    (r"(?<=\s)\.(?=\s|$)", "na"),        # "." = no case
]


def read_raw(path: str):
    return read_mics_pages(path, lang="fr")


def parse_pages(raw):
    pages = [ROUND_LINES(p) for p in _prep(raw)]
    pages = E._apply_subs(pages, SUBS)
    recs = E._records(pages, SPECS, "mics", HEADINGS, WRAPPED, None, FR_END_PATTERNS)
    return E.to_education(E._relabel(recs, None), SURVEY, PERIOD, REFERENCE_PERIOD, "mics")


def parse(local_path: str):
    return parse_pages(read_raw(local_path))


PARSERS = {"togo_mics_2010_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Togo/togo_mics_2010_final_report.pdf"
CHECKS = {
    ("early_learning_participation", "pre_primary", _ECE36): 28.8,
    ("literacy_rate", "all", _W1524, "female"): 59.3,
    ("literacy_rate", "all", _M1524, "male"): 80.0,
    ("adjusted_net_attendance_rate", "primary", _PRI): 88.6,
    ("adjusted_net_attendance_rate", "primary", _PRI, "female"): 86.5,
    ("adjusted_net_attendance_rate", "secondary", _SEC): 46.0,
    ("current_attendance", "all", _SEC, "total", "École primaire"): 29.0,
    ("survival_rate", "primary", _SURV): 89.6,
    ("gross_intake_ratio_last_grade", "primary", _GIR): 83.6,
    ("transition_rate", "secondary", _TRANS): 75.9,
    ("gender_parity_index", "primary", _GPI.format(lvl="primary")): 1.0,
    ("gender_parity_index", "secondary", _GPI.format(lvl="secondary")): 0.8,
}
