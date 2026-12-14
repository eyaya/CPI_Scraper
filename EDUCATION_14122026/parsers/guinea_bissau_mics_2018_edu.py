"""Guinea-Bissau MICS6 2018-19 final report (INE) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/
Guinea_Bissau/guinea_bissau_mics_2018_final_report.pdf, INE's own copy on
stat-guinebissau.com), read in place through `discover: shared_copy`.
Fieldwork 2018-2019 -> period 2018, reference_period "2018-19". Portuguese
report with a decimal point and point-thousands: read with lang="en" after the
health indicator's shared Guinea-Bissau page preparation
(indicators/health/parsers/guinea_bissau_mics_common.prepare, unchanged), which
joins point-thousands, normalises "TABELA ..." titles and rejoins wrapped labels.

Tables (MICS6, all background characteristics as printed: residence, 9
regions, age, mother's education, functional difficulties, ethnicity of the
household head, wealth quintile):
  SR.6.1W / SR.6.1M  % literate (women / men 15-49; the 15-24 row is the youth
                     literacy indicator SR.2)
  LN.1.1   attendance of early childhood education, children 36-59 months
  LN.1.2   participation in organised learning (adjusted NAR, SDG 4.2.2) at age 5
           + the distribution by what the child attends
  LN.2.3 / LN.2.4 / LN.2.6  adjusted net attendance rate, attendance of the
           level below, and out-of-school rate, by sex, for primary (6-11),
           lower secondary (12-14) and upper secondary (15-17)
  LN.2.7   gross intake ratio to the last grade (primary, lower secondary),
           completion rates (primary 14-16, lower secondary 17-19, upper
           secondary 20-22) and effective transition rate to lower secondary
  LN.2.8   gender parity indices of the adjusted NARs (the NARs themselves are
           LN.2.3-2.6's and are not read again)
  LN.4.1 / LN.4.2  foundational reading / numeracy skills, children 7-14, by
           sex, + their gender parity index

Typography handled in FIXES (no figure is changed; the age heading glued to its
first row, "Idade no início do ano letivo 6 46.5 ...", is split by the shared
preparation once that heading is known): the trailing "Índices de paridade" blocks of LN.4.1 / LN.4.2
(wealth, area, functional-difficulty ratios -- not gender parity, no schema
topic) are dropped. Suppressed cells ("*") are not emitted; parenthesised
figures carry the caution flag.

NOT EMITTED, deliberately: LN.2.7's row "Sem Informação [B]" under the mother's
functional difficulties -- the PDF prints counts larger than the national total
(8,830 against 1,202) and a transition rate of 544.1, so the row is corrupt in
the publication itself.
NOT IN THIS ROUND: the SR.6.1 distribution columns (literate / illiterate by
level) -- only % literate is emitted, as for Ghana MICS 2017; LN.2.1 / 2.2
(school readiness, primary entry), LN.2.5 (age for grade) and LN.3.x (learning
support) are not schema topics.
"""
from __future__ import annotations

from indicators.health.parsers.guinea_bissau_mics_2018 import FULL as _GB_FULL
from indicators.health.parsers.guinea_bissau_mics_2018 import HEADINGS as _GB_HEADINGS
from indicators.health.parsers.guinea_bissau_mics_2018 import LABEL_BELOW as _GB_LABEL_BELOW
from indicators.health.parsers.guinea_bissau_mics_2018 import REGIONS as _GB_REGIONS
from indicators.health.parsers.guinea_bissau_mics_common import prepare
from indicators.health.parsers.mics_report import read_mics_pages

from . import _survey_edu as E
from ._survey_edu import TableSpec, ecol

SURVEY = "Guinea-Bissau MICS 2018-19"
PERIOD = "2018"
REFERENCE_PERIOD = "2018-19"

HEADINGS = {
    **_GB_HEADINGS,
    "idade no início do ano letivo": "age",
    "dificuldades funcionais": "functional_difficulty",
    "dificuldades funcionais da mãe": "mother_functional_difficulty",
    "dificuldades funcionais da mãe (18-49 anos de idade)": "mother_functional_difficulty",
    "dificuldades funcionais da criança (5-17 anos de idade)": "child_functional_difficulty",
    "frequência escolar": "school_attendance",
}
END_PATTERNS = [r"^.*\|\s*[Pp]ágina\s*\d+\s*$", r"^[Pp]ágina\s*\d+"]

