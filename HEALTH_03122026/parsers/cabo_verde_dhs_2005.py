"""Cabo Verde DHS 2005 final report (INE Cabo Verde, with the Ministério da Saúde) -> tidy rows.

Official name: "Segundo Inquérito Demográfico e de Saúde Reprodutiva (IDSR-II), Cabo Verde
2005", Instituto Nacional de Estatística / Ministério da Saúde, Praia, with technical
assistance from Macro International (relatório final, Junho de 2008; Portuguese). Fieldwork
July - November 2005 -> period 2005, reference_period "2005".

Source: INE Cabo Verde's own file, attachment "cv_idsr-ii" of publication 662 on its
publication backend (bdmi.ine.cv/site_deploy_api/Uploads/20250401_140407_863c81bd-...pdf,
4,092,855 bytes, 340 pages, text layer present); see sources/cabo_verde_dhs_2005.yaml.

Breakdowns as printed. The report's "Domínio(s) de estudo" block lists the 9 inhabited
islands (Santo Antão ... Brava, with SANTIAGO as one island) AND, indented under Santiago,
its three sub-domains Praia Urbano / Santiago Norte / Resto Santiago, which add up to
Santiago. So the islands go to `region` and the three Santiago sub-domains to breakdown
`zone` (geography Total country) - the two never share a key and Santiago is never counted
twice. Table 12.3 also prints "Grandes Regiões" (Barlavento / Sotavento) -> `zone`.

AS PUBLISHED, NOTHING DERIVED. This DHS-4-era report prints the provider / place
distributions WITHOUT a summary column, so these topics are NOT emitted (they would have to
be summed): ANC from a skilled provider (8.1: Médico + Enfermeira/Aux. PMI), skilled birth
attendance (8.6: Médico + Enfermeira/auxiliar) and facility delivery (8.5: Sector público +
Sector privado). Their national sums would be 97.6, 77.5 and 77.8.

Topics read:
* CPR any / modern, currently married women (5.5.2).
* ANC 4+ visits (8.2, transposed: columns = residence, domains, Total; the "4+" line).
* Postnatal check of the mother within 0-2 days (8.8) - NOTE the population: only women
  whose most recent live birth (5 years) was delivered OUTSIDE a health facility (399
  women), as printed; it is not the DHS-7 all-births indicator.
* DPT3, measles, "Todas" (all vaccines) among children 12-23 months (8.9). The table does
  not list the antigens behind "Todas"; in this DHS-4/5 template it is BCG, measles, three
  DPT and three polio doses, so it is filed as fully_vaccinated_basic.
* ORS packet (Pacote de SRO), children under 5 with diarrhoea in the 2 weeks before (8.13);
  the printed 99.8% is what the report says in its text ("todas receberam SRO").
* Exclusive breastfeeding (9.2; ages <2, 2-3, 4-5 months as age rows, "<6" = national).
* Anaemia in children 6-59 months (9.8) and women 15-49 (9.9), altitude-adjusted (CDC 1998).
* Neonatal mortality: by 5-year period (10.1; 0-4 years = the 5-year rate), and for the
  10-year period by background (10.2 socio-economic, 10.3 demographic; 10.3 repeats 10.2's
  Total, so its Total row is not emitted).
* HIV prevalence (12.3): women 15-49, men 15-59 (the men's sample runs to 59, and the
  report's men Total covers 15-59), and the both-sexes Total (women 15-49 + men 15-59).

NOT IN THIS ROUND'S REPORT: maternal mortality (no sibling module), anthropometry (stunting /
wasting / underweight not tabulated), low birth weight as a percentage (8.7 gives weighed /
not weighed only), ARI care sought (8.10 prints "tratadas num estabelecimento PÚBLICO de
saúde" among children with ARI symptoms OR fever - a different quantity, not emitted), zinc
(not asked), demand satisfied by MODERN methods (7.3 prints demand satisfied by any method
only), ITN (no malaria module), health insurance (not asked), ANC 8+.

Module-level workarounds (the shared engine is unchanged):
* Landscape tables set as rotated text are re-read upright (cabo_verde_dhs_2018._page_words).
* Group headings wrapped over two lines ("Nível de instrução da" / "mulher") are joined when
  the joined text is a known heading.
* Table 9.8's mother-interview block ("Filhos de mães entrevistadas", "Filhos de mães não
  entrevistadas" / "Mãe vivendo no agregado", "Mãe não vive no agregado") follows the
  "Idade da mãe" rows with no heading of its own: a heading line is inserted and the
  two-level labels are joined with " - " (_fix_98); every figure is unchanged.
"""
from __future__ import annotations

import re

