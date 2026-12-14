"""Cabo Verde IDSR-II 2005 final report (INE) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Cabo_Verde/
cabo_verde_dhs_2005_final_report.pdf, INE's own copy), read in place through
`discover: shared_copy`. Fieldwork 2005 -> period 2005. Portuguese report read
with the health module's word-grouping reader and page preparation
(indicators/health/parsers/cabo_verde_dhs_2005.py read_pages, imported
unchanged; it converts decimal commas and closes each table with a
"Nota: (fim do quadro)" line).

Tables (all background characteristics as printed: age, residence, the 9
islands + Santiago's 3 sub-domains):
  2.4.1 / 2.4.2  attainment of the male / female household population age 6+:
                 Sem nível, ALFA/EBI, Secundário, Superior, Não sabe/sem informação
  3.2            literacy of women 15-49: distribution + % "Sabe ler"
  3.3.1 / 3.3.2  attainment of women 15-49 / men 15-59: Sem nível, Básico,
                 Secundário, Pós-secundário, Sem informação

Geography as in the health round: the islands are `region`; Praia Urbano,
Santiago Norte and Resto Santiago (indented under Santiago, adding up to it)
are breakdown `zone` with geography Total country, so Santiago is never
counted twice.

NOT EMITTED: the "Média (de anos de escolaridade)" columns -- they are MEANS
(the text: "Em média as mulheres estudam 5.6 anos"; 6-9-year-olds average 1.4,
which a median of completed years would not be), and the schema carries median
years only. No men's literacy table is printed.
NOT IN THIS ROUND: attendance ratios, out-of-school and completion rates (not
tabulated in IDSR-II).
"""
from __future__ import annotations

from indicators.health.parsers.cabo_verde_dhs_2005 import HEADINGS as _CV_HEADINGS
from indicators.health.parsers.cabo_verde_dhs_2005 import WRAPPED as _CV_WRAPPED
from indicators.health.parsers.cabo_verde_dhs_2005 import _SANTIAGO_ZONES, read_pages

from . import _survey_edu as E
from ._survey_edu import TableSpec, ecol

SURVEY = "Cabo Verde DHS 2005"
PERIOD = "2005"
REFERENCE_PERIOD = "2005"

# the column-header line, not the caption's "seleccionadas, Cabo Verde, IDSR-II, 2005"
_SEL = r"^seleccionadas\b(?!,)"
_HH_CATS = ["Sem nível", "ALFA/EBI", "Secundário", "Superior", "Não sabe/sem informação"]
_RESP_CATS = ["Sem nível", "Básico", "Secundário", "Pós-secundário", "Sem informação"]
_LIT_CATS = ["Secundário ou mais", "Lê facilmente", "Lê com dificuldade", "Não consegue ler",
             "Não quis ler/recusou", "Sem informação"]
_HH_M = "De facto male household population age 6 and over"
_HH_F = "De facto female household population age 6 and over"
_W = "Women age 15-49"
_M = "Men age 15-59"
WRAPPED = set(_CV_WRAPPED) | {"no sabe/sem"}


def _hh(table, sex, who, pop):
    # 5 levels, Total, N, mean years (not emitted)
    cols = [ecol(i, "attainment", category=c, base=6) for i, c in enumerate(_HH_CATS)]
    return TableSpec(table, f"Nível de instrução da população dos agregados familiares: {who}", 8,
                     cols, population=pop, sex=sex, age_group="6+", header_end=_SEL)


def _resp(table, sex, who, pop, ages):
    # 5 levels, Total, N, mean years (not emitted)
    cols = [ecol(i, "attainment", category=c, base=6) for i, c in enumerate(_RESP_CATS)]
    return TableSpec(table, f"Nível de instrução por características seleccionadas: {who}", 8,
                     cols, population=pop, sex=sex, age_group=ages, header_end=_SEL)


SPECS = [
    _hh("2.4.1", "male", "Homem", _HH_M),
    _hh("2.4.2", "female", "Mulher", _HH_F),
    # 6 categories, Total, N, % can read
    TableSpec("3.2", "Alfabetização", 9,
              [ecol(i, "literacy_status", category=c, base=7) for i, c in enumerate(_LIT_CATS)]
              + [ecol(8, "literacy_rate", base=7)],
              population=_W, sex="female", age_group="15-49", header_end=_SEL),
    _resp("3.3.1", "female", "Mulheres", _W, "15-49"),
    _resp("3.3.2", "male", "Homens", _M, "15-59"),
]


def parse(local_path: str):
    pages = read_pages(local_path)
    recs = E._records(pages, SPECS, "dhs", _CV_HEADINGS, WRAPPED, None, None)
    df = E.to_education(E._relabel(recs, None), SURVEY, PERIOD, REFERENCE_PERIOD, "dhs")
    zone = (df["breakdown"] == "region") & df["characteristic"].isin(_SANTIAGO_ZONES)
    df.loc[zone, "breakdown"] = "zone"
    df.loc[zone, "geography"] = "Total country"
    return df


PARSERS = {"cabo_verde_dhs_2005_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Cabo_Verde/cabo_verde_dhs_2005_final_report.pdf"
CHECKS = {
    ("attainment", "all", _HH_M, "male", "Sem nível"): 8.5,
    ("attainment", "all", _HH_M, "male", "Secundário"): 28.6,
    ("literacy_rate", "all", _W, "female"): 85.3,
    ("literacy_status", "all", _W, "female", "Secundário ou mais"): 43.5,
    ("attainment", "all", _W, "female", "Sem nível"): 5.6,
    ("attainment", "all", _W, "female", "Pós-secundário"): 3.5,
    ("attainment", "all", _M, "male", "Sem nível"): 2.1,
    ("attainment", "all", _M, "male", "Secundário"): 42.6,
}
