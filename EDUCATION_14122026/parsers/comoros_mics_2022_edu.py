"""Comoros MICS 2022 (MICS6, INSEED) -> education rows.

"Union des Comores, Enquête par Grappes à Indicateurs Multiples MICS-2022,
Rapport des résultats de l'enquête" (November 2023): carried out by the
Institut National de la Statistique et des Etudes Economiques et
Démographiques (INSEED) with UNICEF -- the NSO is the implementing agency.
Fieldwork July-November 2022 -> period 2022. Pages read with the shared MICS
page reader (indicators/health/parsers/mics_report.read_mics_pages, French);
no health round exists for this survey, so no health clean-ups are applied.

Tables (French MICS6, same layout as Benin MICS 2021; every background
characteristic as printed -- "Ile" = Mwali / Ndzuwani / Ngazidja, with Moroni
and "Reste de Ngazidja" printed as sub-rows of Ngazidja; Masculin | Féminin |
Total column blocks read as sex). Official ages (report p. 240): primary 6-11,
lower secondary 12-15, upper secondary 16-18.
  SR.6.1W / SR.6.1M  % literate women / men 15-49 (published total only)
  LN.1.1   ECE attendance, children 36-59 months
  LN.1.2   participation in organised learning (adjusted NAR), age 5, + distribution
  LN.2.3 / LN.2.4 / LN.2.6  adjusted NAR, attendance at a lower level, out-of-school
  LN.2.7   gross intake to the last grade, completion and effective transition rates
  LN.2.8   gender parity indices of the adjusted NARs
  LN.4.1 / LN.4.2  foundational reading (French) / numeracy, children 7-14, + GPI
  LN.2.1   school readiness: first-graders who attended pre-school the year before
  LN.2.2   net intake rate to the first grade (children of entry age, 6)
NOT IN THIS ROUND: LN.2.5 age for grade,
LN.3.x school support (no schema topic).
"""
from __future__ import annotations

from ._frwest_edu import HEADING_LETTER, TableSpec, _split_nums, ecol, parse_pages

SURVEY = "Comoros MICS 2022"
PERIOD = "2022"
REFERENCE_PERIOD = "2022"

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
    # 7 distribution columns, Total, % literate, N
    TableSpec("SR.6.1W", "Alphabétisation (femmes)", 10, [ecol(8, "literacy_rate", base=9)],
              population="Women age 15-49", sex="female", age_group="15-49"),
    TableSpec("SR.6.1M", "Alphabétisation (hommes)", 10, [ecol(8, "literacy_rate", base=9)],
              population="Men age 15-49", sex="male", age_group="15-49"),
    TableSpec("LN.1.1", "Éducation de la petite enfance", 2,
              [ecol(0, "early_learning_participation", "pre_primary", base=1)],
              population=_ECE36, age_group="36-59 months"),
    TableSpec("LN.1.2", "Taux de participation à l'apprentissage organisé", 6,
              [ecol(0, "current_attendance", category="Early childhood education programme", base=5),
               ecol(1, "current_attendance", category="Primary school", base=5),
               ecol(2, "current_attendance",
                    category="Not attending early childhood education or primary school", base=5),
               ecol(4, "early_learning_participation", "pre_primary", base=5)],
              population=_ECE5, age_group="5"),
    TableSpec("LN.2.1", "Préparation à l'école", 2,
              [ecol(0, "school_readiness", "primary", base=1)],
              population="Children attending the first grade of primary school",
              age_group="Total"),
    TableSpec("LN.2.2", "Entrée à l'école primaire", 2,
              [ecol(0, "net_intake_rate_first_grade", "primary", base=1)],
              population="Children of primary school entry age at the beginning of the school year",
              age_group="6"),
    TableSpec("LN.2.3", "Fréquentation de l'école primaire et enfants non scolarisés", 12,
              _by_sex(4, [(0, "adjusted_net_attendance_rate", "primary", "Total"),
                          (1, "current_attendance", "all", "Early childhood education"),
                          (2, "out_of_school_rate", "primary", "Total")]),
              population=_PRI, age_group="6-11"),
    TableSpec("LN.2.4", "Fréquentation scolaire dans le premier cycle du secondaire", 12,
              _by_sex(4, [(0, "adjusted_net_attendance_rate", "lower_secondary", "Total"),
                          (1, "current_attendance", "all", "Primary school"),
                          (2, "out_of_school_rate", "lower_secondary", "Total")]),
              population=_LSEC, age_group="12-15"),
    TableSpec("LN.2.6", "Fréquentation scolaire dans le second cycle du secondaire", 15,
              _by_sex(5, [(0, "adjusted_net_attendance_rate", "upper_secondary", "Total"),
                          (1, "current_attendance", "all", "Lower secondary school"),
                          (2, "current_attendance", "all", "Primary school"),
                          (3, "out_of_school_rate", "upper_secondary", "Total")]),
              population=_USEC, age_group="16-18"),
    TableSpec("LN.2.7", "Taux brut d'admission, taux d'achèvement et taux de transition effective", 12,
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
    TableSpec("LN.4.1", "Compétences en lecture", 17,
              [ecol(3, "foundational_reading", base=4, sex="male"),
               ecol(8, "foundational_reading", base=9, sex="female"),
               ecol(13, "foundational_reading", base=16),
               ecol(14, "gender_parity_index",
                    population="Ratio of girls' to boys' foundational reading skills, children age 7-14 years")],
              population=_READ, age_group="7-14"),
    TableSpec("LN.4.2", "Compétences en mathématiques", 19,
              [ecol(4, "foundational_numeracy", base=5, sex="male"),
               ecol(10, "foundational_numeracy", base=11, sex="female"),
               ecol(16, "foundational_numeracy", base=18),
               ecol(17, "gender_parity_index",
                    population="Ratio of girls' to boys' foundational numeracy skills, children age 7-14 years")],
              population=_READ, age_group="7-14"),
]

