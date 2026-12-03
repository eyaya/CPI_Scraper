"""Mozambique AIS 2009 final report (INS/MISAU, INE and ICF Macro) -> tidy health rows.

Official name: "Inquérito Nacional de Prevalência, Riscos Comportamentais e
Informação sobre o HIV e SIDA em Moçambique (INSIDA) 2009", Relatório Final
(November 2010; DHS Program AIS8). Conducted by the Instituto Nacional de Saúde
(INS) of the Ministry of Health (MISAU) in collaboration with the Instituto
Nacional de Estatística (INE) -- INE is a named implementing agency and co-author
("INS, INE e ICF Macro") -- with technical assistance from ICF Macro. An AIDS
indicator survey: survey_type "ais". Fieldwork June - September 2009 -> period
2009, reference_period "2009".

Source: THE DHS PROGRAM (ICF) COPY, AS A FALLBACK -- no copy exists on INE's
domain (no Wayback capture of an INSIDA file under ine.gov.mz; the Liferay portal
lists none); MISAU / INS are Ministry of Health hosts, not the NSO. See
sources/mozambique_ais_2009.yaml.

COVERS (in scope): HIV prevalence among women, men and both sexes age 15-49
(Quadro 11.3, section "TOTAL 15-49", and Quadro 11.4). INSIDA tested adults age
15-64; the 50-64 section of Quadro 11.3 is not emitted, so the populations stay
the standard 15-49 ones.

NOT IN THIS REPORT: every other in-scope topic. Quadro 10.2 prints children
under 5 who slept under ANY mosquito net (no ITN figure); there is no household
net-ownership table, no maternal / child health, nutrition, anaemia, family
planning or mortality module.

Breakdowns as printed: Residência, Província (11, incl. Maputo Província and
Maputo Cidade -> `region`), Região (Norte / Centro / Sul, a grouping of provinces
-> `zone`, with its Urbana / Rural sub-rows labelled "<Região> - Urbana"),
Nível de escolaridade, Quintil de riqueza, religion, marital status, ...

Module-level workarounds (the shared engine is unchanged):
* Counts are printed with a POINT as thousands separator ("1.663"): any token
  with exactly three decimals is a count and loses the point (percentages are
  printed with one decimal).
* Section titles carry digits ("TOTAL 15-49", "TOTAL 50-64"), which the engine
  does not read as sections: they are renamed to letter-only titles.
* "Total 15-49" is the Total row; Quadro 11.4 repeats 11.3's national total, so
  its Total row is not emitted.
"""
from __future__ import annotations

import re

from .dhs_report import Col, TableSpec, parse_table, read_pdf_lines, to_frame

SURVEY = "Mozambique AIS 2009"
SURVEY_TYPE = "ais"
PERIOD = "2009"
REFERENCE_PERIOD = "2009"

HEADINGS = {
    "província": "region",
    "região": "zone",
    "religião": "religion",
    "ocupação (nos últimos 12 meses)": "employment",
    "tipo de união marital": "union_type",
    "número de vezes em que dormiu fora de casa na última semana": "times_away",
    "número de vezes em que esteve fora de casa nos últimos 12 meses (por um mês ou mais)": "time_away",
}
WRAPPED = {"número de vezes em que dormiu", "número de vezes em que esteve",
           "número de vezes em que esteve fora de casa nos últimos 12 meses"}

HIV_W = "Women age 15-49 tested for HIV"
HIV_M = "Men age 15-49 tested for HIV"
HIV_T = "Women and men age 15-49 tested for HIV"
_S1549 = "TOTAL QUINZE A QUARENTA E NOVE ANOS"
_SECTIONS = {"TOTAL 15-49": _S1549, "TOTAL 50-64": "TOTAL CINQUENTA A SESSENTA E QUATRO ANOS",
             "TOTAL 15-64": "TOTAL QUINZE A SESSENTA E QUATRO ANOS"}
_SKIP = tuple(v for v in _SECTIONS.values() if v != _S1549)
_REGIOES = {"Norte", "Centro", "Sul"}


def _hiv(table, title, **kw):
    # Women: % HIV+, N | Men: % HIV+, N | Total: % HIV+, N
    return [TableSpec(table, title, 6, [Col(i, "hiv_prevalence", i + 1)], sex=sex,
                      age_group="15-49", paren_flag="baseada em 25-49 casos não ponderados", **kw)
            for i, sex in ((0, "female"), (2, "male"), (4, "total"))]


def _pops(specs):
    pop = {"female": HIV_W, "male": HIV_M, "total": HIV_T}
    for s in specs:
        if s.sections is not None:
            s.sections = {_S1549: pop[s.sex]}
        else:
            s.population = pop[s.sex]
    return specs


SPECS = _pops(_hiv("11.3", "Prevalência de HIV por características sociodemográficas",
                   sections={}, skip_sections=_SKIP)
              + _hiv("11.4", "Prevalência de HIV por características sociodemográficas"))
_DROP_TOTAL = {"11.4"}


def _prep(pages: list[list[str]]) -> list[list[str]]:
    out = []
    for lines in pages:
        new, tid, reg = [], None, None
        for s in lines:
            m = re.match(r"^Quadro (\d+\.\d+)(?![\d.])", s)
            if m:
                tid = m.group(1)
                new.append(s)
                continue
            if tid in ("11.3", "11.4"):
                s = _SECTIONS.get(s.strip(), s)
                s = re.sub(r"(?<![\d.])(\d{1,3})\.(\d{3})(?![\d.])", r"\1\2", s)
                s = re.sub(r"^Total 15-49 ", "Total ", s)
                label = s.split(" ", 1)[0]
                if label in _REGIOES:
                    reg = label
                elif reg and label in ("Urbana", "Rural"):
                    s = f"{reg} - {s}"
                elif not re.search(r"\d", s):        # a heading ends the Região block
                    reg = None
            new.append(s)
        out.append(new)
    return out


def parse(local_path: str):
    pages = _prep(read_pdf_lines(local_path, lang="pt"))
    recs: list[dict] = []
    for spec in SPECS:
        got = parse_table(pages, spec, HEADINGS, WRAPPED)
        if spec.table in _DROP_TOTAL:
            got = [r for r in got if r["breakdown"] != "total"]
        recs.extend(got)
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD, SURVEY_TYPE)


PARSERS = {"mozambique_ais_2009": parse}
SOURCE_FILE = ("Mozambique", "mozambique_insida_2009_relatorio_final.pdf")
CHECKS = {
    ("hiv_prevalence", HIV_W): 13.1,
    ("hiv_prevalence", HIV_M): 9.2,
    ("hiv_prevalence", HIV_T): 11.5,
}
