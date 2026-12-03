"""Guinea-Bissau MICS 2018-19 final report (INE) -> tidy health rows.

Official name: "Inquérito aos Indicadores Múltiplos (MICS6) 2018-2019,
Relatório Final dos Resultados do Inquérito" (MICS6), Ministério da Economia
e Finanças / Direcção-Geral do Plano / Instituto Nacional de Estatística
(INE), as part of the Global MICS Programme with technical and financial
support from UNICEF. Source: INE's own copy,
stat-guinebissau.com/Menu_principal/Pubicações/MICS/MICS6-2018.pdf (859
pages, text layer present). Fieldwork 2018-2019 -> period 2018,
reference_period "2018-19", survey_type "mics".

Portuguese report with a decimal POINT and a point as thousands separator;
read with lang="en" after guinea_bissau_mics_common.prepare joins the
point-thousands and normalises the "TABELA ..." titles. No figure is changed.

Geography: the 9 regions as printed (Tombali, Quinara, Oio, Biombo,
Bolama/Bijagós, Bafatá, Gabú, Cacheu, SAB = Sector Autónomo de Bissau) ->
breakdown region.

CS.2 / CS.3 print rates for the TEN-year period preceding the survey (the
five-year national rate is only in CS.1, by period, not by characteristic);
CS.3 repeats CS.2's Total, kept once. TC.1.2 (12-23 months) prints basic
antigens but not "all antigens"; that column is printed for 24-35 months.

NOT IN THIS ROUND: anaemia, HIV prevalence, maternal mortality (not measured).
"""
from __future__ import annotations

from .guinea_bissau_mics_common import prepare
from .mics_report import Col, TableSpec, parse_table, read_mics_pages, to_frame

SURVEY = "Guinea-Bissau MICS 2018-19"
REFERENCE_PERIOD = "2018-19"
PERIOD = "2018"

HEADINGS = {
    "meio de residência": "residence",
    "meio de residência [*]": "residence",
    "região": "region",
    "sexo": "sex",
    "sexo da criança": "sex",
    "idade": "age",
    "idade (em meses)": "age",
    "idade em meses": "age",
    "nível de educação": "education",
    "nível de educação [*]": "education",
    "nível de educação da mãe": "education",
    "nível de educação da mãe [*]": "education",
    "nível de educação da mulher": "education",
    "nível de educação do homem": "education",
    "nível de educação do chefe do agregado familiar": "household_head_education",
    "idade na altura do parto do filho vivo mais recente": "mother_age",
    "idade ao nascer o filho vivo mais recente": "mother_age",
    "idade da mãe ao nascer": "mother_age",
    "etnia do chefe do agregado familiar": "ethnicity",
    "quintil do índice de riqueza": "wealth_quintile",
    "dificuldades funcionais (18-49 anos de idade)": "functional_difficulty",
    "número de filhos vivos": "living_children",
    "número de consultas pré-natais": "anc_visits",
    "número de consultas de pré-natal": "anc_visits",
    "lugar onde ocorreu o parto": "place_of_delivery",
    "dificuldades funcionais (idade de 18 a 49 anos)": "functional_difficulty",
    "dificuldades funcionais da criança (idade 2-4 anos) [a]": "functional_difficulty",
    "dificuldades funcionais da criança (idade 2-4 anos)": "functional_difficulty",
    "quintil do índice de riqueza [*]": "wealth_quintile",
    "intervalo de nascimento anterior [b]": "birth_interval",
    "intervalo de nascimento anterior": "birth_interval",
    "idade (em anos)": "age",
    "tipo de parto": "delivery_type",
    "estado de dificuldades funcionais da criança": "functional_difficulty",
    "estado de matrimonial/união": "marital_status",
    "estado de matrimónio / união": "marital_status",
    "frequência escolar": "school_attendance",
    "ordem do nascimento vivo mais recente": "birth_order",
}
WRAPPED: set = set()
FULL = {"Pré-escolar ou Nenhum", "Médio / Técnico Profissional", "Tem Dificuldades Funcionais",
        "Não Tem Dificuldades Funcionais", "NS/Falta de informação"}
LABEL_BELOW = {"TC.5.1"}
REGIONS = {"Bolama /Bijagós", "Bolama / Bijagós"}
END_PATTERNS = [r"^.*\|\s*[Pp]ágina\s*\d+\s*$", r"^[Pp]ágina\s*\d+"]

_W2 = "Women age 15-49 with a live birth in the last 2 years"
_F = dict(sex="female", age_group="15-49")
_MARRIED = "Currently married women age 15-49"
_U5 = "Children under age 5"
_LBW = "Last live births in the last 2 years with a reported birth weight"
_NMR = "Births in the 10-year period preceding the survey"
_DIA = "Children under age 5 with diarrhoea in the last 2 weeks"
_ARI = "Children under age 5 with symptoms of ARI in the last 2 weeks"
_EBF = "Living children age 0-5 months"
_NET = "Children under age 5 who stayed in the household the night before the survey"
_V12 = dict(population="Children age 12-23 months", age_group="12-23 months")
_V24 = dict(population="Children age 24-35 months", age_group="24-35 months")

