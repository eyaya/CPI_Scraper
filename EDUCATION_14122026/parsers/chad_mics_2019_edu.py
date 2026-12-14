"""Chad MICS 2019 (MICS6-Tchad, INSEED with UNICEF) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Chad/
chad_mics_2019_final_report.pdf, INSEED's own file via Wayback), read in place
through `discover: shared_copy`. MICS6, French. Pages are prepared exactly as
the health module prepares them (`_prep`: titles normalised, suppressed cells,
"Total" letters; heading footnote letters dropped). Fieldwork 2019 -> period
2019.

Tables (all background characteristics as printed, 23 provinces); Masculin |
Féminin | Total column blocks are read as sex:
  LN.1.1   attendance to early childhood education, children 36-59 months
  LN.1.2   participation in organised learning (adjusted NAR, SDG 4.2.2),
           children age 5, + distribution by what they attend
  LN.2.3   primary (6-11): adjusted NAR, % attending pre-school, out of school --
           first page only (total, residence, province, age): its second page
           carries no title and cannot be attached to the table safely, so the
           education / functional-difficulty / religion / ethnicity / wealth rows
           are not emitted
  LN.2.6   upper secondary (16-18): adjusted NAR, % attending lower secondary /
           primary, out of school
  LN.2.7   gross intake to the last grade (primary, lower secondary), completion
           (primary 14-16, lower secondary 18-20, upper secondary 21-23),
           effective transition -- each with its own population column
  LN.2.8   gender parity indices of the adjusted NARs (the girls/boys/total NAR
           columns restate LN.2.3/2.4/2.6 and are not emitted)
PARTIAL TABLES: this report prints most continuation pages with no title, and
the MICS reader does not attach an untitled page to a table. LN.2.6, LN.2.7 and
LN.2.8 are therefore read up to their first page break only (16, 9 and 19 of
the 22 provinces; no education / wealth rows); LN.1.1's untitled second page
is given its title by a line substitution and is read in full.
School-age bands follow the completion-rate age groups the report prints
(three to five years above the last grade of each level).

NOT IN THIS ROUND: LN.2.4 (lower secondary) -- its header is split across a
page break with no title on the data pages, so it is not located; SR.6.1W/M literacy -- the extracted columns do not agree
with the header (the women's "% literate" reads 0.6 beside a 1.3 + 0.5 share
of literate categories), so the table is not read; LN.2.1/2.2/2.5, LN.3.x
(no schema topic); LN.4.x foundational skills.
"""
from __future__ import annotations

import re

from indicators.health.parsers import chad_mics_2019 as H
from indicators.health.parsers.mics_report import read_mics_pages

from ._edu_frc import TableSpec, ecol, parse_pages

SURVEY = "Chad MICS 2019"
PERIOD = "2019"
REFERENCE_PERIOD = "2019"

_H = {**H.FR_HEADINGS, **H.HEADINGS,
      "âge au début de l'année scolaire": "age",
      "âge au début de l'année scolaire (en années)": "age",
      "difficultés fonctionnelles de la mère": "mother_functional_difficulty",
      "difficultés fonctionnelles de l'enfant": "child_functional_difficulty",
      "milieu de residence": "residence",
      "réligion du chef de menage": "religion", "religion du chef de ménage": "religion",
      "ethnie du chef de ménage": "ethnicity"}

_ECE36 = "Children age 36-59 months"
_ECE5 = ("Children age 5 at the beginning of the school year "
         "(1 year younger than the official primary school entry age)")
_PRI = "Children of primary school age at the beginning of the school year (6-11 years)"
_LSEC = "Children of lower secondary school age at the beginning of the school year (12-15 years)"
_USEC = "Children of upper secondary school age at the beginning of the school year (16-18 years)"
_GPI = "Ratio of girls' to boys' adjusted net attendance ratio, {lvl} school age"
_SEXES = (("male", 0), ("female", 1), (None, 2))


def _by_sex(width, fields):
    cols = []
    for sex, b in _SEXES:
        for off, topic, level, cat in fields:
            cols.append(ecol(b * width + off, topic, level, cat, base=b * width + width - 1, sex=sex))
    return cols


