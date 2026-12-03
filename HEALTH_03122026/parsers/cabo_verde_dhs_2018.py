"""Cabo Verde DHS 2018 final report (INE Cabo Verde, with MSSS) -> tidy health rows.

Official name: "III Inquérito Demográfico e de Saúde Reprodutiva (IDSR-III) 2018",
Instituto Nacional de Estatística / Ministério da Saúde e da Segurança Social, Praia, with
technical assistance from Utica International (NOT ICF / The DHS Program); relatório final,
Abril 2020 (Portuguese). Fieldwork February - May 2018 -> period 2018, reference_period
"2018".

Source: INE Cabo Verde's own file, served by its publication backend
(bdmi.ine.cv/site_deploy_api/Uploads/20250401_162246_5dacda91-...pdf, attachment
"rapport-final_idsr-iii" of publication 2661 "Inquérito demográfico e saúde reprodutiva
(ISDR III - 2018)", 503 pages); see sources/cabo_verde.yaml.

Breakdowns as printed: Meio de residência, Domínio (de estudo) -> `region`: the report's
regional breakdown is the 10 study domains = the 9 inhabited islands with Santiago split
into Santiago Norte / Santiago Sul (Santo Antão, São Vicente, São Nicolau, Sal, Boavista,
Maio, Santiago Norte, Santiago Sul, Fogo, Brava); concelhos are not tabulated. Nível de
instrução / escolaridade, Quintil de bem-estar económico, age, birth order, ...

DHS-7-style layout without ICF: tables are titled "Tabela X.Y", thousands are printed with a
POINT ("2.089" = 2089) and births-based maternal-care tables use the 5-year window (PNC:
2 years). Table 9.2 says "nascido vivo nos últimos 12 meses" in its caption, but its base
(1 717 women) is that of Table 9.1 (most recent live birth in the 5 years), so it carries
the 5-year population.

NOT IN THIS ROUND'S REPORT: maternal mortality (no sibling-history module), ITN ownership /
use (the survey has no malaria chapter), ANC 8+ (not tabulated). Health insurance IS
tabulated ("Qualquer seguro de saúde", 3.7.1 / 3.7.2) and HIV was tested (Chapter 13).

Module-level workarounds (the shared engine is unchanged):
* Titles "Tabela X.Y" (the engine knows "Table"/"Tableau"/"Quadro") are rewritten as
  "Quadro X.Y" before parsing.
* Thousands with a point ("1.133") are joined ("1133"); a stand-alone number with exactly
  three decimals never occurs as a percentage or rate in these tables.
* Landscape tables set as rotated text on portrait pages are re-read from PyMuPDF words
  turned back into reading order (read_pages()).
* Group headings wrapped over two or three lines ("Quintil de bem-" / "estar" /
  "económico") are joined before parsing when the joined text is a known heading.
* "((51.9)" (a doubled parenthesis in Table 10.10) is read as "(51.9)".
* Table 9.2 is transposed (rows = visit counts, columns = Urbano/Rural/Total): the "4+"
  line is read directly.
* Table 11.3 (breastfeeding) is by age only: 0-1, 2-3, 4-5 months kept as age rows and the
  0-5 row as the national figure.
* HIV: Table 13.4 carries the national totals ("Total 15-49"); 13.3 (by age) and 13.5
  repeat them, so their Total rows are not emitted; men age 50-59 / 15-59 rows dropped. The
  same for men's health insurance (3.7.2: "Total 15-49" kept, 50-59 rows dropped).
* Table 10.10 misprints its wealth-quintile block (labels one row off, "Mais alto"
  missing, "Pós-secundário" empty): that block is dropped (_fix_1010), see its docstring.
* Table 8.4 rows by size at birth are for the FIVE-year period (footnote 3).
* Tables continued on the next page carry no "continuação" title (7.12.2, 10.3, 11.1): a
  continuation line is added when the page repeats the previous table's column headings or
  opens with a group heading while that table has no Total yet (_mark_continuations).
"""
from __future__ import annotations

import collections
import re

from .dhs_report import (_FR_DECIMAL, HEADINGS as _SHARED, Col, TableSpec, _group_lines,
                         _norm_heading, _table_pages, parse_table, to_frame)

