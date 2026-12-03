"""Angola DHS 2015 report (INE Angola, with MINSA and ICF) -> tidy health rows.

Official name: "Inquérito de Indicadores Múltiplos e de Saúde (IIMS) 2015-2016"
(Angola's first DHS, DHS-7, combined with MICS indicators). Fieldwork October 2015 -
March 2016, so period = 2015, reference_period = "2015/16". Report published June
2017 (DHS Program FR327); Portuguese.

Source: INE Angola's own file on ine.gov.ao (Publicacao_638384560594813602.pdf,
559 pages, linked from the publication page "Inquérito de Indicadores Múltiplos e de
Saúde (IIMS), Junho 2017"); see sources/angola_dhs_2015.yaml.

Breakdowns as printed (labels / values in Portuguese): Idade, Área de residência,
Província (18 provinces -> region), Nível de escolaridade (da mãe), Quintil
socioeconómico, and table-specific ones (Ordem de nascimento, Local do parto, ...).

DHS-7 windows: ANC / delivery / birth weight for (most recent) live births in the 5
years preceding the survey; postnatal checks for the most recent birth in the 2 years.
Table 9.1 prints both "skilled ANC" and "4+ visits" by background characteristics.

NOT IN THIS ROUND:
* maternal mortality ratio: Chapter 16 estimates only the PREGNANCY-RELATED mortality
  ratio (Quadro 16.5, "Razão da mortalidade associada à gravidez", 239 per 100,000,
  CI 164-313: deaths during pregnancy or within 2 months, from any cause except
  accidents/violence). That is a different indicator from the MMR and is not emitted.
* diarrhoea zinc / ORS+zinc: Quadro 10.8 has no zinc column (zinc not asked).
* anaemia in women: only children were tested for haemoglobin (Quadro 11.9).
* ANC 8+ visits, health insurance of the household population (DHS-8 only).

Module-level workarounds (the shared engine is unchanged):
* The report prints THOUSANDS WITH A POINT ("1.455") and decimals with a comma.
  read_pages() re-reads the PDF from PyMuPDF words, joins point-thousands before the
  decimal-comma rule, and drops the vertical chapter tab printed on landscape pages
  ("Planeamento familiar • 103"), which otherwise glues onto row labels.
* "Nível de escolaridade" / "da mãe" (heading split over two lines) is rejoined;
  superscript footnote digits ("da mãe⁶") and "Continua..." lines are dropped.
* "Notas:" (plural) is rewritten "Nota:" so the table ends there.
* Cells printed "<0.1" / "(<0.1)" (HIV tables) are bounds, not values: not emitted.
* HIV and men's insurance tables print "Total 15-49", then "50-54" and
  "Total 15-54": "Total 15-49" is read as the Total, the 15-54 extension dropped.
* Quadro 11.2 (breastfeeding) is by age only: 0-1, 2-3, 4-5 months kept as age rows,
  the 0-5 row as the national figure.
* HIV Tables 14.3 (age), 14.4 (socioeconomic) and 14.5 (demographic) all print the
  same national Total: it is kept once, from Table 14.4.
"""
from __future__ import annotations

import re

from .dhs_report import _FR_DECIMAL, Col, TableSpec, _group_lines, parse_table, to_frame

SURVEY = "Angola DHS 2015"
PERIOD = "2015"
REFERENCE_PERIOD = "2015/16"

HEADINGS = {
    "quintil socioeconómico": "wealth_quintile",
    "nível de escolaridade da mãe": "education",
    "idade da mãe no nascimento": "mother_age",
    "consultas pré-natais": "anc_visits",
    "local do parto": "place_of_delivery",
    "situação da mãe em relação ao tabaco": "smoking_status",
    "combustível para cozinhar": "cooking_fuel",
    "resultado da entrevista da mãe": "mother_interview_status",
    "intervalo entre nasci- mentos, em meses": "birth_interval",
    "intervalo entre o último e penúltimo nascimento": "birth_interval",
    "tamanho ao nascer": "size_at_birth",
    "tamanho do bebé ao nascer 3": "size_at_birth",       # spaced footnote marker
    "número de crianças sobreviventes": "living_children",
    "religião": "religion",
    "emprego": "employment",
    "tipo de união": "union_type",
    "número de vezes que dormiu fora de casa nos últimos 12 meses": "times_away",
    "duração de tempo fora de casa nos últimos 12 meses": "time_away",
    "actualmente grávida": "maternity_status",
    "consulta pré-natal (cpn) para o nascimento mais recente nos últimos 3 anos": "anc_recent_birth",
}
WRAPPED = {"fuma cigarros/tabaco (ou", "não entrevistada, mas", "não entrevistada e não",
           "cpn nos serviços de saúde não", "nenhuma cpn/nenhum nascimento"}

