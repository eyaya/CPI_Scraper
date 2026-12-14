"""São Tomé and Príncipe MICS6 2019 final report (INE STP with UNICEF,
Portuguese, December 2020) -> education rows. Fieldwork 2019 -> period 2019.

Source: INE's site no longer serves the report; read from the co-publisher's
copy (UNICEF MICS repository, mics-surveys-prod) via its Wayback `id_`
capture -- a labelled fallback.

Read with the shared MICS reader in decimal-comma mode (lang="fr": "89,1" ->
89.1, "1 273" -> 1273). Tables (MICS6; every background characteristic as
printed -- area, region, age, mother's education, mother's functional
difficulty, wealth):
  SR.6.1W / SR.6.1M  % literate, women / men 15-49 (the distribution columns
                     are not emitted)
  LN.1.2   participation in organised learning (adjusted NAR at age 5) and the
           distribution by what the child attends
  LN.2.1   school readiness (% of first-grade pupils who attended pre-school
           the previous year)
  LN.2.2   net intake rate to the first grade of ensino básico
  LN.2.3 / LN.2.4 / LN.2.6  adjusted net attendance rate, attendance of the
           level below and out-of-school rate, by sex: ensino básico (6-11),
           1st cycle secondary (12-14), 2nd cycle secondary (15-17)
  LN.2.7   gross intake ratios to the last grade (básico, 1st cycle secondary),
           completion rates (básico 14-16, 1st cycle 17-19, 2nd cycle 20-22),
           effective transition rate to secondary
  LN.2.8   gender parity indices of the adjusted NARs
Page preparation (no figure changed): proportions printed without the leading
zero (",2") are read as 0.2; suppressed cells "(*)" are read as "*"; bracketed footnote markers on labels ("Total [3]",
"Sem informação [B]") and a trailing "*" on headings are dropped; a stray "("
before "Dificuldade funcional da mãe" (LN.2.4) is dropped; the wealth label
"O mais rico" is read as "Mais rico" (the richest quintile) so the quintile
coder recognises it; LN.2.7's row for mothers with no education prints no
transition-rate cell (suppressed, fewer than 25 cases) -- a "*" is inserted
so the row's other cells stay in their columns. The "Índice(s) de paridade"
blocks (wealth / area ratios, not gender parity) end their tables.
LN.2.1 / LN.2.2 print each group heading on the line of its first row -- the
heading is moved to its own line (no figure changed).
NOT IN THIS ROUND: LN.1.1 (same inline headings, not yet read), LN.2.5, LN.4.x (foundational skills).
"""
from __future__ import annotations

import re

from indicators.health.parsers.mics_report import read_mics_pages

from ._edu_frc import TableSpec, ecol, parse_pages

SURVEY = "Sao Tome and Principe MICS 2019"
PERIOD = "2019"
REFERENCE_PERIOD = "2019"

_H = {"área": "residence", "região": "region", "sexo": "sex",
      "idade no início do ano letivo": "age", "idade no início do ano lectivo": "age",
      "idade": "age", "educação da mãe": "education", "educação": "education",
      "dificuldade funcional da mãe": "mother_functional_difficulty",
      "índice de bem-estar económico": "wealth_quintile",
      "dificuldade funcional (18-49 anos)": "functional_difficulty",
      "dificuldades funcionais(18-49 anos)": "functional_difficulty",
      "dificuldades funcionais (18-49 anos)": "functional_difficulty",
      "dificuldade funcional da criança (5-17 anos)": "child_functional_difficulty",
      "língua do chefe do agregado familiar": "household_head_language",
      "estado civil": "marital_status"}

_ECE5 = ("Children age 5 at the beginning of the school year "
         "(1 year younger than the official primary school entry age)")
_PRI = "Children of ensino básico age at the beginning of the school year (6-11 years)"
_LSEC = "Children of 1st cycle secondary school age at the beginning of the school year (12-14 years)"
_USEC = "Children of 2nd cycle secondary school age at the beginning of the school year (15-17 years)"
_GPI = "Ratio of girls' to boys' adjusted net attendance ratio, {lvl} school age"
_SEXES = (("male", 0), ("female", 1), (None, 2))