HEADINGS = {"ile": "region", "île": "region", "age (en mois)": "age", "âge (en mois)": "age",
            "age": "age", "âge": "age", "sexe": "sex",
            "âge au début de l'année scolaire (en années)": "age",
            "âge de l'enfant au début de l'année scolaire": "age",
            "difficultés fonctionnelles de la mère": "mother_functional_difficulty",
            "difficultés fonctionnelles (âge 18-49 ans)": "functional_difficulty",
            "difficultés fonctionnelles de l'enfant (âge 2-4 ans)": "functional_difficulty",
            "difficultés fonctionnelles de l'enfant (âge 5-17 ans)": "functional_difficulty",
            "difficultés fonctionnelles de l'enfant": "functional_difficulty"}
# The engine reads a digit glued to a letter as a footnote mark, so CP1/CP2,
# CE1/CE2, CM1/CM2 would collapse to CP/CE/CM; SUBS space the digit, RELABEL
# restores the printed spelling.
_GRADES = {f"{g} {d}": f"{g}{d}" for g in ("CP", "CE", "CM") for d in ("1", "2")}
RELABEL: dict = {"SR.6.1W": {"15-241": "15-24"}, "SR.6.1M": {"15-241": "15-24"},
                 "LN.4.1": {"6B": "6", "7-82.5": "7-8", "Classe 2-33.6": "Classe 2-3", **_GRADES},
                 "LN.4.2": {"6A": "6", "7-82.5": "7-8", "Classe 2-33.6": "Classe 2-3", **_GRADES}}
# LN.2.6, mother's education "Supérieur", girls out of school prints "(,0)" -- a
# decimal-comma zero (78.4 + 18.8 + 2.8 + 0.0 = 100); read as (0.0)
FIXES: dict = {"LN.2.6": {
    "Supérieur (64.9) (18.1) (2.6) (14.4) 36 (78.4) (18.8) (2.8) (,0) 39 71.9 18.5 2.7 6.9 75":
    "Supérieur (64.9) (18.1) (2.6) (14.4) 36 (78.4) (18.8) (2.8) (0.0) 39 71.9 18.5 2.7 6.9 75"}}
SUBS = [HEADING_LETTER,
        (r"^(C[PEM])([12]) (?=[\d(*])", r"\1 \2 "),
        (r"^Total\d[\d,]* (?=[\d(])", "Total "),   # footnote marks glued to Total ("Total1,4")
        # the running footer ("Couverture de l'échantillon et caractéristiques des
        # répondants| page 41") would be taken for the "caractéristiques" header line
        (r"^.*\|\s*page \d+\s*$", ""),
        # a lettered footnote naming the "caractéristique de base" (LN.2.x, note C)
        # would likewise be read as the header line
        (r"^[A-Z] .*caract[ée]ristique.*$", ""),
        # a heading with two footnote letters ("Niveau d'instruction de la mère B,C")
        (r"^(\D+?) [A-E](?:,[A-E])+$", r"\1"),
        # continuation pages repeat the title with "(suite)": make it identical so
        # the pages form one run
        (r"^(Tableau [A-Z]{2}\.[\d.]+[A-Z]?:.*?)\s*\(suite\)\s*$", r"\1")]
