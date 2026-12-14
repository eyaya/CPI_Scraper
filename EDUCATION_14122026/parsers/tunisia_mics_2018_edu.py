"""Tunisia MICS 2018 (MICS6, INS with UNICEF) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/
Tunisia/tunisia_mics_2018_final_report.pdf, UNICEF's MICS copy -- labelled
fallback in the health descriptor), read in place through `discover:
shared_copy`. MICS6, French; pages prepared with the health module's own
clean-up (`_prepare`). Fieldwork March - May 2018 -> period 2018.

Geography: as in health, the report's 7 "régions" (District Tunis, Nord-Est,
Nord-Ouest, Centre-Est, Centre-Ouest, Sud-Est, Sud-Ouest) are statistical
regions grouping the 24 governorates, so they are kept as breakdown `zone`.

Levels: primaire (6-11), collège = lower secondary (12-14), lycée = upper
secondary (15-17), matching the completion-rate age groups the report prints
(14-16, 17-19, 20-22).

Tables (all background characteristics as printed); Masculin | Féminin |
Total column blocks are read as sex:
  SR.6.1M  literacy of men 15-49: distribution (pre-primary or
                     none x literate / illiterate, primary x literate / illiterate,
                     secondary, higher) + % literate
  LN.1.1   attendance to pre-school education, children 36-59 months
  LN.1.2   participation in organised learning (adjusted NAR, SDG 4.2.2), age 5,
           + distribution
  LN.2.3   primary: adjusted NAR, % attending pre-school, out of school (the
           "pre-school or out of school" sum column is not emitted)
  LN.2.4   collège: adjusted NAR, % attending primary, % in vocational training,
           out of school
  LN.2.6   lycée: adjusted NAR, % attending collège / primary / vocational
           training, out of school (the "missing" column is not emitted)
  LN.2.7   gross intake to the last grade, completion, effective transition
  LN.2.8   gender parity indices of the adjusted NARs

NOT IN THIS ROUND: SR.6.1W (women's literacy) -- the reader does not locate
its body (its header runs into the "15-49 ans" digits); LN.2.1/2.2/2.5, LN.3.x (no schema topic); LN.4.x.
"""
from __future__ import annotations

from indicators.health.parsers.tunisia_mics_2018 import END_PATTERNS, HEADINGS, WRAPPED, _prepare
from indicators.health.parsers.mics_report import read_mics_pages

from ._edu_frc import TableSpec, ecol, parse_pages

SURVEY = "Tunisia MICS 2018"
PERIOD = "2018"
REFERENCE_PERIOD = "2018"

_H = {**HEADINGS,
      "âge en mois": "age", "instruction de la mère": "education",
      "l’éducation de la mère": "education", "l'éducation de la mère": "education",
      "difficultés fonctionnelles de la mère": "mother_functional_difficulty",
      "les difficultés fonctionnelles de la mère": "mother_functional_difficulty",
      "difficultés fonctionnelles de l'enfant": "child_functional_difficulty"}

_ECE36 = "Children age 36-59 months"
_ECE5 = ("Children age 5 at the beginning of the school year "
         "(1 year younger than the official primary school entry age)")
_PRI = "Children of primary school age at the beginning of the school year (6-11 years)"
_LSEC = "Children of collège (lower secondary) school age at the beginning of the school year (12-14 years)"
_USEC = "Children of lycée (upper secondary) school age at the beginning of the school year (15-17 years)"
_GPI = "Ratio of girls' to boys' adjusted net attendance ratio, {lvl} school age"
_SEXES = (("male", 0), ("female", 1), (None, 2))
_LIT = ["Pré-primaire ou aucun - alphabétisé(e)", "Pré-primaire ou aucun - analphabète",
        "Primaire - alphabétisé(e)", "Primaire - analphabète", "Secondaire", "Supérieur"]


def _by_sex(width, fields):
    cols = []
    for sex, b in _SEXES:
        for off, topic, level, cat in fields:
            cols.append(ecol(b * width + off, topic, level, cat, base=b * width + width - 1, sex=sex))
    return cols


def _literacy(table, title, sex, pop):
    cols = [ecol(i, "literacy_status", category=c, base=8) for i, c in enumerate(_LIT)]
    cols.append(ecol(7, "literacy_rate", base=8))
    return TableSpec(table, title, 9, cols, population=pop, sex=sex, age_group="15-49")