def _by_sex(width, fields):
    cols = []
    for sex, b in _SEXES:
        for off, topic, level, cat in fields:
            cols.append(ecol(b * width + off, topic, level, cat, base=b * width + width - 1, sex=sex))
    return cols


SPECS = [
    TableSpec("SR.6.1W", "Alfabetização (Mulheres)", 9, [ecol(7, "literacy_rate", base=8)],
              population="Women age 15-49", sex="female", age_group="15-49"),
    TableSpec("SR.6.1M", "Alfabetização (Homens)", 9, [ecol(7, "literacy_rate", base=8)],
              population="Men age 15-49", sex="male", age_group="15-49"),
    TableSpec("LN.1.2", "Taxa de participação na aprendizagem organizada", 6,
              [ecol(0, "current_attendance", category="Participam num programa de educação infantil", base=5),
               ecol(1, "current_attendance", category="Frequentam o ensino básico", base=5),
               ecol(2, "current_attendance",
                    category="Não participam num programa de educação infantil ou ensino básico", base=5),
               ecol(4, "early_learning_participation", "pre_primary", base=5)],
              population=_ECE5, age_group="5"),
    TableSpec("LN.2.1", "Preparação para a escola", 2, [ecol(0, "school_readiness", "primary", base=1)],
              population="Children attending the first grade of ensino básico"),
    TableSpec("LN.2.2", "Entrada na escola básica", 2,
              [ecol(0, "net_intake_rate_first_grade", "primary", base=1)],
              population="Children of ensino básico entry age"),
    TableSpec("LN.2.3", "Frequência escolar do nível básico e crianças não escolarizadas", 12,
              _by_sex(4, [(0, "adjusted_net_attendance_rate", "primary", "Total"),
                          (1, "current_attendance", "all", "Frequentam o pré-escolar"),
                          (2, "out_of_school_rate", "primary", "Total")]),
              population=_PRI, age_group="6-11"),
    TableSpec("LN.2.4", "Frequência escolar no 1º ciclo do secundário e adolescentes não escolarizados", 12,
              _by_sex(4, [(0, "adjusted_net_attendance_rate", "lower_secondary", "Total"),
                          (1, "current_attendance", "all", "Frequentam o ensino básico"),
                          (2, "out_of_school_rate", "lower_secondary", "Total")]),
              population=_LSEC, age_group="12-14"),
    TableSpec("LN.2.6", "Frequência escolar no 2º ciclo secundário e jovens não escolarizados", 15,
              _by_sex(5, [(0, "adjusted_net_attendance_rate", "upper_secondary", "Total"),
                          (1, "current_attendance", "all", "Frequentam o 1º ciclo do secundário"),
                          (2, "current_attendance", "all", "Frequentam o ensino básico"),
                          (3, "out_of_school_rate", "upper_secondary", "Total")]),
              population=_USEC, age_group="15-17"),
    TableSpec("LN.2.7", "Taxa bruta de admissão ao último ano do ensino básico, taxas de conclusão e de transição efecti",
              12,
              [ecol(0, "gross_intake_ratio_last_grade", "primary", base=1,
                    population="Children of the official age for the last grade of ensino básico"),
               ecol(2, "completion_rate", "primary", base=3,
                    population="Children age 14-16 years", age_group="14-16"),
               ecol(4, "transition_rate", "lower_secondary", base=5,
                    population="Children who were in the last grade of ensino básico the previous "
                               "year and are not repeating that grade in the current school year"),
               ecol(6, "gross_intake_ratio_last_grade", "lower_secondary", base=7,
                    population="Children of the official age for the last grade of 1st cycle secondary"),
               ecol(8, "completion_rate", "lower_secondary", base=9,
                    population="Adolescents age 17-19 years", age_group="17-19"),
               ecol(10, "completion_rate", "upper_secondary", base=11,
                    population="Youth age 20-22 years", age_group="20-22")],
              population="(per column)"),
    TableSpec("LN.2.8", "Índices de paridade", 12,
              [ecol(3, "gender_parity_index", "primary", population=_GPI.format(lvl="ensino básico")),
               ecol(7, "gender_parity_index", "lower_secondary",
                    population=_GPI.format(lvl="1st cycle secondary")),
               ecol(11, "gender_parity_index", "upper_secondary",
                    population=_GPI.format(lvl="2nd cycle secondary"))],
              population="(per column)"),
]