_ECE36 = "Children age 36-59 months"
_ECE5 = ("Children age 5 at the beginning of the school year "
         "(1 year younger than the official primary school entry age)")
_PRI = "Children of primary school age at the beginning of the school year (6-11 years)"
_LSEC = "Children of lower secondary school age at the beginning of the school year (12-14 years)"
_USEC = "Children of upper secondary school age at the beginning of the school year (15-17 years)"
_GPI = "Ratio of girls' to boys' adjusted net attendance ratio, {lvl} school age"
_GPI_LEARN = "Ratio of girls' to boys' share with foundational {skill} skills, children age 7-14"
_SEXES = (("male", 0), ("female", 1), (None, 2))


def _by_sex(width, fields):
    """Columns for Masculino | Feminino | Total blocks of `width` numbers each,
    the block's last number being its count."""
    cols = []
    for sex, b in _SEXES:
        for off, topic, level, cat in fields:
            cols.append(ecol(b * width + off, topic, level, cat, base=b * width + width - 1, sex=sex))
    return cols


SPECS = [
    # 8 distribution columns, Total, % literate, N
    TableSpec("SR.6.1W", "ALFABETIZAÇÃO (MULHERES)", 11, [ecol(9, "literacy_rate", base=10)],
              population="Women age 15-49", sex="female", age_group="15-49"),
    # 9 distribution columns, Total, % literate, N
    TableSpec("SR.6.1M", "ALFABETIZAÇÃO (HOMENS)", 12, [ecol(10, "literacy_rate", base=11)],
              population="Men age 15-49", sex="male", age_group="15-49"),
    TableSpec("LN.1.1", "EDUCAÇÃO DA PEQUENA INFÂNCIA", 2,
              [ecol(0, "early_learning_participation", "pre_primary", base=1)],
              population=_ECE36, age_group="36-59 months"),
    # ECE programme, primary, neither, Total, adjusted NAR, N
    TableSpec("LN.1.2", "TAXA DE PARTICIPAÇÃO NA APREENDIZAGEM ORGANIZADA", 6,
              [ecol(0, "current_attendance", category="Programa de educação infantil", base=5),
               ecol(1, "current_attendance", category="Ensino primário", base=5),
               ecol(2, "current_attendance",
                    category="Não frequenta um programa de educação infantil ou ensino primário", base=5),
               ecol(4, "early_learning_participation", "pre_primary", base=5)],
              population=_ECE5, age_group="5"),
    # per sex: adjusted NAR, % attending ECE, % out of school, N
    TableSpec("LN.2.3", "FREQUÊNCIA ESCOLAR DO NÍVEL PRIMÁRIO", 12,
              _by_sex(4, [(0, "adjusted_net_attendance_rate", "primary", "Total"),
                          (1, "current_attendance", "all", "Educação infantil"),
                          (2, "out_of_school_rate", "primary", "Total")]),
              population=_PRI, age_group="6-11"),
    # per sex: adjusted NAR, % attending primary, % out of school, N
    TableSpec("LN.2.4", "FREQUÊNCIA NO ENSINO SECUNDÁRIO INFERIOR", 12,
              _by_sex(4, [(0, "adjusted_net_attendance_rate", "lower_secondary", "Total"),
                          (1, "current_attendance", "all", "Ensino primário"),
                          (2, "out_of_school_rate", "lower_secondary", "Total")]),
              population=_LSEC, age_group="12-14"),
    # per sex: adjusted NAR, % lower secondary, % primary, % out of school, N
    TableSpec("LN.2.6", "FREQUÊNCIA NO ENSINO SECUNDÁRIO SUPERIOR", 15,
              _by_sex(5, [(0, "adjusted_net_attendance_rate", "upper_secondary", "Total"),
                          (1, "current_attendance", "all", "Ensino secundário inferior"),
                          (2, "current_attendance", "all", "Ensino primário"),
                          (3, "out_of_school_rate", "upper_secondary", "Total")]),
              population=_USEC, age_group="15-17"),
    # GIR primary, N | primary completion, N | transition, N | GIR lower sec, N |
    # lower sec completion, N | upper sec completion, N
    TableSpec("LN.2.7", "PROPORÇÃO DA RENDA BRUTA, TAXA DE CONCLUSÃO", 12,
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
    # per level: girls, boys, total adjusted NAR, GPI
    TableSpec("LN.2.8", "ÍNDICES DE PARIDADE NA EDUCAÇÃO", 12,
              [ecol(3, "gender_parity_index", "primary", population=_GPI.format(lvl="primary")),
               ecol(7, "gender_parity_index", "lower_secondary",
                    population=_GPI.format(lvl="lower secondary")),
               ecol(11, "gender_parity_index", "upper_secondary",
                    population=_GPI.format(lvl="upper secondary"))],
              population="(per column)"),
    # per sex: read 90%, 3 literal, 2 inferential, foundational, N; total block adds
    # GPI and "% book not available in appropriate language" before N
    TableSpec("LN.4.1", "COMPETÊNCIAS NA LEITURA", 17,
              [ecol(3, "foundational_reading", base=4, sex="male"),
               ecol(8, "foundational_reading", base=9, sex="female"),
               ecol(13, "foundational_reading", base=16),
               ecol(14, "gender_parity_index", population=_GPI_LEARN.format(skill="reading"),
                    age_group="7-14")],
              population="Children age 7-14 years", age_group="7-14"),
    # per sex: number reading, discrimination, addition, pattern, foundational, N;
    # total block adds the GPI before N
    TableSpec("LN.4.2", "COMPETÊNCIAS EM CÁLCULO", 19,
              [ecol(4, "foundational_numeracy", base=5, sex="male"),
               ecol(10, "foundational_numeracy", base=11, sex="female"),
               ecol(16, "foundational_numeracy", base=18),
               ecol(17, "gender_parity_index", population=_GPI_LEARN.format(skill="numeracy"),
                    age_group="7-14")],
              population="Children age 7-14 years", age_group="7-14"),
]

# Added 2026-12-12: LN.2.1 school readiness (% of first-year pupils who attended
# pre-school the previous year) and LN.2.2 primary entry (net intake rate).
_READY = "Children attending the first grade of primary school"
_ENTRY = "Children of primary school entry age"
SPECS += [
    TableSpec("LN.2.1", "PREPARAÇÃO PARA ESCOLA", 2,
              [ecol(0, "school_readiness", "primary", base=1)], population=_READY),
    TableSpec("LN.2.2", "ENTRADA NA ESCOLA PRIMÁRIA", 2,
              [ecol(0, "net_intake_rate_first_grade", "primary", base=1)], population=_ENTRY),
]

SUBS = [
    # footnote marks after the Total label ("Total [3]", "Total [1] [4]")
    (r"^Total(?: \[\d\])+ (?=[\d(*])", "Total "),
    # LN.4.2 prints the ethnicity heading with a trailing comma, which hides it
    (r"^(Etnia do Chefe do Agregado Familiar),$", r"\1"),
]
# footnote marks printed after a row label ("15-24 [1]", "Básico 3 [4]",
# "Sem informação[B]"): typography, removed from the label as printed
_FOOT = r"\s*\[[0-9A-Z]\]$"

_PARITY_TAIL = {
    "Índices de paridade": None, "Riqueza": None, "Área": None,
    "Dificuldades funcionais": None,
}
FIXES = {
    # the caption's second line ends in years and is read as a data row
    "LN.1.1": {"MICS6, Guiné-Bissau, 2018 - 2019": None},
    "LN.2.1": {"no ano anterior, MICS6, Guiné-Bissau, 2018 - 2019": None},
    "LN.2.2": {"MICS6, Guiné-Bissau, 2018 - 2019": None},
    "LN.2.7": {
        "Sem Informação [B] 72.0 8,830 31.9 23,883 77.3 6,311 544.1 8,770 19.8 22,662 10.4 21,108": None,
    },
    "LN.2.8": {
        # trailing wealth / area / orphanhood ratios (not gender parity, no schema topic)
        "Riqueza": None, "Área": None, "Orfandade": None,
        "Mais pobre/Mais Rico1 0.7 0.7 0.7 na 0.1 0.1 0.1 na 0.1 0.0 0.0 na": None,
        "Rural/Urbana2 0.7 0.7 0.7 na 0.2 0.2 0.2 na 0.2 0.1 0.1 na": None,
        "Órfãos/Não órfãos 1.2 1.1 1.1 na 1.7 0.8 0.1 na 0.8 0.7 0.8 na": None,
    },
    "LN.4.1": {
        **_PARITY_TAIL,
        "Mais pobres / mais ricos5 0.3 0.1 0.2 0.1 na 0.2 0.1 0.1 0.1 na 0.2 0.1 0.1 0.1 0.9 3.8 na": None,
        "Rural / Urbano6 0.3 0.3 0.3 0.2 na 0.3 0.2 0.3 0.3 na 0.3 0.2 0.3 0.3 1.2 2.6 na": None,
        "Dificuldades / Sem dificuldades7 0.9 1.4 1.1 1.1 na 0.8 0.6 0.7 0.6 na 0.9 0.9 0.9 0.8 0.5 0.8 na": None,
    },
    "LN.4.2": {
        # a suppressed cell misprinted "1(*)" (every cell of the row is suppressed)
        "9ª Classe 1(*) * * * * 9 * * * * * 12 * * * * * na 21":
            "9ª Classe * * * * * 9 * * * * * 12 * * * * * na 21",
        # the mother's-education "ND/NS" row prints its numbers above its label
        "0 41.7 * * * * 13 * * * * * na 13":
            "ND/NS na na na na na 0 41.7 * * * * 13 * * * * * na 13",
        "ND/NS na na na na na": None,
        **_PARITY_TAIL,
        "Mais pobres / mais ricos5 0.3 0.3 0.3 0.3 0.3 0.3 0.3 0.3 0.3 0.3 0.3 na 0.3 0.3 0.3 0.3 0.3 na na": None,
        "Rural / Urbano6 0.5 0.5 0.5 0.5 0.5 0.5 0.5 0.5 0.5 0.5 0.5 na 0.5 0.5 0.5 0.5 0.5 na na": None,
        "Dificuldades / Sem dificuldades7 1.0 1.0 1.0 1.0 1.0 1.0 1.0 1.0 1.0 1.0 1.0 na 1.0 1.0 1.0 1.0 1.0 na na": None,
        "Orfandade": None, "Órfãos / não órfãos": None,
    },
}
RELABEL: dict = {}


def read_raw(path: str):
    return read_mics_pages(path, lang="en")


def _prepare(raw):
    return prepare(raw, HEADINGS, _GB_REGIONS, full=_GB_FULL, label_below=_GB_LABEL_BELOW)


def parse(local_path: str):
    pages = E._apply_subs(_prepare(read_raw(local_path)), SUBS)
    recs = E._records(pages, SPECS, "mics", HEADINGS, None, FIXES, END_PATTERNS)
    df = E.to_education(E._relabel(recs, RELABEL), SURVEY, PERIOD, REFERENCE_PERIOD, "mics")
    for col in ("characteristic", "age_group", "geography"):
        df[col] = df[col].str.replace(_FOOT, "", regex=True)
    return df


PARSERS = {"guinea_bissau_mics_2018_edu": parse}
SOURCE_FILE = ("indicators/health/source_data/Guinea_Bissau/"
               "guinea_bissau_mics_2018_final_report.pdf")
CHECKS = {
    ("literacy_rate", "all", "Women age 15-49", "female"): 32.6,
    ("literacy_rate", "all", "Men age 15-49", "male"): 52.3,
    ("early_learning_participation", "pre_primary", _ECE36): 14.3,
    ("early_learning_participation", "pre_primary", _ECE5): 45.0,
    ("adjusted_net_attendance_rate", "primary", _PRI): 68.7,
    ("out_of_school_rate", "primary", _PRI): 27.7,
    ("adjusted_net_attendance_rate", "lower_secondary", _LSEC): 9.0,
    ("out_of_school_rate", "lower_secondary", _LSEC): 23.3,
    ("adjusted_net_attendance_rate", "upper_secondary", _USEC): 6.5,
    ("out_of_school_rate", "upper_secondary", _USEC): 31.9,
    ("gross_intake_ratio_last_grade", "primary",
     "Children of the official age for the last grade of primary school"): 67.6,
    ("completion_rate", "primary", "Children age 14-16 years"): 27.2,
    ("completion_rate", "lower_secondary", "Adolescents age 17-19 years"): 17.1,
    ("completion_rate", "upper_secondary", "Youth age 20-22 years"): 10.8,
    ("gender_parity_index", "upper_secondary", _GPI.format(lvl="upper secondary")): 1.3,
    ("foundational_reading", "all", "Children age 7-14 years"): 12.4,
    ("foundational_numeracy", "all", "Children age 7-14 years"): 7.5,
    ("school_readiness", "primary", _READY): 32.8,
    ("net_intake_rate_first_grade", "primary", _ENTRY): 48.5,
}
