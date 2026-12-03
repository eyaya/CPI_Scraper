"""São Tomé and Príncipe DHS 2008 final report (INE STP, with ICF Macro) -> tidy health rows.

Official name: "Inquérito Demográfico e Sanitário (IDS STP 2008-2009)", Instituto Nacional
de Estatística / Ministério da Saúde, with MEASURE DHS, ICF Macro; relatório final, Julho de
2010 (DHS-5, Portuguese). Fieldwork September 2008 - March 2009 -> period 2008,
reference_period "2008/09".

Source: INE STP's own file on ine.st (phocadownload/userupload/Documentos/Inquéritos/
Inquérito Demográfico Sanitário-IDS/Inquérito Demográfico Sanitário-IDS 2009.pdf, 435
pages); see sources/sao_tome_and_principe.yaml.

Breakdowns as printed: Meio de residência, Região (4: Região Centro, Região Sul, Região
Norte, Região do Príncipe -> `region`; the report's regional breakdown, the districts are
not tabulated), Nível de instrução, Quintil de bem-estar económico, age, birth order, ...

DHS-5 windows: ANC, delivery and birth weight for births in the 5 years preceding the
survey; neonatal mortality by background characteristics for the 10-year period (12.2,
12.3); MMR is the DIRECT sisterhood estimate for the 0-9 years preceding the survey
(Table 13.4, TMM 158 per 100 000) -> population "Live births in the 10 years preceding the
survey", as Kenya DHS 2008.

NOT IN THIS ROUND'S REPORT (as tabulated): health insurance (3.8.1/3.8.2 print types of
cover and "Nenhuma", no "any insurance" column; not derived), postnatal check within 2
days for the mother (8.7 prints timing categories <4h / 4-23h / 2 dias / 3-41 dias with
no "within 2 days" column; not summed) and for the newborn (not asked), demand satisfied
by MODERN methods (7.3.1 prints demand satisfied by any method only), zinc / ORS+zinc
(9.8 has no zinc column), ANC 4+ by background characteristics (8.2 is by residence only;
read directly), "fully vaccinated per national schedule", ANC 8+.

Module-level workarounds (the shared engine is unchanged):
* Landscape tables are set as ROTATED TEXT on portrait pages (5.3-5.5, 9.8, 11.5, ...):
  pages are re-read from PyMuPDF words turned back into reading order (read_pages()).
* A group heading wrapped over two lines ("Quintil de bem-estar" / "económico") is joined
  before parsing when the joined text is a known heading.
* "-" (no cases) is read as "*" (no figure).
* Table 8.2 is transposed (rows = visit counts, columns = Urbano/Rural/Total): the "4+"
  line is read directly.
* Table 11.3 (breastfeeding) is by age only: 0-1, 2-3, 4-5 months kept as age rows and the
  0-5 row as the national figure.
* HIV: Table 15.4 carries the national totals ("Total 15-49"); 15.3 (by age) and 15.5 repeat
  them, so their Total rows are not emitted; men age 50-59 / 15-59 rows dropped. Table 15.3
  misprints the 35-39 age group as "25-39": breakdown_value kept as printed, age_group
  corrected.
* Table 12.3 rows by size at birth are for the FIVE-year period (footnote 3): population
  "Births in the 5-year period preceding the survey".
* Table 5.5 prints a section line "TODAS AS MULHERES" although the table is for currently
  married women (caption and totals: 1 718 married women): the section maps to the
  married-women population.
"""
from __future__ import annotations

import collections
import re

from .dhs_report import (_FR_DECIMAL, HEADINGS as _SHARED, Col, TableSpec, _group_lines,
                         _norm_heading, _table_pages, parse_table, to_frame)

SURVEY = "Sao Tome and Principe DHS 2008"
PERIOD = "2008"
REFERENCE_PERIOD = "2008/09"

