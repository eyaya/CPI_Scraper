"""Cabo Verde INE, IMC 2015 -- "Estatísticas das famílias e condições de vida"
workbook (Principais Quadros) -> education rows.

Tabela 9: literacy rate of the population 15+ and of the youth 15-24, by sex,
for Cabo Verde, Urbano / Rural and the concelhos. See _cv_imc_edu for the
shared rules (values as displayed, one round per survey year).
"""
from __future__ import annotations

from indicators.education.parsers import _cv_imc_edu as C


def parse(local_path: str):
    b = C.Book(local_path)
    rows = C.literacy_t9(b, "2015")
    return C.frame(rows)


PARSERS = {"cabo_verde_imc_2015_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Cabo_Verde/cabo_verde_imc_2015_condicoes_vida.xls"
CHECKS = {
    ("literacy_rate", "all", "Population aged 15 and over", "total", "Total", "2015"): 86.7,
}
