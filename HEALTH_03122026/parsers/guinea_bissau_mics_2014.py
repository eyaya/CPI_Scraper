"""Guinea-Bissau MICS 2014 final report (INE) -> tidy health rows.

Official name: "Inquérito aos Indicadores Múltiplos (MICS5) 2014, Relatório
Final", Ministério da Economia e Finanças / Direcção-Geral do Plano /
Instituto Nacional de Estatística (INE), Global MICS Programme, technical and
financial support from UNICEF. Source: INE's own copy,
stat-guinebissau.com/Menu_principal/Pubicações/MICS/MICS5-2014.pdf (255 A3
sheets, each two printed pages side by side, tables printed ROTATED inside
each page; text layer present). Fieldwork 2014 -> period 2014,
reference_period "2014", survey_type "mics".

Read with spreads=True (each sheet as its left and right page) and lang="en":
the report prints decimal POINTS and counts without separators, but a few
tables (RH.7, RH.20, ...) mix in decimal COMMAS ("0,0", "5,7", "100,0"); a
comma followed by exactly one digit is therefore read as a decimal point
(TYPO below) - counts are never printed with a one-digit group. No figure is
changed.

Geography: the 9 regions (region) and, separately, the 4 provinces Norte /
Leste / Sul / SAB (breakdown `province`); SAB appears under both, as printed.

CH.2: columns are BCG, polio at birth, polio 1-3, Penta 1-3, yellow fever,
measles, "Total" (= basic antigens: BCG, Polio3, Penta3, measles; footnote a),
none, card seen, N - CH.1 confirms yellow fever 74.9 and fully vaccinated 64.2.
CM.3 repeats CM.2's Total, kept once.

NOT IN THIS ROUND: low birth weight (NU.1 prints only the MICS5 estimate for
all last births, not a reported weight), demand satisfied by MODERN methods
(RH.6 prints demand satisfied by any method), ANC 8+, health insurance (not
tabulated), anaemia and HIV (not measured). Maternal mortality (RH.20) is not
emitted: the ratio is printed as 900 while its footnote d says "por 1.000
nados-vivos", so the unit as printed contradicts the figure.
"""
from __future__ import annotations

from .guinea_bissau_mics_common import prepare
from .mics_report import Col, TableSpec, parse_table, read_mics_pages, to_frame

SURVEY = "Guinea-Bissau MICS 2014"
REFERENCE_PERIOD = "2014"
PERIOD = "2014"
READ_KW = {"spreads": True}

HEADINGS = {
    "região": "region",
    "província": "province",
    "meio de residência": "residence",
    "sexo": "sex",
    "idade": "age",
    "idade em meses": "age",
    "idade (em meses)": "age",
    "nível de instrução": "education",
    "nível de instrução da mãe": "education",
    "nível de instrução do chefe do agregado": "household_head_education",
    "indice de bem-estar económico": "wealth_quintile",
    "índice de bem-estar económico": "wealth_quintile",
    "etnia do chefe do agregado": "ethnicity",
    "idade da mãe na altura do nascimento": "mother_age",
    "ordem de nascimento": "birth_order",
    "número de filhos vivos": "living_children",
    "idade da mãe à nascença": "mother_age",
    "nivel de instrução da mãe": "education",
    "nível de instrução do chefe do agregado familiar": "household_head_education",
    "indice de bem-estar económico": "wealth_quintile",
    "número de consultas pré-natais": "anc_visits",
    "local do parto": "place_of_delivery",
    "intervalo em relação ao nascimento anteriorb": "birth_interval",
    "provincia": "province",
    "tipo de parto": "delivery_type",
    "idade (em mês)": "age",
    "nível de instrução da mae": "education",
}
WRAPPED: set = set()
REGIONS: set = set()
FULL = {"Secundário e mais"}
LABEL_BELOW: set = set()
TYPO = {r"(?<![\d,.])(\(?-?\d+),(\d)(?![\d,])": r"\1.\2",   # decimal comma
        r"(?<=\s)(\(?)-\.(\d)": r"\1-0.\2"}                         # "-.3" = -0.3
END_PATTERNS = [r"^GUIN[ÉE]-BISSAU\b", r"^\d{1,3}\s+\d{1,3}$", r"^[a-e]\s+[A-ZÀ-Ý]", r"^\(\.\)"]