HEADINGS = {
    "meio de residência": "residence",
    "nível de instrução": "education",
    "nível de instrução da mãe": "education",
    "quintil de bem-estar económico": "wealth_quintile",
    "idade da mãe ao nascimento do filho": "mother_age",
    "idade da mãe ao nascimento da criança": "mother_age",
    "idade em mês": "age",
    "idade em meses": "age",
    "número de filhos vivos": "living_children",
    "número de filhos já nascidos": "children_ever_born",
    "mãe fuma": "smoking_status",
    "tipo de diarreia": "diarrhoea_type",
    "intervalo intergenésico em mês": "birth_interval",
    "intervalo intergenésico": "birth_interval",
    "tamanho ao nascer": "size_at_birth",
    "entrevista da mãe": "mother_interview_status",
    "estado nutricional da mãe": "mother_nutritional_status",
    "religião": "religion",
    "situação no emprego (últimos 12 meses)": "employment",
    "tipo de união": "union_type",
    "número de vez que o entrevistado dormiu fora da casa nos últimos 12 meses": "times_away",
    "fora da casa por mais de um mês seguido": "time_away",
    "actualmente grávida": "maternity_status",
    "cuidados do pré-natal para o último filho, nos 3 últimos anos": "anc_last_birth",
    "estado de gravidez": "maternity_status",
    "situação de gravidez": "maternity_status",
    "fumo de tabaco": "smoking_status",
    "número de filhos nascidos vivos": "children_ever_born",
    "local do parto": "place_of_delivery",
    "consultas do pré-natal": "anc_visits",
    "intervalo intergenésico precedente": "birth_interval",
    "estatuto em relação ao cigarro": "smoking_status",
    "estado da mulher": "maternity_status",
    "fonte de energia para cozinhar": "cooking_fuel",
    "existência de mii no agregado": "itn_in_household",
}
WRAPPED = {
    "fuma cigarros/", "médio ou mais gordo do que a", "não entrevistada mas",
    "não entrevistada e não vivendo", "não entrevistada e não", "cuidados do pré-natal num",
    "cuidados do pré-natal, não num", "nenhum cuidado pré-natal/",
}

_CMW = "Currently married women age 15-49"
_WOMEN_5Y = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_LB5 = "Live births in the 5 years preceding the survey"
_ANTH = "Children under age 5 (de facto, measured)"
_EBF = "Youngest children age 0-5 months living with their mother"
_VAC = "Children age 12-23 months"
HIV_W = "Women age 15-49 tested for HIV"
HIV_M = "Men age 15-49 tested for HIV"
HIV_T = "Women and men age 15-49 tested for HIV"
_MMR_POP = "Live births in the 10 years preceding the survey"
_NMR10 = "Births in the 10-year period preceding the survey"
_NMR5 = "Births in the 5-year period preceding the survey"
_HDR = r"^sociod[ée]mo\w*\b(?!\s*,)|^socioecon\w*\b(?!\s*,)"


def _hiv(table, title, **kw):
    # Mulheres: % positivos, Efectivo | Homens: idem | Total: idem (6)
    return [
        TableSpec(table, title, 6, [Col(0, "hiv_prevalence", 1)], population=HIV_W,
                  sex="female", age_group="15-49", **kw),
        TableSpec(table, title, 6, [Col(2, "hiv_prevalence", 3)], population=HIV_M,
                  sex="male", age_group="15-49", **kw),
        TableSpec(table, title, 6, [Col(4, "hiv_prevalence", 5)], population=HIV_T,
                  age_group="15-49", **kw),
    ]


