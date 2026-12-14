"""Cabo Verde IDSR-III 2018 final report (INE, with MSSS) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Cabo_Verde/
cabo_verde_dhs_2018_final_report.pdf, INE Cabo Verde's own file), read in place
through `discover: shared_copy`. Fieldwork February - May 2018 -> period 2018.
Produced by INE without ICF ("Tabela X.Y", thousands with a point, landscape
tables as rotated text): pages are read with the health module's own reader
(read_pages, imported unchanged from indicators/health/parsers/cabo_verde_dhs_2018.py),
which rewrites "Tabela" as "Quadro", joins point-thousands, turns rotated text
upright and marks untitled continuation pages.

Tables (all background characteristics as printed: age, residence, the 10 study
domains -> region, wealth quintile):
  2.12.1 / 2.12.2  attainment of the de facto female / male household population
                   age 6+: 6 levels + "Não sabe/sem dados" + median years
  3.2.1 / 3.2.2    attainment of women / men 15-49: 6 levels (the men's table also
                   carries the 15-59 extension rows, kept under "Men age 15-59")

Typography handled in SUBS (no figure is changed): the respondents' tables
indent the 15-19 / 20-24 sub-bands of 15-24 with leading dots ("..15-19"),
which are dropped; the men's table closes with "Total 15-49", "50-59", "Total
15-59" -- "Total 15-49" is the Total and the two extension rows are their own
population. Suppressed cells ("*", fewer than 25 unweighted cases) are not emitted;
figures in parentheses carry the caution flag.

NOT EMITTED, deliberately:
* the 3.2.x years column: it is printed "Número médio de ano concluído" -- a MEAN
  by its own label, while 2.12.x prints a "Mediana". The schema holds medians
  only, and a mean is not filed as a median.
* Tabela 2.11 (school attendance of children 10-14 by survival of the parents):
  an orphanhood indicator, not one of the schema's education topics.
NOT IN THIS ROUND: attendance ratios (NAR/GAR), literacy (asked, but tabulated
only in the sampling-error appendix), out-of-school and completion rates.
"""
from __future__ import annotations

from indicators.health.parsers.cabo_verde_dhs_2018 import HEADINGS as _CV_HEADINGS
from indicators.health.parsers.cabo_verde_dhs_2018 import WRAPPED as _CV_WRAPPED
from indicators.health.parsers.cabo_verde_dhs_2018 import read_pages

from . import _survey_edu as E
from ._survey_edu import TableSpec, ecol

SURVEY = "Cabo Verde DHS 2018"
PERIOD = "2018"
REFERENCE_PERIOD = "2018"

_HDR = r"^sociodemogr\w*\s"
_CATS = ["Sem nível", "Primário Incompleto", "Primário Completo", "Secundário Incompleto",
         "Secundário Completo", "Superior"]
_RESP_CATS = ["Sem instrução"] + _CATS[1:]
_EXT = "Men age 15-59"
_WRAPPED = set(_CV_WRAPPED) | {"no sabe/ sem"}


def _hh(table, sex, title, pop):
    # 6 levels, Não sabe/sem dados, Total, N, Median
    cols = [ecol(i, "attainment", category=c, base=8) for i, c in enumerate(_CATS)]
    cols += [ecol(6, "attainment", category="Não sabe/sem dados", base=8),
             ecol(9, "median_years_schooling", base=8)]
    return TableSpec(table, title, 10, cols, population=pop, sex=sex, age_group="6+",
                     header_end=_HDR)


def _resp(table, sex, who, pop):
    # 6 levels, Total, mean years (not emitted), N
    cols = [ecol(i, "attainment", category=c, base=8) for i, c in enumerate(_RESP_CATS)]
    return TableSpec(table, f"Nível de escolaridade: {who}", 9, cols, population=pop, sex=sex,
                     age_group="15-49", header_end=_HDR,
                     sections={"EXTENDED MEN SAMPLE": _EXT} if sex == "male" else None)


SPECS = [
    _hh("2.12.1", "female", "Nível de instrução da população dos agregados familiares: mulheres",
        "De facto female household population age 6 and over"),
    _hh("2.12.2", "male", "Nível de instrução da população dos agregados familiares: homens",
        "De facto male household population age 6 and over"),
    _resp("3.2.1", "female", "Mulheres", "Women age 15-49"),
    _resp("3.2.2", "male", "Homens", "Men age 15-49"),
]

SUBS = [
    (r"^\.\.(?=\d{2}-\d{2} )", ""),
    (r"^Total 15-49 ", "Total "),
    (r"^(50-59(?: [\d.]+){9})$", r"EXTENDED MEN SAMPLE\nGrupo etário\n\1"),
    (r"^Total 15-59 ", "Total "),
]


def read_edu_pages(path: str) -> list[list[str]]:
    return read_pages(path)


def parse(local_path: str):
    pages = E._apply_subs(read_edu_pages(local_path), SUBS)
    recs = E._records(pages, SPECS, "dhs", _CV_HEADINGS, _WRAPPED, None, None)
    df = E.to_education(E._relabel(recs, None), SURVEY, PERIOD, REFERENCE_PERIOD, "dhs")
    ext = df["population"] == _EXT
    df.loc[ext & (df["breakdown"] == "total"), "age_group"] = "15-59"
    return df


PARSERS = {"cabo_verde_dhs_2018_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Cabo_Verde/cabo_verde_dhs_2018_final_report.pdf"
CHECKS = {
    ("attainment", "all", "De facto female household population age 6 and over", "female", "Sem nível"): 13.3,
    ("attainment", "all", "De facto male household population age 6 and over", "male", "Sem nível"): 4.8,
    ("attainment", "all", "De facto female household population age 6 and over", "female", "Superior"): 11.3,
    ("median_years_schooling", "all", "De facto female household population age 6 and over", "female"): 5.7,
    ("median_years_schooling", "all", "De facto male household population age 6 and over", "male"): 6.0,
    ("attainment", "all", "Women age 15-49", "female", "Sem instrução"): 1.4,
    ("attainment", "all", "Women age 15-49", "female", "Superior"): 19.8,
    ("attainment", "all", "Men age 15-49", "male", "Sem instrução"): 0.6,
    ("attainment", "all", "Men age 15-49", "male", "Secundário Incompleto"): 40.5,
    ("attainment", "all", _EXT, "male", "Sem instrução"): 1.3,
}
