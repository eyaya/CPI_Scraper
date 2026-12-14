"""Benin MICS 2021-22 (MICS6, INStaD) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Benin/
benin_mics_2021_final_report.pdf, INStaD's own file via its Wayback `id_`
capture), read in place through `discover: shared_copy` with the health
module's MICS page reader (rotated tables turned upright). Fieldwork 2021-2022
-> period 2021, reference_period "2021/22".

Tables (MICS6, French), all background characteristics as printed; Garçons |
Filles | Total column blocks are read as sex:
  SR.6.1W / SR.6.1M  % literate, women / men 15-49 (only the published total %
                     literate is emitted: the distribution mixes attainment and
                     reading ability in one header, as in Ghana MICS 2017)
  LN.1.1   attendance to early childhood education, children 36-59 months
  LN.1.2   participation rate in organised learning (adjusted NAR), age 5, +
           distribution
  LN.2.3   primary (6-11): adjusted NAR, % attending pre-primary, out-of-school
  LN.2.4   lower secondary (12-15): adjusted NAR, % attending primary, out-of-school
  LN.2.6   upper secondary (16-18): adjusted NAR, % attending lower secondary
           (Fondamental 2), % attending primary, out-of-school
  LN.2.7   gross intake rate to the last grade (primary, lower secondary),
           completion rates (primary 14-16, lower secondary 18-20, upper
           secondary 21-23), effective transition rate -- each with its own
           population column
  LN.2.8   gender parity indices of the adjusted NARs (its girls/boys/total NAR
           columns restate LN.2.3/2.4/2.6 and are not emitted)
  LN.4.1 / LN.4.2  foundational reading (in French) / numeracy skills, children
           7-14, by sex, + their gender parity index

Typography (no figure changed): labels printed around their numbers line are
re-joined (_frwest_edu.join_around, rejoin=True) -- without it the shared MICS
reader ended LN.2.3-LN.2.8 and SR.6.1W silently after the first such row; grade
labels CE1..CM2 and age labels with glued footnotes are restored (RELABEL); the
trailing "Indice(s) de parité" blocks and the running page footer end a table.

NOT IN THIS ROUND: LN.2.1 school readiness, LN.2.2 primary entry, LN.2.5 age for
grade, LN.3.x parental involvement (no schema topic).
"""
from __future__ import annotations

from ._frwest_edu import HEADING_LETTER, TableSpec, ecol, mics_health_pages, parse_pages

SURVEY = "Benin MICS 2021"
PERIOD = "2021"
REFERENCE_PERIOD = "2021/22"

_ECE36 = "Children age 36-59 months"
_ECE5 = ("Children age 5 at the beginning of the school year "
         "(1 year younger than the official primary school entry age)")
_PRI = "Children of primary school age at the beginning of the school year (6-11 years)"
_LSEC = "Children of lower secondary school age at the beginning of the school year (12-15 years)"
_USEC = "Children of upper secondary school age at the beginning of the school year (16-18 years)"
_GPI = "Ratio of girls' to boys' adjusted net attendance ratio, {lvl} school age"
_READ = "Children age 7-14 years"
_SEXES = (("male", 0), ("female", 1), (None, 2))


def _by_sex(width, fields):
    cols = []
    for sex, b in _SEXES:
        for off, topic, level, cat in fields:
            cols.append(ecol(b * width + off, topic, level, cat, base=b * width + width - 1, sex=sex))
    return cols


SPECS = [
    # 6 distribution columns, Total, % literate, N
    TableSpec("SR.6.1W", "Alphabétisation (femmes)", 9, [ecol(7, "literacy_rate", base=8)],
              population="Women age 15-49", sex="female", age_group="15-49"),
    TableSpec("SR.6.1M", "Alphabétisation (hommes)", 9, [ecol(7, "literacy_rate", base=8)],
              population="Men age 15-49", sex="male", age_group="15-49"),
    TableSpec("LN.1.1", "L'éducation de la petite enfance", 2,
              [ecol(0, "early_learning_participation", "pre_primary", base=1)],
              population=_ECE36, age_group="36-59 months"),
    TableSpec("LN.1.2", "Taux de participation à l'apprentissage organisé", 6,
              [ecol(0, "current_attendance", category="Early childhood education programme", base=5),
               ecol(1, "current_attendance", category="Primary school", base=5),
               ecol(2, "current_attendance",
                    category="Not attending early childhood education or primary school", base=5),
               ecol(4, "early_learning_participation", "pre_primary", base=5)],
              population=_ECE5, age_group="5"),
    TableSpec("LN.2.3", "Fréquentation scolaire des enfants en âge d'aller à l'école primaire", 12,
              _by_sex(4, [(0, "adjusted_net_attendance_rate", "primary", "Total"),
                          (1, "current_attendance", "all", "Early childhood education"),
                          (2, "out_of_school_rate", "primary", "Total")]),
              population=_PRI, age_group="6-11"),
    TableSpec("LN.2.4", "Fréquentation scolaire des enfants en âge de fréquenter le premier cycle", 12,
              _by_sex(4, [(0, "adjusted_net_attendance_rate", "lower_secondary", "Total"),
                          (1, "current_attendance", "all", "Primary school"),
                          (2, "out_of_school_rate", "lower_secondary", "Total")]),
              population=_LSEC, age_group="12-15"),
    TableSpec("LN.2.6", "Fréquentation scolaire des enfants en âge de fréquenter le second cycle", 15,
              _by_sex(5, [(0, "adjusted_net_attendance_rate", "upper_secondary", "Total"),
                          (1, "current_attendance", "all", "Lower secondary school"),
                          (2, "current_attendance", "all", "Primary school"),
                          (3, "out_of_school_rate", "upper_secondary", "Total")]),
              population=_USEC, age_group="16-18"),
    TableSpec("LN.2.7", "Taux bruts d'admission, d'achèvement et de transition effective", 12,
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
                    population="Adolescents age 18-20 years", age_group="18-20"),
               ecol(10, "completion_rate", "upper_secondary", base=11,
                    population="Youth age 21-23 years", age_group="21-23")],
              population="(per column)"),
    TableSpec("LN.2.8", "Indices de parité", 12,
              [ecol(3, "gender_parity_index", "primary", population=_GPI.format(lvl="primary")),
               ecol(7, "gender_parity_index", "lower_secondary",
                    population=_GPI.format(lvl="lower secondary")),
               ecol(11, "gender_parity_index", "upper_secondary",
                    population=_GPI.format(lvl="upper secondary"))],
              population="(per column)"),
    # per sex: 90% words, 3 literal, 2 inferential, foundational, N; total block:
    # 4 skills + GPI + % book not available in the appropriate language + N
    TableSpec("LN.4.1", "Compétences fondamentales en lecture", 17,
              [ecol(3, "foundational_reading", base=4, sex="male"),
               ecol(8, "foundational_reading", base=9, sex="female"),
               ecol(13, "foundational_reading", base=16),
               ecol(14, "gender_parity_index",
                    population="Ratio of girls' to boys' foundational reading skills, children age 7-14 years")],
              population=_READ, age_group="7-14"),
    # per sex: number reading, discrimination, addition, pattern, foundational, N;
    # total block: 5 + GPI + N
    TableSpec("LN.4.2", "Compétences en calcul", 19,
              [ecol(4, "foundational_numeracy", base=5, sex="male"),
               ecol(10, "foundational_numeracy", base=11, sex="female"),
               ecol(16, "foundational_numeracy", base=18),
               ecol(17, "gender_parity_index",
                    population="Ratio of girls' to boys' foundational numeracy skills, children age 7-14 years")],
              population=_READ, age_group="7-14"),
]

