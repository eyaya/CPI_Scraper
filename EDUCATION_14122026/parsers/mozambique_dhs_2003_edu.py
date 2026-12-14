"""Mozambique IDS 2003 final report (INE, with MISAU and ORC Macro) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Mozambique/
mozambique_ids_2003_relatorio_final.pdf, a Wayback capture of INE's own file),
read in place through `discover: shared_copy`. Fieldwork 2003 -> period 2003.
Portuguese report: pages are read with the health module's reader and page
preparation (indicators/health/parsers/mozambique_dhs_2003.py read_pages,
imported unchanged; lang="pt", decimal commas converted).

Tables (DHS-4 layout, all background characteristics as printed: age,
residence, 11 provinces, wealth quintile, sex):
  2.6.1 / 2.6.2  attainment of the de facto female / male household population
                 age 6+: 6 levels + "Não sabe/sem informação" + median years
                 ("Número de anos estudados" -- a MEDIAN, 0.0 wherever half or
                 more have none)
  2.7            net (TLF) and gross (TBF) attendance ratios by sex, PRIMÁRIO
                 (6-12) and SECUNDÁRIO (13-17), and ONE gender parity index --
                 per the table's note the ratio of the female to the male GROSS
                 rate, so it carries a GAR population
  2.8            repetition and dropout rates of household members age 5-24, BY
                 GRADE (1-7) of primary school: each grade is its own population
  3.2            attainment of women 15-49 (MULHERES) and men 15-64 (HOMENS) +
                 median years
  3.3            literacy of women 15-49 and men 15-64: distribution + % literate

Typography (no figure is changed): 2.8 prints "[ 1.6" for a percentage based on
25-49 unweighted cases (its note: "precedida por parêntese") -> the usual
parenthesised caution "(1.6)"; its section titles carry footnote digits; 3.2
prints the heading "Quintil de ri queza". Category labels stay Portuguese as
printed (2.6's sixth level is printed "Secundário ou mais").

NOT IN THIS ROUND: Quadro 2.9.2 (attendance of 10-14-year-olds by orphanhood);
out-of-school and completion rates (not tabulated).
"""
from __future__ import annotations

from indicators.health.parsers.mozambique_dhs_2003 import HEADINGS as _MZ_HEADINGS
from indicators.health.parsers.mozambique_dhs_2003 import WRAPPED as _MZ_WRAPPED
from indicators.health.parsers.mozambique_dhs_2003 import _HDR, read_pages

from . import _survey_edu as E
from ._survey_edu import TableSpec, ecol

SURVEY = "Mozambique DHS 2003"
PERIOD = "2003"
REFERENCE_PERIOD = "2003"

_HH_CATS = ["Sem escolaridade", "Primário não completo", "Primário completo",
            "Secundário não completo", "Secundário completo", "Secundário ou mais"]
_RESP_CATS = ["Sem escolaridade", "Primário não completo", "Primário completo",
              "Secundário não completo", "Secundário completo", "Superior e mais"]
_LIT_CATS = ["Segundo ciclo escola Primária/ou Superior", "Leu toda frase", "Só leu parte da frase",
             "Não consegue ler", "Não há cartão no idioma requerido", "Sem informação"]

_HH_F = "De facto female household population age 6 and over"
_HH_M = "De facto male household population age 6 and over"
_PRI = "De facto household population of primary school age (6-12 years)"
_SEC = "De facto household population of secondary school age (13-17 years)"
_GPI = "Ratio of female to male GAR, {lvl} school-age population ({ages} years)"
_W = "Women age 15-49"
_M = "Men age 15-64"
_REP = "Household members age 5-24 who attended grade {g} of primary school the previous year"


def _hh(table, sex, title, pop):
    # 6 levels, Não sabe/sem informação, Total, N, median years
    cols = [ecol(i, "attainment", category=c, base=8) for i, c in enumerate(_HH_CATS)]
    cols += [ecol(6, "attainment", category="Não sabe/sem informação", base=8),
             ecol(9, "median_years_schooling", base=8)]
    return TableSpec(table, title, 10, cols, population=pop, sex=sex, age_group="6+",
                     header_end=_HDR)


def _attendance(section, skip, pop, lvl, ages):
    # TLF: M, F, T | TBF: M, F, T | GPI (GAR-based)
    cols = []
    for off, topic in ((0, "net_attendance_ratio"), (3, "gross_attendance_ratio")):
        cols += [ecol(off, topic, lvl, sex="male"), ecol(off + 1, topic, lvl, sex="female"),
                 ecol(off + 2, topic, lvl)]
    cols.append(ecol(6, "gender_parity_index", lvl, population=_GPI.format(lvl=lvl, ages=ages)))
    return TableSpec("2.7", "Taxas de frequência escolar", 7, cols, sections={section: pop},
                     skip_sections=(skip,), age_group=ages, header_end=_HDR)


