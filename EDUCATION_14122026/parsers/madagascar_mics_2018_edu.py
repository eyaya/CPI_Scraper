"""Madagascar MICS 2018 (INSTAT with UNICEF) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/
Madagascar/madagascar_mics_2018_final_report.pdf, INSTAT's own file), read in
place through `discover: shared_copy`. MICS6, French, two printed pages per
PDF sheet: pages are built with the health module's own reader (`_pages`:
spreads split, soft hyphens and wrapped headings joined, untitled half-sheets
given their table title). Fieldwork 2018 -> period 2018.

Tables (all background characteristics as printed, 22 regions); Masculin |
Féminin | Total column blocks are read as sex:
  SR.6.1W / SR.6.1M  literacy of women / men 15-49: distribution (no schooling /
                     primary x literate / illiterate, secondary or more) + %
                     literate
  LN.1.1   attendance to early childhood education, children 36-59 months (LN.1)
  LN.1.2   participation in organised learning (adjusted NAR, SDG 4.2.2),
           children age 5, + distribution by what they attend
  LN.2.3   primary (6-10): adjusted NAR (LN.5a), % attending pre-school, out of
           school. The block prints five numbers under four legible headings; the
           2nd ("ne fréquentant pas l'école ou le préscolaire") and 4th columns are
           identical in every row; the 4th is read as the out-of-school rate (the
           MICS6 order) and the 2nd is not emitted.
  LN.2.4   lower secondary (11-14): adjusted NAR, % attending primary, out of school
  LN.2.6   upper secondary (15-17): adjusted NAR, % attending lower secondary /
           primary, out of school
  LN.2.7   gross intake to the last grade (primary, lower secondary), completion
           (primary, lower and upper secondary), effective transition -- each with
           its own population column, as printed
  LN.2.8   gender parity indices of the adjusted NARs (its girls/boys/total NAR
           columns restate LN.2.3/2.4/2.6 and are not emitted)

NOT IN THIS ROUND: LN.2.1 school readiness, LN.2.2 entry, LN.2.5 age for grade,
LN.3.x support for learning (no schema topic); LN.4.x foundational skills
(printed separately for Malagasy and for Malagasy-or-French, on mirrored
half-sheets that do not split cleanly).
"""
from __future__ import annotations

from indicators.health.parsers.madagascar_mics_2018 import END_PATTERNS, HEADINGS, WRAPPED, _pages

from ._edu_frc import TableSpec, ecol, parse_pages

SURVEY = "Madagascar MICS 2018"
PERIOD = "2018"
REFERENCE_PERIOD = "2018"

_H = {**HEADINGS,
      "âge au début de l'année scolaire (en années)": "age",
      "difficultés fonctionnelles de la mère": "mother_functional_difficulty",
      "difficultés fonctionnelles de l'enfant": "child_functional_difficulty",
      "les difficultés fonctionnelles de la mère": "mother_functional_difficulty",
      "âge (en mois)": "age", "region": "region"}

# LN.2.6 prints its residence heading as a second "Région" (over Urbain / Rural).
FIXES = {"LN.2.6": {("Région", 1): "Milieu de résidence"}}
# The age heading is glued to its first row ("... (en années) 15 6.0 ..."): split.
SUBS = [(r"^(Âge au début de l'année scolaire \(en années\)) (?=\d)", r"\1\n"),
        # LN.2.3: the same heading hyphen-wrapped ("... sco-" / "laire (en années) 6 66.0 ...")
        (r"^Âge au début de l'année sco-$", "Âge au début de l'année scolaire (en années)"),
        (r"^laire \(en années\) (?=\d)", "")]
# Footnote digit glued to the youth age band.
RELABEL = {"SR.6.1W": {"15-241": "15-24"}, "SR.6.1M": {"15-241": "15-24"}}

_ECE36 = "Children age 36-59 months"
_ECE5 = ("Children age 5 at the beginning of the school year "
         "(1 year younger than the official primary school entry age)")
_PRI = "Children of primary school age at the beginning of the school year (6-10 years)"
_LSEC = "Children of lower secondary school age at the beginning of the school year (11-14 years)"
_USEC = "Children of upper secondary school age at the beginning of the school year (15-17 years)"
_GPI = "Ratio of girls' to boys' adjusted net attendance ratio, {lvl} school age"
_SEXES = (("male", 0), ("female", 1), (None, 2))
_LIT = ["Aucun - alphabétisé(e)", "Aucun - analphabète", "Primaire - alphabétisé(e)",
        "Primaire - analphabète", "Secondaire ou plus"]


