"""Angola DHS 2023 report (INE Angola, with MINSA and ICF) -> tidy health rows.

Official name: "Inquérito de Indicadores Múltiplos e de Saúde (IIMS) 2023-2024"
(Angola's second DHS, DHS-8, combined with MICS indicators). Fieldwork August 2023 -
January 2024, so period = 2023, reference_period = "2023/24". Final report published
May 2025; Portuguese.

Source: INE Angola's own file on ine.gov.ao (Publicacao_638818795475855073.pdf, 865
pages, linked from the publication page "Inquérito de Indicadores Múltiplos e de Saúde
(IIMS), Maio 2025"); see sources/angola.yaml.

Breakdowns as printed (labels / values in Portuguese): Idade, Área de residência,
Província (the 18 provinces of the survey frame, before the 2024 split -> region),
Nível de escolaridade (da mãe), Quintil de riqueza, and table-specific ones.

DHS-8 windows: ANC, delivery and postnatal checks for the most recent live birth and/or
stillbirth in the 2 years preceding the survey, printed in NASCIDOS VIVOS / NADOS-MORTOS
/ NASCIDOS VIVOS E NADOS-MORTOS blocks, each its own population.

NOT IN THIS ROUND'S REPORT:
* health insurance: asked (questionnaire Q1114 / Q817) but not tabulated;
* low birth weight: Quadro 10.1 prints only the share of births with a reported
  weight, not the share under 2.5 kg;
* anaemia in women: women and men were tested, but the report tabulates children only
  (Quadro 11.12).

Module-level workarounds (the shared engine is unchanged):
* THOUSANDS printed with a POINT ("1.455") and decimals with a comma: read_pages()
  re-reads the PDF from PyMuPDF words, joins point-thousands before the decimal-comma
  rule, and drops the vertical chapter tab on landscape pages.
* Confidence intervals printed "IC: (13,20)" (Quadro 8.1) / "CI: (99,242)" (17.4)
  come out as "(13.20)" after the decimal-comma rule: rewritten "[13, 20]" for the
  engine's ci reader; the 17.4 MMR line is read directly (_mmr).
* Section titles with a slash ("MULHERES ACTUALMENTE CASADAS/EM UNIÃO DE FACTO") are
  not recognised as sections by the engine: the slash is replaced by " OU ".
* A heading that is itself a heading AND the start of a longer one ("Nível de
  escolaridade" / "da mãe") is joined into one line.
* "Notas:" is rewritten "Nota:"; "Continua..." lines, the "Intervalo de confiança" lines
  of Quadro 14.3, and superscript footnote digits are dropped.
* Cells printed "<0.1" / "(<0.1)" (HIV tables) are bounds, not values: not emitted.
* HIV tables print "Total 15–49", then "50–54" and "Total 15–54": "Total 15–49" is read
  as the Total, the 15–54 extension dropped; the national Total is kept once, from
  Quadro 14.4.
"""
from __future__ import annotations

import re

from .dhs_report import HEADINGS as _BASE_HEADINGS
from .dhs_report import _FR_DECIMAL, Col, TableSpec, _group_lines, _norm_heading, parse_table, to_frame

SURVEY = "Angola DHS 2023"
PERIOD = "2023"
REFERENCE_PERIOD = "2023/24"

HEADINGS = {
    "quintil de riqueza": "wealth_quintile",
    "nível de escolaridade da mãe": "education",
    "idade da mãe no nascimento": "mother_age",
    "idade da mãe no nascimento do filho": "mother_age",
    "idade da mãe ao nascimento do filho": "mother_age",
    "idade da mãe ao nascimento da criança": "mother_age",
    "idade da mãe no parto": "mother_age",
    "ordem de nascimento": "birth_order",
    "ordem de nascimentos": "birth_order",
    "ordem de nascimiento": "birth_order",              # sic, Quadro 8.3
    "intervalo do nascimento anterior": "birth_interval",
    "intervalo entre nascimentos em meses": "birth_interval",
    "número de filhos vivos": "living_children",
    "consultas pré-natais": "anc_visits",
    "consultas pré- natais": "anc_visits",
    "local do parto": "place_of_delivery",
    "registo de vacinas": "vaccination_card",
    "mãe actualmente fumadora ou não": "smoking_status",
    "combustíveis e tecnologias para cozinhar": "cooking_fuel",
    "tamanho à nascença": "size_at_birth",
    "estado da entrevista da mãe": "mother_interview_status",
    "estado nutricional da mãe": "mother_nutritional_status",
    "religião": "religion",
    "emprego (últimos 12 meses)": "employment",
    "tipo de união": "union_type",
    "estado de maternidade": "maternity_status",
    "consulta pré-natal (cpn) para o nascimento mais recente nos últimos 2 anos": "anc_recent_birth",
}
WRAPPED = {"cuando", "estabelecimento", "sector médico", "não sabe/sem", "não verificado",
           "tecnologias e combustíveis", "não entrevistada,", "não entrevistada e",
           "excesso de", "sem emprego (últimos", "cpn nos serviços de saúde",
           "nenhuma cpn/nenhum"}

