"""Mozambique DHS 2022 final report (INE, with MISAU and ICF) -> tidy health rows.

Official name: "Inquérito Demográfico e de Saúde em Moçambique (IDS) 2022-23",
Relatório Final (INE e ICF, 2024; DHS-8 questionnaire; DHS Program FR389).
Fieldwork 2022-2023 -> period 2022, reference_period "2022/23".

Source: INE Moçambique's own file in its Liferay document library (folder 190711
"Inquérito Demográfico e de Saúde", entry 251844 "IDS 2022-23 Relatorio Final",
848 pages); see sources/mozambique.yaml. NSO-hosted, not the ICF mirror.

ANAEMIA EDITION: this is the edition INE posted in May 2024, whose anaemia tables use
the WHO 2017 cut-offs (children 72.5%, women 51.8%). ICF later issued an updated
edition of FR389 revising the anaemia results to the 2024 WHO cut-offs; the figures
here are the ones the NSO publishes.

Breakdowns as printed: Área de residência, Província (11 provinces incl. Cidade de
Maputo, the first-level admin unit -> `region`), Nível de escolaridade (da mãe),
Quintil de riqueza, age, sex, birth order, ...

NOT IN THIS ROUND'S REPORT: HIV prevalence (no HIV testing in IDS 2022-23; chapter 13
covers knowledge, prior testing and behaviour only) and low birth weight (Quadro 10.1
prints only the share of births with a reported weight, not the share < 2.5 kg).

Module-level workarounds (the shared engine is unchanged):
* all-caps section lines carry a slash ("MULHERES ACTUALMENTE CASADAS/EM UNIÃO
  MARITAL"), which the engine's section pattern does not accept: the slash is
  replaced by a space;
* "Continua..." markers are dropped;
* a group heading that is itself a known heading but continues on the next line
  ("Idade da mãe no nascimento" + "do filho") is joined before parsing;
* Quadro 8.1 prints CIs as "24 IC: (20.29)" (the PT decimal rule turned "20,29" into
  "20.29"): rewritten to the engine's "(CI: 20, 29)" form;
* Quadro 3.9.2 (men) prints "Total 15–49", "50–54", "Total 15–54": the 15-49 total is
  kept as the national row, the 50-54 rows are dropped;
* MMR is a one-line statement in Quadro 14.4, read directly.
"""
from __future__ import annotations

import re

from .dhs_report import (HEADINGS as _SHARED, Col, TableSpec, _norm_heading, _table_pages,
                         parse_table, read_pdf_lines, to_frame)

SURVEY = "Mozambique DHS 2022"
PERIOD = "2022"
REFERENCE_PERIOD = "2022/23"

HEADINGS = {
    "grupo de idade": "age",
    "número de filhos vivos": "living_children",
    "número de crianças alguma vez nascidas": "children_ever_born",
    "situação de maternidade": "maternity_status",
    "a usar diu": "using_iud",
    "idade da mãe no nascimento do filho": "mother_age",
    "idade da mãe ao nascimento da criança": "mother_age",
    "idade da mãe no parto": "mother_age",
    "ordem de nascimento": "birth_order",
    "ordem de nascimentos": "birth_order",
    "ordem de parto": "birth_order",
    "intervalo do nascimento anterior": "birth_interval",
    "intervalo entre nascimentos em meses": "birth_interval",
    "consultas pré-natais": "anc_visits",
    "consultas pré- natais": "anc_visits",
    "lugar do parto": "place_of_delivery",
    "mãe actualmente fumadora ou não": "smoking_status",
    "cartão de saúde": "vaccination_card",
    "combustíveis e tecnologias para cozinhar": "cooking_fuel",
    "tamanho à nascença": "size_at_birth",
    "estado da entrevista da mãe": "mother_interview_status",
    "estado nutricional da mãe": "mother_nutritional_status",
    "província": "region",
}
WRAPPED = {"cidade de", "não sabe/sem", "não verificado ou já não", "tecnologias e",
           "não entrevistada", "primeiro", "excesso de", "nunca"}

_KNOWN = {**_SHARED, **HEADINGS}

