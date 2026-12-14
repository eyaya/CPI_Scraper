"""Guinea-Bissau MICS5 2014 final report (INE) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/
Guinea_Bissau/guinea_bissau_mics_2014_final_report.pdf, INE's own copy on
stat-guinebissau.com), read in place through `discover: shared_copy`.
Fieldwork 2014 -> period 2014. Portuguese report printed as A3 spreads: read
with spreads=True, lang="en", then the health indicator's shared Guinea-Bissau
page preparation (indicators/health/parsers/guinea_bissau_mics_common.prepare,
unchanged) with the health round's decimal-comma TYPO rules.

Tables (MICS5, all background characteristics as printed: sex, 9 regions, 4
provinces, residence, age, mother's education, wealth quintile):
  CD.1   attendance of early childhood education, children 36-59 months
  ED.1 / ED.1M  % literate, young women / young men 15-24
  ED.4   per sex: adjusted NAR (primary), % not attending school or preschool,
         % attending preschool, % out of school
  ED.5   per sex: adjusted NAR (secondary), % attending primary, % out of school
  ED.6   % of first-grade entrants reaching the last grade of primary
         (survival rate); the grade-to-grade columns are not schema topics
  ED.7   "taxa de conclusão do ensino primário" -- defined in the report as
         entrants to the last grade (any age) over the completion-age
         population, i.e. a GROSS INTAKE RATIO TO THE LAST GRADE (it reaches
         115.6), filed as such; simple and effective transition rates to
         secondary, each with its own denominator
  ED.8   gender parity indices of the adjusted NARs (the NARs restate ED.4/ED.5
         and are not read again)

Typography handled in SUBS/FIXES (no figure is changed): ED.8's wealth rows
print the GPI with a decimal COMMA and no leading zero (",62"); footnote
letters after "Não pode ser determinada"; ED.6's "Em falta/NS" row prints 2 of
6 cells and is dropped.

NOT IN THIS ROUND: ED.2 (school readiness) and ED.3 (net intake) are not schema
topics; ED.9 (girls' share of the out-of-school population) is not a schema
topic, and its "% out of school" uses a different base from ED.4/ED.5.
"""
from __future__ import annotations

from indicators.health.parsers.guinea_bissau_mics_2014 import FULL as _GB_FULL
from indicators.health.parsers.guinea_bissau_mics_2014 import HEADINGS as _GB_HEADINGS
from indicators.health.parsers.guinea_bissau_mics_2014 import LABEL_BELOW as _GB_LABEL_BELOW
from indicators.health.parsers.guinea_bissau_mics_2014 import REGIONS as _GB_REGIONS
from indicators.health.parsers.guinea_bissau_mics_2014 import TYPO as _GB_TYPO
from indicators.health.parsers.guinea_bissau_mics_common import prepare
from indicators.health.parsers.mics_report import read_mics_pages

from . import _survey_edu as E
from ._survey_edu import TableSpec, ecol

SURVEY = "Guinea-Bissau MICS 2014"
PERIOD = "2014"
REFERENCE_PERIOD = "2014"

HEADINGS = {
    **_GB_HEADINGS,
    "idade no início do ano lectivo": "age",
    "idade da criança": "age",
    "nível de instução": "education",
}
END_PATTERNS = [r"^GUIN[ÉE]-BISSAU\b", r"^Inquérito aos Indicadores Múltiplos", r"^\(\.\)",
                r"^na: ",
                # an all-capitals running-text section heading after a table
                # ("QUALIDADE DOS CUIDADOS", "PREPARAÇÃO PARA A ESCOLA")
                r"^[A-ZÁÉÍÓÚÂÊÔÃÕÇ ]{10,}$"]

_ECE36 = "Children age 36-59 months"
_W1524 = "Women age 15-24"
_M1524 = "Men age 15-24"
_PRI = "Children of primary school age at the beginning of the school year"
_SEC = "Children of secondary school age at the beginning of the school year"
_GPI = "Ratio of girls' to boys' adjusted net attendance ratio, {lvl} school age"
_SEXES = (("male", 0), ("female", 1), (None, 2))


def _by_sex(width, fields):
    cols = []
    for sex, b in _SEXES:
        for off, topic, level, cat in fields:
            cols.append(ecol(b * width + off, topic, level, cat, base=b * width + width - 1, sex=sex))
    return cols


