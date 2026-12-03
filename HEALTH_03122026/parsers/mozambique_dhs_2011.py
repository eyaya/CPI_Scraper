"""Mozambique DHS 2011 final report (INE, with MISAU and ICF) -> tidy health rows.

Official name: "Moçambique Inquérito Demográfico e de Saúde (IDS) 2011", Relatório
Final (INE, MISAU e ICF International, 2013; DHS-6; DHS Program FR266). Fieldwork
June-November 2011 -> period 2011, reference_period "2011".

Source: INE Moçambique's own file from its former Plone site
(www.ine.gov.mz/operacoes-estatisticas/inqueritos/inquerito-demografico-e-de-saude/
ids-2011.pdf, 430 pages), via its Wayback `id_` capture of 2015-04-09; the current
Liferay portal no longer carries the 2011 report. See sources/mozambique_dhs_2011.yaml.

Breakdowns as printed: Área de residência, Província (11, incl. Maputo Província and
Maputo Cidade -> `region`), Nível de escolaridade (da mãe), Quintil de riqueza, age,
sex, birth order, ...

DHS-6 windows: ANC, delivery and low birth weight for births in the 5 years preceding
the survey; vaccination 12-23 months; NMR by background characteristics for the
10-year period (Quadros 8.2, 8.3, which print no total row; the 5-year national NMR
is the 0-4 row of Quadro 8.1).

NOT IN THIS ROUND'S REPORT: HIV prevalence (no HIV testing in IDS 2011; INSIDA 2009
and IMASIDA 2015 tested), postnatal checks of mother or newborn (no PNC table in
chapter 9), ANC 8+ (not tabulated), diarrhoea zinc / ORS+zinc (Quadro 10.8 has no zinc
column), fully vaccinated by the national schedule (only "todas as vacinas básicas").

Module-level workarounds (the shared engine is unchanged):
* Quadro 7.4 is set as ROTATED text on a portrait page: every page is read from
  PyMuPDF words with rotated pages turned back into reading order (as senegal_dhs_2019);
* thousands are printed with a POINT ("3.061", "13.745"): any number with exactly three
  decimals is rejoined (no percentage in these tables has three decimals);
* footnote markers are printed on their own line ("1" / "Necessidade ..."): rejoined
  so the engine sees a footnote and ends the table; "Notas:" -> "Nota:";
* one typo "{18.1)" in Quadro 10.5 -> "(18.1)"; "-" cells (Quadro 8.3) -> "na";
* Quadro 9.2 is transposed (by residence only): the 4+ row is read directly;
* Quadro 11.3 (breastfeeding) is by age only: 0-1, 2-3, 4-5 kept as age rows and the
  0-5 row as the national figure;
* Quadro 3.8.2 (men) prints "Total 15-49", "50-64", "Total 15-64": 15-49 kept;
* sex values "Homem"/"Mulher" (Quadro 12.5) set `sex`;
* MMR is the one-line "Rácio da mortalidade materna (RMM)3 408" in Quadro 8.8 (no CI
  printed).
"""
from __future__ import annotations

import collections
import re

from .dhs_report import (HEADINGS as _SHARED, _FR_DECIMAL, Col, TableSpec, _group_lines,
                         _norm_heading, _table_pages, parse_table, to_frame)

SURVEY = "Mozambique DHS 2011"
PERIOD = "2011"
REFERENCE_PERIOD = "2011"