HEADINGS = {"âge de l'enfant au début de l'année scolaire": "age"}
# The engine reads a digit glued to a letter as a footnote mark, so the grade labels
# CE1/CE2/CM1/CM2 would all come out as "CE"/"CM" and collide; "CP-CE1" also carries
# glued footnotes "3,6". SUBS space the grade digit so it survives; RELABEL restores
# the printed spelling.
_GRADES = {"CE 1": "CE1", "CE 2": "CE2", "CM 1": "CM1", "CM 2": "CM2", "CP-CE 1": "CP-CE1"}
# "7-82.5" = age 7-8 with footnote marks 2,5 (read as a decimal); "6A"/"6B" = age 6
# with a footnote letter; "15-241" = the youth literacy row 15-24 with footnote 1.
RELABEL: dict = {"SR.6.1W": {"15-241": "15-24"}, "SR.6.1M": {"15-241": "15-24"},
                 "LN.4.1": {"6B": "6", "7-82.5": "7-8", **_GRADES},
                 "LN.4.2": {"6A": "6", "7-82.5": "7-8", **_GRADES}}
FIXES: dict = {}
SUBS = [HEADING_LETTER,
        (r"^Total\d[\d,]* (?=[\d(])", "Total "),   # footnote marks glued to Total ("Total1,4")
        (r"^(C[EM])([12]) (?=[\d(*])", r"\1 \2 "),
        (r"^CP-CE13,6 (?=[\d(*])", "CP-CE 1 ")]
# a trailing "Indices de parité" block (girls/boys, poorest/richest, rural/urban
# ratios of the table's own rate) closes several tables: not part of the
# background-characteristic rows, so the table ends there
END = [r"^Indices? de parité$", r"(?i)^[a-zé ]+ \| page \d+$"]   # + the running page footer "APPRENDRE | page 180"


def parse(local_path: str):
    pages, mod = mics_health_pages("benin_mics_2021", local_path)
    return parse_pages(pages, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD, kind="mics",
                       headings={**mod.HEADINGS, **HEADINGS}, relabel=RELABEL, fixes=FIXES, subs=SUBS,
                       end_patterns=END, rejoin=True)


PARSERS = {"benin_mics_2021_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Benin/benin_mics_2021_final_report.pdf"
CHECKS = {
    ("literacy_rate", "all", "Women age 15-49", "female"): 32.5,
    ("literacy_rate", "all", "Men age 15-49", "male"): 51.9,
    ("early_learning_participation", "pre_primary", _ECE36): 12.7,
    ("early_learning_participation", "pre_primary", _ECE5): 59.9,
    ("adjusted_net_attendance_rate", "primary", _PRI): 75.3,
    ("out_of_school_rate", "primary", _PRI): 24.5,
    ("adjusted_net_attendance_rate", "lower_secondary", _LSEC): 36.7,
    ("out_of_school_rate", "lower_secondary", _LSEC): 39.5,
    ("adjusted_net_attendance_rate", "upper_secondary", _USEC): 18.5,
    ("out_of_school_rate", "upper_secondary", _USEC): 60.8,
    ("gross_intake_ratio_last_grade", "primary",
     "Children of the official age for the last grade of primary school"): 62.6,
    ("completion_rate", "primary", "Children age 14-16 years"): 51.9,
    ("completion_rate", "lower_secondary", "Adolescents age 18-20 years"): 25.4,
    ("completion_rate", "upper_secondary", "Youth age 21-23 years"): 12.5,
    ("gender_parity_index", "primary", _GPI.format(lvl="primary")): 0.94,
    ("foundational_reading", "all", _READ): 14.2,
    ("foundational_numeracy", "all", _READ): 17.0,
}
