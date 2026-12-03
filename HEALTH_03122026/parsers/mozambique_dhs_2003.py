"""Mozambique DHS 2003 final report (INE, with MISAU and ORC Macro) -> tidy health rows.

Official name: "Moçambique Inquérito Demográfico e de Saúde 2003" (IDS 2003; DHS-4;
DHS Program FR161), Relatório Final, June 2005. Implemented by the Instituto Nacional
de Estatística (INE) and the Ministério da Saúde (MISAU), with technical assistance from
MEASURE DHS+/ORC Macro (title page). Fieldwork August-December 2003 -> period 2003,
reference_period "2003".

Source: INE Moçambique's own file from its former Plone site
(www.ine.gov.mz/operacoes-estatisticas/inqueritos/inquerito-demografico-e-de-saude/
ids-2003.pdf, 374 pages), via its Wayback `id_` capture of 2015-04-09. See
sources/mozambique_dhs_2003.yaml.

Breakdowns as printed: Residência, Província (10 provinces + Maputo Cidade -> `region`),
Nível de escolaridade (da mãe), Quintil de riqueza, age, sex, birth order, ...

DHS-4 windows: births in the 5 years preceding the survey; NMR by background
characteristics for the 10-year period (Quadro 8.2, which here prints a Total row);
5-year NMR from Quadro 8.1. Anthropometry uses the NCHS/CDC/WHO reference (the report's
own definition), not the 2006 WHO standard.

Populations written as the tables state them:
* low birth weight (Quadro 9.7) is the share of ALL live births in the 5 years weighing
  < 2.5 kg (49 percent were not weighed), hence population "Live births in the 5 years
  preceding the survey", not the "... with a reported birth weight" of later rounds;
* PNC within 2 days (Quadro 9.8) is for the most recent NON-INSTITUTIONAL birth;
* ARI care sought (Quadro 9.13) is among children with ARI symptoms and/or fever.

NOT IN THIS ROUND'S REPORT (or not published as a figure):
* ANC from a skilled provider, skilled birth attendance, facility delivery: Quadros 9.1,
  9.6 and 9.5 print only the distributions by provider / place, with no "skilled" or
  "health facility" total column; summing columns would be a derived figure;
* demand satisfied by MODERN methods: Quadro 7.3 prints only demand satisfied (any
  method);
* ITN household ownership / children under ITN: the IDS 2003 asked about nets only
  of women (Quadros 9.14.1-3: women owning any or a treated net; women and children
  sleeping under ANY net) - no household or ITN measure;
* HIV prevalence and anaemia (no biomarker testing in IDS 2003), overweight (no
  weight-for-height > +2 SD column), zinc, newborn PNC, ANC 8+, health insurance,
  fully vaccinated by the national schedule.

Module-level workarounds (the shared engine is unchanged):
* thousands are printed with a POINT ("6.199"): any number with exactly three decimals
  is rejoined (no percentage or rate in these tables has three decimals);
* rule lines of dashes are dropped; footnotes glued to their marker ("1Calculada ...")
  and legends ("ARI = ...") become "Nota:" lines so the table ends there;
* ANC 4+ is read directly from the transposed Quadros 9.2.2 (by province, with Total)
  and 9.2.1 (by residence; set inside two-column text);
* Quadro 10.2 (breastfeeding) has residence blocks and a Total block by age: the
  "<6" row of each block (rural, urban, national) and the Total block's <2, 2-3, 4-5
  age rows are read directly;
* MMR is printed in the chapter text above Quadro 8.10 ("razão de mortalidade materna
  ... estimada em 408 ... entre 327 e 492"), ten years before the survey.
"""
from __future__ import annotations

import re

from .dhs_report import (HEADINGS as _SHARED, Col, TableSpec, _norm_heading, _table_pages,
                         parse_table, read_pdf_lines, to_frame)

SURVEY = "Mozambique DHS 2003"
PERIOD = "2003"
REFERENCE_PERIOD = "2003"

HEADINGS = {
    "níve l de escolaridade da mãe": "education",
    "nível de escolaridade da mãe": "education",
    "idade da mãe na época do nascimento": "mother_age",
    "idade da mãe": "mother_age",
    "número de ordem": "birth_order",
    "ordem de nascimento": "birth_order",
    "intervalo do nascimento anterior": "birth_interval",
    "intervalo de nascimento en meses": "birth_interval",
    "tamanho ao nascer": "size_at_birth",
    "tamanho da criança ao nascer": "size_at_birth",
    "número consultas no prénatal": "anc_visits",
    "idade da crianca em meses": "age",
    "idade da criança": "age",
    "idade em meses": "age",
    "estatuto de fumar da mãe": "smoking_status",
    "estatuto da mãe": "mother_interview_status",
    "número de filhos": "living_children",
    "sexo da criança": "sex",
}
WRAPPED = {"mãe não entrevistada"}
_KNOWN = {**_SHARED, **HEADINGS}