HEADINGS = {
    "idade (em anos)": "age",
    "número de filhos": "living_children",
    "número de crianças nascidas": "children_ever_born",
    "estado materno": "maternity_status",
    "estado de consumo de tabaco": "smoking_status",
    "estatuto da mãe em relação ao fumo de cigarro": "smoking_status",
    "idade da mãe ao nascimento do filho": "mother_age",
    "idade da mãe no nascimento do filho": "mother_age",
    "idade da mãe ao nascimento da criança": "mother_age",
    "idade da mãe no parto": "mother_age",
    "ordem de nascimento": "birth_order",
    "intervalos de nascimentos anteriores": "birth_interval",
    "intervalo de nascimentos em meses": "birth_interval",
    "tamanho do bebe": "size_at_birth",
    "tamanho à nascença": "size_at_birth",
    "visitas de cuidados pré- natais": "anc_visits",
    "lugar do parto": "place_of_delivery",
    "combustível para cozinhar": "cooking_fuel",
    "tipo de diarreia": "diarrhoea_type",
    "estatuto da mãe quanto a entrevista": "mother_interview_status",
    "estado da entrevista da mãe": "mother_interview_status",
    "estado nutricional da mãe": "mother_nutritional_status",
    "província": "region",
}
WRAPPED = {"não entrevistada", "excesso de", "cidade de", "não sabe/sem"}
_KNOWN = {**_SHARED, **HEADINGS}

_CMW = "Currently married women age 15-49"
_W5 = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_LB5 = "Live births in the 5 years preceding the survey"
_ANTH = "Children under age 5 (de facto, measured)"
_EBF = "Children age 0-5 months living with their mother"
_HDR = r"^(caracter[íi]sticas\s+)?seleccionadas\b(?!\s*,)"
MMR_POP = "Live births in the 7 years preceding the survey"

