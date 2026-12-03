"""Burundi MICS 2005 final report (ISTEEBU) -> tidy health rows.

Official name: "Enquête Nationale d'Évaluation des Conditions de vie de
l'Enfant et de la Femme au Burundi - 2005 (ENECEF-Burundi 2005), Rapport
définitif" (MICS3). Agence d'exécution: Institut de Statistiques et d'Études
Économiques du Burundi (ISTEEBU, now INSBU), Vice-Ministère chargé de la
Planification; UNICEF support. Source: UNICEF's MICS copy via its Wayback
`id_` capture - the UNICEF MICS FALLBACK (no ISTEEBU-hosted copy found); see
sources/burundi_mics_2005.yaml. Fieldwork 2005 -> period 2005.

The tables print the group heading BESIDE the first row of its group, often
broken over lines ("Niveau de Sans ..." / "l'éducation de" / "Primaire ..."),
so the rows are rebuilt with parsers/_mics_rows.py: the printed rows are paired
in order with the labels declared in ROWS and every extracted label word is
checked. Values printed ",3" / ".3" are 0.3.

Geography: the 5 regions (Nord, Sud, Est, Ouest, Centre) -> breakdown
`region`, as in the Burundi DHS rounds, which print the same grouping.

Topic notes: DTP3 = "DTC3", measles = "Rougeole", "Tous" (all vaccinations
of the table) -> fully_vaccinated_basic (CH.2). ARI care sought = children
with suspected pneumonia taken to an appropriate provider (CH.6, MICS
indicator 23). ITN: households with at least one ITN (CH.10), children 0-59
months who slept under an ITN (CH.11, all children). CPR (RH.1): the title
says "15-59 ans" but the rows and the summary table are women 15-49.

PRINTED TOTAL NOT EMITTED: RH.3's Total row prints "100.0" for "Tout
personnel qualifié" (and "13" for 1.3 in the auxiliary-midwife column) where
its own cells (5.3 + 87.2) and the report's summary table give 92.4; that row
is read but not emitted, the breakdown rows are.

NOT IN THIS ROUND: anthropometry and exclusive breastfeeding (not tabulated
in this report), ORS (CH.4 prints packet and pre-packaged liquid separately),
zinc, ANC 4+, facility delivery as a separate table (RH.5 column used),
neonatal mortality (indirect), PNC, insurance, anaemia, HIV, MMR (RH.6 is a
sisterhood estimate - not emitted).
"""
from __future__ import annotations

from ._mics_rows import rebuild, table_lines
from .mics_report import Col, TableSpec, parse_table, read_mics_pages, to_frame

SURVEY = "Burundi MICS 2005"
REFERENCE_PERIOD = "2005"
PERIOD = "2005"

_SEX = ("Sexe", ["Masculin", "Féminin"])
_REG = ("Région", ["Nord", "Sud", "Est", "Ouest", "Centre"])
_RES = ("Milieu", ["Urbain", "Rural"])
_WQ_CH = ("Indice de bien-être", ["Très pauvre", "Pauvres", "Moyen", "Riches", "Plus riches"])
_WQ_RH = ("Indice de bien-être", ["Très pauvre", "Pauvre", "Moyen", "Riche", "Plus riche"])
_AGE_W = ("Age", ["15-19", "20-24", "25-29", "30-34", "35-39", "40-44", "45-49"])
_AGE_C = ("Age", ["0-11 mois", "12-23 mois", "24-35 mois", "36-47 mois", "48-59 mois"])
_EDU_M = "Niveau d'éducation de la mère"
_EDU_W = "Niveau d'éducation de la femme"

ROWS = {
    "CH.2": [_SEX, _REG, _RES,
             (_EDU_M, ["Sans", "Primaire", "Secondaire", "Programme Informel"]), _WQ_CH],
    "CH.6": [_SEX, _REG, _RES, _AGE_C,
             (_EDU_M, ["Sans", "Primaire", "Secondaire+", "Informel"]), _WQ_CH],
    "CH.10": [_REG, _RES,
              ("Niveau d'éducation du chef de ménage",
               ["Sans", "Primaire", "Secondaire", "Programme Informel", "Manquant/Ne sait pas"]),
              _WQ_CH],
    "CH.11": [_SEX, _REG, _RES, _AGE_C, _WQ_CH],
    "RH.1": [_REG, _RES, _AGE_W,
             ("Nombre d'enfants vivants", ["0", "1", "2", "3", "4+"]),
             (_EDU_W, ["Sans", "Primaire", "Secondaire+", "Informel"]), _WQ_RH],
    "RH.3": [_REG, _RES, _AGE_W,
             (_EDU_W, ["Sans", "Primaire", "Secondaire +", "Informel"]), _WQ_RH],
    "RH.5": [_REG, _RES, _AGE_W,
             ("Education", ["Sans", "Primaire", "Secondaire +", "Programme informel"]), _WQ_RH],
}

