"""Guinea-Bissau MICS 2010 final report (INE) -> tidy health rows.

Official name: "Inquérito aos Indicadores Múltiplos (MICS4) Guiné-Bissau
2010, Relatório Final", Ministério da Economia, do Plano e Integração
Regional / Instituto Nacional de Estatística (INE), Global MICS Programme,
technical and financial support from UNICEF. Source: INE's own copy,
stat-guinebissau.com/Menu_principal/Pubicações/MICS/MICS4-2010.pdf (311
pages, text layer present). Fieldwork 2010 -> period 2010,
reference_period "2010", survey_type "mics".

Portuguese report with DECIMAL COMMAS in some cells (",5", "1,5") and points
in others: read with lang="pt" (decimal commas -> points); a comma cell with
no leading digit (",5") is read as 0.5 (TYPO). Tables are titled "QUADRO
CH.2:" with the title on the next line, and print the Total row LAST (MICS4
layout). No figure is changed.

Geography: the 4 provinces (SAB, Leste, Norte, Sul; breakdown `province`)
and the 9 regions (region), as printed. CM.2 prints rates with two decimals,
by province and residence only, for the five years preceding the survey.

CH.2 "Todas" ("Todas as vacinas" in CH.1) is filed as the basic antigens
(BCG, Polio 3, DPT 3, measles - the MICS4 "fully immunized" definition the
report's text describes): it cannot include yellow fever, since its 61.2
exceeds yellow-fever coverage (56.9). CH.7 is care sought from an appropriate provider for
SUSPECTED PNEUMONIA (MICS4 wording of the ARI care-seeking indicator), kept
with its own population.

NOT IN THIS ROUND: nutritional status (NU.1 is printed as a picture with no
text layer), low birth weight (NU.11 is the MICS estimate for all births),
zinc (not asked), demand satisfied by modern methods, ANC 8+, postnatal care,
health insurance, anaemia, HIV.
"""
from __future__ import annotations

from .guinea_bissau_mics_common import prepare
from .mics_report import Col, TableSpec, parse_table, read_mics_pages, to_frame

SURVEY = "Guinea-Bissau MICS 2010"
REFERENCE_PERIOD = "2010"
PERIOD = "2010"

HEADINGS = {
    "província": "province",
    "provincia": "province",
    "região": "region",
    "meio": "residence",
    "meio de residência": "residence",
    "sexo": "sex",
    "idade": "age",
    "idade em meses": "age",
    "nível de instrução": "education",
    "nível de instrução da mãe": "education",
    "nível de instrução da mulher": "education",
    "nível de instrução do chefe do agregado": "household_head_education",
    "quintis de bem-estar económico": "wealth_quintile",
    "quintil de bem-estar económico": "wealth_quintile",
    "regiões": "region",
    "nivel de instrução da mae": "education",
    "nível de instrução do chefe do af": "household_head_education",
    "nível de instrução da mãe/responsável pela criança": "education",
    "número de filhos/as vivos": "living_children",
    "idade aquando do nascimento do filho": "mother_age",
    "local do parto": "place_of_delivery",
    "número de consultas de pré-natal": "anc_visits",
}
WRAPPED: set = set()
REGIONS: set = set()
FULL: set = set()
LABEL_BELOW: set = set()
TYPO = {r"(?<=\s)(\(?),(\d)": r"\g<1>0.\2",      # ",5" = 0.5
        r"(?<=\s)\.(?=\s|$)": "na"}               # "." = no case
END_PATTERNS = [r"^\d{1,3}$", r"^\(\.\)|^\(\s?\)"]

_W2 = "Women age 15-49 with a live birth in the last 2 years"
_F = dict(sex="female", age_group="15-49")
_MARRIED = "Currently married women age 15-49"
_NMR = "Births in the 5-year period preceding the survey"
_DIA = "Children under age 5 with diarrhoea in the last 2 weeks"
_PNEU = "Children under age 5 with suspected pneumonia in the last 2 weeks"
_EBF = "Living children age 0-5 months living with their mother"
_U5 = "Children under age 5"
_V12 = dict(population="Children age 12-23 months", age_group="12-23 months")

