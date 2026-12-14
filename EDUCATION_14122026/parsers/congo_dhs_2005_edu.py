"""Congo DHS 2005 (EDSC-I, CNSEE -- now INS -- with ORC Macro) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Congo/
congo_dhs_2005_final_report.pdf, the DHS Program copy, labelled fallback in the
health descriptor), read in place through `discover: shared_copy`, with the
health module's own page reader (`_prep(read_pdf_lines(...))`). French,
pre-DHS-6 layout. Fieldwork May - October 2005 -> period 2005.

Tables (all background characteristics as printed):
  3.2.1 / 3.2.2   highest level attained, women / men (Aucun, Primaire,
                  Secondaire 1er cycle, Secondaire 2nd cycle, Supérieur); no
                  median column. The men's sample runs to age 59 (its age list
                  includes 50-54 / 55-59), so the men's national row is
                  population "Men age 15-59"; the women's 50-54 row prints "na".
  3.3.1 / 3.3.2   literacy of women 15-49 / men 15-59 (5-category distribution,
                  Total, N, then % literate)

WITHHELD, from the PDF itself:
  2.3.1 / 2.3.2   household attainment: every age row prints nearly the same
                  distribution (6-9-year-olds 28.7% "Secondaire I cycle", the
                  national row's own shares), so the table is corrupt as printed.
NOT READ: 2.4 is attendance by single age band with sex x residence in the
columns (no NAR/GAR, no background characteristics). Not in this round:
NAR/GAR, median years, organised learning, out-of-school, completion.
"""
from __future__ import annotations

from indicators.health.parsers import congo_dhs_2005 as _h
from indicators.health.parsers.dhs_report import read_pdf_lines

from ._edu_frc import TableSpec, ecol, men_extension, parse_pages

SURVEY = "Congo DHS 2005"
PERIOD = "2005"
REFERENCE_PERIOD = "2005"

_LVL = ["Aucun", "Primaire", "Secondaire 1er cycle", "Secondaire 2nd cycle", "Supérieur"]
_LIT = ["Secondaire ou plus", "Lit une phrase entière", "Lit une partie de phrase",
        "Ne sait pas lire", "Autre/ND"]
_W, _M = "Women age 15-49", "Men age 15-59"


def _attain(table, title, sex, pop, ages):
    # cats..., Total, Effectif
    cols = [ecol(i, "attainment", category=c, base=6) for i, c in enumerate(_LVL)]
    return TableSpec(table, title, 7, cols, population=pop, sex=sex, age_group=ages)


def _lit(table, title, sex, pop, ages):
    # cats..., Total, Effectif, % alphabétisé(e)s
    cols = [ecol(i, "literacy_status", category=c, base=6) for i, c in enumerate(_LIT)]
    cols.append(ecol(7, "literacy_rate", base=6))
    return TableSpec(table, title, 8, cols, population=pop, sex=sex, age_group=ages)


SPECS = [
    _attain("3.2.1", "Niveau d'instruction par caractéristiques sociodémographiques : femmes",
            "female", _W, "15-49"),
    _attain("3.2.2", "Niveau d'instruction par caractéristiques sociodémographiques : hommes",
            "male", _M, "15-59"),
    _lit("3.3.1", "Alphabétisation : femmes", "female", _W, "15-49"),
    _lit("3.3.2", "Alphabétisation : hommes", "male", _M, "15-59"),
]


def read_pages(local_path: str):
    return _h._prep(read_pdf_lines(local_path, lang="fr"))


def parse(local_path: str):
    return parse_pages(read_pages(local_path), SPECS, SURVEY, PERIOD, REFERENCE_PERIOD,
                       headings=_h.HEADINGS, wrapped=_h.WRAPPED, post=[men_extension],
                       # literacy footnote 1 printed bare after the last row
                       subs=[(r"^1 (Correspond aux (?:femmes|hommes) qui ont)", r"Note : \1")])


PARSERS = {"congo_dhs_2005_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Congo/congo_dhs_2005_final_report.pdf"
CHECKS = {
    ("attainment", "all", _W, "female", "Aucun"): 7.2,
    ("attainment", "all", _W, "female", "Secondaire 1er cycle"): 48.3,
    ("attainment", "all", _M, "male", "Aucun"): 1.8,
    ("attainment", "all", _M, "male", "Supérieur"): 10.1,
    ("literacy_rate", "all", _W, "female"): 78.0,
    ("literacy_rate", "all", _M, "male"): 90.0,
}
