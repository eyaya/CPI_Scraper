"""DR Congo MICS-Palu 2017-18 (INS with UNICEF) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/
DR_Congo/drc_mics_2017_final_report.pdf, UNICEF's MICS copy -- labelled
fallback in the health descriptor), read in place through `discover:
shared_copy`. MICS6, French; pages prepared with the health module's own
reader (`_pages`). Fieldwork 2017-2018 -> period 2017, reference_period
"2017/18".

Levels: primaire (6-11), secondaire 1er cycle (12-13), secondaire 2e cycle
(14-17) -- the single-year age rows LN.2.3/2.4/2.6 print. LN.2.7's completion
age groups (14-16, 17-19, 20-22) are kept as printed.

Tables (all background characteristics as printed); Masculin | Féminin | Total
column blocks are read as sex:
  SR.6.1W / SR.6.1M  literacy of women / men 15-49: distribution (pre-primary or
                     none x literate / illiterate, primary x literate / illiterate,
                     secondary 1st / 2nd cycle, higher) + % literate
  LN.1.1   participation in a pre-school programme, children 36-59 months
  LN.1.2   participation in organised learning (adjusted NAR, SDG 4.2.2), age 5,
           + distribution
  LN.2.3   primary: adjusted NAR, % attending pre-school, out of school
  LN.2.4   lower secondary: adjusted NAR and out of school. Its middle column is
           headed "Fréquentent un programme d'enseignement préscolaire" (the LN.2.3
           heading repeated) but holds about half the age group -- the children
           still in primary: with a misprinted heading it is not emitted.
  LN.2.6   upper secondary: adjusted NAR, % attending lower secondary / primary,
           out of school
  LN.2.7   gross intake to the last grade, completion, effective transition
  LN.2.8   gender parity indices of the adjusted NARs

NOT IN THIS ROUND: LN.2.1/2.2/2.5, LN.3.x (no schema topic); LN.4.x.
"""
from __future__ import annotations

from indicators.health.parsers.drc_mics_2017 import END_PATTERNS, HEADINGS, WRAPPED, _pages

from ._edu_frc import TableSpec, ecol, parse_pages

SURVEY = "DR Congo MICS 2017"
PERIOD = "2017"
REFERENCE_PERIOD = "2017/18"

_H = {**HEADINGS,
      "âge au début de l'année scolaire": "age",
      "âge au début de l’année scolaire": "age",
      "difficultés fonctionnelles de la mère": "mother_functional_difficulty",
      "difficultés fonctionnelles de l'enfant": "child_functional_difficulty",
      "difficultés fonctionnelles de l’enfant": "child_functional_difficulty",
      "statut d’orphelin": "orphanhood", "statut d'orphelin": "orphanhood"}

# LN.2.6 prints the mother's "Secondaire 1er cycle" / "Secondaire 2e cycle" rows with
# the cycle on the line below the numbers: the label is rejoined.
FIXES = {"LN.2.6": {
    "Secondaire 33.8 29.6 19.4 17.0 452 33.4 32.2 16.9 17.5 408 33.6 30.8 18.3 17.2 860":
        "Secondaire 1er cycle 33.8 29.6 19.4 17.0 452 33.4 32.2 16.9 17.5 408 33.6 30.8 18.3 17.2 860",
    "1er cycle": None,
    "Secondaire 53.2 28.7 9.6 8.5 882 53.8 24.1 6.3 15.8 1125 53.6 26.1 7.7 12.6 2007":
        "Secondaire 2e cycle 53.2 28.7 9.6 8.5 882 53.8 24.1 6.3 15.8 1125 53.6 26.1 7.7 12.6 2007",
    ("2e cycle", 2): None,
    # "Aucune" / "Information" and the three-line functional-difficulty labels
    "Aucune 42.7 14.9 10.2 32.2 836 27.5 10.9 5.3 56.4 1091 34.1 12.6 7.4 45.9 1928":
        "Aucune information 42.7 14.9 10.2 32.2 836 27.5 10.9 5.3 56.4 1091 34.1 12.6 7.4 45.9 1928",
    "Information": None,
    "A au moins": None,
    "N’a aucune": None,
    "fonctionnelle": None,
    "une difficulté 27.9 26.2 30.1 15.8 134 31.4 25.3 15.0 28.4 208 30.0 25.6 20.9 23.4 343":
        "A au moins une difficulté fonctionnelle 27.9 26.2 30.1 15.8 134 31.4 25.3 15.0 28.4 208 30.0 25.6 20.9 23.4 343",
    "difficulté 32.7 26.4 20.5 20.4 2053 33.2 25.7 18.0 23.1 2174 33.0 26.0 19.2 21.8 4227":
        "N'a aucune difficulté fonctionnelle 32.7 26.4 20.5 20.4 2053 33.2 25.7 18.0 23.1 2174 33.0 26.0 19.2 21.8 4227",
    "une difficulté 21.2 27.1 23.8 27.9 208 32.1 18.7 14.7 34.5 270 27.4 22.3 18.7 31.6 478":
        "A au moins une difficulté fonctionnelle 21.2 27.1 23.8 27.9 208 32.1 18.7 14.7 34.5 270 27.4 22.3 18.7 31.6 478",
    "difficulté 38.3 24.4 14.8 22.5 1326 31.9 18.7 10.0 39.3 2129 34.4 20.9 11.8 32.9 3455":
        "N'a aucune difficulté fonctionnelle 38.3 24.4 14.8 22.5 1326 31.9 18.7 10.0 39.3 2129 34.4 20.9 11.8 32.9 3455",
}}