_CMW = "Currently married women age 15-49"
_SAU = "Sexually active unmarried women age 15-49"
_WOMEN = {
    "NASCIDOS VIVOS": "Women age 15-49 with a live birth in the 2 years preceding the survey (most recent birth)",
    "NADOS-MORTOS": "Women age 15-49 with a stillbirth in the 2 years preceding the survey (most recent birth)",
    "NASCIDOS VIVOS E NADOS-MORTOS": "Women age 15-49 with a live birth and/or stillbirth in the 2 years preceding the survey (most recent birth)",
}
_BIRTHS = {
    "NASCIDOS VIVOS": "Live births in the 2 years preceding the survey",
    "NADOS-MORTOS": "Stillbirths in the 2 years preceding the survey",
    "NASCIDOS VIVOS E NADOS-MORTOS": "Live births and stillbirths in the 2 years preceding the survey",
}
_NB_2Y = "Most recent live births in the 2 years preceding the survey"
_MORT5 = "Births in the 5-year period preceding the survey"
_MORT10 = "Births in the 10-year period preceding the survey"
_ARI = "Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey"
_DIA = "Children under age 5 with diarrhoea in the 2 weeks preceding the survey"
_ANTH = "Children under age 5 (de facto, measured)"
_ANC = "Children age 6-59 months tested for anaemia"
_EBF = "Youngest children age 0-5 months living with their mother"
_ITNC = "Children under age 5 who stayed in the household the night before the survey"
_VAC = "Children age 12-23 months"
_HIV = {"female": "Women age 15-49 tested for HIV", "male": "Men age 15-49 tested for HIV",
        "total": "Women and men age 15-49 tested for HIV"}
_MMR_POP = "Live births in the 7 years preceding the survey"

