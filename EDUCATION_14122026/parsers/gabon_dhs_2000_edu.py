"""Gabon DHS 2000 (EDSG-I, DGSEE -- now INSTAT Gabon -- with ORC Macro) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Gabon/
gabon_dhs_2000_final_report.pdf, the DHS Program copy, labelled fallback in the
health descriptor), read in place through `discover: shared_copy`, with the
health module's own page reader. French, DHS-4 layout. Fieldwork January - July
2000 -> period 2000.

Tables (background characteristics as printed: age, residence incl.
Libreville/Port-Gentil and "Ensemble urbain", the survey's regions):
  2.4.1 / 2.4.2  highest level attained by the de facto female / male household
                 population age 6+ (Aucun, Primaire, Secondaire 1er / 2nd cycle,
                 Supérieur, ND); no median column
  2.11           highest level attained by women 15-49 and men 15-59, printed
                 side by side (5 levels); the women's 50-54 / 55-59 rows print NA

NOT READ: 2.5 (attendance by single age band, sex x residence in the columns:
no NAR/GAR); 2.12 (women 15-24's attendance and reasons for leaving school,
by attainment in the columns); 2.13 (literacy) is printed rotated and
TRANSPOSED (categories as rows, characteristics as columns) and the text layer
cannot be put back into rows. Not in this round: NAR/GAR, median years,
literacy, organised learning, out-of-school, completion.
"""
from __future__ import annotations

from indicators.health.parsers.gabon_dhs_2000 import HEADINGS, WRAPPED, read_pages

from ._edu_frc import TableSpec, ecol, parse_pages

SURVEY = "Gabon DHS 2000"
PERIOD = "2000"
REFERENCE_PERIOD = "2000"

_LVL = ["Aucun", "Primaire", "Secondaire 1er cycle", "Secondaire 2nd cycle", "Supérieur"]
_HHF = "De facto female household population age 6 and over"
_HHM = "De facto male household population age 6 and over"
_W, _M = "Women age 15-49", "Men age 15-59"
_HDR = r"^Caract[ée]ristique\b"


def _hh(table, title, sex, pop):
    # cats..., ND, Total, Effectif
    cols = [ecol(i, "attainment", category=c, base=7) for i, c in enumerate(_LVL + ["ND"])]
    return TableSpec(table, title, 8, cols, population=pop, sex=sex, age_group="6+",
                     header_end=_HDR)


_RESP_COLS = (
    [ecol(i, "attainment", category=c, base=6, sex="female", population=_W, age_group="15-49")
     for i, c in enumerate(_LVL)]
    + [ecol(7 + i, "attainment", category=c, base=13, sex="male", population=_M,
            age_group="15-59") for i, c in enumerate(_LVL)])

SPECS = [
    _hh("2.4.1", "Niveau d'instruction de la population des femmes", "female", _HHF),
    _hh("2.4.2", "Niveau d'instruction de la population des hommes", "male", _HHM),
    # columns name their own sex / population; the table-level one is the engine's
    # required default
    TableSpec("2.11", "Niveau d'instruction des femmes et des hommes enquêtés", 14,
              _RESP_COLS, population=_W, header_end=_HDR),
]


def parse(local_path: str):
    return parse_pages(read_pages(local_path), SPECS, SURVEY, PERIOD, REFERENCE_PERIOD,
                       headings=HEADINGS, wrapped=set(WRAPPED) | {"libreville/"})  # 2.11 wraps the label


PARSERS = {"gabon_dhs_2000_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Gabon/gabon_dhs_2000_final_report.pdf"
CHECKS = {
    ("attainment", "all", _HHF, "female", "Aucun"): 17.2,
    ("attainment", "all", _HHM, "male", "Aucun"): 12.0,
    ("attainment", "all", _W, "female", "Secondaire 1er cycle"): 42.4,
    ("attainment", "all", _W, "female", "Aucun"): 5.7,
    ("attainment", "all", _M, "male", "Supérieur"): 10.3,
    ("attainment", "all", _M, "male", "Aucun"): 7.9,
}
