"""Madagascar DHS 2003-04 (EDSMD-III, INSTAT with ORC Macro) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/
Madagascar/madagascar_dhs_2003_final_report.pdf, INSTAT's own file), read in
place through `discover: shared_copy`, with the health module's own page reader
(`_prep(read_pdf_lines(...))`). French, DHS-4 layout. Fieldwork September 2003 -
March 2004 -> period 2003, reference_period "2003/04".

Tables (all background characteristics as printed: residence Capitale / Autres
villes / Ensemble urbain / Rural, 6 provinces, wealth quintiles):
  2.5.1 / 2.5.2  attainment of the de facto male / female household population
                 age 6+ (6 levels + "NSP/ND"), median years ("a" = not computed)
  2.6            NAR and GAR by sex, de jure population, 6-10 primary / 11-17
                 secondary, with ONE gender parity index of the GAR -- printed
                 MULTIPLIED BY 100 (94.5 for 0.945). Kept as printed; its
                 population says "(x100, as printed)" so it never shares a
                 series with a ratio-scale GPI.
  3.2.1 / 3.2.2  attainment of women 15-49 / men 15-59 (6 levels, median years);
                 the men's age list runs to 55-59, so the men's national row is
                 "Men age 15-59"
  3.3.1 / 3.3.2  literacy of women 15-49 / men 15-59 (5-category distribution,
                 Total, N, then % literate)

NOT IN THIS ROUND: organised learning, out-of-school and completion rates.
"""
from __future__ import annotations

from indicators.health.parsers import madagascar_dhs_2003 as _h
from indicators.health.parsers.dhs_report import read_pdf_lines

from ._edu_frc import (PRIMARY_FR, SECONDARY_FR, TableSpec, ecol, hh_attainment,
                       parse_pages, resp_attainment)
from ._survey_edu import OMITTED_A

SURVEY = "Madagascar DHS 2003"
PERIOD = "2003"
REFERENCE_PERIOD = "2003/04"

_HH = ["Aucun", "Primaire incomplet", "Primaire complet", "Secondaire incomplet",
       "Secondaire complet", "Supérieur"]
_RESP = ["Sans instruction"] + _HH[1:]
_LIT = ["Secondaire ou plus", "Peut lire toute une phrase", "Peut lire une partie de la phrase",
        "Ne peut pas lire du tout", "ND"]

_PRI = "De jure household population of primary school age (6-10 years)"
_SEC = "De jure household population of secondary school age (11-17 years)"
_GPI = "Ratio of female to male GAR (x100, as printed), {lvl} school-age population ({ages} years)"
_HHF = "De facto female household population age 6 and over"
_HHM = "De facto male household population age 6 and over"
_W, _M = "Women age 15-49", "Men age 15-59"
_HDR = r"^Caract[ée]ristique\b"


def _attendance(section, skip, pop, lvl, ages):
    cols = [ecol(0, "net_attendance_ratio", lvl, sex="male"),
            ecol(1, "net_attendance_ratio", lvl, sex="female"),
            ecol(2, "net_attendance_ratio", lvl),
            ecol(3, "gross_attendance_ratio", lvl, sex="male"),
            ecol(4, "gross_attendance_ratio", lvl, sex="female"),
            ecol(5, "gross_attendance_ratio", lvl),
            ecol(6, "gender_parity_index", lvl, population=_GPI.format(lvl=lvl, ages=ages))]
    return TableSpec("2.6", "Taux de fréquentation scolaire", 7, cols,
                     sections={section: pop}, skip_sections=(skip,), age_group=ages,
                     header_end=_HDR)


def _lit(table, title, sex, pop, ages):
    cols = [ecol(i, "literacy_status", category=c, base=6) for i, c in enumerate(_LIT)]
    cols.append(ecol(7, "literacy_rate", base=6))
    return TableSpec(table, title, 8, cols, population=pop, sex=sex, age_group=ages,
                     header_end=_HDR)


SPECS = [
    hh_attainment("2.5.1", "Niveau d'instruction de la population des hommes", "male", _HHM,
                  _HH, header_end=_HDR),
    hh_attainment("2.5.2", "Niveau d'instruction de la population des femmes", "female", _HHF,
                  _HH, header_end=_HDR),
    _attendance(PRIMARY_FR, SECONDARY_FR, _PRI, "primary", "6-10"),
    _attendance(SECONDARY_FR, PRIMARY_FR, _SEC, "secondary", "11-17"),
    resp_attainment("3.2.1", "Niveau d'instruction des femmes", "female", _W, _RESP,
                    order="total_n_med", header_end=_HDR),
    resp_attainment("3.2.2", "Niveau d'instruction des hommes", "male", _M, _RESP,
                    order="total_n_med", header_end=_HDR, age_group="15-59"),
    _lit("3.3.1", "Alphabétisation chez les femmes", "female", _W, "15-49"),
    _lit("3.3.2", "Alphabétisation chez les hommes", "male", _M, "15-59"),
]


def read_pages(local_path: str):
    return _h._prep(read_pdf_lines(local_path, lang="fr"))


def parse(local_path: str):
    return parse_pages(read_pages(local_path), SPECS, SURVEY, PERIOD, REFERENCE_PERIOD,
                       headings=_h.HEADINGS, wrapped=_h.WRAPPED, subs=[OMITTED_A])


PARSERS = {"madagascar_dhs_2003_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Madagascar/madagascar_dhs_2003_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 75.0,
    ("gross_attendance_ratio", "primary", _PRI): 117.1,
    ("net_attendance_ratio", "secondary", _SEC): 18.4,
    ("gross_attendance_ratio", "secondary", _SEC): 24.6,
    ("median_years_schooling", "all", _HHF, "female"): 2.0,
    ("median_years_schooling", "all", _HHM, "male"): 2.1,
    ("attainment", "all", _W, "female", "Sans instruction"): 21.9,
    ("median_years_schooling", "all", _W, "female"): 3.5,
    ("median_years_schooling", "all", _M, "male"): 3.7,
    ("literacy_rate", "all", _W, "female"): 71.0,
    ("literacy_rate", "all", _M, "male"): 75.2,
}