_ECE36 = "Children age 36-59 months"
_ECE5 = ("Children age 5 at the beginning of the school year "
         "(1 year younger than the official primary school entry age)")
_PRI = "Children of primary school age at the beginning of the school year (6-11 years)"
_LSEC = "Children of lower secondary school age at the beginning of the school year (12-13 years)"
_USEC = "Children of upper secondary school age at the beginning of the school year (14-17 years)"
_GPI = "Ratio of girls' to boys' adjusted net attendance ratio, {lvl} school age"
_SEXES = (("male", 0), ("female", 1), (None, 2))
_LIT = ["Pré-primaire ou aucun - alphabétisé(e)", "Pré-primaire ou aucun - analphabète",
        "Primaire - alphabétisé(e)", "Primaire - analphabète", "Secondaire 1er cycle",
        "Secondaire 2e cycle", "Supérieur"]


def _by_sex(width, fields):
    cols = []
    for sex, b in _SEXES:
        for off, topic, level, cat in fields:
            cols.append(ecol(b * width + off, topic, level, cat, base=b * width + width - 1, sex=sex))
    return cols


def _literacy(table, title, sex, pop):
    cols = [ecol(i, "literacy_status", category=c, base=9) for i, c in enumerate(_LIT)]
    cols.append(ecol(8, "literacy_rate", base=9))
    return TableSpec(table, title, 10, cols, population=pop, sex=sex, age_group="15-49")


