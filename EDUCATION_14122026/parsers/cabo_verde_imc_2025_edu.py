"""Cabo Verde INE, IMC 2025 -- "Estatísticas das famílias e condições de vida"
workbook (Principais Quadros) -> education rows.

Tabela 9: literacy rate of the population 15+ and of the youth 15-24, by sex,
for Cabo Verde, Urbano / Rural and the concelhos. See _cv_imc_edu for the
shared rules (values as displayed, one round per survey year).

Also the SDG 4 evolution tables 2022-2025: completion (Tabelas 13.2-13.5:
share of 14-16 / 16-18 / 20-22 / 23-25 year-olds with at least the 6th /
8th / 12th grade / higher education completed) and out of school
(Tabelas 14.2-14.4: ages 4-5, 4-14, 15-17); every year 2022-2025 goes to
its own round (no other edition in this collection prints them).
"""
from __future__ import annotations

from indicators.education.parsers import _cv_imc_edu as C


def parse(local_path: str):
    b = C.Book(local_path)
    rows = C.literacy_t9(b, "2025")
    yrs = {"2022", "2023", "2024", "2025"}
    for sh, lvl, pop, age in (
            ("TAB_13.2", "primary", "Population aged 14-16 (at least 6th grade completed)", "14-16"),
            ("TAB_13.3", "lower_secondary", "Population aged 16-18 (at least 8th grade completed)", "16-18"),
            ("TAB_13.4", "upper_secondary", "Population aged 20-22 (at least 12th grade completed)", "20-22"),
            ("TAB_13.5", "tertiary", "Population aged 23-25 (higher education completed)", "23-25")):
        rows += C.evolution(b, sh, yrs, "completion_rate", lvl, pop, age, "2025", "Tabela " + sh[4:])
    for sh, lvl, pop, age in (
            ("TAB_14.2", "pre_primary", "Children aged 4-5", "4-5"),
            ("TAB_14.3", "all", "Children aged 4-14", "4-14"),
            ("TAB_14.4", "all", "Children aged 15-17", "15-17")):
        rows += C.evolution(b, sh, yrs, "out_of_school_rate", lvl, pop, age, "2025", "Tabela " + sh[4:])
    return C.frame(rows)


PARSERS = {"cabo_verde_imc_2025_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Cabo_Verde/cabo_verde_imc_2025_condicoes_vida.xlsx"
CHECKS = {
    ("literacy_rate", "all", "Population aged 15 and over", "total", "Total", "2025"): 89.7,
    ("out_of_school_rate", "pre_primary", "Children aged 4-5", "total", "Total", "2022"): 9.2,
    ("out_of_school_rate", "pre_primary", "Children aged 4-5", "total", "Total", "2023"): 4.5,
    ("completion_rate", "primary", "Population aged 14-16 (at least 6th grade completed)", "total", "Total", "2023"): 100.0,
}