SPECS = [
    _literacy("SR.6.1M", "Alphabétisation (Hommes)", "male", "Men age 15-49"),
    TableSpec("LN.1.1", "Éducation de la petite enfance", 2,
              [ecol(0, "early_learning_participation", "pre_primary", base=1)],
              population=_ECE36, age_group="36-59 months"),
    TableSpec("LN.1.2", "Taux de participation à l'apprentissage formel", 6,
              [ecol(0, "current_attendance", category="Programme d'éducation préscolaire", base=5),
               ecol(1, "current_attendance", category="Enseignement primaire", base=5),
               ecol(2, "current_attendance",
                    category="Ni programme d'éducation préscolaire ni enseignement primaire", base=5),
               ecol(4, "early_learning_participation", "pre_primary", base=5)],
              population=_ECE5, age_group="5"),
    TableSpec("LN.2.3", "Fréquentation de l’école primaire et enfants non scolarisés", 15,
              _by_sex(5, [(0, "adjusted_net_attendance_rate", "primary", "Total"),
                          (1, "current_attendance", "all", "Préscolaire"),
                          (2, "out_of_school_rate", "primary", "Total")]),
              population=_PRI, age_group="6-11"),
    TableSpec("LN.2.4", "Fréquentation scolaire dans le secondaire 1er cycle", 15,
              _by_sex(5, [(0, "adjusted_net_attendance_rate", "lower_secondary", "Total"),
                          (1, "current_attendance", "all", "École primaire"),
                          (2, "current_attendance", "tvet", "Formation professionnelle"),
                          (3, "out_of_school_rate", "lower_secondary", "Total")]),
              population=_LSEC, age_group="12-14"),
    TableSpec("LN.2.6", "Fréquentation scolaire dans l'enseignement secondaire 2eme cycle", 21,
              _by_sex(7, [(0, "adjusted_net_attendance_rate", "upper_secondary", "Total"),
                          (1, "current_attendance", "all", "Collège"),
                          (2, "current_attendance", "all", "École primaire"),
                          (3, "current_attendance", "tvet", "Formation professionnelle"),
                          (4, "out_of_school_rate", "upper_secondary", "Total")]),
              population=_USEC, age_group="15-17"),
    TableSpec("LN.2.7", "Taux brut d'admission, d'achèvement et de transition effective", 12,
              [ecol(0, "gross_intake_ratio_last_grade", "primary", base=1,
                    population="Children of the official age for the last grade of primary school"),
               ecol(2, "completion_rate", "primary", base=3,
                    population="Children age 14-16 years", age_group="14-16"),
               ecol(4, "transition_rate", "lower_secondary", base=5,
                    population="Children who were in the last grade of primary school the previous "
                               "year and are not repeating that grade in the current school year"),
               ecol(6, "gross_intake_ratio_last_grade", "lower_secondary", base=7,
                    population="Children of the official age for the last grade of collège"),
               ecol(8, "completion_rate", "lower_secondary", base=9,
                    population="Adolescents age 17-19 years", age_group="17-19"),
               ecol(10, "completion_rate", "upper_secondary", base=11,
                    population="Youth age 20-22 years", age_group="20-22")],
              population="(per column)"),
    TableSpec("LN.2.8", "Indices de parité", 12,
              [ecol(3, "gender_parity_index", "primary", population=_GPI.format(lvl="primary")),
               ecol(7, "gender_parity_index", "lower_secondary",
                    population=_GPI.format(lvl="collège")),
               ecol(11, "gender_parity_index", "upper_secondary",
                    population=_GPI.format(lvl="lycée"))],
              population="(per column)"),
]

FIXES = {"LN.2.6": {("Région", 1): "Milieu de résidence",
                    "Les Difficultés fonctionnelles de la": "Les Difficultés fonctionnelles de la mère",
                    "mère": None}}


def _zone(r):
    if r["breakdown"] == "region":
        r.update(breakdown="zone", geography="Total country")
    return r


def parse(local_path: str):
    pages = _prepare(read_mics_pages(local_path, lang="fr"))
    return parse_pages(pages, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD, kind="mics",
                       headings=_H, wrapped=WRAPPED, fixes=FIXES, post=[_zone],
                       end_patterns=list(END_PATTERNS) + [r"^Indices de parité$", r"^\d+ [Ii]ndicateur MICS"])


PARSERS = {"tunisia_mics_2018_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Tunisia/tunisia_mics_2018_final_report.pdf"
CHECKS = {
    ("literacy_rate", "all", "Men age 15-49", "male"): 89.8,
    ("early_learning_participation", "pre_primary", _ECE36): 50.6,
    ("early_learning_participation", "pre_primary", _ECE5): 90.3,
    ("adjusted_net_attendance_rate", "primary", _PRI): 96.9,
    ("out_of_school_rate", "primary", _PRI): 2.8,
    ("adjusted_net_attendance_rate", "lower_secondary", _LSEC): 82.0,
    ("out_of_school_rate", "lower_secondary", _LSEC): 7.4,
    ("adjusted_net_attendance_rate", "upper_secondary", _USEC): 59.3,
    ("out_of_school_rate", "upper_secondary", _USEC): 26.8,
    ("completion_rate", "primary", "Children age 14-16 years"): 95.0,
    ("completion_rate", "lower_secondary", "Adolescents age 17-19 years"): 74.2,
    ("completion_rate", "upper_secondary", "Youth age 20-22 years"): 48.7,
    ("gender_parity_index", "upper_secondary", _GPI.format(lvl="lycée")): 1.37,
}