SPECS = [
    # Sim, N
    TableSpec("3.8.1", "Cobertura de seguro de saúde", 2,
              [Col(0, "health_insurance_coverage", 1)],
              population="Women age 15-49", sex="female", age_group="15-49"),
    TableSpec("3.8.2", "Cobertura de seguro de saúde", 2,
              [Col(0, "health_insurance_coverage", 1)],
              population="Men age 15-49", sex="male", age_group="15-49"),
    # Algum, moderno, F.ester, Pílula, DIU, Inj, Impl, Pres m, Pres f, MAL, Outros mod,
    # Tradicional, Absti., Coito int., Outro, Não usa, Total, N (18)
    TableSpec("7.4", "Uso actual de métodos contraceptivos por", 18,
              [Col(0, "contraceptive_prevalence_any", 17),
               Col(1, "contraceptive_prevalence_modern", 17)],
              population=_CMW, sex="female", age_group="15-49"),
    # Insatisfeita (esp, lim, tot), satisfeita (x3), procura (x3), % satisf., % modernos, N
    TableSpec("7.9", "Necessidade e procura por contracepção entre mulheres actualmente", 12,
              [Col(10, "fp_demand_satisfied_modern", 11)],
              population=_CMW, sex="female", age_group="15-49"),
    # NN, PNN, 1q0, 4q1, 5q0 (5-year periods)
    TableSpec("8.1", "Mortalidade infantil e na inf", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 5-year period indicated", header_end=r"^antes do inquérito \(NN\)",
              default_breakdown=("years_preceding_survey", "Períodos quinquenais antes do inquérito")),
    # NN, PNN, 1q0, 4q1, 5q0 (10 years, no total row)
    TableSpec("8.2", "Mortalidade infantil e na infância por características socioecon", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 10-year period preceding the survey",
              header_end=r"^seleccionadas \(NN\)"),
    TableSpec("8.3", "Mortalidade infantil e na infância por características demogr", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 10-year period preceding the survey",
              header_end=r"^demográficas \(NN\)"),
    # Médico, Enfermeira/parteira, Enf./parteira auxiliar, P. tradicional, Outros, Sem CPN,
    # Total, % especializado, N (9)
    TableSpec("9.1", "Cuidados pré-natais", 9,
              [Col(7, "anc_skilled_provider", 8)],
              population=_W5, sex="female", age_group="15-49"),
    # Público, Privado, Em casa, Outro, Sem informação, Total, % unidades sanitárias, N (8)
    TableSpec("9.5", "Local do parto", 8,
              [Col(6, "facility_delivery", 7)], population=_LB5),
    # Médico, Enf./parteira, Enf./parteira aux., P. tradicional, Parente/outro, Ninguém,
    # NS, Total, % qualificado, % cesariana, N (11)
    TableSpec("9.6", "Assistência durante o parto", 11,
              [Col(8, "skilled_birth_attendance", 10)], population=_LB5),
    # % com peso, <2.5, >=2.5, Total, N com peso | tamanho: muito pequena, menor, normal,
    # NS, Total, N (11)
    TableSpec("10.1", "Peso e tamanho da criança", 11,
              [Col(1, "low_birth_weight", 4)],
              population="Live births in the 5 years preceding the survey with a reported birth weight"),
    # BCG, DPT1-3, Pólio0-3, Sarampo, Todas básicas, Nenhuma, % cartão, N (13)
    TableSpec("10.3", "Vacinação por características seleccionadas", 13,
              [Col(3, "vaccination_dtp3", 12), Col(8, "vaccination_mcv1", 12),
               Col(9, "fully_vaccinated_basic", 12)],
              population="Children age 12-23 months", age_group="12-23 months"),
    # % IRA, N | % unidade sanitária, % antibióticos, N
    TableSpec("10.5", "Prevalência e tratamento de infecções respiratórias", 5,
              [Col(2, "ari_care_sought", 4)],
              population="Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # % procurou, SRO, FCR, SRO ou FCR, Aumento, TRO ou aumento, Antibiótico, IV,
    # Caseiro/outro, Sem informação, Sem tratamento, N (12)
    TableSpec("10.8", "Tratamento da diarreia", 12,
              [Col(1, "diarrhoea_ors", 11)],
              population="Children under age 5 with diarrhoea in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # HAZ: <-3, <-2, média | WHZ: <-3, <-2, >+2, média | WAZ: <-3, <-2, >+2, média | N (12)
    TableSpec("11.1", "Estado nutricional das crianças", 12,
              [Col(1, "stunting", 11), Col(4, "wasting", 11), Col(5, "overweight", 11),
               Col(8, "underweight", 11)],
              population=_ANTH, age_group="0-59 months", paren_flag=""),
    # Não, Exclusiva, +água, +líquidos, +leite, +complementares, Total, % amamentando, N,
    # % biberão, N (11)
    TableSpec("11.3", "Estado de amamentação por idade", 11,
              [Col(1, "exclusive_breastfeeding", 8)], population=_EBF, age_group="0-5 months",
              header_end=r"^meses tadas", default_breakdown=("age", "Idade em meses")),
    # Qualquer, ligeira, moderada, grave, N
    TableSpec("11.7", "Prevalência de anemia entre as crianças", 5,
              [Col(0, "anaemia_children", 4)],
              population="Children age 6-59 months tested for anaemia", age_group="6-59 months"),
    TableSpec("11.11", "Prevalência de anemia nas mulheres", 5,
              [Col(0, "anaemia_women", 4)],
              population="Women age 15-49 tested for anaemia", sex="female", age_group="15-49"),
    # % qualquer, % MTI, % MTILD, médias x3, N | 1/2 pessoas x3, N (11)
    TableSpec("12.1", "Posse de redes mosquiteiros", 11,
              [Col(1, "itn_household_ownership", 6)], population="Households",
              header_end=r"^Características qualquer tipo"),
    # % qualquer, % MTI, % MTILD, % MTI ou PID, N | em AF com MTI: % MTILD, N (7)
    TableSpec("12.5", "Uso de redes mosquiteiras por crianças", 7,
              [Col(1, "itn_use_children", 4)],
              population="Children under age 5 who stayed in the household the night before the survey",
              age_group="0-59 months"),
]


# ------------------------------------------------------------------ reading
def _page_words(p):
    """Words of a PyMuPDF page in reading order; rotated-text pages turned back."""
    import pymupdf
    blocks = p.get_text("dict", flags=pymupdf.TEXTFLAGS_WORDS)["blocks"]
    dirs = collections.Counter(tuple(round(x) for x in l["dir"])
                               for b in blocks for l in b.get("lines", []))
    words = p.get_text("words")
    if not dirs or dirs.most_common(1)[0][0] not in ((0, -1), (0, 1)):
        return [w[:5] for w in words]
    d = dirs.most_common(1)[0][0]
    H, W = p.rect.height, p.rect.width
    out = []
    for w in words:
        if tuple(round(x) for x in blocks[w[5]]["lines"][w[6]]["dir"]) != d:
            continue           # page number printed horizontally
        x0, y0, x1, y1 = w[:4]
        out.append((H - y1, x0, H - y0, x1, w[4]) if d == (0, -1)
                   else (y0, W - x1, y1, W - x0, w[4]))
    return out


_THOUSANDS = re.compile(r"(?<![\w.,])(\(?\d{1,3})\.(\d{3})(?:\.(\d{3}))?(\)?)(?![\w.,])")
_BARE_DASH = re.compile(r"(?<=\s)-(?=\s|$)")


def _prepare(lines: list[str]) -> list[str]:
    out: list[str] = []
    for l in lines:
        s = l.strip()
        if not s or re.fullmatch(r"Continua(?:…|\.\.\.)?", s):
            continue
        s = _THOUSANDS.sub(lambda m: m.group(1) + m.group(2) + (m.group(3) or "") + m.group(4), s)
        s = s.replace("{", "(")
        s = _BARE_DASH.sub("na", s)
        s = re.sub(r"^Notas\s?:", "Nota:", s)
        if (re.match(r"^[A-Za-z]{2,6}:?\s?= ?[^\W\d_]", s) or re.match(r"^IC: Intervalo", s)
                or re.match(r"^\d+\.\d+(?:\.\d+)?\s+[A-ZÀ-Ú]{2}", s)):   # legend / next section
            s = "Nota: " + s
        if out:
            prev = out[-1]
            if re.fullmatch(r"\d{1,2}", prev) and re.match(r"[A-ZÀ-Ú]", s):
                out[-1] = "Nota: " + prev + " " + s   # footnote marker on its own line
                continue
            if _norm_heading(prev) in _KNOWN and _norm_heading(prev + " " + s) in _KNOWN:
                out[-1] = prev + " " + s
                continue
        out.append(s)
    return out


def read_pages(path: str) -> list[list[str]]:
    import pymupdf
    pymupdf.TOOLS.mupdf_display_errors(False)
    pages = []
    with pymupdf.open(path) as doc:
        for p in doc:
            lines = _group_lines(_page_words(p), merge_thousands=True)
            pages.append(_prepare([_FR_DECIMAL.sub(r"\1.\2", l) for l in lines]))
    return pages


# ------------------------------------------------------------------ custom tables
def _rec(topic, population, value, table, code, breakdown="total", label="Total", bval="Total",
         sex="total", age_group="Total", unit="percent", base=None):
    return {"topic": topic, "population": population, "sex": sex, "age_group": age_group,
            "breakdown": breakdown, "breakdown_label": label, "breakdown_value": bval,
            "geography": "Total country", "value": value, "unit": unit, "ci_low": None,
            "ci_high": None, "base_n": base, "flag": "", "table_ref": f"Table {table}",
            "series_code": code}


def _anc4(pages):
    """Quadro 9.2 (transposed, by residence): the '4+' row and 'Número de mulheres'."""
    pi, li = _table_pages(pages, TableSpec("9.2", "Número de visitas de consultas", 1, []))[0]
    lines = pages[pi][li:]
    if "Número e tempo de visitas de CPN Urbana Rural Total" not in lines:
        raise ValueError("Quadro 9.2: unexpected header")
    four = next(s for s in lines if s.startswith("4+ "))
    num = next(s for s in lines if s.startswith("Número de mulheres "))
    v = [float(x) for x in four.split()[1:]]
    n = [float(x) for x in num.split()[3:]]
    if not (len(v) == 3 and len(n) == 3):
        raise ValueError(f"Quadro 9.2: unexpected layout {four!r} / {num!r}")
    cols = [("Urbana", "residence", "Área de residência"), ("Rural", "residence", "Área de residência"),
            ("Total", "total", "Total")]
    return [_rec("anc_4plus_visits", _W5, val, "9.2", "T9.2:4plus", slug, label, bval,
                 sex="female", age_group="15-49", base=base)
            for (bval, slug, label), val, base in zip(cols, v, n)]


def _mmr(pages):
    """Quadro 8.8: 'Rácio da mortalidade materna (RMM)3 408' (no CI printed)."""
    pi, li = _table_pages(pages, TableSpec("8.8", "Mortalidade materna", 1, []))[0]
    for s in pages[pi][li:]:
        m = re.match(r"^Rácio da mortalidade materna \(RMM\)\d?\s+(\d+)$", s)
        if m:
            return [_rec("maternal_mortality_ratio", MMR_POP, float(m.group(1)), "8.8", "T8.8:mmr",
                         sex="female", age_group="15-49", unit="per_100000_live_births")]
    raise ValueError("Quadro 8.8: MMR line not found")


_EBF_AGES = {"0-1", "2-3", "4-5"}
_NO_TOTAL = {"8.1", "8.2", "8.3"}


def parse_records(local_path: str) -> list[dict]:
    pages = read_pages(local_path)
    recs: list[dict] = []
    for spec in SPECS:
        if spec.header_end == TableSpec.header_end:
            spec.header_end = _HDR
        got = []
        for r in parse_table(pages, spec, HEADINGS, WRAPPED):
            v = r["breakdown_value"]
            if spec.table == "3.8.2":
                if v == "Total 15-49":
                    r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total")
                elif v in ("50-64", "Total 15-64"):
                    continue
            elif spec.table == "11.3":
                if v == "0-5":
                    r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total")
                elif v not in _EBF_AGES:
                    continue
            elif spec.table == "8.3" and r["breakdown"] == "size_at_birth":
                continue          # 5-year rates, not the table's 10-year population
            if r["breakdown"] == "sex" and v in ("Homem", "Mulher"):
                r["sex"] = "male" if v == "Homem" else "female"
            got.append(r)
        pops = {r["population"] for r in got}
        done = {r["population"] for r in got if r["breakdown"] == "total"}
        if spec.table not in _NO_TOTAL and pops - done:
            raise ValueError(f"Quadro {spec.table}: no Total row for {sorted(pops - done)}")
        recs.extend(got)
    return recs + _anc4(pages) + _mmr(pages)


def parse(local_path: str):
    return to_frame(parse_records(local_path), SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"mozambique_dhs_2011": parse}
# Retained source + printed national totals, replayed by tests/test_offline.py.
SOURCE_FILE = ("Mozambique", "mozambique_ids_2011_relatorio_final.pdf")
CHECKS = {
    ("contraceptive_prevalence_modern", _CMW): 11.3,
    ("contraceptive_prevalence_any", _CMW): 11.6,
    ("fp_demand_satisfied_modern", _CMW): 28.3,
    ("anc_skilled_provider", _W5): 90.6,
    ("anc_4plus_visits", _W5): 50.6,
    ("facility_delivery", _LB5): 54.8,
    ("skilled_birth_attendance", _LB5): 54.3,
    ("low_birth_weight", "Live births in the 5 years preceding the survey with a reported birth weight"): 14.1,
    ("vaccination_dtp3", "Children age 12-23 months"): 76.2,
    ("fully_vaccinated_basic", "Children age 12-23 months"): 64.1,
    ("stunting", _ANTH): 42.6,
    ("wasting", _ANTH): 5.9,
    ("exclusive_breastfeeding", _EBF): 42.8,
    ("anaemia_women", "Women age 15-49 tested for anaemia"): 54.0,
    ("itn_household_ownership", "Households"): 51.4,
    ("itn_use_children", "Children under age 5 who stayed in the household the night before the survey"): 35.7,
    ("health_insurance_coverage", "Women age 15-49"): 2.7,
    ("maternal_mortality_ratio", MMR_POP): 408.0,
}