SUBS = [(r" \[\d\](?= |$)", ""), (r" \[[A-Z]\](?= |$)", ""), (r"\*$", ""),
        (r"^\(Dificuldade funcional da mãe$", "Dificuldade funcional da mãe"),
        (r"^O mais rico ", "Mais rico ")]

FIXES = {"LN.2.7": {"Pré-escolar / Nenhum (102.5) 35 78.3 87 21 (42.2) 28 na na na na":
                    "Pré-escolar / Nenhum (102.5) 35 78.3 87 * 21 (42.2) 28 na na na na"}}

END_PATTERNS = [r"^Índices? de paridade$", r"^\* Não (?:são|é|serão) apres", r"^Ensino \| página"]

_NOLEAD = re.compile(r"(?<=[\s(]),(\d)")


_INLINE = re.compile(r"^(Sexo|Área|Região|Educação da mãe\*?) (\S.* [\d(*].*)$")


def _split_inline(lines):
    """LN.2.1 / LN.2.2 print each group heading on the line of its first row
    ("Sexo Masculino 79.3 201") and wrap the wealth heading ("Índice de
    bem-estar Mais pobre ..." / "económico Segundo ..."): the heading is put on
    its own line. Rows of other tables never start with a bare heading word
    followed by a label and figures, so they are untouched."""
    out = []
    for l in lines:
        m = _INLINE.match(l)
        if m:
            out += [m.group(1), m.group(2)]
        elif l.startswith("Índice de bem-estar ") and re.search(r"\d", l):
            out += ["Índice de bem-estar económico", l[len("Índice de bem-estar "):]]
        elif l.startswith("económico ") and re.search(r"\d", l):
            out.append(l[len("económico "):])
        else:
            out.append(l)
    return out


def _pages(path):
    return [_split_inline([_NOLEAD.sub(r"0.\1", l).replace("(*)", "*") for l in pg])
            for pg in read_mics_pages(path, lang="fr")]


def parse(local_path: str):
    return parse_pages(_pages(local_path), SPECS, SURVEY, PERIOD, REFERENCE_PERIOD, kind="mics",
                       headings=_H, subs=SUBS, fixes=FIXES, end_patterns=END_PATTERNS)


PARSERS = {"sao_tome_mics_2019_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Sao_Tome_and_Principe/stp_mics_2019_final_report_pt.pdf"
CHECKS = {
    ("school_readiness", "primary", "Children attending the first grade of ensino básico"): 80.5,
    ("net_intake_rate_first_grade", "primary", "Children of ensino básico entry age"): 63.5,
    ("literacy_rate", "all", "Women age 15-49", "female"): 75.7,
    ("early_learning_participation", "pre_primary", _ECE5): 74.1,
    ("adjusted_net_attendance_rate", "primary", _PRI): 89.8,
    ("out_of_school_rate", "primary", _PRI): 3.4,
    ("adjusted_net_attendance_rate", "lower_secondary", _LSEC): 55.3,
    ("adjusted_net_attendance_rate", "upper_secondary", _USEC): 29.9,
    ("out_of_school_rate", "upper_secondary", _USEC): 17.2,
    ("gross_intake_ratio_last_grade", "primary",
     "Children of the official age for the last grade of ensino básico"): 84.8,
    ("completion_rate", "primary", "Children age 14-16 years"): 87.1,
    ("completion_rate", "upper_secondary", "Youth age 20-22 years"): 10.1,
    ("gender_parity_index", "primary", _GPI.format(lvl="ensino básico")): 1.02,
}