_W15 = "Women age 15-49"
_M15 = "Men age 15-49"
_CMW = "Currently married women age 15-49"
_WOMEN_5Y = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_WOMEN_2Y = "Women age 15-49 with a live birth in the 2 years preceding the survey (most recent birth)"
_BIRTHS_5Y = "Live births in the 5 years preceding the survey"
_NB_2Y = "Most recent live births in the 2 years preceding the survey"
_LBW = "Live births in the 5 years preceding the survey with a reported birth weight"
_MORT10 = "Births in the 10-year period preceding the survey"
_MORT5 = "Births in the 5-year period preceding the survey"
_ARI = "Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey"
_DIA = "Children under age 5 with diarrhoea in the 2 weeks preceding the survey"
_ANTH = "Children under age 5 (de facto, measured)"
_ANC = "Children age 6-59 months tested for anaemia"
_EBF = "Youngest children age 0-5 months living with their mother"
_ITNC = "Children under age 5 who stayed in the household the night before the survey"
_HIV = {"female": "Women age 15-49 tested for HIV", "male": "Men age 15-49 tested for HIV",
        "total": "Women and men age 15-49 tested for HIV"}
_VAC = "Children age 12-23 months"

_SEL = r"^seleccionadas\b(?!,)"     # last header line: "Características" / "seleccionadas ..."
_NMR = dict(unit="per_1000_live_births")


def _hiv(tid: str, title: str, header_end: str, **kw) -> list[TableSpec]:
    # Mulheres: %, N | Homens: %, N | Total: %, N
    return [TableSpec(tid, title, 6, [Col(i, "hiv_prevalence", i + 1)], population=_HIV[sex],
                      sex=sex, age_group="15-49", header_end=header_end, **kw)
            for i, sex in ((0, "female"), (2, "male"), (4, "total"))]


