"""Chad DHS 2004 (EDST-II, INSEED with ORC Macro) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Chad/
chad_dhs_2004_final_report.pdf, the DHS Program copy, labelled fallback in the
health descriptor), read in place through `discover: shared_copy`, with the
health module's own page reader. French, DHS-4 layout. Fieldwork July 2004 -
January 2005 -> period 2004, reference_period "2004/05".

Tables (all background characteristics as printed: residence N'Djaména / Autres
villes / Ensemble urbain / Rural, the survey's 8 zones, wealth quintiles):
  2.3.1 / 2.3.2  highest level attained by the de facto male / female household
                 population age 6+ (Aucune instruction, Primaire, Secondaire,
                 Supérieur); no median column
  3.2            highest level attained by women 15-49 and men 15-59, printed
                 side by side (Aucune instruction, Primaire, Secondaire ou plus);
                 the women's 50-54 / 55-59 rows print "na"
  3.4.1 / 3.4.2  literacy of women 15-49 / men 15-59 (4-category distribution,
                 Total, N, then % literate)

NOT READ: 2.4 is attendance by single age band with sex x residence in the
columns (no NAR/GAR, no background characteristics). Not in this round: NAR/GAR,
median years, organised learning, out-of-school, completion.
"""
from __future__ import annotations

from indicators.health.parsers.chad_dhs_2004 import HEADINGS, WRAPPED, read_pages

from ._edu_frc import TableSpec, ecol, parse_pages

SURVEY = "Chad DHS 2004"
PERIOD = "2004"
REFERENCE_PERIOD = "2004/05"

_HH = ["Aucune instruction", "Primaire", "Secondaire", "Supérieur"]
_RESP = ["Aucune instruction", "Primaire", "Secondaire ou plus"]
_LIT = ["Secondaire ou plus", "Lit une phrase entière", "Lit une partie de phrase",
        "Ne sait pas lire"]
_HHF = "De facto female household population age 6 and over"
_HHM = "De facto male household population age 6 and over"
_W, _M = "Women age 15-49", "Men age 15-59"


def _hh(table, title, sex, pop):
    cols = [ecol(i, "attainment", category=c, base=5) for i, c in enumerate(_HH)]
    return TableSpec(table, title, 6, cols, population=pop, sex=sex, age_group="6+")


def _lit(table, title, sex, pop, ages):
    # cats..., Total, Effectif, % alphabétisé(e)s
    cols = [ecol(i, "literacy_status", category=c, base=5) for i, c in enumerate(_LIT)]
    cols.append(ecol(6, "literacy_rate", base=5))
    return TableSpec(table, title, 7, cols, population=pop, sex=sex, age_group=ages)


_RESP_COLS = (
    [ecol(i, "attainment", category=c, base=4, sex="female", population=_W, age_group="15-49")
     for i, c in enumerate(_RESP)]
    + [ecol(5 + i, "attainment", category=c, base=9, sex="male", population=_M,
            age_group="15-59") for i, c in enumerate(_RESP)])

SPECS = [
    _hh("2.3.1", "Niveau d'instruction de la population des hommes", "male", _HHM),
    _hh("2.3.2", "Niveau d'instruction de la population des femmes", "female", _HHF),
    # every column names its own sex / population; the table-level one is the engine's
    # required default and is overridden column by column
    TableSpec("3.2", "Niveau d'instruction des enquêtés", 10, _RESP_COLS, population=_W),
    _lit("3.4.1", "Alphabétisation (femmes)", "female", _W, "15-49"),
    _lit("3.4.2", "Alphabétisation (hommes)", "male", _M, "15-59"),
]


def parse(local_path: str):
    return parse_pages(read_pages(local_path), SPECS, SURVEY, PERIOD, REFERENCE_PERIOD,
                       headings=HEADINGS, wrapped=WRAPPED,
                       # footnotes printed bare after the last row: end the table
                       subs=[(r"^1 (Y compris les non déterminés\.?)$", r"Note : \1")])


PARSERS = {"chad_dhs_2004_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Chad/chad_dhs_2004_final_report.pdf"
CHECKS = {
    ("attainment", "all", _HHM, "male", "Aucune instruction"): 53.7,
    ("attainment", "all", _HHF, "female", "Aucune instruction"): 73.0,
    ("attainment", "all", _W, "female", "Aucune instruction"): 74.8,
    ("attainment", "all", _M, "male", "Secondaire ou plus"): 20.5,
    ("literacy_rate", "all", _W, "female"): 12.1,
    ("literacy_rate", "all", _M, "male"): 35.1,
}