def _by_grade(section, skip, topic):
    cols = [ecol(g - 1, topic, "primary", population=_REP.format(g=g)) for g in range(1, 8)]
    return TableSpec("2.8", "Taxas de repetição e de desistências", 7, cols,
                     sections={section: "(per column)"}, skip_sections=(skip,),
                     age_group="5-24", header_end=_HDR)


def _sexed(table, title, ncols, cols):
    return TableSpec(table, title, ncols, cols, sections={"MULHERES": _W, "HOMENS": _M},
                     header_end=_HDR)


SPECS = [
    _hh("2.6.1", "female", "Nível de instrução da população dos agregados familiares: população feminina", _HH_F),
    _hh("2.6.2", "male", "Nível de instrução da população dos agregados familiares: população masculina", _HH_M),
    _attendance("PRIMÁRIO", "SECUNDÁRIO", _PRI, "primary", "6-12"),
    _attendance("SECUNDÁRIO", "PRIMÁRIO", _SEC, "secondary", "13-17"),
    _by_grade("TAXA DE REPETIÇÃO", "TAXA DE DESISTÊNCIA", "repetition_rate"),
    _by_grade("TAXA DE DESISTÊNCIA", "TAXA DE REPETIÇÃO", "dropout_rate"),
    # 6 levels, Total, N, median years
    _sexed("3.2", "Nível de instrução da população entrevistada", 9,
           [ecol(i, "attainment", category=c, base=7) for i, c in enumerate(_RESP_CATS)]
           + [ecol(8, "median_years_schooling", base=7)]),
    # 6 categories, Total, N, % literate
    _sexed("3.3", "Alfabetismo", 9,
           [ecol(i, "literacy_status", category=c, base=7) for i, c in enumerate(_LIT_CATS)]
           + [ecol(8, "literacy_rate", base=7)]),
]

SUBS = [
    (r"\[ (\d+\.\d)", r"(\1)"),                         # 25-49 cases (2.8's note)
    (r"^(TAXA DE (?:REPETIÇÃO|DESISTÊNCIA))\d$", r"\1"),
    (r"^Quintil de ri queza$", "Quintil de riqueza"),
    # 2.7 / 2.8 footnotes printed without "Nota:" ("1A taxa liquida ...")
    (r"^(\d)(A taxa|A TBF|O Índice)", r"Nota: \1\2"),
]

_SEX_OF = {_W: ("female", "15-49"), _M: ("male", "15-64")}


def parse(local_path: str):
    pages = E._apply_subs(read_pages(local_path), SUBS)
    recs = E._records(pages, SPECS, "dhs", _MZ_HEADINGS, _MZ_WRAPPED, None, None)
    df = E.to_education(E._relabel(recs, None), SURVEY, PERIOD, REFERENCE_PERIOD, "dhs")
    for pop, (sex, ages) in _SEX_OF.items():
        m = df["population"] == pop
        df.loc[m, "sex"] = sex
        df.loc[m & (df["breakdown"] != "age"), "age_group"] = ages
    return df


PARSERS = {"mozambique_dhs_2003_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Mozambique/mozambique_ids_2003_relatorio_final.pdf"
CHECKS = {
    ("attainment", "all", _HH_F, "female", "Sem escolaridade"): 44.4,
    ("median_years_schooling", "all", _HH_F, "female"): 0.0,
    ("net_attendance_ratio", "primary", _PRI): 59.7,
    ("gross_attendance_ratio", "primary", _PRI): 94.9,
    ("net_attendance_ratio", "secondary", _SEC): 7.6,
    ("gross_attendance_ratio", "secondary", _SEC, "female"): 18.1,
    ("gender_parity_index", "primary", _GPI.format(lvl="primary", ages="6-12")): 0.8,
    ("repetition_rate", "primary", _REP.format(g=1)): 25.7,
    ("repetition_rate", "primary", _REP.format(g=7)): 21.0,
    ("attainment", "all", _W, "female", "Sem escolaridade"): 41.1,
    ("median_years_schooling", "all", _W, "female"): 1.0,
    ("attainment", "all", _M, "male", "Sem escolaridade"): 17.3,
    ("median_years_schooling", "all", _M, "male"): 3.5,
    ("literacy_rate", "all", _W, "female"): 37.5,
    ("literacy_rate", "all", _M, "male"): 67.0,
}
