"""Mauritania MICS 2011 final report (ONS) -> tidy health rows.

Official name: "Suivi de la situation des femmes et des enfants - Enquête par
grappes à indicateurs multiples 2011, Rapport final, avril 2014" (MICS4-2011
Mauritanie). "Réalisée par l'Office National de la Statistique (ONS)" with
UNICEF technical and financial support. Source: UNICEF's MICS copy via its
Wayback `id_` capture - the UNICEF MICS FALLBACK (no ONS/ANSADE-hosted copy
of the 2011 report found; the MICS5 2015 round is read from ONS's own file);
see sources/mauritania_mics_2011.yaml. Fieldwork 2011 -> period 2011.

Layout: upper-case group headings on their own lines, TOTAL printed LAST,
some labels wrapped ("Coranique/" / "Mahadra", "Dakhlet" / "Nouadhibou"),
and the vertical chapter sidebar ("NUTRITION", "SANTE DE LA REPRODUCTION",
"SANTE DES ENFANTS", page-tab digits) extracting as stray tokens, some glued
to the end of a row ("Nouakchott ... 2679 ENFANTS"). The sidebar tokens are
stripped from line ends, then the rows are rebuilt with parsers/_mics_rows.py
(printed rows paired in order with ROWS, every label word checked). Values
printed ",6" are 0.6. A table continuing on the next page ("(suite)") is read
across both pages.

Geography: the 13 wilayas -> breakdown `region`; the malaria "zone de
transmission" -> `malaria_zone`; language of household head -> `language`.

Topic notes: DTP3 = Penta 3 (the only DTP-containing antigen in the
schedule), measles, "Toutes" -> fully_vaccinated_basic (CH.2). ARI care
sought = children with suspected pneumonia taken to an appropriate provider
(CH.7, MICS indicator 3.9; CH.7 prints no wilaya rows). ITN: households with
at least one ITN (CH.11, MICS 3.12), children who slept under an ITN among
those who spent the previous night in the household (CH.12, MICS 3.15).

NOT IN THIS ROUND: NMR (indirect), demand satisfied by modern methods (RH.5
prints any method), ANC 8+, ORS (CH.4 prints packet and pre-packaged
separately), zinc, ORS+zinc, PNC within 2 days (RH.11 timing differs),
insurance, low birth weight (estimate), anaemia, HIV, MMR (RH.13 sisterhood).
"""
from __future__ import annotations

import re

from ._mics_rows import rebuild, table_lines
from .mics_report import Col, TableSpec, parse_table, read_mics_pages, to_frame

SURVEY = "Mauritania MICS 2011"
REFERENCE_PERIOD = "2011"
PERIOD = "2011"

_W = ["Hodh El Charghi", "Hodh El Gharbi", "Assaba", "Gorgol", "Brakna", "Trarza", "Adrar"]
_W2_ = ["Tagant", "Guidimakha", "Tiris-Zemmour", "Nouakchott"]


def _wil(nouadhibou: str) -> tuple:
    return ("WILAYA", _W + [nouadhibou] + _W2_)


_SEX = ("SEXE", ["Masculin", "Féminin"])
_RES = ("MILIEU", ["Urbain", "Rural"])
_AGE_M = ("AGE (en mois)", ["0-5", "6-11", "12-23", "24-35", "36-47", "48-59"])
_AGE_M11 = ("AGE (en mois)", ["0-11", "12-23", "24-35", "36-47", "48-59"])
_EDU5 = ["Aucun", "Coranique/Mahadra", "Primaire", "Secondaire & +", "Manquant/NSP"]
_EDU4 = _EDU5[:4]
_EDU_M = ("NIVEAU D'INSTRUCTION DE LA MERE", _EDU5)
_EDU_W4 = ("NIVEAU D'INSTRUCTION DE LA FEMME", _EDU4)
_WQ = ("QUINTILE DU BIEN-ETRE ECONOMIQUE", ["Le plus pauvre", "Second", "Moyen", "Quatrième",
                                             "Le plus riche"])
_LANG = ("LANGUE DU CHEF DE MENAGE", ["Arabe", "Poular", "Soninke", "Wolof", "Autre langue", "Manquant"])
_ZONE = ("ZONE DE TRANSMISSION", ["Zone de forte transmission", "Zone de faible transmission"])
_MAGE = ("AGE DE LA MERE A LA NAISSANCE", ["Moins de 20 ans", "20-34 ans", "35-49 ans", "Manquant"])