def _by_sex(width, fields):
    cols = []
    for sex, b in _SEXES:
        for off, topic, level, cat in fields:
            cols.append(ecol(b * width + off, topic, level, cat, base=b * width + width - 1, sex=sex))
    return cols


def _literacy(table, title, sex, pop):
    cols = [ecol(i, "literacy_status", category=c, base=7) for i, c in enumerate(_LIT)]
    cols.append(ecol(6, "literacy_rate", base=7))
    return TableSpec(table, title, 8, cols, population=pop, sex=sex, age_group="15-49")


SPECS = [
    _literacy("SR.6.1W", "Alphabétisation (femmes)", "female", "Women age 15-49"),
    _literacy("SR.6.1M", "Alphabétisation (hommes)", "male", "Men age 15-49"),
    TableSpec("LN.1.1", "Éducation de la petite enfance", 2,
              [ecol(0, "early_learning_participation", "pre_primary", base=1)],
              population=_ECE36, age_group="36-59 months"),
    TableSpec("LN.1.2", "Taux de participation à l'apprentissage organisé", 6,
              [ecol(0, "current_attendance", category="Programme d'éducation préscolaire", base=5),
               ecol(1, "current_attendance", category="École primaire", base=5),
               ecol(2, "current_attendance",
                    category="Ni programme d'éducation préscolaire ni école primaire", base=5),
               ecol(4, "early_learning_participation", "pre_primary", base=5)],
              population=_ECE5, age_group="5"),
    TableSpec("LN.2.3", "Fréquentation de l'école primaire et enfants non scolarisés", 15,
              _by_sex(5, [(0, "adjusted_net_attendance_rate", "primary", "Total"),
                          (2, "current_attendance", "all", "Préscolaire"),
                          (3, "out_of_school_rate", "primary", "Total")]),
              population=_PRI, age_group="6-10"),
    TableSpec("LN.2.4", "Fréquentation scolaire dans le premier cycle du secondaire", 12,
              _by_sex(4, [(0, "adjusted_net_attendance_rate", "lower_secondary", "Total"),
                          (1, "current_attendance", "all", "École primaire"),
                          (2, "out_of_school_rate", "lower_secondary", "Total")]),
              population=_LSEC, age_group="11-14"),
    TableSpec("LN.2.6", "Fréquentation scolaire dans le second cycle du secondaire", 15,
              _by_sex(5, [(0, "adjusted_net_attendance_rate", "upper_secondary", "Total"),
                          (1, "current_attendance", "all", "Premier cycle du secondaire"),
                          (2, "current_attendance", "all", "École primaire"),
                          (3, "out_of_school_rate", "upper_secondary", "Total")]),
              population=_USEC, age_group="15-17"),
    TableSpec("LN.2.7", "Taux brut d'admission, taux d'achèvement et taux de transition", 12,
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


def parse(local_path: str):
    return parse_pages(_pages(local_path), SPECS, SURVEY, PERIOD, REFERENCE_PERIOD, kind="mics",
                       headings=_H, wrapped=WRAPPED, fixes=FIXES, subs=SUBS, relabel=RELABEL,
                       end_patterns=list(END_PATTERNS) + [r"^\d+ [Ii]ndicateur MICS",
                                                       # LN.2.8 closes with a wealth / area / orphan parity
                                                       # block (SDG 4.5.1, not gender parity): not read
                                                       r"^Indices de parité$"])


PARSERS = {"madagascar_mics_2018_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Madagascar/madagascar_mics_2018_final_report.pdf"
CHECKS = {
    ("literacy_rate", "all", "Women age 15-49", "female"): 60.1,
    ("literacy_rate", "all", "Men age 15-49", "male"): 62.0,
    ("early_learning_participation", "pre_primary", _ECE36): 14.9,
    ("early_learning_participation", "pre_primary", _ECE5): 59.4,
    ("adjusted_net_attendance_rate", "primary", _PRI): 76.1,
    ("out_of_school_rate", "primary", _PRI): 21.8,
    ("adjusted_net_attendance_rate", "lower_secondary", _LSEC): 27.2,
    ("out_of_school_rate", "lower_secondary", _LSEC): 35.6,
    ("adjusted_net_attendance_rate", "upper_secondary", _USEC): 12.8,
    ("out_of_school_rate", "upper_secondary", _USEC): 65.7,
    ("completion_rate", "primary", "Children age 14-16 years"): 55.9,
    ("completion_rate", "lower_secondary", "Adolescents age 17-19 years"): 26.4,
    ("completion_rate", "upper_secondary", "Youth age 20-22 years"): 15.3,
    ("gender_parity_index", "primary", _GPI.format(lvl="primary")): 1.07,
}