SPECS = [
    # Com cobertura, Sem cobertura, N
    TableSpec("3.9.1", "Cobertura de seguro de saúde: Mulheres", 3,
              [Col(0, "health_insurance_coverage", 2)], population=_W15, sex="female",
              age_group="15-49", header_end=_SEL),
    TableSpec("3.9.2", "Cobertura de seguro de saúde: Homens", 3,
              [Col(0, "health_insurance_coverage", 2)], population=_M15, sex="male",
              age_group="15-49", header_end=_SEL),
    # Any, Any modern, F.ster, Pill, IUD, Inj, Impl, M.condom, F.condom, EC, SDM, LAM,
    # Other modern, Any trad, Rhythm, Withdrawal, Other, Not using, Total, N (20)
    TableSpec("7.3.2", "Uso actual de métodos contraceptivos por características", 20,
              [Col(0, "contraceptive_prevalence_any", 19),
               Col(1, "contraceptive_prevalence_modern", 19)],
              population=_CMW, sex="female", age_group="15-49", header_end=_SEL),
    # Unmet (x3), Met (x3), Demand (x3), % satisfied, % satisfied modern, N
    TableSpec("7.10.1", "Necessidade e procura de planeamento familiar entre as mulheres actualmente", 12,
              [Col(10, "fp_demand_satisfied_modern", 11)],
              population=_CMW, sex="female", age_group="15-49", header_end=_SEL),
    # NN, PNN, 1q0, 4q1, 5q0
    TableSpec("8.1", "Taxas de mortalidade infantil e na infância", 5,
              [Col(0, "neonatal_mortality_rate", **_NMR)],
              population="Births in the 5-year period indicated", header_end=r"^ao inquérito\b",
              default_breakdown=("years_preceding_survey", "Anos anteriores ao inquérito")),
    TableSpec("8.2", "Taxa de mortalidade infantil e na infância por características socioecon", 5,
              [Col(0, "neonatal_mortality_rate", **_NMR)], population=_MORT10,
              header_end=r"^socioeconómicas\b"),
    TableSpec("8.3", "Taxa de mortalidade infantil e na infância por características demog", 5,
              [Col(0, "neonatal_mortality_rate", **_NMR)], population=_MORT10,
              header_end=r"^demográficas\b", paren_flag="based on 250-499 unweighted person-years"),
    # Médico, Enfermeira, Parteira, Parteira trad., Outro, Sem CPN, Total, % qualificado,
    # % 4+ consultas, N mulheres
    TableSpec("9.1", "Consultas pré-natais", 10,
              [Col(7, "anc_skilled_provider", 9), Col(8, "anc_4plus_visits", 9)],
              population=_WOMEN_5Y, sex="female", age_group="15-49", header_end=_SEL),
    # Público, Privado, Em casa, Outro, Total, % unidade de saúde, N
    TableSpec("9.5", "Local do parto", 7, [Col(5, "facility_delivery", 6)],
              population=_BIRTHS_5Y, header_end=_SEL),
    # Médico, Enfermeiro, Parteira, P. trad., Familiares, Ninguém, Total, % qualificado, N
    TableSpec("9.6", "Assistência durante o parto", 9, [Col(7, "skilled_birth_attendance", 8)],
              population=_BIRTHS_5Y, header_end=_SEL),
    # <4h, 4-23h, 1-2d, 3-6d, 7-41d, NS, Nenhuma, Total, % 2 dias, N mulheres
    TableSpec("9.8", "Momento da primeira consulta pós-natal da mãe", 10,
              [Col(8, "postnatal_check_mother_2days", 9)],
              population=_WOMEN_2Y, sex="female", age_group="15-49", header_end=_SEL),
    # <1h, 1-3h, 4-23h, 1-2d, 3-6d, NS, Nenhuma, Total, % 2 dias, N nascimentos
    TableSpec("9.10", "Momento da primeira consulta pós-natal do recém-nascido", 10,
              [Col(8, "postnatal_check_newborn_2days", 9)], population=_NB_2Y, header_end=_SEL),
    # Muito pequeno, Menor, Normal+, NS, Total, % peso declarado, N, % <2.5 kg, N
    TableSpec("10.1", "Tamanho e peso da criança à nascença", 9,
              [Col(7, "low_birth_weight", 8)], population=_LBW, header_end=_SEL),
    # BCG, HepB0, Penta1-3, Polio0-3, Pneumo1-3, Rota1-2, Sarampo1, todas básicas,
    # todas para a idade, nenhuma, N | 24-35m: Sarampo2, todas para a idade, N (22)
    TableSpec("10.3.1", "Vacinação segundo características", 22,
              [Col(4, "vaccination_dtp3", 18), Col(14, "vaccination_mcv1", 18),
               Col(15, "fully_vaccinated_basic", 18), Col(16, "fully_vaccinated_national", 18)],
              population=_VAC, age_group="12-23 months",
              header_end=r"^(seleccionadas BCG|BCG nascer)"),
    # % IRA, N crianças, % aconselhamento, N com IRA
    TableSpec("10.5", "Prevalência e tratamento dos sintomas de IRA", 4,
              [Col(2, "ari_care_sought", 3)], population=_ARI, age_group="0-59 months",
              header_end=_SEL),
    # Aconselhamento, SRO, FCR, SRO ou FCR, SRO ou +líquidos, TRO, TRO+alim., Antibióticos,
    # Antimotílicos, IV, Caseiro, Sem resp., Nenhum, N (14)
    TableSpec("10.8", "Tratamento da diarreia", 14, [Col(1, "diarrhoea_ors", 13)],
              population=_DIA, age_group="0-59 months", header_end=_SEL),
    # Não amam., Exclusiva, +água, +líquidos, +leite, +complementares, Total, % amam.,
    # N, % biberão, N
    TableSpec("11.2", "Tipo de amamentação por idade", 11,
              [Col(1, "exclusive_breastfeeding", 8)], population=_EBF,
              header_end=r"^meses\b", default_breakdown=("age", "Idade em meses")),
    # Alguma, ligeira, moderada, grave, N
    TableSpec("11.9", "Prevalência da anemia nas crianças", 5,
              [Col(0, "anaemia_children", 4)], population=_ANC, age_group="6-59 months",
              header_end=_SEL),
    # A/I: <-3, <-2, média, N | P/A: <-3, <-2, >+2, média, N | P/I: <-3, <-2, >+2, média, N
    TableSpec("11.10", "Estado nutricional das crianças", 14,
              [Col(1, "stunting", 3), Col(5, "wasting", 8), Col(6, "overweight", 8),
               Col(10, "underweight", 13)],
              population=_ANTH, age_group="0-59 months", header_end=_SEL),
    # % qualquer, MTI, MTILD; média qualquer, MTI, MTILD; N; por 2 pessoas (x3); N
    TableSpec("12.1", "Posse de mosquiteiros tratados", 11,
              [Col(1, "itn_household_ownership", 6)], population="Households", header_end=_SEL),
    # % qualquer, MTI, MTILD, MTI ou PID, N | em AF com MTI: % MTI, N
    TableSpec("12.7", "Uso de mosquiteiros por crianças", 7,
              [Col(1, "itn_use_children", 4)], population=_ITNC, age_group="0-59 months",
              header_end=_SEL),
    *_hiv("14.3", "Prevalência do VIH por idade", r"^Idade VIH\b",
          default_breakdown=("age", "Idade")),
    *_hiv("14.4", "Prevalência do VIH por características socioecon", r"^socioecon\S* VIH"),
    *_hiv("14.5", "Prevalência do VIH por características demog", r"^demogr\S* VIH"),
]