ROWS = {
    "NU.1": [_SEX, _RES, _wil("Dakhlet Nouadhibou"), _AGE_M, _EDU_M, _WQ,
             ("LANGUE DU CHEF DE MENAGE", ["Arabe", "Poular", "Soninké", "Wolof", "Autre langue",
                                           "Manquant"])],
    "NU.3": [_SEX, _wil("Dakhlet Nouadhibou"), _RES, _EDU_M, _WQ, _LANG],
    "CH.2": [_SEX, _wil("D. Nouadhibou"), _RES, _EDU_M, _WQ],
    "CH.7": [_SEX, _RES, _AGE_M11, _EDU_M, _WQ, _LANG],
    "CH.11": [_wil("Dakhlet Nouadhibou"), _ZONE, _RES, ("NIVEAU D'INSTRUCTION DU CHEF DE MENAGE", _EDU5),
              _WQ, _LANG],
    "CH.12": [_SEX, _wil("Dakhlet Nouadhibou"), _ZONE, _RES, _AGE_M11, _EDU_M, _WQ, _LANG],
    "RH.4": [_wil("D. Nouadhibou"), _RES,
             ("AGE (en année)", ["15-19", "20-24", "25-29", "30-34", "35-39", "40-44", "45-49"]),
             ("NOMBRE D'ENFANTS VIVANTS", ["0", "1", "2", "3", "4 +"]),
             ("NIVEAU D'INSTRUCTION DE LA FEMME", _EDU5), _WQ],
    "RH.6": [_wil("Dakhlet Nouadhibou"), _RES, _MAGE, _EDU_W4, _WQ],
    "RH.7": [_wil("Dakhlet Nouadhibou"), _RES, _MAGE, _EDU_W4, _WQ, _LANG],
    "RH.9": [_wil("Dakhlet Nouadhibou"), _RES, _MAGE,
             ("LIEU D'ACCOUCHEMENT", ["Secteur publlic de santé", "Secteur médical privé", "A domicile",
                                      "Autre", "Manquant/NSP"]), _EDU_W4, _WQ],
    "RH.10": [_wil("D.Nouadhibou"), _RES, _MAGE,
              ("NOMBRE DE VISITES POUR SOINS PRENATALS", ["Aucune", "1-3 visites", "4+ visites", "Manquant"]),
              ("NIVEAU D'INSTRUCTION DE LA FEMME", ["Aucun", "Coran./Mahadra", "Primaire", "Secondaire & +"]),
              _WQ],
}

HEADINGS = {
    "sexe": "sex",
    "milieu": "residence",
    "wilaya": "region",
    "age (en mois)": "age",
    "age (en année)": "age",
    "niveau d'instruction de la mere": "education",
    "niveau d'instruction de la femme": "education",
    "niveau d'instruction du chef de menage": "household_head_education",
    "quintile du bien-etre economique": "wealth_quintile",
    "langue du chef de menage": "language",
    "zone de transmission": "malaria_zone",
    "age de la mere a la naissance": "mother_age",
    "nombre d'enfants vivants": "living_children",
    "lieu d'accouchement": "place_of_delivery",
    "nombre de visites pour soins prenatals": "anc_visits",
}

FRAG: set = set()
# the vertical chapter sidebar, extracted as tokens at line ends
SIDEBAR = {"NUTRITION", "SANTE", "DE", "LA", "REPRODUCTION", "ENFANTS", "DES"}

_U5 = "Children under age 5"
_EBF = "Living children age 0-5 months"
_V = "Children age 12-23 months"
_PNEU = "Children under age 5 with suspected pneumonia in the last 2 weeks"
_ITNC = "Children under age 5 who stayed in the household the night before the survey"
_MARRIED = "Currently married women age 15-49"
_W2 = "Women age 15-49 with a live birth in the last 2 years"
_F = dict(sex="female", age_group="15-49")