_W2 = "Women age 15-49 with a live birth in the last 2 years"
_F = dict(sex="female", age_group="15-49")
_MARRIED = "Currently married women age 15-49"
_U5 = "Children under age 5"
_NMR = "Births in the 5-year period preceding the survey"
_DIA = "Children under age 5 with diarrhoea in the last 2 weeks"
_ARI = "Children under age 5 with symptoms of ARI in the last 2 weeks"
_EBF = "Living children age 0-5 months"
_NET = "Children under age 5 who stayed in the household the night before the survey"
_V12 = dict(population="Children age 12-23 months", age_group="12-23 months")

SPECS = [
    # NN, PNN, IMR, CMR, U5MR (5 years)
    TableSpec("CM.2", "TAXAS DE MORTALIDADE NA PRIMEIRA INFÂNCIA POR CARACTERÍSTICAS SOCIO", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")], population=_NMR),
    TableSpec("CM.3", "TAXAS DE MORTALIDADE NA PRIMEIRA INFÂNCIA POR CARACTERÍSTICAS DEMO", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")], population=_NMR),
    # WAZ <-2, <-3, mean, N | HAZ <-2, <-3, mean, N | WHZ <-2, <-3, >+2, mean, N
    TableSpec("NU.2", "ESTADO NUTRICIONAL", 13,
              [Col(0, "underweight", 3), Col(4, "stunting", 7), Col(8, "wasting", 12),
               Col(10, "overweight", 12)], population=_U5, age_group="0-59 months"),
    # 0-5 m: exclusive [1], predominant [2], N | 12-15 m: %, N | 20-23 m: %, N
    TableSpec("NU.4", "ALEITAMENTO MATERNO", 7, [Col(0, "exclusive_breastfeeding", 2)],
              population=_EBF, age_group="0-5 months"),
    # BCG, polio birth, polio 1-3, Penta 1-3, yellow fever, measles, Total (basic), none, card, N
    TableSpec("CH.2", "VACINA", 14,
              [Col(7, "vaccination_dtp3", 13), Col(9, "vaccination_mcv1", 13),
               Col(10, "fully_vaccinated_basic", 13)], **_V12),
    # ORS (packet), RHF, ORS or RHF, zinc tablet, syrup, any zinc, ORS + zinc [1], N
    TableSpec("CH.7", "SOLU", 8,
              [Col(0, "diarrhoea_ors", 7), Col(5, "diarrhoea_zinc", 7), Col(6, "diarrhoea_ors_zinc", 7)],
              population=_DIA, age_group="0-59 months"),
    # public, private, CHW, other, facility/provider [1], none, % antibiotics [2], N
    TableSpec("CH.10", "PROCURA DE TRATAMENTO", 8, [Col(4, "ari_care_sought", 7)],
              population=_ARI, age_group="0-59 months"),
    # % any net, LLIN, ITN [1] | per 2 persons: any, LLIN, ITN [2] | N households
    TableSpec("CH.14", "DISPONIBILIDADE NO AGREGADO", 7, [Col(2, "itn_household_ownership", 6)],
              population="Households"),
    # % slept in hh, N | any net, ITN [1], LLIN, N | in hh with ITN: % ITN, N
    TableSpec("CH.18", "CRIAN", 8, [Col(3, "itn_use_children", 5)], population=_NET, age_group="0-59 months"),
    # none, 14 methods, any modern, any traditional, any [1], N
    TableSpec("RH.5", "USO DE CONTRACEP", 19,
              [Col(17, "contraceptive_prevalence_any", 18), Col(15, "contraceptive_prevalence_modern", 18)],
              population=_MARRIED, **_F),
    # Médico, Enf., PT, ASC, Outro, Sem, Total, skilled [1], N
    TableSpec("RH.7", "COBERTURA DE CUIDADOS", 9, [Col(7, "anc_skilled_provider", 8)], population=_W2, **_F),
    # none, 1, 2, 3, 4+ [1], NS, Total | timing (6), Total | N, median, N with ANC
    TableSpec("RH.8", "NÚMERO DE CONSULTAS", 17, [Col(4, "anc_4plus_visits", 14)], population=_W2, **_F),
    # Médico, Enf., PT, ASC, family, other, none, Total, skilled [1], C-section (3), N
    TableSpec("RH.10", "ASSIST", 13, [Col(8, "skilled_birth_attendance", 12)], population=_W2, **_F),
    # public, private, home, other, Total, facility [1], N
    TableSpec("RH.11", "LOCAL DO PARTO", 7, [Col(5, "facility_delivery", 6)], population=_W2, **_F),
    # check before discharge, PNC: same day, 1, 2, 3-6 days, after 1st week, none, NS, Total,
    # % PNC [1], N
    TableSpec("RH.13", "CONSULTAS P", 11, [Col(9, "postnatal_check_newborn_2days", 10)],
              population="Last live births in the last 2 years"),
    TableSpec("RH.15", "EXAMES DE SA", 11, [Col(9, "postnatal_check_mother_2days", 10)], population=_W2, **_F),
]

CONT = {"CM.3"}
# Printed layout repairs (each must be used). RH.5: an "Em falta/NS" education
# row printed with no figures beyond the method columns (no totals, no N) is
# dropped. RH.10: a row whose label and right-hand cells were set one line
# above its other cells is put back together; the cell order is fixed by the
# arithmetic (the attendant columns sum to 99.9, skilled 20.3 = 9.4 + 10.8)
# and the printed "0.0)" is the parenthesised (0.0). RH.13: the same kind of
# split row ("Outro/NS/Em" / cells / "falta") where one "(0.0)" cell cannot be
# placed is dropped, not guessed.
FIXES: dict = {
    "RH.5": {"Em falta/NS 0.0 0.0 0.0 0.0 0.0 0.0 0.0 0.0 0.0 0.0 0.0 0.0 0.0 0.0 0.0": ""},
    "RH.10": {"Outro/NS/Em falta (0.0) (0.0) (0.0)": "",
              "(9.4) (10.8) (6.2) 0.0) (24.0) (32.0) (17.5) 100.0 (20.3) 25":
              "Outro/NS/Em falta (9.4) (10.8) (6.2) (0.0) (24.0) (32.0) (17.5) 100.0 (20.3) (0.0) (0.0) (0.0) 25"},
    "RH.13": {"Outro/NS/Em (0.0)": "", "(10.3) ()10.9 (1.4) (6.8) (13.7) (2.7) (64.4) 100.0 (19.2) 25": "",
              "falta": ""},
}


def _prepare_pages(raw):
    return prepare(raw, HEADINGS, REGIONS, typo=TYPO, full=FULL, label_below=LABEL_BELOW)


def _read(spec_list, pages):
    recs = []
    for spec in spec_list:
        got = parse_table(pages, spec, HEADINGS, WRAPPED, FIXES.get(spec.table), END_PATTERNS)
        if spec.table in CONT:
            got = [r for r in got if r["breakdown"] != "total"]   # Total printed again
        recs.extend(got)
    return recs


def parse(local_path: str):
    pages = _prepare_pages(read_mics_pages(local_path, lang="en", **READ_KW))
    recs = _read(SPECS, pages)
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD, survey_type="mics")


PARSERS = {"guinea_bissau_mics_2014": parse}
SOURCE_FILE = ("Guinea_Bissau", "guinea_bissau_mics_2014_final_report.pdf")
CHECKS = {
    ("neonatal_mortality_rate", _NMR): 35.8,
    ("underweight", _U5): 17.0,
    ("stunting", _U5): 27.6,
    ("wasting", _U5): 6.0,
    ("overweight", _U5): 2.3,
    ("exclusive_breastfeeding", _EBF): 52.5,
    ("vaccination_dtp3", "Children age 12-23 months"): 82.9,
    ("vaccination_mcv1", "Children age 12-23 months"): 81.3,
    ("fully_vaccinated_basic", "Children age 12-23 months"): 64.2,
    ("diarrhoea_ors", _DIA): 35.1,
    ("diarrhoea_zinc", _DIA): 27.8,
    ("diarrhoea_ors_zinc", _DIA): 16.5,
    ("ari_care_sought", _ARI): 34.3,
    ("itn_household_ownership", "Households"): 89.7,
    ("itn_use_children", _NET): 80.6,
    ("contraceptive_prevalence_any", _MARRIED): 16.0,
    ("contraceptive_prevalence_modern", _MARRIED): 14.4,
    ("anc_skilled_provider", _W2): 92.4,
    ("anc_4plus_visits", _W2): 64.9,
    ("skilled_birth_attendance", _W2): 45.0,
    ("facility_delivery", _W2): 44.0,
    ("postnatal_check_newborn_2days", "Last live births in the last 2 years"): 55.4,
    ("postnatal_check_mother_2days", _W2): 48.4,
}
