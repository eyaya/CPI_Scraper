"""Cameroon DHS 2004 (EDSC-III, INS with ORC Macro) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Cameroon/
cameroon_dhs_2004_final_report.pdf, INS's own file via Wayback), read in place
through `discover: shared_copy`, with the health module's own page reader
(which already ends each table at "Note : fin du tableau"). French, DHS-4/5
layout. Fieldwork February - August 2004 -> period 2004.

Tables (all background characteristics as printed: residence Yaoundé/Douala /
Autres villes / Ensemble urbain / Rural, 12 regions incl. Yaoundé and Douala,
wealth quintiles):
  2.5.1 / 2.5.2  attainment of the de facto male / female household population
                 age 6+ (Aucune instruction, Primaire, Secondaire, Supérieur),
                 median years; each prints a MASCULIN / FÉMININ section line
  2.6            NAR and GAR by sex (6-11 primary / 12-18 secondary, the
                 secondary block on the "Suite" page) with ONE gender parity
                 index, of the GAR (footnote 3)
  3.3.1 / 3.3.2  attainment of women / men 15-49 (4 levels, median years)
  3.4.1 / 3.4.2  literacy of women / men 15-49 (5-category distribution, Total,
                 N, then % literate)

NOT IN THIS ROUND: organised learning, out-of-school and completion rates.
"""
from __future__ import annotations

from indicators.health.parsers.cameroon_dhs_2004 import HEADINGS, WRAPPED, read_pages

from ._edu_frc import (PRIMARY_FR, SECONDARY_FR, TableSpec, ecol, hh_attainment,
                       parse_pages, resp_attainment)

SURVEY = "Cameroon DHS 2004"
PERIOD = "2004"
REFERENCE_PERIOD = "2004"

_HH = ["Aucune instruction", "Primaire", "Secondaire", "Supérieur"]
_RESP = ["Aucun niveau", "Primaire", "Secondaire", "Supérieur"]
_LIT = ["Secondaire ou plus", "Lit une phrase entière", "Lit une partie de phrase",
        "Ne sait pas lire", "Pas de carte dans la langue"]

_PRI = "De jure household population of primary school age (6-11 years)"
_SEC = "De jure household population of secondary school age (12-18 years)"
_GPI = "Ratio of female to male GAR, {lvl} school-age population ({ages} years)"
_HHF = "De facto female household population age 6 and over"
_HHM = "De facto male household population age 6 and over"
_W, _M = "Women age 15-49", "Men age 15-49"
_HDR = r"^socio-d[ée]mographique\b"


def _attendance(section, skip, pop, lvl, ages):
    cols = [ecol(0, "net_attendance_ratio", lvl, sex="male"),
            ecol(1, "net_attendance_ratio", lvl, sex="female"),
            ecol(2, "net_attendance_ratio", lvl),
            ecol(3, "gross_attendance_ratio", lvl, sex="male"),
            ecol(4, "gross_attendance_ratio", lvl, sex="female"),
            ecol(5, "gross_attendance_ratio", lvl),
            ecol(6, "gender_parity_index", lvl,
                 population=_GPI.format(lvl=lvl, ages=ages))]
    return TableSpec("2.6", "Taux de fréquentation scolaire", 7, cols,
                     sections={section: pop}, skip_sections=(skip,), age_group=ages,
                     header_end=_HDR)


def _lit(table, title, sex, pop):
    # cats..., Total, Effectif, % alphabétisé(e)s
    cols = [ecol(i, "literacy_status", category=c, base=6) for i, c in enumerate(_LIT)]
    cols.append(ecol(7, "literacy_rate", base=6))
    return TableSpec(table, title, 8, cols, population=pop, sex=sex, age_group="15-49",
                     header_end=_HDR)


SPECS = [
    hh_attainment("2.5.1", "Niveau d'instruction de la population des ménages : hommes",
                  "male", _HHM, _HH, dk=False, header_end=_HDR, sections={"MASCULIN": _HHM}),
    hh_attainment("2.5.2", "Niveau d'instruction de la population des ménages : femmes",
                  "female", _HHF, _HH, dk=False, header_end=_HDR, sections={"FÉMININ": _HHF}),
    _attendance(PRIMARY_FR, SECONDARY_FR, _PRI, "primary", "6-11"),
    _attendance(SECONDARY_FR, PRIMARY_FR, _SEC, "secondary", "12-18"),
    resp_attainment("3.3.1", "Niveau d'instruction par caractéristiques socio-démographiques : femmes",
                    "female", _W, _RESP, order="total_n_med", header_end=_HDR),
    resp_attainment("3.3.2", "Niveau d'instruction par caractéristiques socio-démographiques : hommes",
                    "male", _M, _RESP, order="total_n_med", header_end=_HDR),
    _lit("3.4.1", "Alphabétisation : femmes", "female", _W),
    _lit("3.4.2", "Alphabétisation : hommes", "male", _M),
]


def parse(local_path: str):
    return parse_pages(read_pages(local_path), SPECS, SURVEY, PERIOD, REFERENCE_PERIOD,
                       headings=HEADINGS, wrapped=WRAPPED)


PARSERS = {"cameroon_dhs_2004_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Cameroon/cameroon_dhs_2004_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 77.8,
    ("gross_attendance_ratio", "primary", _PRI): 117.7,
    ("net_attendance_ratio", "secondary", _SEC): 32.8,
    ("gross_attendance_ratio", "secondary", _SEC): 46.3,
    ("median_years_schooling", "all", _HHF, "female"): 2.9,
    ("median_years_schooling", "all", _HHM, "male"): 4.3,
    ("attainment", "all", _W, "female", "Aucun niveau"): 22.4,
    ("median_years_schooling", "all", _W, "female"): 5.5,
    ("median_years_schooling", "all", _M, "male"): 6.7,
    ("literacy_rate", "all", _W, "female"): 64.8,
    ("literacy_rate", "all", _M, "male"): 81.3,
}