SPECS = [
    # WAZ <-2, <-3, mean, N | HAZ <-2, <-3, mean, N | WHZ <-2, <-3, >+2, mean, N
    TableSpec("NU.1", "Etat nutritionnel des enfants", 13,
              [Col(0, "underweight", 3), Col(4, "stunting", 7), Col(8, "wasting", 12),
               Col(10, "overweight", 12)], population=_U5, age_group="0-59 months"),
    # 0-5 m: % exclusive, % predominant, N | 12-15 m: %, N | 20-23 m: %, N
    TableSpec("NU.3", "Allaitement au sein", 7, [Col(0, "exclusive_breastfeeding", 2)],
              population=_EBF, age_group="0-5 months"),
    # BCG, Polio 0-3, HepB 0, Penta 1-3, Rougeole, Aucune, Toutes, % carte vue, N
    TableSpec("CH.2", "Vaccinations selon des caractéristiques de base", 14,
              [Col(8, "vaccination_dtp3", 13), Col(9, "vaccination_mcv1", 13),
               Col(11, "fully_vaccinated_basic", 13)], population=_V, age_group="12-23 months"),
    # % suspected pneumonia, N | 14 sources | any appropriate provider [1], % antibiotics [2], N
    TableSpec("CH.7", "Recours au traitement", 19, [Col(16, "ari_care_sought", 18)],
              population=_PNEU, age_group="0-59 months"),
    # % any net, % LLIN, % ITN [1], N households
    TableSpec("CH.11", "Disponibilité de moustiquaires imprégnées", 4,
              [Col(2, "itn_household_ownership", 3)], population="Households"),
    # % spent last night, N | any net [1], ITN [2], N | in hh with ITN: % ITN, N
    TableSpec("CH.12", "Enfants ayant dormi sous moustiquaire", 7,
              [Col(3, "itn_use_children", 4)], population=_ITNC, age_group="0-59 months"),
    # none, F.ster, M.ster, IUD, inj, implants, pill, M.condom, F.condom, diaphragm, LAM,
    # periodic, withdrawal, other, any modern, any trad., any [1], N
    TableSpec("RH.4", "Utilisation de la contraception", 18,
              [Col(16, "contraceptive_prevalence_any", 17),
               Col(14, "contraceptive_prevalence_modern", 17)], population=_MARRIED, **_F),
    # doctor, nurse/midwife, aux. midwife, TBA, CHW, other, none, Total, any skilled [1], N
    TableSpec("RH.6", "Couverture des soins prénatals", 11,
              [Col(9, "anc_skilled_provider", 10)], population=_W2, **_F),
    # none, 1, 2, 3, 4+ [1], missing, Total, N
    TableSpec("RH.7", "Nombre de visites prénatales", 8,
              [Col(4, "anc_4plus_visits", 7)], population=_W2, **_F),
    # doctor, nurse/midwife, aux. midwife, qualified TBA?, TBA, CHW, relative, other, none,
    # Total, skilled [1], C-section [2], N
    TableSpec("RH.9", "Assistance au cours de l", 13,
              [Col(10, "skilled_birth_attendance", 12)], population=_W2, **_F),
    # public, private, home, other, missing, Total, health facility [1], N
    TableSpec("RH.10", "Lieu d", 8, [Col(6, "facility_delivery", 7)], population=_W2, **_F),
]


def _strip_sidebar(line: str) -> str:
    toks = line.split()
    while len(toks) > 1 and toks[-1] in SIDEBAR:
        toks.pop()
    return " ".join(toks)


def parse(local_path: str):
    raw = read_mics_pages(local_path, lang="fr")
    recs: list[dict] = []
    for spec in SPECS:
        rx = rf"^Tableau\s+{re.escape(spec.table)}\s*:\s*\S"
        lines = [_strip_sidebar(l) for l in table_lines(raw, spec.table, rx)]
        page = rebuild(lines, spec.table, spec.title, spec.ncols, ROWS[spec.table], FRAG, total="TOTAL")
        # the shared reader recognises the national row as "Total", and takes an
        # all-capitals line for a DHS section, so the headings go sentence case
        page = ["Total" + l[len("TOTAL"):] if l.startswith("TOTAL ") else
                l.capitalize() if l.lower() in HEADINGS else l for l in page]
        recs.extend(parse_table([page], spec, HEADINGS))
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD, survey_type="mics")


PARSERS = {"mauritania_mics_2011": parse}
SOURCE_FILE = ("Mauritania", "mauritania_mics_2011_final_report.pdf")
CHECKS = {
    ("underweight", _U5): 24.4,
    ("stunting", _U5): 29.7,
    ("wasting", _U5): 13.9,
    ("overweight", _U5): 3.2,
    ("exclusive_breastfeeding", _EBF): 26.9,
    ("vaccination_dtp3", _V): 60.2,
    ("vaccination_mcv1", _V): 71.3,
    ("fully_vaccinated_basic", _V): 38.4,
    ("ari_care_sought", _PNEU): 43.0,
    ("itn_household_ownership", "Households"): 45.7,
    ("itn_use_children", _ITNC): 18.7,
    ("contraceptive_prevalence_any", _MARRIED): 11.4,
    ("contraceptive_prevalence_modern", _MARRIED): 10.0,
    ("anc_skilled_provider", _W2): 84.2,
    ("anc_4plus_visits", _W2): 48.4,
    ("skilled_birth_attendance", _W2): 65.1,
    ("facility_delivery", _W2): 64.5,
}
