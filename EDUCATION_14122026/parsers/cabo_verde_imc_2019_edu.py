"""Cabo Verde INE, IMC 2019 -- "Estatísticas das famílias e condições de vida"
workbook (Principais Quadros) -> education rows.

Tabela 9: literacy rate of the population 15+ and of the youth 15-24, by sex,
for Cabo Verde, Urbano / Rural and the concelhos. See _cv_imc_edu for the
shared rules (values as displayed, one round per survey year).

Also Tabelas 10 / 11 (evolution of literacy 15+ / 15-24, 2012-2019): only
2012, 2013 and 2014 are emitted (rounds Cabo Verde IMC 2012-2014; those
editions' own workbooks print no literacy table). 2015-2019 come from
their own editions.
"""
from __future__ import annotations

from indicators.education.parsers import _cv_imc_edu as C


def parse(local_path: str):
    b = C.Book(local_path)
    rows = C.literacy_t9(b, "2019")
    rows += C.evolution(b, "TAB_10", {"2012", "2013", "2014"}, "literacy_rate", "all",
                        *C.LIT["15"], "2019", "Tabela 10")
    rows += C.evolution(b, "TAB_11", {"2012", "2013", "2014"}, "literacy_rate", "all",
                        *C.LIT["15-24"], "2019", "Tabela 11")
    return C.frame(rows)


PARSERS = {"cabo_verde_imc_2019_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Cabo_Verde/cabo_verde_imc_2019_condicoes_vida.xls"
CHECKS = {
    ("literacy_rate", "all", "Population aged 15 and over", "total", "Total", "2019"): 88.5,
    ("literacy_rate", "all", "Population aged 15 and over", "total", "Total", "2012"): 85.3,
    ("literacy_rate", "all", "Population aged 15 and over", "total", "Total", "2014"): 86.5,
}