END = [r"(?i)^[a-zé ]+ \| page \d+$"]


# Row labels whose last word wraps BELOW the numbers line with a capital letter
# ("Reste de 33.3 ..." / "Ngazidja", "Préscolaire / 23.6 ..." / "Primaire",
# "Premier cycle du 65.2 ..." / "secondaire"): join_around only re-joins a label
# printed on BOTH sides of a numbers-only line. Typography only.
_TAILS = {"Ngazidja", "Primaire", "secondaire"}


def _join_tails(pages):
    out = []
    for pg in pages:
        new = []
        for ln in pg:
            if ln.strip() in _TAILS and new:
                txt, nums = _split_nums(new[-1])
                if txt and len(nums) >= 2 and not txt.endswith(ln.strip()):
                    new[-1] = f"{txt} {ln.strip()} {' '.join(nums)}"
                    continue
            new.append(ln)
        out.append(new)
    return out


def _drop_parity_blocks(pages):
    """Drop a table's closing "Indices de parité" block (poorest/richest,
    rural/urban, functional-difficulty ratios of the table's own rate) up to
    the footnotes: not background-characteristic rows (END ends a table there
    too, but a block printed alone on a continuation page has no rows above it
    to end)."""
    out = []
    for pg in pages:
        i = next((k for k, ln in enumerate(pg) if ln.strip() in ("Indices de parité", "Indice de parité")), None)
        if i is None:
            out.append(pg)
            continue
        j = next((k for k in range(i, len(pg)) if pg[k].startswith("1 Indicateur")), len(pg))
        out.append(pg[:i] + pg[j:])
    return out


def parse(local_path: str):
    from indicators.health.parsers.mics_report import read_mics_pages
    raw = read_mics_pages(local_path, lang="fr")
    # "(*)" -> "*" first, so a wrapped label's numbers line splits cleanly
    pages = _drop_parity_blocks(_join_tails([[ln.replace("(*)", "*") for ln in pg] for pg in raw]))
    return parse_pages(pages, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD, kind="mics",
                       headings=HEADINGS, relabel=RELABEL, fixes=FIXES, subs=SUBS,
                       end_patterns=END, rejoin=True)


PARSERS = {"comoros_mics_2022_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Comoros/comoros_mics_2022_final_report.pdf"
CHECKS = {
    ("literacy_rate", "all", "Women age 15-49", "female"): 67.1,
    ("school_readiness", "primary", "Children attending the first grade of primary school"): 47.5,
    ("net_intake_rate_first_grade", "primary",
     "Children of primary school entry age at the beginning of the school year"): 62.2,
    ("literacy_rate", "all", "Men age 15-49", "male"): 72.6,
    ("early_learning_participation", "pre_primary", _ECE36): 31.1,
    ("early_learning_participation", "pre_primary", _ECE5): 77.1,
    ("adjusted_net_attendance_rate", "primary", _PRI): 87.7,
    ("out_of_school_rate", "primary", _PRI): 10.6,
    ("adjusted_net_attendance_rate", "lower_secondary", _LSEC): 62.3,
    ("out_of_school_rate", "lower_secondary", _LSEC): 12.3,
    ("adjusted_net_attendance_rate", "upper_secondary", _USEC): 39.4,
    ("out_of_school_rate", "upper_secondary", _USEC): 25.1,
    ("gross_intake_ratio_last_grade", "primary",
     "Children of the official age for the last grade of primary school"): 105.9,
    ("completion_rate", "primary", "Children age 14-16 years"): 81.5,
    ("completion_rate", "lower_secondary", "Adolescents age 18-20 years"): 59.9,
    ("completion_rate", "upper_secondary", "Youth age 21-23 years"): 36.7,
    ("gender_parity_index", "primary", _GPI.format(lvl="primary")): 1.05,
    ("foundational_reading", "all", _READ): 25.6,
    ("foundational_numeracy", "all", _READ): 25.5,
}