SURVEY = "Cabo Verde DHS 2018"
PERIOD = "2018"
REFERENCE_PERIOD = "2018"

HEADINGS = {
    "meio de residência": "residence",
    "domínio": "region",
    "domínio de estudo": "region",
    "nível de instrução": "education",
    "nível de instrução da mãe": "education",
    "nível de escolaridade da mãe": "education",
    "quintil de bem-estar económico": "wealth_quintile",
    "idade atual": "age",
    "idade em meses": "age",
    "idade da mãe no nascimento": "mother_age",
    "idade da mãe à nascença": "mother_age",
    "número de crianças sobreviventes": "living_children",
    "número de filhos": "children_ever_born",
    "intervalo de nascimento anterior": "birth_interval",
    "tamanho ao nascimento": "size_at_birth",
    "religião": "religion",
    "utiliza o diu": "using_iud",
    "consumo de tabaco/cigarro": "smoking_status",
    "gravidez/amamentação": "maternity_status",
    "entrevista à mãe": "mother_interview_status",
    "tamanho ao nascer": "size_at_birth",
    "estado da entrevista da mãe": "mother_interview_status",
    "estado nutricional da mãe": "mother_nutritional_status",
    "intervalo entre nascimentos (meses)": "birth_interval",
    "fonte de energia para cozinhar": "cooking_fuel",
    "situação da mãe em relação ao consumo do tabaco": "smoking_status",
    "local de parto": "place_of_delivery",
    "visitas de cuidados pré-natais": "anc_visits",
    "emprego (últimos 12 meses)": "employment",
    "situação matrimonial": "marital_status",
    "união": "union_type",
    "atualmente gravida": "maternity_status",
    "cpn para o último nascimento dos últimos 3 anos": "anc_last_birth",
}
WRAPPED = {"ensino", "mãe não entrevistada mas vive no", "mãe não entrevistada e não vive no", "cpn num estabelecimento de", "sem cpn/sem nascimento nos"}