SPECS = [
    # Nenhum, 14 methods, any modern, any traditional, any [1], N
    TableSpec("TM.3.1", "USO DE CONTRACEP", 19,
              [Col(17, "contraceptive_prevalence_any", 18), Col(15, "contraceptive_prevalence_modern", 18)],
              population=_MARRIED, **_F),
    # unmet (3), met (3), demand (3), N | % demand satisfied: any, modern [1], N with need
    TableSpec("TM.3.3", "NECESSIDADE DE CONTRACEP", 13,
              [Col(11, "fp_demand_satisfied_modern", 12)], population=_MARRIED, **_F),
    # Médico, Enf./Parteira, Parteira trad., Outro/NS, Sem ANC, Total, % skilled [1], N
    TableSpec("TM.4.1", "COBERTURA DE CUIDADOS PR", 8,
              [Col(6, "anc_skilled_provider", 7)], population=_W2, **_F),
    # none, 1-3, 4+ [1], 8+ [2], NS | timing (6), Total | N, median, N with ANC
    TableSpec("TM.4.2", "NÚMERO DE CONSULTAS", 15,
              [Col(2, "anc_4plus_visits", 12), Col(3, "anc_8plus_visits", 12)], population=_W2, **_F),
    # Público, Privado, Casa, Outro, NS, Total, % facility [1], N
    TableSpec("TM.6.1", "LOCAL DE PARTO", 8, [Col(6, "facility_delivery", 7)], population=_W2, **_F),
    # Médico, Enf./Parteira, Outros qual., Parteira trad., ASC, Parente, Outro, Ninguém, Total,
    # % skilled [1], C-section before, after, total [2], N
    TableSpec("TM.6.2", "ASSIST", 14, [Col(9, "skilled_birth_attendance", 13)], population=_W2, **_F),
    # % weighed: card, memory, total [1], N | % < 2500 g: card, memory, total, N with weight
    TableSpec("TM.7.1", "CRIAN", 8, [Col(6, "low_birth_weight", 7)], population=_LBW),
    # check before discharge, PNC: same day, 1 day, 3-6 days, none, Total, % PNC [1], N
    TableSpec("TM.8.2", "CONTROLOS DE SA", 8, [Col(6, "postnatal_check_newborn_2days", 7)],
              population="Last live births in the last 2 years"),
    # check before discharge, PNC: same day, 1 day, 2 days, 3-6 days, 1st week, none, Total,
    # % PNC [1], N
    TableSpec("TM.8.7", "CONTROLO P", 10, [Col(8, "postnatal_check_mother_2days", 9)], population=_W2, **_F),
    # NN, PNN, IMR, CMR, U5MR (10 years)
    TableSpec("CS.2", "TAXAS DE MORTALIDADE INFANTIL POR CARACTERISTICAS SOCIO", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")], population=_NMR),
    TableSpec("CS.3", "TAXAS DE MORTALIDADE INFANTIL POR CARACTER", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")], population=_NMR),
    # 12-23 m: BCG, polio birth, OPV1-3, Penta1-3, PCV1-3, Rota1-2, OPV3+IPV, measles, yellow
    # fever, no vaccine, basic antigens, card, card seen, N |
    # 24-35 m: basic antigens, all antigens, no vaccine, card, card seen, N
    TableSpec("TC.1.2", "VACINA", 27,
              [Col(7, "vaccination_dtp3", 20), Col(14, "vaccination_mcv1", 20),
               Col(17, "fully_vaccinated_basic", 20)], **_V12),
    TableSpec("TC.1.2", "VACINA", 27,
              [Col(21, "fully_vaccinated_basic", 26), Col(22, "fully_vaccinated_national", 26)], **_V24),
    # packet, pre-packaged, ORS [1], RHF, ORS or RHF, zinc, ORS + zinc [2], N
    TableSpec("TC.3.3", "SOLU", 8,
              [Col(2, "diarrhoea_ors", 7), Col(5, "diarrhoea_zinc", 7), Col(6, "diarrhoea_ors_zinc", 7)],
              population=_DIA, age_group="0-59 months"),
    # advice: public, private, CHW, other, facility/provider [1], none, % antibiotics [2], N |
    # source: public, private, CHW, other, Total, N
    TableSpec("TC.5.1", "PROCURA DE CUIDADOS", 14, [Col(4, "ari_care_sought", 7)],
              population=_ARI, age_group="0-59 months"),
    # % any net, % ITN [1], mean any, mean ITN, per 2 persons any, ITN [2], N households
    TableSpec("TC.6.1", "POSSE DE REDES", 7, [Col(1, "itn_household_ownership", 6)], population="Households"),
    # % slept in hh, N | any net, ITN [1], N | in hh with ITN: % ITN, N
    TableSpec("TC.6.7", "USO DE MOSQUITEIROS PARA CRIAN", 7, [Col(3, "itn_use_children", 4)],
              population=_NET, age_group="0-59 months"),
    # 0-5 m: exclusive [1], predominant [2], N | 12-15 m: %, N | 20-23 m: %, N
    TableSpec("TC.7.3", "ESTADO DE AMAMENTA", 7, [Col(0, "exclusive_breastfeeding", 2)],
              population=_EBF, age_group="0-5 months"),
    # WAZ <-2, <-3, mean, N | HAZ <-2, <-3, mean, N | WHZ <-2, <-3, >+2, >+3, mean, N
    TableSpec("TC.8.1", "ESTADO NUTRICIONAL", 14,
              [Col(0, "underweight", 3), Col(4, "stunting", 7), Col(8, "wasting", 13),
               Col(10, "overweight", 13)], population=_U5, age_group="0-59 months"),
    # % insured [1], N | among insured: 5 schemes, N insured
    TableSpec("EQ.2.1W", "COBERTURA DE SEGURO", 8, [Col(0, "health_insurance_coverage", 1)],
              population="Women age 15-49", **_F),
    TableSpec("EQ.2.1M", "COBERTURA DE SEGURO", 8, [Col(0, "health_insurance_coverage", 1)],
              population="Men age 15-49", sex="male", age_group="15-49"),
    TableSpec("EQ.2.2", "COBERTURA DE SEGURO", 8, [Col(0, "health_insurance_coverage", 1)],
              population="Children age 5-17", age_group="5-17"),
    TableSpec("EQ.2.3", "COBERTURA DE SEGURO", 8, [Col(0, "health_insurance_coverage", 1)],
              population=_U5, age_group="0-59 months"),
]

CONT = {"CS.3"}
# Printed layout repairs (each must be used): "--" cells (no case) printed on their own line beside the row.
FIXES: dict = {
    "EQ.2.1W": {("na na na na na", 1): "", ("na na na na na", 2): "",
                "Tombali 0.0 457 0": "Tombali 0.0 457 na na na na na 0",
                "Oio 0.0 1,354 0": "Oio 0.0 1,354 na na na na na 0"},
}


def _read(spec_list, pages):
    recs = []
    for spec in spec_list:
        got = parse_table(pages, spec, HEADINGS, WRAPPED, FIXES.get(spec.table), END_PATTERNS)
        if spec.table in CONT:
            got = [r for r in got if r["breakdown"] != "total"]   # Total printed again
        recs.extend(got)
    return recs


def _prepare_pages(raw):
    return prepare(raw, HEADINGS, REGIONS, full=FULL, label_below=LABEL_BELOW)


def parse(local_path: str):
    pages = _prepare_pages(read_mics_pages(local_path, lang="en"))
    recs = _read(SPECS, pages)
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD, survey_type="mics")


PARSERS = {"guinea_bissau_mics_2018": parse}
SOURCE_FILE = ("Guinea_Bissau", "guinea_bissau_mics_2018_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_any", _MARRIED): 20.6,
    ("contraceptive_prevalence_modern", _MARRIED): 20.2,
    ("fp_demand_satisfied_modern", _MARRIED): 47.5,
    ("anc_skilled_provider", _W2): 97.0,
    ("anc_4plus_visits", _W2): 80.7,
    ("anc_8plus_visits", _W2): 7.2,
    ("facility_delivery", _W2): 50.4,
    ("skilled_birth_attendance", _W2): 53.8,
    ("low_birth_weight", _LBW): 11.9,
    ("postnatal_check_newborn_2days", "Last live births in the last 2 years"): 57.0,
    ("postnatal_check_mother_2days", _W2): 53.3,
    ("neonatal_mortality_rate", _NMR): 22,
    ("vaccination_dtp3", "Children age 12-23 months"): 84.5,
    ("vaccination_mcv1", "Children age 12-23 months"): 75.5,
    ("fully_vaccinated_basic", "Children age 12-23 months"): 66.3,
    ("fully_vaccinated_basic", "Children age 24-35 months"): 52.5,
    ("fully_vaccinated_national", "Children age 24-35 months"): 26.3,
    ("diarrhoea_ors", _DIA): 30.0,
    ("diarrhoea_zinc", _DIA): 34.1,
    ("diarrhoea_ors_zinc", _DIA): 21.5,
    ("ari_care_sought", _ARI): 47.6,
    ("itn_household_ownership", "Households"): 96.6,
    ("itn_use_children", _NET): 93.6,
    ("exclusive_breastfeeding", _EBF): 59.3,
    ("underweight", _U5): 16.3,
    ("stunting", _U5): 27.7,
    ("wasting", _U5): 5.1,
    ("overweight", _U5): 2.6,
    ("health_insurance_coverage", "Women age 15-49"): 1.0,
    ("health_insurance_coverage", "Men age 15-49"): 1.8,
    ("health_insurance_coverage", "Children age 5-17"): 0.9,
    ("health_insurance_coverage", _U5): 1.0,
}