from .cabo_verde_dhs_2018 import _page_words
from .dhs_report import (_FR_DECIMAL, HEADINGS as _SHARED, Col, TableSpec, _group_lines,
                         _norm_heading, _table_pages, parse_table, to_frame)

SURVEY = "Cabo Verde DHS 2005"
PERIOD = "2005"
REFERENCE_PERIOD = "2005"

HEADINGS = {
    "meio de residência": "residence",
    "domínio": "region",
    "domínio de estudo": "region",
    "domínios de estudo": "region",
    "grandes regiões": "zone",
    "nível de instrução": "education",
    "nível de instrução da mulher": "education",
    "nível de instrução da mãe": "education",
    "número de filhos vivos": "living_children",
    "filhos nascidos vivos": "children_ever_born",
    "ordem de nascimento da criança": "birth_order",
    "idade da mãe": "mother_age",
    "idade da mãe ao parto": "mother_age",
    "intervalo entre nascimentos em meses": "birth_interval",
    "intervalo intergenésico": "birth_interval",
    "estado da mulher": "maternity_status",
    "usando diu": "using_iud",
    "crianças cujas mães": "smoking_status",
    "estado da entrevista da mãe": "mother_interview_status",
    "tamanho ao nascer": "size_at_birth",
    "lugar de nascimento": "place_of_delivery",
    "assistência ao parto": "delivery_assistance",
    "tempo de gestação na 1ª consulta pré-natal": "anc_timing",
}
WRAPPED = {"fumam", "não fez pré-natal/sem"}
_KNOWN = {**_SHARED, **HEADINGS}

_SANTIAGO_ZONES = {"Praia Urbano", "Santiago Norte", "Resto Santiago"}

_CMW = "Currently married women age 15-49"
_WOMEN_5Y = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_PNC_POP = ("Women age 15-49 whose most recent live birth in the 5 years preceding the survey "
            "was delivered outside a health facility")