_CMW = "Currently married women age 15-49"
_WOMEN_5Y = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_WOMEN_2Y = "Women age 15-49 with a live birth in the 2 years preceding the survey (most recent birth)"
_LB5 = "Live births in the 5 years preceding the survey"
_ANTH = "Children under age 5 (de facto, measured)"
_EBF = "Youngest children age 0-5 months living with their mother"
_VAC = "Children age 12-23 months"
HIV_W = "Women age 15-49 tested for HIV"
HIV_M = "Men age 15-49 tested for HIV"
HIV_T = "Women and men age 15-49 tested for HIV"
_NMR5 = "Births in the 5-year period preceding the survey"
_NMR10 = "Births in the 10-year period preceding the survey"
_NMR = [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")]


def _hiv(table, title, **kw):
    # Mulheres: % positivo, Efetivo | Homens: idem | Total: idem (6)
    return [
        TableSpec(table, title, 6, [Col(0, "hiv_prevalence", 1)], population=HIV_W,
                  sex="female", age_group="15-49", **kw),
        TableSpec(table, title, 6, [Col(2, "hiv_prevalence", 3)], population=HIV_M,
                  sex="male", age_group="15-49", **kw),
        TableSpec(table, title, 6, [Col(4, "hiv_prevalence", 5)], population=HIV_T,
                  age_group="15-49", **kw),
    ]


SPECS = [
    # Seguro social, Outro (empregador), Mútuo/comunal, Privado, Outro, Nenhum, Qualquer,
    # Efetivo (8)
    TableSpec("3.7.1", "Seguro médico: Mulheres", 8,
              [Col(6, "health_insurance_coverage", 7)],
              population="Women age 15-49", sex="female", age_group="15-49",
              header_end=r"^sociodemogr\w*\s+Seguro"),
    TableSpec("3.7.2", "Seguro médico: Homens", 8,
              [Col(6, "health_insurance_coverage", 7)],
              population="Men age 15-49", sex="male", age_group="15-49",
              header_end=r"^sociodemogr\w*\s+Seguro"),
    # Algum, Algum moderno, Ester. fem., Ester. masc., Pílula, DIU, Injeção, Implantes,
    # Preserv. masc., Preserv. fem., Diafragma, Espermicida, Emergência, MDF, MAMA, Outro,
    # Algum trad., Ritmo, Coito, Outro, Não usa, Total, Número (23)
    TableSpec("7.4.1", "Uso atual de método contracetivo de acordo com as características", 23,
              [Col(0, "contraceptive_prevalence_any", 22),
               Col(1, "contraceptive_prevalence_modern", 22)],
              population=_CMW, sex="female", age_group="15-49", header_end=r"^Selecionadas"),
    # Não satisfeita (3), satisfeita (3), procura (3), Número, % satisfeita, % modernos (12)
    TableSpec("7.12.1", "Necessidade e procura de planeamento familiar entre as mulheres atualmente", 12,
              [Col(11, "fp_demand_satisfied_modern", 9)],
              population=_CMW, sex="female", age_group="15-49", header_end=r"^Selecionadas"),
    # (anos anteriores) NN, PNN, 1q0, 4q1, 5q0
    TableSpec("8.1", "Quocientes de mortalidade das crianças menores de cinco anos", 5, _NMR,
              population="Births in the 5-year period indicated", header_end=r"^ao inquérito",
              default_breakdown=("years_preceding_survey", "Número de anos anterior ao inquérito")),
    TableSpec("8.3", "Quocientes da mortalidade das crianças segundo características", 5, _NMR,
              population=_NMR5, header_end=r"^sociodemogr\w*\s+neonatal"),
    TableSpec("8.4", "Quocientes da mortalidade das crianças para o período de dez anos", 5, _NMR,
              population=_NMR10, header_end=r"^Característica sociodemogr"),
    # Médico, Enfermeira, Auxiliar/PMI, Sem cuidados, Total, % qualificado, Efetivo (7)
    TableSpec("9.1", "Cuidados pré-natais", 7,
              [Col(5, "anc_skilled_provider", 6)],
              population=_WOMEN_5Y, sex="female", age_group="15-49"),
    # Público, Privado, Em casa, Outro, Total, % estabelecimento, Efetivo (7)
    TableSpec("9.5", "Local do parto", 7,
              [Col(5, "facility_delivery", 6)], population=_LB5),
    # Médico, Enfermeira/parteira, Auxiliar, Outro prof., Parteira trad., Parentes, Ninguém,
    # NS/ND, Total, % qualificado, Efetivo (11)
    TableSpec("9.6", "Assistência durante o parto", 11,
              [Col(9, "skilled_birth_attendance", 10)], population=_LB5),
    # <4h, 4-23h, 1-2d, 3-6d, 7-41d, NS/ND, Sem cuidados, Total, % 2 dias, Efetivo (10)
    TableSpec("9.9", "Momento do primeiro exame pós-natal à mãe", 10,
              [Col(8, "postnatal_check_mother_2days", 9)],
              population=_WOMEN_2Y, sex="female", age_group="15-49"),
    # <1h, 1-3h, 4-23h, 1-2d, 3-6d, NS, Sem exames, Total, % 2 dias, Efetivo (10)
    TableSpec("9.11", "Momento do primeiro exame pós-natal do recém-nascido", 10,
              [Col(8, "postnatal_check_newborn_2days", 9)],
              population="Most recent live births in the 2 years preceding the survey"),
    # Muito pequeno, Normal+, NS, Total, % peso declarado, Efetivo | % <2.5 kg, Efetivo (8)
    TableSpec("10.1", "Peso da criança à nascença", 8,
              [Col(6, "low_birth_weight", 7)],
              population="Live births in the 5 years preceding the survey with a reported birth weight"),
    # BCG, HepB0, DPT 1-3, Pólio 0-3, IPV, Sarampo, Básicas, Apropriadas, Nenhuma, Efetivo |
    # 24-35: Sarampo2, Todas idade, Efetivo (18)
    TableSpec("10.3", "Vacinação por características sociodemográficas", 18,
              [Col(4, "vaccination_dtp3", 14), Col(10, "vaccination_mcv1", 14),
               Col(11, "fully_vaccinated_basic", 14), Col(12, "fully_vaccinated_national", 14)],
              population=_VAC, age_group="12-23 months"),
    # % IRA, Efetivo | % aconselhamento, % mesmo dia, Efetivo (5)
    TableSpec("10.5", "Prevalência e tratamento dos sintomas de IRA", 5,
              [Col(2, "ari_care_sought", 4)],
              population="Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # SRO, MCR, SRO ou MCR, Zinco, SRO e zinco, SRO ou líquidos, TRO, Continuou e SRO,
    # Antibiótico, Anti-motilidade, Intravenosos, Remédios/outro, Sem informação, Não fez,
    # Efetivo (15)
    TableSpec("10.10", "Tratamento por reidratação oral, suplemento em zinco", 15,
              [Col(0, "diarrhoea_ors", 14), Col(3, "diarrhoea_zinc", 14),
               Col(4, "diarrhoea_ors_zinc", 14)],
              population="Children under age 5 with diarrhoea in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # A/I: <-3, <-2, média, Efetivo | P/A: <-3, <-2, >+2, média, Efetivo |
    # P/I: <-3, <-2, >+2, média, Efetivo (14)
    TableSpec("11.1", "Estado nutricional das crianças", 14,
              [Col(1, "stunting", 3), Col(5, "wasting", 8), Col(6, "overweight", 8),
               Col(10, "underweight", 13)],
              population=_ANTH, age_group="0-59 months"),
    # Não amamentadas, Exclusiva, +água, +líquidos, +leites, +complemento, Total,
    # % amamentadas, Efetivo, % biberão, Efetivo (11)
    TableSpec("11.3", "Tipo de amamentação segundo a idade da criança", 11,
              [Col(1, "exclusive_breastfeeding", 8)], population=_EBF,
              header_end=r"^meses\b", default_breakdown=("age", "Idade em meses")),
    # Anemia, Ligeira, Moderada, Severa, Efetivo (5)
    TableSpec("11.8", "Prevalência da anemia nas crianças", 5,
              [Col(0, "anaemia_children", 4)],
              population="Children age 6-59 months tested for anaemia", age_group="6-59 months"),
    TableSpec("11.12.1", "Prevalência da anemia nas mulheres", 5,
              [Col(0, "anaemia_women", 4)],
              population="Women age 15-49 tested for anaemia", sex="female", age_group="15-49"),
    # per sex: % HIV-1, % HIV-2, % HIV-1 ou 2, Efetivo (x3 = 12)
    TableSpec("13.3", "Prevalência do VIH por idade", 12, [Col(2, "hiv_prevalence", 3)],
              population=HIV_W, sex="female", header_end=r"^Idade positivo",
              default_breakdown=("age", "Idade")),
    TableSpec("13.3", "Prevalência do VIH por idade", 12, [Col(6, "hiv_prevalence", 7)],
              population=HIV_M, sex="male", header_end=r"^Idade positivo",
              default_breakdown=("age", "Idade")),
    TableSpec("13.3", "Prevalência do VIH por idade", 12, [Col(10, "hiv_prevalence", 11)],
              population=HIV_T, header_end=r"^Idade positivo",
              default_breakdown=("age", "Idade")),
    *_hiv("13.4", "HIV Prevalência do VIH por características socioecon"),
    *_hiv("13.5", "HIV Prevalência do VIH por características demogr"),
]

_NUMTOK = re.compile(r"^\(?[−–-]?\d[\d.,]*\)?$|^\*$")
_THOUSANDS = re.compile(r"(?<![\S])(\(?[1-9]\d{0,2})\.(\d{3}\)?)(?!\S)")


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


_KNOWN = {**_SHARED, **HEADINGS}


def _label_only(s: str) -> bool:
    return not any(_NUMTOK.match(t) for t in s.split()[1:])


def _prepare(lines):
    out = []
    for l in lines:
        l = re.sub(r"^Tabela (\d+(?:\.\d+)*)\b", r"Quadro \1", l)
        l = l.replace("((", "(")
        l = _THOUSANDS.sub(r"\1\2", l)
        if out and _label_only(l) and _label_only(out[-1]):
            joined = out[-1] + ("" if out[-1].endswith("-") else " ") + l
            # join a wrapped heading when the joined text (or its start) is a known heading
            if any(k == _norm_heading(joined) or k.startswith(_norm_heading(joined) + " ")
                   for k in _KNOWN) and not out[-1].startswith("Quadro "):
                out[-1] = joined
                continue
        out.append(l)
    return out


def read_pages(path: str) -> list[list[str]]:
    import pymupdf
    pymupdf.TOOLS.mupdf_display_errors(False)
    pages = []
    with pymupdf.open(path) as doc:
        for p in doc:
            lines = _group_lines(_page_words(p), merge_thousands=True)
            pages.append(_prepare([_FR_DECIMAL.sub(r"\1.\2", l) for l in lines]))
    _mark_continuations(pages)
    return pages


def _mark_continuations(pages):
    """A table continued on the next page reprints its column headings there but no
    title ("Tabela 11.1" spans pp. 215-216 with no "continuação" line). When a page with
    no title of its own starts with a heading line of the previous page's last table, a
    continuation line ("Quadro 11.1—Continuação") is put on top so the engine reads it."""
    for i in range(1, len(pages)):
        pg = pages[i]
        if not pg or any(re.match(r"^Quadro \d", l) for l in pg[:3]):
            continue
        prev = pages[i - 1]
        titles = [k for k, l in enumerate(prev) if re.match(r"^Quadro \d+(?:\.\d+)*\s", l)]
        if not titles:
            continue
        k = titles[-1]
        tid = prev[k].split()[1]
        repeated_header = len(pg[0]) > 25 and pg[0] in prev[k + 1:k + 20]
        # or: the previous page's table has no Total/Nota yet and this page opens with a
        # group heading (Table 10.3 runs on to p. 188 with "Quintil de bem-estar económico")
        unfinished = not any(re.match(r"^(Total\b|Notas?\s?:)", l) for l in prev[k + 1:])
        if repeated_header:
            pg.insert(0, f"Quadro {tid}—Continuação")
        elif unfinished and _norm_heading(pg[0]) in _KNOWN:
            # no column headings on this page: repeat the previous page's (title line
            # excluded, up to its first group heading) so the spec's header_end is found
            h = next(j for j in range(k + 1, len(prev)) if _norm_heading(prev[j]) in _KNOWN)
            pg[0:0] = [f"Quadro {tid}—Continuação"] + prev[k + 1:h]


def _rec(topic, population, value, table, code, slug="total", label="Total", bval="Total",
         sex="total", age_group="Total", base=None):
    return {"topic": topic, "population": population, "sex": sex, "age_group": age_group,
            "breakdown": slug, "breakdown_label": label, "breakdown_value": bval,
            "geography": "Total country", "value": value, "unit": "percent", "ci_low": None,
            "ci_high": None, "base_n": base, "flag": "", "table_ref": f"Table {table}",
            "series_code": code}


def _anc4(pages):
    """Table 9.2 (transposed): columns Urbano, Rural, Total."""
    pi, li = _table_pages(pages, TableSpec("9.2", "Número de visitas em cuidados", 1, []))[0]
    lines = pages[pi][li:]
    if not any(s.endswith("Urbano Rural Total") for s in lines[:15]):
        raise ValueError("Table 9.2: unexpected column header")
    four = next(s for s in lines if s.startswith("4+ "))
    num = next(s for s in lines if s.startswith("Efetivo de mulheres "))
    v = [float(x) for x in four.split()[1:]]
    n = [float(x) for x in num.split()[3:]]
    if len(v) != 3 or len(n) != 3:
        raise ValueError(f"Table 9.2: unexpected layout {four!r} / {num!r}")
    cols = [("Urbano", "residence"), ("Rural", "residence"), ("Total", "total")]
    return [_rec("anc_4plus_visits", _WOMEN_5Y, val, "9.2", "T9.2:4plus", slug,
                 "Total" if slug == "total" else "Meio de residência", bval,
                 sex="female", age_group="15-49", base=base)
            for (bval, slug), val, base in zip(cols, v, n)]


_EBF_AGES = {"0-1", "2-3", "4-5"}
_NO_TOTAL = {"Table 13.3", "Table 13.5"}
_OVER_49 = re.compile(r"^(?:Total )?(?:15-)?5\d-5\d(?:\[59\])?$|^50-54\[59\]$")


def _fix_1010(pages):
    """Table 10.10 misprints its last rows: 'Pós-secundário' carries no figures (the three
    other education rows already add up to the 106 children), the values of the first
    quintile are printed on the wrapped heading line ('económico (48.0) ... 25') and the
    following four labels sit one row low, with 'Mais alto' missing. Which quintile each
    row belongs to cannot be told from the page, so the quintile block (and the empty
    'Pós-secundário' line) is dropped; every other row is kept."""
    pi, li = _table_pages(pages, TableSpec("10.10", "Tratamento por reidratação oral", 1, []))[0]
    lines = pages[pi]
    a = lines.index("Pós-secundário", li)
    b = next(i for i in range(a, len(lines)) if lines[i].startswith("Total "))
    block = lines[a:b]
    if not (len(block) == 7 and block[1] == "Quintil de bem-estar"
            and block[2].startswith("económico (48.0)") and block[-1].startswith("Quarto ")):
        raise ValueError(f"Table 10.10: unexpected misprinted block {block!r}")
    del lines[a:b]


def parse_records(local_path: str) -> list[dict]:
    pages = read_pages(local_path)
    _fix_1010(pages)
    recs = []
    for spec in SPECS:
        for r in parse_table(pages, spec, HEADINGS, WRAPPED):
            v = r["breakdown_value"]
            if r["table_ref"] == "Table 11.3":
                if v == "0-5":
                    r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total",
                             age_group="0-5 months")
                elif v not in _EBF_AGES:
                    continue
            if r["topic"] in ("hiv_prevalence", "health_insurance_coverage"):
                if _OVER_49.match(v) or v.startswith("Total 15-5"):
                    continue           # men age 50-59 / 15-59
                if v == "Total 15-49":
                    if r["table_ref"] in _NO_TOTAL:
                        continue
                    r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total",
                             geography="Total country", age_group="15-49")
            if r["table_ref"] == "Table 8.4" and r["breakdown"] == "size_at_birth":
                r["population"] = _NMR5     # footnote 3: five-year period for size at birth
            recs.append(r)
    return recs + _anc4(pages)


def parse(local_path: str):
    return to_frame(parse_records(local_path), SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"cabo_verde_dhs_2018": parse}
# Retained source + printed national totals, replayed by tests/test_offline.py.
SOURCE_FILE = ("Cabo_Verde", "cabo_verde_dhs_2018_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_modern", _CMW): 56.3,
    ("fp_demand_satisfied_modern", _CMW): 68.5,
    ("anc_skilled_provider", _WOMEN_5Y): 98.8,
    ("anc_4plus_visits", _WOMEN_5Y): 85.6,
    ("skilled_birth_attendance", _LB5): 97.3,
    ("facility_delivery", _LB5): 97.0,
    ("postnatal_check_mother_2days", _WOMEN_2Y): 87.2,
    ("postnatal_check_newborn_2days", "Most recent live births in the 2 years preceding the survey"): 91.1,
    ("vaccination_dtp3", _VAC): 95.0,
    ("vaccination_mcv1", _VAC): 96.9,
    ("stunting", _ANTH): 6.0,
    ("exclusive_breastfeeding", _EBF): 41.8,
    ("anaemia_children", "Children age 6-59 months tested for anaemia"): 42.7,
    ("anaemia_women", "Women age 15-49 tested for anaemia"): 20.6,
    ("diarrhoea_ors", "Children under age 5 with diarrhoea in the 2 weeks preceding the survey"): 55.7,
    ("neonatal_mortality_rate", _NMR5): 12.0,
    ("health_insurance_coverage", "Women age 15-49"): 33.0,
    ("health_insurance_coverage", "Men age 15-49"): 29.9,
    ("hiv_prevalence", HIV_T): 0.4,
    ("hiv_prevalence", HIV_W): 0.6,
    ("hiv_prevalence", HIV_M): 0.2,
}