SPECS = [
    _literacy("SR.6.1W", "Alphabétisation (femmes)", "female", "Women age 15-49"),
    _literacy("SR.6.1M", "Alphabétisation (hommes)", "male", "Men age 15-49"),
    TableSpec("LN.1.1", "Éducation de la petite enfance", 2,
              [ecol(0, "early_learning_participation", "pre_primary", base=1)],
              population=_ECE36, age_group="36-59 months"),
    TableSpec("LN.1.2", "Taux de participation à l’apprentissage organisé", 6,
              [ecol(0, "current_attendance", category="Programme d'enseignement préscolaire", base=5),
               ecol(1, "current_attendance", category="Enseignement primaire", base=5),
               ecol(2, "current_attendance",
                    category="Ni programme d'enseignement préscolaire ni enseignement primaire",
                    base=5),
               ecol(4, "early_learning_participation", "pre_primary", base=5)],
              population=_ECE5, age_group="5"),
    TableSpec("LN.2.3", "Fréquentation scolaire et enfants non scolarisés", 12,
              _by_sex(4, [(0, "adjusted_net_attendance_rate", "primary", "Total"),
                          (1, "current_attendance", "all", "Préscolaire"),
                          (2, "out_of_school_rate", "primary", "Total")]),
              population=_PRI, age_group="6-11"),
    TableSpec("LN.2.4", "Fréquentation scolaire du secondaire 1er cycle", 12,
              _by_sex(4, [(0, "adjusted_net_attendance_rate", "lower_secondary", "Total"),
                          (2, "out_of_school_rate", "lower_secondary", "Total")]),
              population=_LSEC, age_group="12-13"),
    TableSpec("LN.2.6", "Fréquentation scolaire du secondaire 2ème cycle", 15,
              _by_sex(5, [(0, "adjusted_net_attendance_rate", "upper_secondary", "Total"),
                          (1, "current_attendance", "all", "Secondaire 1er cycle"),
                          (2, "current_attendance", "all", "École primaire"),
                          (3, "out_of_school_rate", "upper_secondary", "Total")]),
              population=_USEC, age_group="14-17"),
    TableSpec("LN.2.7", "Taux brut d’admission, d’achèvement et de transition effective", 12,
              [ecol(0, "gross_intake_ratio_last_grade", "primary", base=1,
                    population="Children of the official age for the last grade of primary school"),
               ecol(2, "completion_rate", "primary", base=3,
                    population="Children age 14-16 years", age_group="14-16"),
               ecol(4, "transition_rate", "lower_secondary", base=5,
                    population="Children who were in the last grade of primary school the previous "
                               "year and are not repeating that grade in the current school year"),
               ecol(6, "gross_intake_ratio_last_grade", "lower_secondary", base=7,
                    population="Children of the official age for the last grade of lower secondary school"),
               ecol(8, "completion_rate", "lower_secondary", base=9,
                    population="Adolescents age 17-19 years", age_group="17-19"),
               ecol(10, "completion_rate", "upper_secondary", base=11,
                    population="Youth age 20-22 years", age_group="20-22")],
              population="(per column)"),
    TableSpec("LN.2.8", "Indices de parité", 12,
              [ecol(3, "gender_parity_index", "primary", population=_GPI.format(lvl="primary")),
               ecol(7, "gender_parity_index", "lower_secondary",
                    population=_GPI.format(lvl="lower secondary")),
               ecol(11, "gender_parity_index", "upper_secondary",
                    population=_GPI.format(lvl="upper secondary"))],
              population="(per column)"),
]


# The age heading glued to its first row ("Âge au début de l'année scolaire 14 ...").
SUBS = [(r"^(Âge au début de l.année scolaire) (?=\d)", r"\1\n")]


RELABEL = {"SR.6.1W": {"15-241": "15-24"}, "SR.6.1M": {"15-241": "15-24"}}


def parse(local_path: str):
    return parse_pages(_pages(local_path), SPECS, SURVEY, PERIOD, REFERENCE_PERIOD, kind="mics",
                       headings=_H, wrapped=WRAPPED, fixes=FIXES, subs=SUBS, relabel=RELABEL,
                       end_patterns=list(END_PATTERNS) + [r"^Indices de parité$"])


PARSERS = {"drc_mics_2017_edu": parse}
SOURCE_FILE = "indicators/health/source_data/DR_Congo/drc_mics_2017_final_report.pdf"
CHECKS = {
    ("literacy_rate", "all", "Women age 15-49", "female"): 60.4,
    ("literacy_rate", "all", "Men age 15-49", "male"): 80.8,
    ("early_learning_participation", "pre_primary", _ECE36): 5.1,
    ("early_learning_participation", "pre_primary", _ECE5): 43.0,
    ("adjusted_net_attendance_rate", "primary", _PRI): 78.2,
    ("out_of_school_rate", "primary", _PRI): 21.6,
    ("adjusted_net_attendance_rate", "lower_secondary", _LSEC): 31.7,
    ("out_of_school_rate", "lower_secondary", _LSEC): 16.6,
    ("adjusted_net_attendance_rate", "upper_secondary", _USEC): 34.1,
    ("out_of_school_rate", "upper_secondary", _USEC): 28.2,
    ("completion_rate", "primary", "Children age 14-16 years"): 66.7,
    ("completion_rate", "lower_secondary", "Adolescents age 17-19 years"): 54.4,
    ("completion_rate", "upper_secondary", "Youth age 20-22 years"): 31.1,
    ("gender_parity_index", "primary", _GPI.format(lvl="primary")): 0.98,
}