SPECS = [
    TableSpec("CD.1", "EDUCAÇÃO NA PRIMEIRA INFÂNCIA", 2,
              [ecol(0, "early_learning_participation", "pre_primary", base=1)],
              population=_ECE36, age_group="36-59 months"),
    # % literate, % unknown, N
    TableSpec("ED.1", "ALFABETIZAÇÃO (MULHERES JOVENS)", 3, [ecol(0, "literacy_rate", base=2)],
              population=_W1524, sex="female", age_group="15-24"),
    TableSpec("ED.1M", "ALFABETIZAÇÃO (HOMENS JOVENS)", 3, [ecol(0, "literacy_rate", base=2)],
              population=_M1524, sex="male", age_group="15-24"),
    # per sex: adjusted NAR, not attending school or preschool, attending preschool,
    # out of school, N
    TableSpec("ED.4", "FREQUÊNCIA DO ENSINO PRIMÁRIO", 15,
              _by_sex(5, [(0, "adjusted_net_attendance_rate", "primary", "Total"),
                          (1, "current_attendance", "all", "Não frequenta escola nem pré-escolar"),
                          (2, "current_attendance", "all", "Pré-escolar"),
                          (3, "out_of_school_rate", "primary", "Total")]),
              population=_PRI, age_group="6-11"),
    # per sex: adjusted NAR, attending primary, out of school, N
    TableSpec("ED.5", "FREQUÊNCIA DO ENSINO SECUNDÁRIO", 12,
              _by_sex(4, [(0, "adjusted_net_attendance_rate", "secondary", "Total"),
                          (1, "current_attendance", "all", "Ensino primário"),
                          (2, "out_of_school_rate", "secondary", "Total")]),
              population=_SEC, age_group="12-17"),
    # grade 1->2 ... 5->6, % reaching the last grade
    TableSpec("ED.6", "CRIANÇAS QUE CHEGAM AO ÚLTIMO ANO", 6,
              [ecol(5, "survival_rate", "primary")],
              population="Children who entered the first grade of primary school"),
    # GIR-type completion, N | simple transition, N | effective transition, N
    TableSpec("ED.7", "CONCLUSÃO DO ENSINO PRIMÁRIO E TRANSIÇÃO", 6,
              [ecol(0, "gross_intake_ratio_last_grade", "primary", base=1,
                    population="Children of primary school completion age"),
               ecol(2, "transition_rate", "secondary", base=3,
                    population="Simple transition: children in the last grade of primary school "
                               "the previous year"),
               ecol(4, "transition_rate", "secondary", base=5,
                    population="Effective transition: children in the last grade of primary school "
                               "the previous year who are not repeating it")],
              population="(per column)"),
    # girls NAR, boys NAR, GPI (primary) | girls NAR, boys NAR, GPI (secondary)
    TableSpec("ED.8", "PARIDADE DE GÉNERO NA EDUCAÇÃO", 6,
              [ecol(2, "gender_parity_index", "primary", population=_GPI.format(lvl="primary")),
               ecol(5, "gender_parity_index", "secondary", population=_GPI.format(lvl="secondary"))],
              population="(per column)"),
]

# Added 2026-12-12: ED.2 school readiness and ED.3 primary entry (net intake rate).
_READY = "Children attending the first grade of primary school"
_ENTRY = "Children of primary school entry age"
SPECS += [
    TableSpec("ED.2", "PREPARAÇÃO PARA A ESCOLA", 2,
              [ecol(0, "school_readiness", "primary", base=1)], population=_READY),
    TableSpec("ED.3", "ENTRADA NO ENSINO PRIMÁRIO", 2,
              [ecol(0, "net_intake_rate_first_grade", "primary", base=1)], population=_ENTRY),
]

SUBS = [
    # ED.8's wealth rows: decimal comma with no leading zero
    (r"(?<=\s),(\d{2})$", r".\1"),
    # footnote letter after the label
    (r"^(Não pode ser determinada) [ab] (?=[\d(*])", r"\1 "),
]
FIXES = {
    "ED.6": {"Em falta/NS 100.0 100.0": None},
}


def read_raw(path: str):
    return read_mics_pages(path, lang="en", spreads=True)


def _prepare(raw):
    return prepare(raw, HEADINGS, _GB_REGIONS, typo=_GB_TYPO, full=_GB_FULL,
                   label_below=_GB_LABEL_BELOW)


def parse_pages(raw):
    pages = E._apply_subs(_prepare(raw), SUBS)
    recs = E._records(pages, SPECS, "mics", HEADINGS, None, FIXES, END_PATTERNS)
    return E.to_education(E._relabel(recs, None), SURVEY, PERIOD, REFERENCE_PERIOD, "mics")


def parse(local_path: str):
    return parse_pages(read_raw(local_path))


PARSERS = {"guinea_bissau_mics_2014_edu": parse}
SOURCE_FILE = ("indicators/health/source_data/Guinea_Bissau/"
               "guinea_bissau_mics_2014_final_report.pdf")
CHECKS = {
    ("early_learning_participation", "pre_primary", _ECE36): 13.1,
    ("literacy_rate", "all", _W1524, "female"): 50.5,
    ("literacy_rate", "all", _M1524, "male"): 70.4,
    ("adjusted_net_attendance_rate", "primary", _PRI): 62.4,
    ("out_of_school_rate", "primary", _PRI): 37.6,
    ("adjusted_net_attendance_rate", "primary", _PRI, "female"): 62.3,
    ("adjusted_net_attendance_rate", "secondary", _SEC): 20.4,
    ("out_of_school_rate", "secondary", _SEC): 21.9,
    ("survival_rate", "primary", "Children who entered the first grade of primary school"): 73.4,
    ("gross_intake_ratio_last_grade", "primary", "Children of primary school completion age"): 75.7,
    ("gender_parity_index", "primary", _GPI.format(lvl="primary")): 1.0,
    ("gender_parity_index", "secondary", _GPI.format(lvl="secondary")): 0.81,
    ("school_readiness", "primary", _READY): 28.8,
    ("net_intake_rate_first_grade", "primary", _ENTRY): 31.1,
}