_CMW = "Currently married women age 15-49"
_ANTH = "Children under age 5 (de facto, measured)"
_BIRTHS_2Y = {
    "NASCIDOS VIVOS": "Live births in the 2 years preceding the survey",
    "NADOS-MORTOS": "Stillbirths in the 2 years preceding the survey",
    "NASCIDOS VIVOS E NADOS-MORTOS": "Live births and stillbirths in the 2 years preceding the survey",
}
_WOMEN_RECENT = {
    "NASCIDOS VIVOS": "Women age 15-49 with a live birth in the 2 years preceding the survey (most recent birth)",
    "NADOS-MORTOS": "Women age 15-49 with a stillbirth in the 2 years preceding the survey (most recent birth)",
    "NASCIDOS VIVOS E NADOS-MORTOS": "Women age 15-49 with a live birth and/or stillbirth in the 2 years preceding the survey (most recent birth)",
}
_HDR = r"^(caracter[íi]sticas\s+)?seleccionadas\b(?!\s*,)"
MMR_POP = "Live births in the 7 years preceding the survey"

SPECS = [
    # Seg. social, empregador, mutualidades, comercial, outro, nenhum, qualquer, N
    TableSpec("3.9.1", "Cobertura de seguro de saúde: Mulheres", 8,
              [Col(6, "health_insurance_coverage", 7)],
              population="Women age 15-49", sex="female", age_group="15-49"),
    # same without "Outro" (7)
    TableSpec("3.9.2", "Cobertura de seguro de saúde: Homens", 7,
              [Col(5, "health_insurance_coverage", 6)],
              population="Men age 15-49", sex="male", age_group="15-49"),
    # Qualquer, moderno, F.ester, DIU, Inj, Impl, Pílula, Pres m, Pres f, Contr. emerg,
    # MDP, MAL, Outro mod, Trad, Absti. periódica, Coito int., Outro, Não usa, Total, N (20)
    TableSpec("7.4.2", "Uso actual de contraceptivos segundo", 20,
              [Col(0, "contraceptive_prevalence_any", 19),
               Col(1, "contraceptive_prevalence_modern", 19)],
              sections={"MULHERES ACTUALMENTE CASADAS EM UNIÃO MARITAL": _CMW},
              skip_sections=("MULHERES NÃO CASADAS EM UNIÃO MARITAL MAS SEXUALMENTE ACTIVAS",),
              sex="female", age_group="15-49"),
    # Não satisfeita (esp, lim, tot), satisfeita (x3), procura (x3), N, % satisf., % modernos
    TableSpec("7.14.1", "Necessidade e procura de planeamento familiar entre as mulheres actualmente", 12,
              [Col(11, "fp_demand_satisfied_modern", 9)],
              population=_CMW, sex="female", age_group="15-49"),
    # NN (CI), PNN, 1q0, 4q1, 5q0
    TableSpec("8.1", "Mortalidade infantil e na inf", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 5-year period indicated", header_end=r"^ao inquérito", ci=True,
              default_breakdown=("years_preceding_survey", "Anos anteriores ao inquérito")),
    TableSpec("8.2", "Taxas de mortalidade infantil e na infância nos 5 anos", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 5-year period preceding the survey",
              header_end=r"^seleccionadas \(NN\)"),
    TableSpec("8.3", "Taxas de mortalidade infantil e na infância nos 10 anos", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 10-year period preceding the survey",
              header_end=r"^seleccionadas \(NN\)",
              paren_flag="based on 250-499 children"),
    # Médico, Enfermeira, Parteira, APS, P. tradicional, Sem CPN, Total, % qualificado, N
    TableSpec("9.1", "Cuidados pré-natais", 9,
              [Col(7, "anc_skilled_provider", 8)],
              sections=_WOMEN_RECENT, sex="female", age_group="15-49"),
    # Nenhuma, 1, 2-3, 4-7, 8+, NS, Total, 4+ | Sem CPN, <4, 4-6, 7+, NS, Total, % 1o trim.? ;
    # N mulheres, % adiaram, mediana, N com CPN (19)
    TableSpec("9.2", "Número de consultas pré-natais", 19,
              [Col(7, "anc_4plus_visits", 15), Col(4, "anc_8plus_visits", 15)],
              sections=_WOMEN_RECENT, sex="female", age_group="15-49"),
    # Público, Privado, Em casa, Outro, Total, % unidade sanitária, N
    TableSpec("9.8", "Local do parto", 7,
              [Col(5, "facility_delivery", 6)], sections=_BIRTHS_2Y),
    # Médico, Enfermeira, Parteira, P. tradicional, Familiar, Ninguém, Total, % qualificado, N,
    # % pele a pele, N (11)
    TableSpec("9.11", "Assistência durante o parto", 11,
              [Col(7, "skilled_birth_attendance", 8)], sections=_BIRTHS_2Y),
    # <4h, 4-23h, 1-2d, 3-6d, 7-41d, NS, Sem consulta, Total, % 2 dias, N
    TableSpec("9.13", "Cuidados pós-natal", 10,
              [Col(8, "postnatal_check_mother_2days", 9)],
              sections=_WOMEN_RECENT, sex="female", age_group="15-49"),
    # <1h, 1-3h, 4-23h, 1-2d, 3-6d, NS, Não recebeu, Total, % 2 dias, N
    TableSpec("9.16", "Tempo até à primeira consulta pós-natal do recém-nascido", 10,
              [Col(8, "postnatal_check_newborn_2days", 9)],
              population="Most recent live births in the 2 years preceding the survey"),
    # BCG, DPT1-3, OPV0-3, IPV, PCV1-3, Rota1-2, MR1, básicos, nacional, sem vacinas, N |
    # MR2, nacional (24-35), N (22)
    TableSpec("10.4", "Vacinas por características seleccionadas", 22,
              [Col(3, "vaccination_dtp3", 18), Col(14, "vaccination_mcv1", 18),
               Col(15, "fully_vaccinated_basic", 18), Col(16, "fully_vaccinated_national", 18)],
              population="Children age 12-23 months", age_group="12-23 months"),
    # % IRA, N | % procura, % mesmo dia, N
    TableSpec("10.7", "Crianças com sintomas de IRA", 5,
              [Col(2, "ari_care_sought", 4)],
              population="Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # SRO, Zinco, SRO+zinco, SRO+AC, SRO+zinco+AC, SRO ou fluidos, LCR, TRO, TRO+AC, Antibiótico,
    # Antimotilidade, IV, Remédio caseiro, NS, Sem tratamento, N (16)
    TableSpec("10.12", "Sais de rehidratação por via oral", 16,
              [Col(0, "diarrhoea_ors", 15), Col(1, "diarrhoea_zinc", 15),
               Col(2, "diarrhoea_ors_zinc", 15)],
              population="Children under age 5 with diarrhoea in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # HAZ: <-3, <-2, média, N | WHZ: <-3, <-2, >+2, média, N | WAZ: <-3, <-2, média, N (13)
    TableSpec("11.1", "Estado nutricional das crianças", 13,
              [Col(1, "stunting", 3), Col(5, "wasting", 8), Col(6, "overweight", 8),
               Col(10, "underweight", 12)],
              population=_ANTH, age_group="0-59 months"),
    # 0-5m: % exclusiva, % mista, N | 12-23m: % amamenta, N | 0-23m: % biberão, N
    TableSpec("11.4", "Estado de amamentação segundo a idade", 7,
              [Col(0, "exclusive_breastfeeding", 2)],
              population="Youngest children age 0-5 months living with their mother",
              age_group="0-5 months"),
    # Qualquer, ligeira, moderada, severa, N
    TableSpec("11.12", "Prevalência da anemia nas crianças", 5,
              [Col(0, "anaemia_children", 4)],
              population="Children age 6-59 months tested for anaemia", age_group="6-59 months"),
    TableSpec("11.17", "Prevalência da anemia em mulheres", 5,
              [Col(0, "anaemia_women", 4)],
              population="Women age 15-49 tested for anaemia", sex="female", age_group="15-49"),
    # % qualquer rede, % RTI, média, média RTI, N | 1/2 pessoas qualquer, RTI, N (8)
    TableSpec("12.1", "Posse de redes mosquiteiras", 8,
              [Col(1, "itn_household_ownership", 4)], population="Households"),
    # % qualquer rede, % RTI, N | em AF com RTI: % RTI, N
    TableSpec("12.6", "Uso de redes mosquiteiras por crianças", 5,
              [Col(1, "itn_use_children", 2)],
              population="Children under age 5 who stayed in the household the night before the survey",
              age_group="0-59 months"),
]

_CI = re.compile(r"(\d+) IC: \((\d+)\.(\d+)\)")


def _prepare(lines: list[str]) -> list[str]:
    out: list[str] = []
    for l in lines:
        s = l.strip()
        if re.fullmatch(r"Continua(?:…|\.\.\.)?", s):
            continue
        if "/" in s and s.upper() == s and not re.search(r"\d", s[:-1]) and len(s) > 8:
            s = re.sub(r"\s*/\s*", " ", s)
        s = _CI.sub(r"\1 (CI: \2, \3)", s)
        s = re.sub(r"^Notas\s?:", "Nota:", s)   # the engine's end pattern knows "Nota:" only
        if re.match(r"^[A-Za-z]{2,6}:?\s?= ?[^\W\d_]", s):
            s = "Nota: " + s           # abbreviation legend ("IC = Intervalo ...") ends a table
        if out:
            prev = out[-1]
            joined = _norm_heading(prev + " " + s)
            if _norm_heading(prev) in _KNOWN and joined in _KNOWN:
                out[-1] = prev + " " + s
                continue
        out.append(s)
    return out


def read_pages(path: str) -> list[list[str]]:
    return [_prepare(p) for p in read_pdf_lines(path, lang="pt")]


def _rec(topic, population, value, table, code, sex="total", age_group="Total",
         unit="percent", lo=None, hi=None):
    return {"topic": topic, "population": population, "sex": sex, "age_group": age_group,
            "breakdown": "total", "breakdown_label": "Total", "breakdown_value": "Total",
            "geography": "Total country", "value": value, "unit": unit, "ci_low": lo,
            "ci_high": hi, "base_n": None, "flag": "", "table_ref": f"Table {table}",
            "series_code": code}


def _mmr(pages):
    """Quadro 14.4: 'Razão de mortalidade materna (RMM)2 233 IC: (131, 335)'."""
    pi, li = _table_pages(pages, TableSpec("14.4", "Razão de mortalidade materna", 1, []))[0]
    for s in pages[pi][li:]:
        m = re.match(r"^Razão de mortalidade materna \(RMM\)\d?\s+(\d+)\s+IC:\s*\((\d+),\s*(\d+)\)$", s)
        if m:
            v, lo, hi = map(float, m.groups())
            return [_rec("maternal_mortality_ratio", MMR_POP, v, "14.4", "T14.4:mmr", sex="female",
                         age_group="15-49", unit="per_100000_live_births", lo=lo, hi=hi)]
    raise ValueError("Quadro 14.4: MMR line not found")


def parse_records(local_path: str) -> list[dict]:
    pages = read_pages(local_path)
    recs: list[dict] = []
    for spec in SPECS:
        if spec.header_end == TableSpec.header_end:
            spec.header_end = _HDR
        got = parse_table(pages, spec, HEADINGS, WRAPPED)
        if spec.table == "3.9.2":
            kept = []
            for r in got:
                if r["breakdown_value"] == "Total 15–49":
                    r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total")
                elif r["breakdown_value"] in ("50–54", "Total 15–54"):
                    continue
                kept.append(r)
            got = kept
        pops = {r["population"] for r in got}
        done = {r["population"] for r in got if r["breakdown"] == "total"}
        if spec.table not in ("8.1", "8.3") and pops - done:
            raise ValueError(f"Quadro {spec.table}: no Total row for {sorted(pops - done)}")
        recs.extend(got)
    return recs + _mmr(pages)


def parse(local_path: str):
    return to_frame(parse_records(local_path), SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"mozambique_dhs_2022": parse}
# Retained source + printed national totals, replayed by tests/test_offline.py.
SOURCE_FILE = ("Mozambique", "mozambique_ids_2022_23_relatorio_final.pdf")
CHECKS = {
    ("contraceptive_prevalence_modern", _CMW): 25.4,
    ("contraceptive_prevalence_any", _CMW): 26.4,
    ("fp_demand_satisfied_modern", _CMW): 48.0,
    ("neonatal_mortality_rate", "Births in the 5-year period preceding the survey"): 24.0,
    ("anc_skilled_provider", _WOMEN_RECENT["NASCIDOS VIVOS"]): 87.0,
    ("anc_4plus_visits", _WOMEN_RECENT["NASCIDOS VIVOS"]): 48.6,
    ("facility_delivery", _BIRTHS_2Y["NASCIDOS VIVOS"]): 64.6,
    ("skilled_birth_attendance", _BIRTHS_2Y["NASCIDOS VIVOS"]): 67.5,
    ("postnatal_check_mother_2days", _WOMEN_RECENT["NASCIDOS VIVOS"]): 35.8,
    ("vaccination_dtp3", "Children age 12-23 months"): 50.4,
    ("fully_vaccinated_basic", "Children age 12-23 months"): 38.0,
    ("diarrhoea_ors", "Children under age 5 with diarrhoea in the 2 weeks preceding the survey"): 49.8,
    ("exclusive_breastfeeding", "Youngest children age 0-5 months living with their mother"): 55.5,
    ("anaemia_children", "Children age 6-59 months tested for anaemia"): 72.5,
    ("anaemia_women", "Women age 15-49 tested for anaemia"): 51.8,
    ("itn_household_ownership", "Households"): 56.5,
    ("itn_use_children", "Children under age 5 who stayed in the household the night before the survey"): 42.5,
    ("health_insurance_coverage", "Women age 15-49"): 1.4,
    ("health_insurance_coverage", "Men age 15-49"): 3.4,
    ("maternal_mortality_ratio", MMR_POP): 233.0,
}
