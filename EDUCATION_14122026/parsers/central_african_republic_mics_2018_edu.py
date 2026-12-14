"""Central African Republic MICS 2018-19 (MICS6-RCA, ICASEES with UNICEF) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/
Central_African_Republic/central_african_republic_mics_2018_final_report.pdf,
UNICEF's MICS copy -- labelled fallback in the health descriptor), read in
place through `discover: shared_copy`. MICS6, French; pages prepared with the
health module's own reader (`_pages`). Fieldwork 2018-2019 -> period 2018,
reference_period "2018/19".

CAR's levels are named "fondamental 1" (primary, 6-11), "fondamental 2" (lower
secondary, 12-15) and "secondaire" (upper secondary, 16-18), mapped to the
schema's primary / lower_secondary / upper_secondary; the age bands follow the
completion-rate groups the report prints (14-16, 18-20, 21-23).

Tables (all background characteristics as printed); Masculin | Féminin | Total
column blocks are read as sex:
  SR.6.1W / SR.6.1M  % literate, women / men 15-49 (only the published total %:
                     the distribution header does not assign its columns safely)
  LN.1.1   attendance to pre-school education, children 36-59 months
  LN.1.2   participation in organised learning (adjusted NAR, SDG 4.2.2), age 5,
           + distribution by what they attend
  LN.2.3   fondamental 1: adjusted NAR, % attending pre-school, out of school
  LN.2.4   fondamental 2: adjusted NAR and out of school. Its middle column is
           headed "Fréquentant le fondamental 2" but completes the row to 100 with
           the other two, i.e. it is the share attending fondamental 1: given the
           misprinted heading it is not emitted.
  LN.2.6   secondary (2nd cycle): adjusted NAR, % attending fondamental 2 /
           fondamental 1, out of school
  LN.2.7   gross intake to the last grade, completion, effective transition
  LN.2.8   gender parity indices of the adjusted NARs

NOT IN THIS ROUND: LN.2.1/2.2/2.5, LN.3.x (no schema topic); LN.4.x
foundational skills.
"""
from __future__ import annotations

from indicators.health.parsers.central_african_republic_mics_2018 import (END_PATTERNS, HEADINGS,
                                                                          WRAPPED, _pages)

from ._edu_frc import TableSpec, ecol, parse_pages

SURVEY = "Central African Republic MICS 2018"
PERIOD = "2018"
REFERENCE_PERIOD = "2018/19"

_H = {**HEADINGS,
      "âge au début de l'année scolaire": "age",
      "difficultés fonctionnelles de la mère": "mother_functional_difficulty",
      "difficultés fonctionnelles de l'enfant": "child_functional_difficulty",
      "milieu de residence": "residence",
      "difficultés fonctionnelles de la mère/gardienne de l'enfant": "mother_functional_difficulty",
      "niveau d'instruction de la mère": "education",
      "statut d'orphelin": "orphanhood"}
# labels wrapped downwards ("Pas de difficulté" / "fonctionnelle", "Préscolaire ou" / "aucun")
_WRAPPED = set(WRAPPED) | {"pas de difficulté", "a des difficultés", "préscolaire ou",
                             "secondaire ou"}

_ECE36 = "Children age 36-59 months"
_ECE5 = ("Children age 5 at the beginning of the school year "
         "(1 year younger than the official primary school entry age)")
_PRI = "Children of fondamental 1 (primary) school age at the beginning of the school year (6-11 years)"
_LSEC = ("Children of fondamental 2 (lower secondary) school age at the beginning of the school "
         "year (12-15 years)")
_USEC = "Children of secondary (2nd cycle) school age at the beginning of the school year (16-18 years)"
_GPI = "Ratio of girls' to boys' adjusted net attendance ratio, {lvl} school age"
_SEXES = (("male", 0), ("female", 1), (None, 2))


def _by_sex(width, fields):
    cols = []
    for sex, b in _SEXES:
        for off, topic, level, cat in fields:
            cols.append(ecol(b * width + off, topic, level, cat, base=b * width + width - 1, sex=sex))
    return cols