HEADINGS = {
    "sexe": "sex",
    "région": "region",
    "milieu": "residence",
    "age": "age",
    "niveau d'éducation de la mère": "education",
    "niveau d'éducation de la femme": "education",
    "education": "education",
    "niveau d'éducation du chef de ménage": "household_head_education",
    "indice de bien-être": "wealth_quintile",
    "nombre d'enfants vivants": "living_children",
}

FRAG = set("""
Sexe Région Milieu Age Niveau Niveau de l'éducation d'éducation l'éducation de la mère femme
Indice du bien-être bien- être Nombre d'enfants vivants Education chef ménage
""".split())

_W2 = "Women age 15-49 with a live birth in the last 2 years"
_F = dict(sex="female", age_group="15-49")
_MARRIED = "Currently married women age 15-49"
_PNEU = "Children under age 5 with suspected pneumonia in the last 2 weeks"
_V = "Children age 12-23 months"
_U5 = "Children under age 5"

SPECS = [
    # BCG, DTC1-3, Polio 0-3, Rougeole, Tous, Aucun, % avec carnet, N
    TableSpec("CH.2", "Vaccinations selon les caractéristiques contextuelles", 13,
              [Col(3, "vaccination_dtp3", 12), Col(8, "vaccination_mcv1", 12),
               Col(9, "fully_vaccinated_basic", 12)], population=_V, age_group="12-23 months"),
    # % suspected pneumonia, N | 15 sources | any appropriate provider*, N suspected
    TableSpec("CH.6", "Recherche de soins pour des cas de pneumonie", 19,
              [Col(17, "ari_care_sought", 18)], population=_PNEU, age_group="0-59 months"),
    # % any net, % ITN*, N households
    TableSpec("CH.10", "Disponibilité de moustiquaires imprégnées", 3,
              [Col(1, "itn_household_ownership", 2)], population="Households"),
    # net*, ITN**, untreated, unknown whether treated, DK, no net, N children
    TableSpec("CH.11", "Enfants dormant dans un lit avec moustiquaire", 7,
              [Col(1, "itn_use_children", 6)], population=_U5, age_group="0-59 months"),
    # none, F.ster, pill, IUD, inj, implants, condom, diaphragm, LAM, periodic abst.,
    # withdrawal, other, Total, any modern, any traditional, any*, N
    TableSpec("RH.1", "Utilisation de la contraception", 17,
              [Col(15, "contraceptive_prevalence_any", 16),
               Col(13, "contraceptive_prevalence_modern", 16)], population=_MARRIED, **_F),
    # doctor, nurse/midwife, aux. midwife, TBA, CHW, relative, other, no ANC, Total,
    # any skilled*, N
    TableSpec("RH.3", "Les prestataires de soins prénatals", 11,
              [Col(9, "anc_skilled_provider", 10)], population=_W2, **_F),
    # doctor, nurse/midwife, aux. midwife, TBA, CHW, relative, other/missing, none,
    # Total, any skilled*, in a health centre**, N
    TableSpec("RH.5", "Assistance pendant l", 12,
              [Col(9, "skilled_birth_attendance", 11), Col(10, "facility_delivery", 11)],
              population=_W2, **_F),
]

DROP_TOTAL = {"RH.3"}


def parse(local_path: str):
    raw = read_mics_pages(local_path, lang="fr")
    recs: list[dict] = []
    for spec in SPECS:
        lines = table_lines(raw, spec.table)
        page = rebuild(lines, spec.table, spec.title, spec.ncols, ROWS[spec.table], FRAG,
                       drop_total=spec.table in DROP_TOTAL)
        recs.extend(parse_table([page], spec, HEADINGS))
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD, survey_type="mics")


PARSERS = {"burundi_mics_2005": parse}
SOURCE_FILE = ("Burundi", "burundi_mics_2005_final_report.pdf")
CHECKS = {
    ("vaccination_dtp3", _V): 62.7,
    ("vaccination_mcv1", _V): 77.9,
    ("fully_vaccinated_basic", _V): 45.8,
    ("ari_care_sought", _PNEU): 37.8,
    ("itn_household_ownership", "Households"): 7.7,
    ("itn_use_children", _U5): 8.3,
    ("contraceptive_prevalence_any", _MARRIED): 9.1,
    ("contraceptive_prevalence_modern", _MARRIED): 7.5,
    ("skilled_birth_attendance", _W2): 33.6,
    ("facility_delivery", _W2): 28.5,
}