SPECS = [
    TableSpec("LN.1.1", "Éducation de la petite enfance", 2,
              [ecol(0, "early_learning_participation", "pre_primary", base=1)],
              population=_ECE36, age_group="36-59 months"),
    TableSpec("LN.1.2", "Taux de participation à l'apprentissage organisé", 6,
              [ecol(0, "current_attendance", category="Programme d'éducation de la petite enfance",
                    base=5),
               ecol(1, "current_attendance", category="Enseignement primaire", base=5),
               ecol(2, "current_attendance",
                    category="Ni programme d'éducation de la petite enfance ni enseignement primaire",
                    base=5),
               ecol(4, "early_learning_participation", "pre_primary", base=5)],
              population=_ECE5, age_group="5"),
    TableSpec("LN.2.3", "Fréquentation scolaire et enfants non scolarisés", 12,
              _by_sex(4, [(0, "adjusted_net_attendance_rate", "primary", "Total"),
                          (1, "current_attendance", "all", "Préscolaire"),
                          (2, "out_of_school_rate", "primary", "Total")]),
              population=_PRI, age_group="6-11"),
    TableSpec("LN.2.6", "Fréquentation scolaire dans l'enseignement secondaire 2eme cycle", 15,
              _by_sex(5, [(0, "adjusted_net_attendance_rate", "upper_secondary", "Total"),
                          (1, "current_attendance", "all", "Secondaire 1er cycle"),
                          (2, "current_attendance", "all", "École primaire"),
                          (3, "out_of_school_rate", "upper_secondary", "Total")]),
              population=_USEC, age_group="16-18"),
    TableSpec("LN.2.7", "Taux brut d'admission, d'achèvement et de transition effective", 12,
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
]

# LN.2.6 prints its residence heading as "Région" (over Urbain / Rural).
FIXES = {
    "LN.2.6": {("Région", 1): "Milieu de résidence"},
    "LN.2.3": {
        # the age-11 row prints its label on the line below its numbers
        "59.0 0.1 40.9 1714 49.0 0.0 51.0 1628 54.1 0.1 45.8 3342":
            "11 59.0 0.1 40.9 1714 49.0 0.0 51.0 1628 54.1 0.1 45.8 3342",
        "11": None,
    },
}
# LN.1.1's second page carries no title: give it the table's title.
SUBS = [(r"^(Kanem 0\.1 446)$", r"Table LN.1.1: Éducation de la petite enfance\n\1")]


def _pages(path):
    pages = H._prep(read_mics_pages(path, lang="fr", **H.READ_KW))
    if getattr(H, "ROUND_LINES", None):
        pages = [H.ROUND_LINES(p) for p in pages]
    heads = _H
    return [[l[:-1] if (l[-1:] in "abcdef" and not re.search(r"\d", l)
                        and re.sub(r"\s+", " ", l[:-1].replace("’", "'")).strip().lower() in heads
                        and re.sub(r"\s+", " ", l.replace("’", "'")).strip().lower() not in heads)
             else l for l in p] for p in pages]


def parse(local_path: str):
    return parse_pages(_pages(local_path), SPECS, SURVEY, PERIOD, REFERENCE_PERIOD, kind="mics",
                       headings=_H, wrapped=H.WRAPPED, fixes=FIXES, subs=SUBS,
                       end_patterns=list(H.FR_END_PATTERNS) + list(H.END_PATTERNS)
                       + [r"^Indices de parité$"])


PARSERS = {"chad_mics_2019_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Chad/chad_mics_2019_final_report.pdf"
CHECKS = {
    ("early_learning_participation", "pre_primary", _ECE36): 1.0,
    ("early_learning_participation", "pre_primary", _ECE5): 0.8,
    ("adjusted_net_attendance_rate", "primary", _PRI): 43.0,
    ("out_of_school_rate", "primary", _PRI): 56.8,
    ("adjusted_net_attendance_rate", "primary", _PRI, "female"): 40.4,
    ("adjusted_net_attendance_rate", "upper_secondary", _USEC): 6.8,
    ("out_of_school_rate", "upper_secondary", _USEC): 63.6,
    ("completion_rate", "primary", "Children age 14-16 years"): 27.0,
    ("completion_rate", "lower_secondary", "Adolescents age 18-20 years"): 13.6,
    ("completion_rate", "upper_secondary", "Youth age 21-23 years"): 5.0,
    ("transition_rate", "lower_secondary",
     "Children who were in the last grade of primary school the previous year and are not "
     "repeating that grade in the current school year"): 90.2,
    ("gender_parity_index", "primary", _GPI.format(lvl="primary")): 0.9,
}