SPECS = [
    # NN, PNN, IMR, CMR, U5MR (5 years), province + residence only
    TableSpec("CM.2", "", 5, [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")], population=_NMR),
    # 0-5 m: exclusive [1], predominant [2], N | 12-15 m: %, N | 20-23 m: %, N
    TableSpec("NU.3", "", 7, [Col(0, "exclusive_breastfeeding", 2)], population=_EBF, age_group="0-5 months"),
    # BCG, Polio 0-3, DPT 1-3, measles, yellow fever, none, all (basic), card, N
    TableSpec("CH.2", "", 14,
              [Col(7, "vaccination_dtp3", 13), Col(8, "vaccination_mcv1", 13),
               Col(11, "fully_vaccinated_basic", 13)], **_V12),
    # % with diarrhoea, N children | ORS packet, RHF, ORS or RHF, N with diarrhoea
    TableSpec("CH.4", "", 6, [Col(2, "diarrhoea_ors", 5)], population=_DIA, age_group="0-59 months"),
    # % suspected pneumonia, N | provider (8) | appropriate provider [1], antibiotics [2], N
    TableSpec("CH.7", "", 13, [Col(10, "ari_care_sought", 12)], population=_PNEU, age_group="0-59 months"),
    # any net, LLIN, ITN [1], N households
    TableSpec("CH.11", "", 4, [Col(2, "itn_household_ownership", 3)], population="Households"),
    # any net [1], ITN [2], N | in hh with ITN: ITN, N
    TableSpec("CH.12", "", 5, [Col(1, "itn_use_children", 2)], population=_U5, age_group="0-59 months"),
    # none, IUD, injectables, pill, male condom, LAM, periodic abstinence, other, modern,
    # traditional, any [1], N
    TableSpec("RH.4", "", 12,
              [Col(10, "contraceptive_prevalence_any", 11), Col(8, "contraceptive_prevalence_modern", 11)],
              population=_MARRIED, **_F),
    # doctor, nurse, midwife, TBA, other, no ANC, Total, skilled [1], N
    TableSpec("RH.6", "", 9, [Col(7, "anc_skilled_provider", 8)], population=_W2, **_F),
    # none, 1, 2, 3, 4+ [1], NS, Total, N
    TableSpec("RH.7", "", 8, [Col(4, "anc_4plus_visits", 7)], population=_W2, **_F),
    # doctor, nurse, midwife, TBA, family, other/NS, none, Total, skilled [1], C-section [2], N
    TableSpec("RH.9", "", 11, [Col(8, "skilled_birth_attendance", 10)], population=_W2, **_F),
    # public, private, home, other, NS, Total, facility [1], N
    TableSpec("RH.10", "", 8, [Col(6, "facility_delivery", 7)], population=_W2, **_F),
]

CONT: set = set()
# Line repairs (each must be used). CM.2: the running text printed after the
# table names "características", which the shared reader would take for the
# table's header line - that text line is blanked. CH.2: the page number "45"
# is extracted at the end of the last row. CH.12: the first row's figures are
# printed on the second line of its two-line group heading, its label below.
FIXES: dict = {
    "CM.2": {"O quadro CM.3, apresenta as taxas de mortalidade infantil segundo várias outras características das crianças.": ""},
    "CH.12": {"Nível de instrução da": "Nível de instrução da mãe/responsável pela criança",
              "mãe/responsável pela criança 59.4 33.2 7967 56.7 4664": "Nenhum 59.4 33.2 7967 56.7 4664",
              "Nenhum": ""},
    "CH.2": {"Mais rico 98.9 92.5 97.3 95.2 90.7 95.8 96.2 90.0 77.6 64.5 0.0 73.1 81.5 327 45":
             "Mais rico 98.9 92.5 97.3 95.2 90.7 95.8 96.2 90.0 77.6 64.5 0.0 73.1 81.5 327"},
}


def _prepare_pages(raw):
    return prepare(raw, HEADINGS, REGIONS, typo=TYPO, full=FULL, label_below=LABEL_BELOW)


def _read(spec_list, pages):
    recs = []
    for spec in spec_list:
        got = parse_table(pages, spec, HEADINGS, WRAPPED, FIXES.get(spec.table), END_PATTERNS)
        if spec.table in CONT:
            got = [r for r in got if r["breakdown"] != "total"]
        recs.extend(got)
    return recs


def parse(local_path: str):
    pages = _prepare_pages(read_mics_pages(local_path, lang="pt"))
    recs = _read(SPECS, pages)
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD, survey_type="mics")


PARSERS = {"guinea_bissau_mics_2010": parse}
SOURCE_FILE = ("Guinea_Bissau", "guinea_bissau_mics_2010_final_report.pdf")
CHECKS = {
    ("neonatal_mortality_rate", _NMR): 44.56,
    ("exclusive_breastfeeding", _EBF): 38.3,
    ("vaccination_dtp3", "Children age 12-23 months"): 81.0,
    ("vaccination_mcv1", "Children age 12-23 months"): 69.2,
    ("fully_vaccinated_basic", "Children age 12-23 months"): 61.2,
    ("diarrhoea_ors", _DIA): 18.7,
    ("ari_care_sought", _PNEU): 52.1,
    ("itn_household_ownership", "Households"): 53.3,
    ("itn_use_children", _U5): 35.5,
    ("contraceptive_prevalence_any", _MARRIED): 14.2,
    ("contraceptive_prevalence_modern", _MARRIED): 10.3,
    ("anc_skilled_provider", _W2): 92.6,
    ("anc_4plus_visits", _W2): 67.6,
    ("skilled_birth_attendance", _W2): 43.0,
    ("facility_delivery", _W2): 41.4,
}