# tables printing "Total 15-49" + "50-54" + "Total 15-54" rows
_AGE_TOTAL_TABLES = {"3.9.2", "14.3", "14.4", "14.5"}
_EBF_AGES = {"0-1", "2-3", "4-5"}
_PT_THOUSANDS = re.compile(r"^(\(?)(\d{1,3}(?:\.\d{3})+)(\)?)$")
_SUPERSCRIPTS = str.maketrans("", "", "⁰¹²³⁴⁵⁶⁷⁸⁹")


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
            if re.match(r"^Continua\s*(\.\.\.|…)$", s):
                continue
            s = re.sub(r"(?<!\S)\(?<0\.1\)?(?!\S)", "*", s)
            s = re.sub(r"^Notas\s?:", "Nota:", s)        # the engine stops at "Nota:"
            if tid in _AGE_TOTAL_TABLES:
                if s.startswith("Total 15-49 "):
                    s = "Total " + s[len("Total 15-49 "):]
                elif s.startswith(("50-54 ", "Total 15-54 ")):
                    continue
            if (re.fullmatch(r"da mãe\d?", s) and new
                    and re.fullmatch(r"Nível de escolaridade\d?", new[-1])):
                new[-1] = "Nível de escolaridade " + s
                continue
            new.append(s)
        out.append(new)
    return out


def parse_records(local_path: str) -> list[dict]:
    pages = _prep(read_pages(local_path))
    recs = []
    for spec in SPECS:
        for r in parse_table(pages, spec, HEADINGS, WRAPPED):
            if r["table_ref"] == "Table 11.2":
                if r["breakdown_value"] == "0-5":
                    r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total",
                             age_group="0-5 months")
                elif r["breakdown_value"] in _EBF_AGES:
                    r["age_group"] = r["breakdown_value"] + " months"
                else:
                    continue
            if r["table_ref"] in ("Table 14.3", "Table 14.5") and r["breakdown"] == "total":
                continue               # the same national figure is kept from Table 14.4
            recs.append(r)
    return recs


def parse(local_path: str):
    return to_frame(parse_records(local_path), SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"angola_dhs_2015": parse}
# Retained source + printed national totals, replayed by tests/test_offline.py.
SOURCE_FILE = ("Angola", "angola_dhs_2015_final_report.pdf")
CHECKS = {
    ("health_insurance_coverage", _W15): 4.4,
    ("health_insurance_coverage", _M15): 9.2,
    ("contraceptive_prevalence_modern", _CMW): 12.5,
    ("fp_demand_satisfied_modern", _CMW): 24.3,
    ("anc_skilled_provider", _WOMEN_5Y): 81.6,
    ("anc_4plus_visits", _WOMEN_5Y): 61.4,
    ("facility_delivery", _BIRTHS_5Y): 45.6,
    ("skilled_birth_attendance", _BIRTHS_5Y): 49.6,
    ("postnatal_check_mother_2days", _WOMEN_2Y): 23.3,
    ("postnatal_check_newborn_2days", _NB_2Y): 20.9,
    ("low_birth_weight", _LBW): 10.6,
    ("vaccination_dtp3", _VAC): 39.6,
    ("vaccination_mcv1", _VAC): 56.1,
    ("fully_vaccinated_basic", _VAC): 30.6,
    ("ari_care_sought", _ARI): 49.0,
    ("diarrhoea_ors", _DIA): 42.6,
    ("exclusive_breastfeeding", _EBF): 37.5,
    ("anaemia_children", _ANC): 64.8,
    ("stunting", _ANTH): 37.6,
    ("wasting", _ANTH): 4.9,
    ("underweight", _ANTH): 19.0,
    ("itn_household_ownership", "Households"): 30.9,
    ("itn_use_children", _ITNC): 21.7,
    ("hiv_prevalence", _HIV["female"]): 2.6,
    ("hiv_prevalence", _HIV["male"]): 1.2,
    ("hiv_prevalence", _HIV["total"]): 2.0,
}