_NMR = [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")]

SPECS = [
    # Algum método, Algum moderno, Ester. fem., Pílula, DIU, Injecção, Preserv. masc.,
    # Espermicidas, MAMA, Algum trad., Abstinência, Coito, Popular, Não usa, Total,
    # Efectivo (16)
    TableSpec("5.5", "Uso actual de métodos contraceptivos por características", 16,
              [Col(0, "contraceptive_prevalence_any", 15),
               Col(1, "contraceptive_prevalence_modern", 15)],
              population=_CMW, sections={"TODAS AS MULHERES": _CMW},
              sex="female", age_group="15-49"),
    # Médico, Enfermeira parteira, Enfermeira auxiliar, Ninguém, Sem informação, Total,
    # % profissional de saúde, Efectivo (8)
    TableSpec("8.1", "Cuidados do pré-natal", 8,
              [Col(6, "anc_skilled_provider", 7)],
              population=_WOMEN_5Y, sex="female", age_group="15-49"),
    # Público, Privado, Domicílio, Outro, Sem informação, Total, % estabelecimento, Efectivo (8)
    TableSpec("8.5", "Local do parto", 8,
              [Col(6, "facility_delivery", 7)], population=_LB5),
    # Médico, Enf. parteira, Enf. auxiliar, Parteira tradicional, Outra, Ninguém, NS, Total,
    # % profissional, % cesariana, Efectivo (11)
    TableSpec("8.6", "Assistência durante o parto", 11,
              [Col(8, "skilled_birth_attendance", 10)], population=_LB5),
    # <2.5 kg, 2.5+, Total, Efectivo, % peso declarado | Muito pequeno, Mais pequeno, Médio+,
    # NS, Total, Efectivo (11)
    TableSpec("9.1", "Tamanho e peso da criança ao nascer", 11,
              [Col(0, "low_birth_weight", 3)],
              population="Live births in the 5 years preceding the survey with a reported birth weight"),
    # BCG, DTCoq 1-3, Polio 0-3, Sarampo, Todas, Nenhuma, % cartão, Efectivo (13)
    TableSpec("9.3", "Vacinação por características sociodemográficas", 13,
              [Col(3, "vaccination_dtp3", 12), Col(8, "vaccination_mcv1", 12),
               Col(9, "fully_vaccinated_basic", 12)],
              population=_VAC, age_group="12-23 months"),
    # % IRA, Efectivo | % tratamento, % antibióticos, Efectivo (5)
    TableSpec("9.5", "Prevalência e tratamento de sintomas de Infecção Respiratória", 5,
              [Col(2, "ari_care_sought", 4)],
              population="Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # % centro de saúde, SRO, SCR, SRO ou SCR, Aumento líquidos, SRO ou aumento, Antibióticos,
    # Antimotílicos, Intravenosa, Remédio caseiro/Outro, Sem informação, Nenhum, Efectivo (13)
    TableSpec("9.8", "Tratamento da diarreia", 13,
              [Col(1, "diarrhoea_ors", 12)],
              population="Children under age 5 with diarrhoea in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # Qualquer (>=1, >1, média) | Impregnado (>=1, >1, média) | MII (>=1, >1, média) | Efectivo
    TableSpec("10.1", "Posse de mosquiteiros", 10,
              [Col(6, "itn_household_ownership", 9)], population="Households"),
    # % mosquiteiro, % impregnado, % MII, Efectivo | % MII (agregados com MII), Efectivo (6)
    TableSpec("10.2", "Utilização de mosquiteiros nas crianças", 6,
              [Col(2, "itn_use_children", 3)],
              population="Children under age 5 who stayed in the household the night before the survey",
              age_group="0-59 months"),
    # A/I: <-3, <-2 | P/A: <-3, <-2, >+2 | P/I: <-3, <-2, >+2 | Efectivo (9)
    TableSpec("11.1", "Estado nutricional das crianças", 9,
              [Col(1, "stunting", 8), Col(3, "wasting", 8), Col(4, "overweight", 8),
               Col(6, "underweight", 8)],
              population=_ANTH, age_group="0-59 months"),
    # Não amamentou, Exclusiva, +água, +líquidos, +leite, +complementos, Total,
    # % amamentada, Efectivo, % biberão, Efectivo (11)
    TableSpec("11.3", "Situação da amamentação por idade da criança", 11,
              [Col(1, "exclusive_breastfeeding", 8)], population=_EBF,
              header_end=r"^Idade em mês\b", default_breakdown=("age", "Idade em mês")),
    # Leve, Moderada, Severa, Total anémicas, Efectivo (5)
    TableSpec("11.7", "Prevalência da anemia nas crianças", 5,
              [Col(3, "anaemia_children", 4)],
              population="Children age 6-59 months tested for anaemia", age_group="6-59 months"),
    TableSpec("11.11.1", "Prevalência da anemia nas mulheres", 5,
              [Col(3, "anaemia_women", 4)],
              population="Women age 15-49 tested for anaemia", sex="female", age_group="15-49"),
    # (anos anteriores ao inquérito) MNN, PNN, 1q0, 4q1, 5q0
    TableSpec("12.1", "Quocientes de mortalidade das crianças menores de 5 anos", 5, _NMR,
              population="Births in the 5-year period indicated",
              header_end=r"^anteriores ao inqu",
              default_breakdown=("years_preceding_survey", "Número de anos anteriores ao inquérito")),
    TableSpec("12.2", "Mortalidade das crianças por características socio", 5, _NMR,
              population=_NMR10, header_end=r"^ocioecon"),
    TableSpec("12.3", "Quocientes de mortalidade das crianças por algumas características", 5, _NMR,
              population=_NMR10, header_end=r"^demogr[áa]ficas\b"),
    # Mulheres: % VIH-1, Efectivo | Homens: idem | Total: idem (6)
    *_hiv("15.3", "Prevalência do VIH segundo a idade", header_end=r"^Grupo etário",
          default_breakdown=("age", "Grupo etário")),
    *_hiv("15.4", "Prevalência do VIH por algumas características socioecon"),
    *_hiv("15.5", "Prevalência do VIH por algumas características sociodemo"),
]

_NUMTOK = re.compile(r"^\(?[−–-]?\d[\d.,]*\)?$|^\*$")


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
        l = re.sub(r"(?<= )-(?= |$)", "*", l)      # "-" = no case: no figure, like "*"
        if out and _label_only(l) and _label_only(out[-1]):
            joined = out[-1] + ("" if out[-1].endswith("-") else " ") + l
            if _norm_heading(joined) in _KNOWN and _norm_heading(out[-1]) not in ("total",):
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
    return pages


def _rec(topic, population, value, table, code, slug="total", label="Total", bval="Total",
         sex="total", age_group="Total", base=None, unit="percent"):
    return {"topic": topic, "population": population, "sex": sex, "age_group": age_group,
            "breakdown": slug, "breakdown_label": label, "breakdown_value": bval,
            "geography": "Total country", "value": value, "unit": unit, "ci_low": None,
            "ci_high": None, "base_n": base, "flag": "", "table_ref": f"Table {table}",
            "series_code": code}


def _anc4(pages):
    """Table 8.2 (transposed): columns Urbano, Rural, Total."""
    pi, li = _table_pages(pages, TableSpec("8.2", "Assistência no pré-natal por número", 1, []))[0]
    lines = pages[pi][li:]
    if not any(s == "Consultas do pré-natal Urbano Rural Total" for s in lines):
        raise ValueError("Table 8.2: unexpected column header")
    four = next(s for s in lines if s.startswith("4+ "))
    num = next(s for s in lines if s.startswith("Efectivo de mulheres "))
    v = [float(x) for x in four.split()[1:]]
    n = [float(x) for x in num.split()[3:]]
    if len(v) != 3 or len(n) != 3:
        raise ValueError(f"Table 8.2: unexpected layout {four!r} / {num!r}")
    cols = [("Urbano", "residence"), ("Rural", "residence"), ("Total", "total")]
    return [_rec("anc_4plus_visits", _WOMEN_5Y, val, "8.2", "T8.2:4plus", slug,
                 "Total" if slug == "total" else "Meio de residência", bval,
                 sex="female", age_group="15-49", base=base)
            for (bval, slug), val, base in zip(cols, v, n)]


def _mmr(pages):
    """Table 13.4: 'Taxa de mortalidade materna (TMM) 1 158' (0-9 years before the survey)."""
    pi, li = _table_pages(pages, TableSpec("13.4", "Estimativa directa da mortalidade materna", 1, []))[0]
    for s in pages[pi][li:]:
        m = re.fullmatch(r"Taxa de mortalidade materna \(TMM\) 1 (\d+)", s)
        if m:
            return [_rec("maternal_mortality_ratio", _MMR_POP, float(m.group(1)), "13.4",
                         "T13.4:mmr", sex="female", age_group="15-49",
                         unit="per_100000_live_births")]
    raise ValueError("Table 13.4: MMR line not found")


_EBF_AGES = {"0-1", "2-3", "4-5"}
_NO_TOTAL = {"Table 15.3", "Table 15.5"}


def parse_records(local_path: str) -> list[dict]:
    pages = read_pages(local_path)
    recs = []
    for spec in SPECS:
        if spec.header_end == TableSpec.header_end:
            spec.header_end = _HDR
        for r in parse_table(pages, spec, HEADINGS, WRAPPED):
            v = r["breakdown_value"]
            if r["table_ref"] == "Table 11.3":
                if v == "0-5":
                    r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total",
                             age_group="0-5 months")
                elif v not in _EBF_AGES:
                    continue
            if r["topic"] == "hiv_prevalence":
                if v in ("Homens 50-59", "Total 15-59", "Total dos homens 15-59"):
                    continue           # men age 50-59 / 15-59
                if v == "Total 15-49":
                    if r["table_ref"] in _NO_TOTAL:
                        continue
                    r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total",
                             geography="Total country", age_group="15-49")
                if r["table_ref"] == "Table 15.3" and v == "25-39":
                    r["age_group"] = "35-39"   # misprint (row between 30-34 and 40-44)
            if r["table_ref"] == "Table 12.3" and r["breakdown"] == "size_at_birth":
                r["population"] = _NMR5     # footnote 3: five-year period for size at birth
            recs.append(r)
    return recs + _anc4(pages) + _mmr(pages)


def parse(local_path: str):
    return to_frame(parse_records(local_path), SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"sao_tome_and_principe_dhs_2008": parse}
# Retained source + printed national totals, replayed by tests/test_offline.py.
SOURCE_FILE = ("Sao_Tome_and_Principe", "sao_tome_and_principe_dhs_2008_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_any", _CMW): 38.4,
    ("contraceptive_prevalence_modern", _CMW): 33.7,
    ("anc_skilled_provider", _WOMEN_5Y): 97.9,
    ("anc_4plus_visits", _WOMEN_5Y): 72.4,
    ("skilled_birth_attendance", _LB5): 81.7,
    ("facility_delivery", _LB5): 78.8,
    ("vaccination_dtp3", _VAC): 87.4,
    ("stunting", _ANTH): 29.3,
    ("exclusive_breastfeeding", _EBF): 51.4,
    ("anaemia_children", "Children age 6-59 months tested for anaemia"): 62.2,
    ("anaemia_women", "Women age 15-49 tested for anaemia"): 43.1,
    ("itn_household_ownership", "Households"): 60.8,
    ("maternal_mortality_ratio", _MMR_POP): 158.0,
    ("hiv_prevalence", HIV_T): 1.5,
    ("hiv_prevalence", HIV_W): 1.3,
    ("hiv_prevalence", HIV_M): 1.7,
}