SPECS = [
    # 7 distribution columns, Total, % literate, N
    TableSpec("SR.6.1W", "Alphabétisation (Femmes)", 10, [ecol(8, "literacy_rate", base=9)],
              population="Women age 15-49", sex="female", age_group="15-49"),
    TableSpec("LN.1.1", "Education préscolaire", 2,
              [ecol(0, "early_learning_participation", "pre_primary", base=1)],
              population=_ECE36, age_group="36-59 months"),
    TableSpec("LN.1.2", "Taux de participation à l'apprentissage organisé", 6,
              [ecol(0, "current_attendance", category="Programme d'éducation préscolaire", base=5),
               ecol(1, "current_attendance", category="Enseignement fondamental 1", base=5),
               ecol(2, "current_attendance",
                    category="Ni programme d'éducation préscolaire ni enseignement fondamental 1",
                    base=5),
               ecol(4, "early_learning_participation", "pre_primary", base=5)],
              population=_ECE5, age_group="5"),
    TableSpec("LN.2.3", "Fréquentation scolaire et enfants non scolarisés", 12,
              _by_sex(4, [(0, "adjusted_net_attendance_rate", "primary", "Total"),
                          (1, "current_attendance", "all", "Préscolaire"),
                          (2, "out_of_school_rate", "primary", "Total")]),
              population=_PRI, age_group="6-11"),
    TableSpec("LN.2.4", "Fréquentation du fondamental 2", 12,
              _by_sex(4, [(0, "adjusted_net_attendance_rate", "lower_secondary", "Total"),
                          (2, "out_of_school_rate", "lower_secondary", "Total")]),
              population=_LSEC, age_group="12-15"),
    TableSpec("LN.2.6", "Fréquentation scolaire dans l'enseignement secondaire", 15,
              _by_sex(5, [(0, "adjusted_net_attendance_rate", "upper_secondary", "Total"),
                          (1, "current_attendance", "all", "Fondamental 2"),
                          (2, "current_attendance", "all", "Fondamental 1"),
                          (3, "out_of_school_rate", "upper_secondary", "Total")]),
              population=_USEC, age_group="16-18"),
    TableSpec("LN.2.7", "Taux brut d'admission, d'achèvement et de transition effective", 12,
              [ecol(0, "gross_intake_ratio_last_grade", "primary", base=1,
                    population="Children of the official age for the last grade of fondamental 1"),
               ecol(2, "completion_rate", "primary", base=3,
                    population="Children age 14-16 years", age_group="14-16"),
               ecol(4, "transition_rate", "lower_secondary", base=5,
                    population="Children who were in the last grade of fondamental 1 the previous "
                               "year and are not repeating that grade in the current school year"),
               ecol(6, "gross_intake_ratio_last_grade", "lower_secondary", base=7,
                    population="Children of the official age for the last grade of fondamental 2"),
               ecol(8, "completion_rate", "lower_secondary", base=9,
                    population="Adolescents age 18-20 years", age_group="18-20"),
               ecol(10, "completion_rate", "upper_secondary", base=11,
                    population="Youth age 21-23 years", age_group="21-23")],
              population="(per column)"),
    TableSpec("LN.2.8", "Indices de parité", 12,
              [ecol(3, "gender_parity_index", "primary", population=_GPI.format(lvl="fondamental 1")),
               ecol(7, "gender_parity_index", "lower_secondary",
                    population=_GPI.format(lvl="fondamental 2")),
               ecol(11, "gender_parity_index", "upper_secondary",
                    population=_GPI.format(lvl="secondary"))],
              population="(per column)"),
]

# LN.2.7 wraps "N'a aucune / difficulté / fonctionnelle" over three lines: the
# two tail lines are dropped and the label restored by RELABEL.
FIXES = {"LN.2.7": {"difficulté": None, "fonctionnelle": None}}
RELABEL = {"LN.2.7": {"N'a aucune": "N'a aucune difficulté fonctionnelle"}}

# a bracketed footnote on the national row ("Ensemble [3]")
SUBS = [(r"^Ensemble \[\d\] (?=[\d(])", "Ensemble "),
        # bracketed footnote letters on headings and labels ("... de la mère [A]")
        (r" \[[A-Z]\]$", "")]


def parse(local_path: str):
    return parse_pages(_pages(local_path), SPECS, SURVEY, PERIOD, REFERENCE_PERIOD, kind="mics",
                       headings=_H, wrapped=_WRAPPED, subs=SUBS, fixes=FIXES, relabel=RELABEL,
                       end_patterns=list(END_PATTERNS) + [r"^Indices de parité$"])


PARSERS = {"central_african_republic_mics_2018_edu": parse}
SOURCE_FILE = ("indicators/health/source_data/Central_African_Republic/"
               "central_african_republic_mics_2018_final_report.pdf")
CHECKS = {
    ("literacy_rate", "all", "Women age 15-49", "female"): 24.9,
    ("early_learning_participation", "pre_primary", _ECE36): 6.3,
    ("early_learning_participation", "pre_primary", _ECE5): 42.9,
    ("adjusted_net_attendance_rate", "primary", _PRI): 72.8,
    ("out_of_school_rate", "primary", _PRI): 26.5,
    ("adjusted_net_attendance_rate", "lower_secondary", _LSEC): 13.3,
    ("out_of_school_rate", "lower_secondary", _LSEC): 24.2,
    ("adjusted_net_attendance_rate", "upper_secondary", _USEC): 5.4,
    ("out_of_school_rate", "upper_secondary", _USEC): 48.8,
    ("completion_rate", "primary", "Children age 14-16 years"): 26.8,
    ("completion_rate", "lower_secondary", "Adolescents age 18-20 years"): 12.3,
    ("completion_rate", "upper_secondary", "Youth age 21-23 years"): 6.2,
    ("gender_parity_index", "primary", _GPI.format(lvl="fondamental 1")): 0.91,
}