# last header line: "Características" / "seleccionadas <column heads>" (a lone
# "seleccionadas" is a wrapped title, "seleccionadas , Angola" a caption)
_SEL = r"^seleccionadas\s+[^\s,]"
_F = dict(sex="female", age_group="15-49")
_NMR = [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")]


def _hiv(tid: str, title: str, header_end: str, **kw) -> list[TableSpec]:
    # Mulheres: %, N | Homens: %, N | Total: %, N
    return [TableSpec(tid, title, 6, [Col(i, "hiv_prevalence", i + 1)], population=_HIV[sex],
                      sex=sex, age_group="15-49", header_end=header_end, **kw)
            for i, sex in ((0, "female"), (2, "male"), (4, "total"))]


SPECS = [
    # Any, Modern, F.ster, M.ster, IUD, Inj, Impl, Pill, M.condom, F.condom, EC, Cycle
    # beads, LAM, Other modern, Any trad, Periodic abst., Withdrawal, Other, Not using,
    # Total, N (21)
    TableSpec("7.4.2", "Uso actual de contraceptivos segundo características", 21,
              [Col(0, "contraceptive_prevalence_any", 20),
               Col(1, "contraceptive_prevalence_modern", 20)],
              sections={"MULHERES ACTUALMENTE CASADAS OU EM UNIÃO DE FACTO": _CMW,
                        "MULHERES NÃO CASADAS OU EM UNIÃO DE FACTO MAS SEXUALMENTE ACTIVAS": _SAU},
              header_end=_SEL, **_F),
    # Unmet (x3), Met (x3), Demand (x3), N, % satisfied, % satisfied modern
    TableSpec("7.14.1", "Necessidade e procura de planeamento familiar entre as mulheres actualmente", 12,
              [Col(11, "fp_demand_satisfied_modern", 9)], population=_CMW, header_end=_SEL, **_F),
    # (label: years before survey + calendar years) NN [CI], PNN, 1q0, 4q1, 5q0
    TableSpec("8.1", "Taxas de mortalidade infantil e na infância", 5, _NMR,
              population="Births in the 5-year period indicated", header_end=r"^ao inquérito\b",
              ci=True, default_breakdown=("years_preceding_survey", "Anos anteriores ao inquérito")),
    TableSpec("8.2", "Taxas de mortalidade infantil e na infância nos 5 anos", 5, _NMR,
              population=_MORT5, header_end=_SEL),
    TableSpec("8.3", "Taxas de mortalidade infantil e na infância nos 10 anos", 5, _NMR,
              population=_MORT10, header_end=_SEL,
              paren_flag="based on 250-499 unweighted children"),
    # Médico, Enf./parteira, Parteira auxiliar, Parteira trad., Sem CPN, Total,
    # % qualificado, N mulheres
    TableSpec("9.1", "Cuidados pré-natais", 8, [Col(6, "anc_skilled_provider", 7)],
              sections=_WOMEN, header_end=_SEL, **_F),
    # Visits: Nenhuma, 1, 2, 3, 4-7, 8+, NS, Total, 4+ | month: Sem CPN, <4, 4-6, 7+, NS,
    # Total | N mulheres, % adiaram, mediana, N com CPN (19)
    TableSpec("9.2", "Número de consultas pré-natais e momento", 19,
              [Col(8, "anc_4plus_visits", 15), Col(5, "anc_8plus_visits", 15)],
              sections=_WOMEN, header_end=_SEL, **_F),
    # Público, Privado (não ONG), Em casa, Outro, Total, % unidade de saúde, N
    TableSpec("9.8", "Local do parto", 7, [Col(5, "facility_delivery", 6)],
              sections=_BIRTHS, header_end=_SEL),
    # Médico, Enf./parteira, P. auxiliar, P. trad., Parente, Ninguém, Total, % qualificado,
    # N | % pele a pele, N nascidos vivos (11)
    TableSpec("9.11", "Assistência durante o parto", 11, [Col(7, "skilled_birth_attendance", 8)],
              sections=_BIRTHS, header_end=_SEL),
    # <4h, 4-23h, 1-2d, 3-6d, 7-41d, NS, Sem consulta, Total, % 2 dias, N mulheres
    TableSpec("9.13", "Momento do primeiro cuidado pós-natal da mãe", 10,
              [Col(8, "postnatal_check_mother_2days", 9)],
              sections=_WOMEN, header_end=_SEL, **_F),
    # <1h, 1-3h, 4-23h, 1-2d, 3-6d, NS, Não recebeu, Total, % 2 dias, N recém-nascidos
    TableSpec("9.16", "Tempo até à primeira consulta pós-natal do recém-nascido", 10,
              [Col(8, "postnatal_check_newborn_2days", 9)], population=_NB_2Y, header_end=_SEL),
    # BCG, HepB0, DPT-HepB-Hib 1-3, VOP 0-3, VPI, PCV 1-3, Rota 1-2, Sarampo 1, Febre
    # amarela, básicos, esquema nacional, sem vacinas, N | 24-35m: Sarampo 2, nacional, N (24)
    TableSpec("10.4", "Vacinas por características", 24,
              [Col(4, "vaccination_dtp3", 20), Col(15, "vaccination_mcv1", 20),
               Col(17, "fully_vaccinated_basic", 20), Col(18, "fully_vaccinated_national", 20)],
              population=_VAC, age_group="12-23 months", header_end=_SEL),
    # % IRA, N crianças, % aconselhamento, % mesmo/próximo dia, N com IRA
    TableSpec("10.7", "Crianças com sintomas de IRA e procura", 5,
              [Col(2, "ari_care_sought", 4)], population=_ARI, age_group="0-59 months",
              header_end=_SEL),
    # SRO, Zinco, SRO+zinco, SRO+alim., SRO+zinco+alim., SRO ou +fluidos, FCR, TRO,
    # TRO+alim., Antibiótico, Antimotilidade, IV, Caseiro, NS, Sem tratamento, N (16)
    TableSpec("10.12", "Sais de reidratação por via oral, zinco", 16,
              [Col(0, "diarrhoea_ors", 15), Col(1, "diarrhoea_zinc", 15),
               Col(2, "diarrhoea_ors_zinc", 15)],
              population=_DIA, age_group="0-59 months", header_end=_SEL),
    # A/I: <-3, <-2, média, N | P/A: <-3, <-2, >+2, média, N | P/I: <-3, <-2, média, N (13)
    TableSpec("11.1", "Estado nutricional das crianças", 13,
              [Col(1, "stunting", 3), Col(5, "wasting", 8), Col(6, "overweight", 8),
               Col(10, "underweight", 12)],
              population=_ANTH, age_group="0-59 months", header_end=_SEL),
    # 0-5m: % exclusiva, % mistura de leite, N | 12-23m: % amamenta, N | 0-23m: % biberão, N
    TableSpec("11.4", "Estado de amamentação por idade", 7,
              [Col(0, "exclusive_breastfeeding", 2)], population=_EBF, age_group="0-5 months",
              header_end=_SEL),
    # Qualquer, ligeira, moderada, severa, Hb média, N
    TableSpec("11.12", "Prevalência da anemia nas crianças", 6,
              [Col(0, "anaemia_children", 5)], population=_ANC, age_group="6-59 months",
              header_end=_SEL),
    # % qualquer, % MTI; média qualquer, MTI; N AF; por 2 pessoas: qualquer, MTI; N AF
    TableSpec("12.1", "Posse de mosquiteiros nos agregados familiares", 8,
              [Col(1, "itn_household_ownership", 4)], population="Households", header_end=_SEL),
    # % qualquer, % MTI, N | em AF com MTI: % MTI, N
    TableSpec("12.6", "Uso de mosquiteiros por crianças", 5,
              [Col(1, "itn_use_children", 2)], population=_ITNC, age_group="0-59 months",
              header_end=_SEL),
    *_hiv("14.3", "Prevalência do VIH por idade", r"^Idade positivas\b",
          default_breakdown=("age", "Idade")),
    *_hiv("14.4", "Prevalência do VIH por características socioecon", r"^socioecon\S* positivas"),
    *_hiv("14.5", "Prevalência do VIH por características demog", r"^demogr\S* positivas"),
]

_AGE_TOTAL_TABLES = {"14.3", "14.4", "14.5"}
_HMAP = {**_BASE_HEADINGS, **HEADINGS}
_NO_TOTAL = {"8.1", "8.3"}
_DROP_TOTAL = {"Table 14.3", "Table 14.5"}
_PT_THOUSANDS = re.compile(r"^(\(?)(\d{1,3}(?:\.\d{3})+)(\)?)$")
_SUPERSCRIPTS = str.maketrans("", "", "⁰¹²³⁴⁵⁶⁷⁸⁹")
_CI = re.compile(r"\b(?:IC|CI):\s*\((\d+)\.(\d+)\)")
_MMR_RE = re.compile(r"^Razão de mortalidade materna \(RMM\)\d? (\d+) \[(\d+), (\d+)\]$")


def read_pages(path: str) -> list[list[str]]:
    """Page lines: horizontal words only, point-thousands joined, decimal commas."""
    import pymupdf
    pymupdf.TOOLS.mupdf_display_errors(False)
    out = []
    with pymupdf.open(path) as doc:
        for p in doc:
            blocks = p.get_text("dict", flags=pymupdf.TEXTFLAGS_WORDS)["blocks"]
            ws = []
            for w in p.get_text("words"):
                line = blocks[w[5]]["lines"][w[6]]
                if tuple(round(x) for x in line["dir"]) != (1, 0):
                    continue           # vertical chapter tab on landscape pages
                t = w[4].translate(_SUPERSCRIPTS)
                m = _PT_THOUSANDS.match(t)
                if m:
                    t = m.group(1) + m.group(2).replace(".", "") + m.group(3)
                if t:
                    ws.append((w[0], w[1], w[2], w[3], t))
            lines = _group_lines(ws, merge_thousands=True)
            out.append([_FR_DECIMAL.sub(r"\1.\2", l) for l in lines])
    return out


def _prep(pages: list[list[str]]) -> list[list[str]]:
    out = []
    for lines in pages:
        toc = sum("...." in l for l in lines) >= 3
        new, tid = [], None
        for s in lines:
            if not toc and s.startswith("Quadro "):
                m = re.match(r"^Quadro (\d+(?:\.\d+)+)", s)
                tid = m.group(1) if m else None
            if re.match(r"^Continua\s*(\.\.\.|…)$", s) or s.startswith("Intervalo de confiança"):
                continue
            s = re.sub(r"(?<!\S)\(?<0\.1\)?(?!\S)", "*", s)
            s = re.sub(r"^Notas\s?:", "Nota:", s)        # the engine stops at "Nota:"
            if re.match(r"^[A-Z]{2,5}\s?= [^\W\d]", s):
                s = "Nota: " + s                           # abbreviation key ("IC = ...")
            s = _CI.sub(r"[\1, \2]", s)
            if s.isupper() and "/" in s:
                s = s.replace("/", " OU ")                 # section titles
            if tid in _AGE_TOTAL_TABLES:
                if re.match(r"^Total 15[–-]49 ", s):
                    s = "Total " + s[len("Total 15-49 "):]
                elif re.match(r"^(50[–-]54|Total 15[–-]54) ", s):
                    continue
            for k in (1, 2, 3):                            # "Nível de" / "escolaridade" / "da mãe"
                head = " ".join(new[-k:])
                if (len(new) >= k and _norm_heading(head) in _HMAP
                        and _norm_heading(head + " " + s) in _HMAP):
                    new[-k:] = [head + " " + s]
                    break
            else:
                new.append(s)
        out.append(new)
    return out


def _mmr(pages) -> list[dict]:
    hits = [p for p in pages if sum("...." in l for l in p) < 3
            and any(l.startswith("Quadro 17.4 Razão de mortalidade materna") for l in p)]
    for s in (hits[-1] if hits else []):
        if m := _MMR_RE.match(s):
            v, lo, hi = (float(x) for x in m.groups())
            return [{"topic": "maternal_mortality_ratio", "population": _MMR_POP,
                     "sex": "female", "age_group": "15-49", "breakdown": "total",
                     "breakdown_label": "Total", "breakdown_value": "Total",
                     "geography": "Total country", "value": v, "unit": "per_100000_live_births",
                     "ci_low": lo, "ci_high": hi, "base_n": None, "flag": "",
                     "table_ref": "Table 17.4", "series_code": "T17.4:mmr"}]
    raise ValueError("Quadro 17.4: MMR line not found")


def parse_records(local_path: str) -> list[dict]:
    pages = _prep(read_pages(local_path))
    recs: list[dict] = []
    for spec in SPECS:
        got = parse_table(pages, spec, HEADINGS, WRAPPED)
        if spec.table not in _NO_TOTAL:
            pops = {r["population"] for r in got}
            done = {r["population"] for r in got if r["breakdown"] == "total"}
            if pops - done:
                raise ValueError(f"Quadro {spec.table}: no Total row for {sorted(pops - done)}")
        for r in got:
            if r["breakdown"] == "total" and r["table_ref"] in _DROP_TOTAL:
                continue
            recs.append(r)
    return recs + _mmr(pages)


def parse(local_path: str):
    return to_frame(parse_records(local_path), SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"angola_dhs_2023": parse}
# Retained source + printed national totals, replayed by tests/test_offline.py.
SOURCE_FILE = ("Angola", "angola_dhs_2023_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_modern", _CMW): 14.9,
    ("contraceptive_prevalence_modern", _SAU): 27.1,
    ("fp_demand_satisfied_modern", _CMW): 27.4,
    ("neonatal_mortality_rate", _MORT5): 16.0,
    ("anc_skilled_provider", _WOMEN["NASCIDOS VIVOS"]): 77.3,
    ("anc_4plus_visits", _WOMEN["NASCIDOS VIVOS"]): 51.2,
    ("anc_8plus_visits", _WOMEN["NASCIDOS VIVOS"]): 7.0,
    ("facility_delivery", _BIRTHS["NASCIDOS VIVOS"]): 45.8,
    ("skilled_birth_attendance", _BIRTHS["NASCIDOS VIVOS"]): 49.8,
    ("postnatal_check_mother_2days", _WOMEN["NASCIDOS VIVOS"]): 14.7,
    ("postnatal_check_newborn_2days", _NB_2Y): 15.0,
    ("vaccination_dtp3", _VAC): 41.4,
    ("vaccination_mcv1", _VAC): 49.5,
    ("fully_vaccinated_basic", _VAC): 29.4,
    ("ari_care_sought", _ARI): 64.6,
    ("diarrhoea_ors", _DIA): 38.7,
    ("diarrhoea_zinc", _DIA): 32.4,
    ("stunting", _ANTH): 39.9,
    ("wasting", _ANTH): 5.2,
    ("underweight", _ANTH): 21.3,
    ("exclusive_breastfeeding", _EBF): 32.7,
    ("anaemia_children", _ANC): 62.9,
    ("itn_household_ownership", "Households"): 28.8,
    ("itn_use_children", _ITNC): 21.8,
    ("hiv_prevalence", _HIV["female"]): 2.2,
    ("hiv_prevalence", _HIV["male"]): 0.8,
    ("hiv_prevalence", _HIV["total"]): 1.6,
    ("maternal_mortality_ratio", _MMR_POP): 170.0,
}