_CMW = "Currently married women age 15-49"
_W5 = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_PNC = ("Women age 15-49 with a non-institutional live birth in the 5 years preceding the "
        "survey (most recent non-institutional birth)")
_LB5 = "Live births in the 5 years preceding the survey"
_CH = "Children age 12-23 months"
_ARI = "Children under age 5 with symptoms of ARI and/or fever in the 2 weeks preceding the survey"
_DIAR = "Children under age 5 with diarrhoea in the 2 weeks preceding the survey"
_ANTH = "Children under age 5 (de facto, measured)"
_EBF = "Youngest children age 0-5 months living with their mother"
_NMR10 = "Births in the 10-year period preceding the survey"
MMR_POP = "Live births in the 10 years preceding the survey"
_F = dict(sex="female", age_group="15-49")
# the column-header line "Característica ..."; captions also start lines with
# "características seleccionadas," / "características sócio-económicas", which must not match
_HDR = r"^caracter[íi]stica(?!s?\s+(?:seleccionadas|s[óo]cio|demogr))"
_NMR = [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")]

SPECS = [
    # Algum método, Algum moderno, Ester. fem., Pílula, DIU, Injecções, Condom, Algum
    # tradicional, Abst. periódica, Coito interr., Outro, Não usando, N mulheres (13)
    TableSpec("5.5", "Uso actual de métodos contraceptivos por características", 13,
              [Col(0, "contraceptive_prevalence_any", 12),
               Col(1, "contraceptive_prevalence_modern", 12)], population=_CMW, **_F),
    # Anos anteriores (+ anos calendários in the label): NN, PNN, 1q0, 4q1, 5q0
    TableSpec("8.1", "Mortalidade infantil e na inf", 5, _NMR,
              population="Births in the 5-year period indicated", header_end=r"^ao inquérito calend",
              default_breakdown=("years_preceding_survey", "Anos anteriores ao inquérito")),
    # NN, PNN, 1q0, 4q1, 5q0 (10 years; Total row printed)
    TableSpec("8.2", "Mortalidade infantil e na infância por características", 5, _NMR,
              population=_NMR10),
    # Até 2 dias, 3-6 dias, 7-41 dias, NS, Não teve, Total, N mulheres (7)
    TableSpec("9.8", "Cuidado pós-parto", 7, [Col(0, "postnatal_check_mother_2days", 6)],
              population=_PNC, **_F),
    # % cesariana | peso: não pesado, <2.5, 2.5+, NS, Total | tamanho: muito pequeno,
    # menor, médio+, NS, Total | N nascimentos (12)
    TableSpec("9.7", "Características do parto", 12, [Col(2, "low_birth_weight", 11)],
              population=_LB5),
    # BCG, Tríplice 1-3, Pólio 0-3, Sarampo, Todas, Nenhuma, % cartão, N (13)
    TableSpec("9.11", "Vacinação por características", 13,
              [Col(3, "vaccination_dtp3", 12), Col(8, "vaccination_mcv1", 12),
               Col(9, "fully_vaccinated_basic", 12)], population=_CH, age_group="12-23 months"),
    # % IRA, % febre, N crianças | % procurou cuidados, N com IRA e/ou febre (5)
    TableSpec("9.13", "Prevalência e tratamento das infecções respiratórias", 5,
              [Col(3, "ari_care_sought", 4)], population=_ARI, age_group="0-59 months"),
    # % unidade sanitária, Pacote SRO, Mistura caseira, SRO ou mistura, Aumento, TRO,
    # Comprimido, Injecção, IV, Remédio caseiro, NS, Sem tratamento, N (13)
    TableSpec("9.20", "Tratamento da diarreia", 13, [Col(1, "diarrhoea_ors", 12)],
              population=_DIAR, age_group="0-59 months"),
    # HAZ: -3, -2 | WHZ: -3, -2 | WAZ: -3, -2 | N (7)
    TableSpec("10.10", "Estado nutricional das crianças menores de cinco anos por características demo", 7,
              [Col(1, "stunting", 6), Col(3, "wasting", 6), Col(5, "underweight", 6)],
              population=_ANTH, age_group="0-59 months"),
    TableSpec("10.11", "Estado nutricional das crianças menores de cinco anos por características socio", 7,
              [Col(1, "stunting", 6), Col(3, "wasting", 6), Col(5, "underweight", 6)],
              population=_ANTH, age_group="0-59 months"),
]


# ------------------------------------------------------------------ reading
_THOUSANDS = re.compile(r"(?<![\w.,])(\(?\d{1,3})\.(\d{3})(?:\.(\d{3}))?(\)?)(?![\w.,])")


def _wraps(prev: str, s: str) -> bool:
    """True if `s` continues the label-only heading line `prev`."""
    if re.search(r"\d[\d.]*\)?$", prev) and not re.search(r"[^\W\d_]\d$", prev):
        return False                                  # prev is a data row
    j = _norm_heading(prev + " " + s)
    return j in _KNOWN or any(k.startswith(j + " ") for k in _KNOWN)


def _prepare(lines: list[str]) -> list[str]:
    out: list[str] = []
    for l in lines:
        s = l.strip()
        if not s or re.fullmatch(r"[–—_\-\s]+", s):
            continue                                  # rule lines
        s = _THOUSANDS.sub(lambda m: m.group(1) + m.group(2) + (m.group(3) or "") + m.group(4), s)
        s = re.sub(r"^Notas\s?:", "Nota:", s)
        if (re.match(r"^\d{1,2}[A-ZÀ-Ú][a-zà-ú]", s)          # "1Calculada com ..."
                or re.match(r"^[A-Z]{2,5}\s?= ?[^\W\d_]", s)):  # "ARI = Infecções ..."
            s = "Nota: " + s
        if out and re.fullmatch(r"\d", out[-1]):     # a footnote marker set on its own line
            if _norm_heading(s) in _KNOWN or any(k.startswith(_norm_heading(s) + " ") for k in _KNOWN):
                out.pop()                             # ... of a heading ("Ordem de nascimento2")
            elif re.match(r"[A-ZÀ-Ú][a-zà-ú]", s):
                out[-1] = "Nota: " + out[-1] + s       # ... of a footnote text
                continue
        if out and _wraps(out[-1], s):
            out[-1] = out[-1] + " " + s               # heading wrapped over two or three lines
            continue
        out.append(s)
    return out


def read_pages(path: str) -> list[list[str]]:
    return [_prepare(p) for p in read_pdf_lines(path, lang="pt")]


# ------------------------------------------------------------------ custom tables
def _rec(topic, population, value, table, code, breakdown="total", label="Total", bval="Total",
         sex="total", age_group="Total", unit="percent", base=None, ci=(None, None)):
    return {"topic": topic, "population": population, "sex": sex, "age_group": age_group,
            "breakdown": breakdown, "breakdown_label": label, "breakdown_value": bval,
            "geography": bval if breakdown == "region" else "Total country", "value": value,
            "unit": unit, "ci_low": ci[0], "ci_high": ci[1], "base_n": base, "flag": "",
            "table_ref": f"Table {table}", "series_code": code}


_PROV = ["Niassa", "Cabo Delgado", "Nampula", "Zambézia", "Tete", "Manica", "Sofala",
         "Inhambane", "Gaza", "Maputo", "Maputo Cidade"]


def _anc4(pages):
    """Quadro 9.2.2 (transposed, by province + Total) and 9.2.1 (by residence)."""
    recs = []
    pi, li = _table_pages(pages, TableSpec("9.2.2", "Número de consultas pré-natais", 1, []))[0]
    lines = pages[pi][li:]
    four = [float(x) for x in next(s for s in lines if s.startswith("4+ ")).split()[1:]]
    num = [float(x) for x in next(s for s in lines if s.startswith("Número de mulheres ")).split()[3:]]
    if len(four) != 12 or len(num) != 12:
        raise ValueError(f"Quadro 9.2.2: unexpected layout {four} / {num}")
    for name, v, n in zip(_PROV + ["Total"], four, num):
        if name == "Total":
            recs.append(_rec("anc_4plus_visits", _W5, v, "9.2.2", "T9.2.2:4plus", base=n, **_F))
        else:
            recs.append(_rec("anc_4plus_visits", _W5, v, "9.2.2", "T9.2.2:4plus", "region",
                             "Província", name, base=n, **_F))
    pi, li = _table_pages(pages, TableSpec("9.2.1", "Número de consultas pré-natais", 1, []))[0]
    lines = pages[pi][li:]
    four = [float(x) for x in next(s for s in lines if re.match(r"^4\+ [\d.]+ [\d.]+ [\d.]+$", s)).split()[1:]]
    num = [float(x) for x in next(s for s in lines if "Número de mulheres" in s).split()[-3:]]
    if four[2] != recs[-1]["value"] or num[2] != recs[-1]["base_n"]:
        raise ValueError("Quadro 9.2.1: Total differs from Quadro 9.2.2")
    for name, v, n in zip(("Rural", "Urbana"), four, num):
        recs.append(_rec("anc_4plus_visits", _W5, v, "9.2.1", "T9.2.1:4plus", "residence",
                         "Residência", name, base=n, **_F))
    return recs


def _ebf(pages):
    """Quadro 10.2: '<6' row of the Área rural / Área urbana / Total blocks; Total-block
    age rows <2, 2-3, 4-5. Columns: não, exclusiva, água, líquidos, leites, complementação,
    Total, N crianças, % biberão, N (10)."""
    pi, li = _table_pages(pages, TableSpec("10.2", "Condição da amamentação", 1, []))[0]
    block, recs = None, []
    for s in pages[pi][li + 1:]:
        if s.startswith("Nota:"):
            break
        if s in ("Área rural", "Área urbana", "Total"):
            block = s
            continue
        toks = s.split()
        if block is None or len(toks) != 11 or not re.fullmatch(r"<?\d+(?:-\d+)?", toks[0]):
            continue
        age, v, n = toks[0], float(toks[2]), float(toks[8])
        if age == "<6":
            if block == "Total":
                recs.append(_rec("exclusive_breastfeeding", _EBF, v, "10.2", "T10.2:c1",
                                 age_group="0-5 months", base=n))
            else:
                recs.append(_rec("exclusive_breastfeeding", _EBF, v, "10.2", "T10.2:c1",
                                 "residence", "Área de residência",
                                 "Rural" if block == "Área rural" else "Urbana",
                                 age_group="0-5 months", base=n))
        elif block == "Total" and age in ("<2", "2-3", "4-5"):
            recs.append(_rec("exclusive_breastfeeding", _EBF, v, "10.2", "T10.2:c1", "age",
                             "Idade em meses", age, age_group=age, base=n))
    if len(recs) != 6:
        raise ValueError(f"Quadro 10.2: expected 6 rows, got {len(recs)}")
    return recs


def _mmr(pages):
    """Chapter text above Quadro 8.10: ratio 408, interval 327-492 (10 years)."""
    text = ""
    for lines in pages:
        if any(l.startswith("Quadro 8.10 Estimativa directa") for l in lines):
            text = " ".join(lines)
    m = re.search(r"maternas? em cada cem mil nascimentos, mas este valor pode se situar entre "
                  r"(\d+) e (\d+)", text)
    v = re.search(r"razão da mortalidade materna foi estimada em (\d+) mortes", text)
    if not (m and v):
        raise ValueError("Quadro 8.10: MMR statement not found")
    return [_rec("maternal_mortality_ratio", MMR_POP, float(v.group(1)), "8.10", "T8.10:mmr",
                 unit="per_100000_live_births", ci=(float(m.group(1)), float(m.group(2))), **_F)]


def parse_records(local_path: str) -> list[dict]:
    pages = read_pages(local_path)
    recs: list[dict] = []
    for spec in SPECS:
        if spec.header_end == TableSpec.header_end:
            spec.header_end = _HDR
        got = []
        for r in parse_table(pages, spec, HEADINGS, WRAPPED):
            if spec.table == "8.1":                   # "0-4 1998-2003" -> "0-4"
                r["breakdown_value"] = r["breakdown_value"].split()[0]
            if spec.table == "10.10" and r["breakdown"] == "total":
                continue                              # same national row as Quadro 10.11
            if spec.table == "8.2" and r["breakdown"] == "size_at_birth":
                continue                              # 5-year rates, not the 10-year population
            got.append(r)
        if spec.table not in ("8.1", "10.10") and not any(r["breakdown"] == "total" for r in got):
            raise ValueError(f"Quadro {spec.table}: no Total row")
        recs.extend(got)
    return recs + _anc4(pages) + _ebf(pages) + _mmr(pages)


def parse(local_path: str):
    return to_frame(parse_records(local_path), SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"mozambique_dhs_2003": parse}
# Retained source + printed national totals, replayed by tests/test_offline.py.
SOURCE_FILE = ("Mozambique", "mozambique_ids_2003_relatorio_final.pdf")
CHECKS = {
    ("contraceptive_prevalence_any", _CMW): 16.5,
    ("contraceptive_prevalence_modern", _CMW): 11.7,
    ("neonatal_mortality_rate", _NMR10): 48.0,
    ("anc_4plus_visits", _W5): 53.1,
    ("postnatal_check_mother_2days", _PNC): 12.1,
    ("low_birth_weight", _LB5): 6.0,
    ("vaccination_dtp3", _CH): 71.6,
    ("vaccination_mcv1", _CH): 76.7,
    ("fully_vaccinated_basic", _CH): 63.3,
    ("ari_care_sought", _ARI): 51.4,
    ("diarrhoea_ors", _DIAR): 48.5,
    ("stunting", _ANTH): 41.0,
    ("wasting", _ANTH): 4.0,
    ("underweight", _ANTH): 23.7,
    ("exclusive_breastfeeding", _EBF): 30.0,
    ("maternal_mortality_ratio", MMR_POP): 408.0,
}
