"""Mozambique AIS 2015 HIV prevalence (IMASIDA 2015 supplemental report) -> tidy rows.

Official name: "Inquérito de Indicadores de Imunização, Malária e HIV/SIDA em
Moçambique (IMASIDA) 2015: Relatório Suplementar Incorporando os Resultados de
Biomarcadores de Antiretrovirais" (MISAU, INE e ICF, 2019; DHS Program AIS12_SP).

WHY A SECOND MODULE FOR ONE ROUND: the IMASIDA 2015 final report (mozambique_ais_2015)
had its chapters 12-14 (HIV prevalence, incidence, treatment cascade) REMOVED after
antiretroviral biomarker testing; the revised chapters exist only in this supplemental
report, so HIV prevalence for the round comes from here. Same SURVEY label, so the rows
sit beside the final report's rows in out/mozambique_health.csv (no topic overlaps).

Source: THE DHS PROGRAM (ICF) COPY, AS A FALLBACK -- no copy on INE's domain (live
portal or Wayback). See sources/mozambique_ais_2015_hiv.yaml.

Tables: Quadro 2.3 (by age) and 2.4 (by socio-economic characteristics: religion,
employment, residence, province, education, wealth), each with women / men / total
columns -> populations "Women age 15-49 tested for HIV", "Men age 15-49 tested for
HIV", "Women and men age 15-49 tested for HIV". The printed "Total 15-49" row is the
national figure (kept once, from Quadro 2.3; 2.4 prints the same row); the 50-59 and
"Total 15-59" rows are dropped (15-49 population).
Thousands printed with a POINT ("5.809") are rejoined.
"""
from __future__ import annotations

import re

from .dhs_report import Col, TableSpec, parse_table, read_pdf_lines, to_frame

SURVEY = "Mozambique AIS 2015"
SURVEY_TYPE = "ais"
PERIOD = "2015"
REFERENCE_PERIOD = "2015/16"

HEADINGS = {
    "religião": "religion",
    "emprego (nos últimos doze meses)": "employment",
    "província": "region",
}

HIV_W = "Women age 15-49 tested for HIV"
HIV_M = "Men age 15-49 tested for HIV"
HIV_T = "Women and men age 15-49 tested for HIV"

_SPLIT = [(0, 1, HIV_W, "female"), (2, 3, HIV_M, "male"), (4, 5, HIV_T, "total")]
SPECS = []
for _v, _n, _pop, _sex in _SPLIT:
    # Mulheres: % HIV+, N | Homens: % HIV+, N | Total: % HIV+, N (6)
    SPECS.append(TableSpec("2.3", "Prevalência de HIV por idade", 6,
                           [Col(_v, "hiv_prevalence", _n)], population=_pop, sex=_sex,
                           age_group="15-49", header_end=r"^Idade HIV",
                           default_breakdown=("age", "Idade")))
    SPECS.append(TableSpec("2.4", "Prevalência de HIV por características socioecon", 6,
                           [Col(_v, "hiv_prevalence", _n)], population=_pop, sex=_sex,
                           age_group="15-49"))

_THOUSANDS = re.compile(r"(?<![\w.,])(\(?\d{1,3})\.(\d{3})(\)?)(?![\w.,])")


def read_pages(path: str) -> list[list[str]]:
    pages = read_pdf_lines(path, lang="pt")
    return [[_THOUSANDS.sub(r"\1\2\3", l) for l in pg] for pg in pages]


def parse_records(local_path: str) -> list[dict]:
    pages = read_pages(local_path)
    recs = []
    for spec in SPECS:
        got = []
        for r in parse_table(pages, spec, HEADINGS):
            v = r["breakdown_value"]
            if v == "Total 15-49":
                r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total")
            elif v in ("50-59", "Total 15-59"):
                continue
            got.append(r)
        if not any(r["breakdown"] == "total" for r in got):
            raise ValueError(f"Quadro {spec.table}: no 'Total 15-49' row")
        if spec.table == "2.4":       # same national figure as Quadro 2.3: keep it once
            got = [r for r in got if r["breakdown"] != "total"]
        recs.extend(got)
    return recs


def parse(local_path: str):
    return to_frame(parse_records(local_path), SURVEY, PERIOD, REFERENCE_PERIOD, SURVEY_TYPE)


PARSERS = {"mozambique_ais_2015_hiv": parse}
# Retained source + printed national totals, replayed by tests/test_offline.py.
SOURCE_FILE = ("Mozambique", "mozambique_imasida_2015_relatorio_suplementar.pdf")
CHECKS = {
    ("hiv_prevalence", HIV_W): 15.4,
    ("hiv_prevalence", HIV_M): 10.1,
    ("hiv_prevalence", HIV_T): 13.2,
}