_VAC = "Children age 12-23 months"
_DIAR = "Children under age 5 with diarrhoea in the 2 weeks preceding the survey"
_EBF = "Youngest children age 0-5 months living with their mother"
_AN_C = "Children age 6-59 months tested for anaemia"
_AN_W = "Women age 15-49 tested for anaemia"
_NMR5 = "Births in the 5-year period preceding the survey"
_NMR10 = "Births in the 10-year period preceding the survey"
HIV_W = "Women age 15-49 tested for HIV"
HIV_M = "Men age 15-59 tested for HIV"
HIV_T = "Women age 15-49 and men age 15-59 tested for HIV"
_NMR = [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")]
_SEL = r"^seleccionadas\b"

SPECS = [
    # Algum, moderno, Ester. fem., Pílula, DIU, Injecção, Implantes, Preservativo,
    # Espermicidas, MAMA, Algum trad., Abstinência, Coito, Outro, Não usa, Total, Número (17)
    TableSpec("5.5.2", "Uso actual de métodos contraceptivos por características seleccionadas: Mulheres casadas", 17,
              [Col(0, "contraceptive_prevalence_any", 16),
               Col(1, "contraceptive_prevalence_modern", 16)],
              population=_CMW, sex="female", age_group="15-49", header_end=_SEL),
    # 0-2 dias, 3-6 dias, 7-41 dias, NS/NR, Nenhuma, Total, Efectivos (7)
    TableSpec("8.8", "Assistência pós- parto", 7,
              [Col(0, "postnatal_check_mother_2days", 6)],
              population=_PNC_POP, sex="female", age_group="15-49",
              header_end=r"^sócio-demogr"),
    # BCG, DPT1-3, Polio 0-3, Sarampo, Ref. polio, Ref. tripla, HepB1-3, Todas, Não vac.,
    # % cartão, Nº (18)
    TableSpec("8.9", "Vacinação por características sócio-demográficas", 18,
              [Col(3, "vaccination_dtp3", 17), Col(8, "vaccination_mcv1", 17),
               Col(14, "fully_vaccinated_basic", 17)],
              population=_VAC, age_group="12-23 months", header_end=r"^sócio-demogr"),
    # % tratadas, Pacote SRO, Mistura caseira, SRO/mistura, Aumento líquidos, TRO, Comprimidos,
    # Injecção, Intra-venosa, Remédio caseiro, Não fez, Número (12)
    TableSpec("8.13", "Tratamento da diarreia", 12,
              [Col(1, "diarrhoea_ors", 11)],
              population=_DIAR, age_group="0-59 months", header_end=r"^socio-demogr"),
    # Não amamentadas, Exclusiva, Só água, Líquidos, Outros, Complementos, Total, Número,
    # % biberão, Número (10)
    TableSpec("9.2", "Situação da amamentação por idade", 10,
              [Col(1, "exclusive_breastfeeding", 7)], population=_EBF,
              header_end=r"^em meses\b", default_breakdown=("age", "Idade em meses")),
    # % anémicas, Leve, Moderada, Severa, Número (5)
    TableSpec("9.8", "Prevalência da anemia nas crianças", 5,
              [Col(0, "anaemia_children", 4)], population=_AN_C, age_group="6-59 months",
              header_end=_SEL),
    TableSpec("9.9", "Prevalência de anemia nas mulheres", 5,
              [Col(0, "anaemia_women", 4)], population=_AN_W, sex="female", age_group="15-49",
              header_end=_SEL),
    # NN, PNN, 1q0, 4q1, 5q0 (5)
    TableSpec("10.1", "Mortalidade das crianças menores de 5 anos", 5, _NMR,
              population="Births in the 5-year period indicated", header_end=r"^ao inquérito",
              default_breakdown=("years_preceding_survey", "Número de anos anteriores ao inquérito")),
    TableSpec("10.2", "Mortalidade de crianças menores de 5 anos por características socio-econ", 5, _NMR,
              population=_NMR10, header_end=r"^seleccionadas \(NN\)"),
    TableSpec("10.3", "Mortalidade das crianças menores de 5 anos por características socio-demogr", 5, _NMR,
              population=_NMR10, header_end=r"^Características seleccionadas \(NN\)"),
    # per Mulher / Homem / Total: Positivo, VIH-1, VIH-2, Negativo, Efectivo (15)
    TableSpec("12.3", "Resultado dos testes de VIH", 15, [Col(0, "hiv_prevalence", 4)],
              population=HIV_W, sex="female", age_group="15-49", header_end=_SEL),
    TableSpec("12.3", "Resultado dos testes de VIH", 15, [Col(5, "hiv_prevalence", 9)],
              population=HIV_M, sex="male", age_group="15-59", header_end=_SEL),
    TableSpec("12.3", "Resultado dos testes de VIH", 15, [Col(10, "hiv_prevalence", 14)],
              population=HIV_T, age_group="15-59", header_end=_SEL),
]

_TOTAL_ROW = re.compile(r"^Total(?: [\d.()*]+| na)+$")
_NUMTOK = re.compile(r"^\(?[−–-]?\d[\d.,]*\)?$|^\*$|^na$")


def _label_only(s: str) -> bool:
    return not any(_NUMTOK.match(t) for t in s.split()[1:])


def _prepare(lines):
    out = []
    for l in lines:
        if out and _label_only(l) and _label_only(out[-1]) and not out[-1].startswith("Quadro "):
            joined = out[-1] + ("" if out[-1].endswith("-") else " ") + l
            j = _norm_heading(joined)
            if any(k == j or k.startswith(j + " ") for k in _KNOWN):
                out[-1] = joined
                continue
        out.append(l)
    # Every table read here prints its Total row LAST and is often followed directly by
    # running text (no "Nota:"), which the engine would read as unknown label lines: end
    # the table after its Total row.
    ended = []
    for k, l in enumerate(out):
        ended.append(l)
        if (_TOTAL_ROW.match(l) and k + 1 < len(out)
                and not re.match(r"^(Notas?\s?:|Total )", out[k + 1])):
            ended.append("Nota: (fim do quadro)")
    return ended


def read_pages(path: str) -> list[list[str]]:
    import pymupdf
    pymupdf.TOOLS.mupdf_display_errors(False)
    pages = []
    with pymupdf.open(path) as doc:
        for p in doc:
            lines = _group_lines(_page_words(p), merge_thousands=True)
            pages.append(_prepare([_FR_DECIMAL.sub(r"\1.\2", l) for l in lines]))
    return pages


def _fix_98(pages):
    """Table 9.8: give the mother-interview rows their own heading (see module docstring)."""
    pi, li = _table_pages(pages, TableSpec("9.8", "Prevalência da anemia nas crianças", 1, []))[0]
    L = pages[pi]
    a = L.index("Filhos de mães", li)
    block = L[a:a + 5]
    if not (block[1].startswith("entrevistadas3 ") and block[2] == "Filhos de mães não"
            and block[3] == "entrevistadas" and block[4].startswith("Mãe vivendo no agregado ")
            and L[a + 5].startswith("Mãe não vive no agregado4 ")):
        raise ValueError(f"Table 9.8: unexpected mother-interview block {L[a:a + 6]!r}")
    L[a:a + 6] = [
        "Estado da entrevista da mãe",
        "Filhos de mães entrevistadas " + block[1].split(" ", 1)[1],
        "Filhos de mães não entrevistadas - " + block[4],
        "Filhos de mães não entrevistadas - " + L[a + 5].replace("agregado4 ", "agregado ", 1),
    ]


def _end_101(pages):
    """Table 10.1 has no Total row (three 5-year periods): end it after '10-14'."""
    pi, li = _table_pages(pages, TableSpec("10.1", "Mortalidade das crianças menores de 5 anos", 1, []))[0]
    L = pages[pi]
    k = next(i for i in range(li, len(L)) if L[i].startswith("10-14 "))
    L.insert(k + 1, "Nota: (fim do quadro)")


def _rec(topic, population, value, table, code, slug, label, bval, base, sex="female",
         age_group="15-49"):
    return {"topic": topic, "population": population, "sex": sex, "age_group": age_group,
            "breakdown": slug, "breakdown_label": label, "breakdown_value": bval,
            "geography": bval if slug == "region" else "Total country", "value": value,
            "unit": "percent", "ci_low": None, "ci_high": None, "base_n": base, "flag": "",
            "table_ref": f"Table {table}", "series_code": code}


_COLS_82 = ["Urbano", "Rural", "Santo Antão", "São Vicente", "São Nicolau", "Sal", "Boa Vista",
            "Maio", "Santiago", "Praia Urbano", "Santiago Norte", "Resto Santiago", "Fogo",
            "Brava", "Total"]


def _anc4(pages):
    """Table 8.2 (transposed): 15 columns = Urbano, Rural, 12 domains, Total."""
    pi, li = _table_pages(pages, TableSpec("8.2", "Assistência no pré-natal por número de consultas", 1, []))[0]
    L = pages[pi][li:]
    if not any(s.endswith("Norte Santiago Fogo Brava Total") for s in L[:15]):
        raise ValueError("Table 8.2: unexpected column header")
    four = next(s for s in L if s.startswith("4+ "))
    num = next(s for s in L if s.startswith("Efectivos "))
    v = [float(x) for x in four.split()[1:]]
    n = [float(x) for x in num.split()[1:]]
    if len(v) != 15 or len(n) != 15:
        raise ValueError(f"Table 8.2: unexpected layout {four!r} / {num!r}")
    out = []
    for col, val, base in zip(_COLS_82, v, n):
        if col == "Total":
            slug, label = "total", "Total"
        elif col in ("Urbano", "Rural"):
            slug, label = "residence", "Meio de residência"
        elif col in _SANTIAGO_ZONES:
            slug, label = "zone", "Domínios de estudo"
        else:
            slug, label = "region", "Domínios de estudo"
        out.append(_rec("anc_4plus_visits", _WOMEN_5Y, val, "8.2", "T8.2:4plus", slug, label,
                        col, base))
    return out


_EBF_AGES = {"<2", "2-3", "4-5"}


def parse_records(local_path: str) -> list[dict]:
    pages = read_pages(local_path)
    _fix_98(pages)
    _end_101(pages)
    recs = []
    for spec in SPECS:
        for r in parse_table(pages, spec, HEADINGS, WRAPPED):
            v = r["breakdown_value"]
            t = r["table_ref"]
            if t == "Table 9.2":
                if v == "<6":
                    r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total",
                             age_group="0-5 months")
                elif v not in _EBF_AGES:
                    continue
            if t == "Table 10.3" and r["breakdown"] == "total":
                continue                         # repeats Table 10.2's Total
            if t == "Table 12.3" and r["breakdown"] == "age":
                r["age_group"] = v
            if r["breakdown"] == "region" and v in _SANTIAGO_ZONES:
                r.update(breakdown="zone", geography="Total country")
            if r["breakdown"] == "zone":
                r["geography"] = "Total country"
            recs.append(r)
    return recs + _anc4(pages)


def parse(local_path: str):
    return to_frame(parse_records(local_path), SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"cabo_verde_dhs_2005": parse}
# Retained source + printed national totals, replayed by tests/test_offline.py.
SOURCE_FILE = ("Cabo_Verde", "cabo_verde_dhs_2005_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_any", _CMW): 61.3,
    ("contraceptive_prevalence_modern", _CMW): 57.1,
    ("anc_4plus_visits", _WOMEN_5Y): 72.3,
    ("postnatal_check_mother_2days", _PNC_POP): 26.0,
    ("vaccination_dtp3", _VAC): 84.4,
    ("vaccination_mcv1", _VAC): 88.7,
    ("fully_vaccinated_basic", _VAC): 73.6,
    ("diarrhoea_ors", _DIAR): 99.8,
    ("exclusive_breastfeeding", _EBF): 59.6,
    ("anaemia_children", _AN_C): 52.1,
    ("anaemia_women", _AN_W): 28.6,
    ("neonatal_mortality_rate", _NMR10): 23.0,
    ("hiv_prevalence", HIV_W): 0.4,
    ("hiv_prevalence", HIV_M): 1.1,
    ("hiv_prevalence", HIV_T): 0.8,
}
