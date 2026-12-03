"""Côte d'Ivoire MICS 2006 final report (INS) -> tidy health rows.

Official name: "Enquête à Indicateurs Multiples de la Côte d'Ivoire (MICS
2006), Rapport final" (MICS3). "Réalisée par l'Institut National de la
Statistique (INS)", technical and financial assistance from UNICEF (EU, WFP,
UNDP...). Source: UNICEF's MICS copy via its Wayback `id_` capture - the
UNICEF MICS FALLBACK (ins.ci / anstat.ci carry no reachable copy; anstat.ci
is behind a Cloudflare challenge); see sources/cote_divoire_mics_2006.yaml.
Fieldwork 2006 -> period 2006.

Layout: group headings on their own lines, the national row "Ensemble"
LAST; a few labels wrapped ("Sud (sans" / numbers / "Abidjan)"). Rows are
rebuilt with parsers/_mics_rows.rebuild_vocab (each printed label must be
declared in the vocabulary of its group; groups contiguous).

Geography: the 11 regions of the survey (Centre, ..., Ville d'Abidjan) ->
breakdown `region`.

Topic notes: CH.2 (children 12-23 months, vaccinated at any age) prints no
"Number of children" column, so base_n is empty; DTP3 = "DTCHépB3", measles
= "Rougeole", "Tous" -> fully_vaccinated_basic. CH.6 (ARI care sought,
MICS indicator 23) prints the number of all children 0-59 months but not the
number with ARI - base_n empty; CH.11 (children under an ITN) prints no
"Number of children" column either. CPR (RH.1), ANC skilled (RH.4), SBA and
delivery in a health facility (RH.5).

NOT IN THIS ROUND: ORS (CH.4 packet and pre-packaged separate), zinc, ANC 4+,
NMR (indirect), demand satisfied, PNC, insurance, LBW, anaemia, HIV, MMR.
"""
from __future__ import annotations

from ._mics_rows import rebuild_vocab, table_parts
from .mics_report import Col, TableSpec, parse_table, read_mics_pages, to_frame

SURVEY = "Côte d'Ivoire MICS 2006"
REFERENCE_PERIOD = "2006"
PERIOD = "2006"

_REG = ["Centre", "Centre Nord", "Nord Est", "Centre Est", "Sud (sans Abidjan)", "Sud Ouest",
        "Centre Ouest", "Ouest", "Nord Ouest", "Nord", "Ville d'Abidjan"]
_EDU = ["Aucun", "Aucune", "Primaire", "Secondaire ou plus", "Secondaire ou +", "Secondaire +", "Secondaire et plus",
        "Manquant/NSP"]
_WQ = ["Plus pauvre", "Deuxième", "Moyen", "Quatrième", "Plus riche"]
_AGE_C = ["< 6 mois", "6-11 mois", "0-11 mois", "12-23 mois", "24-35 mois", "36-47 mois", "48-59 mois"]
_AGE_W = ["15-19", "20-24", "25-29", "30-34", "35-39", "40-44", "45-49"]
_EDU_H = "Niveau d'instruction de la mère"


def _vocab(sex: bool = True, age: list | None = None, edu: str = _EDU_H) -> dict:
    v = {"Sexe": ["Masculin", "Féminin"]} if sex else {}
    v.update({"Région": _REG, "Milieu de résidence": ["Urbain", "Rural"]})
    if age:
        v["Age"] = age
    v[edu] = _EDU
    v["Quintiles de bien-être économique du ménage"] = _WQ
    return v


VOCAB = {
    "NU.1": _vocab(age=_AGE_C),
    "NU.3": _vocab(),
    "CH.2": _vocab(),
    "CH.6": _vocab(age=_AGE_C),
    "CH.10": _vocab(sex=False, edu="Niveau d'instruction du chef de ménage"),
    "CH.11": _vocab(age=_AGE_C),
    "RH.1": _vocab(sex=False, age=_AGE_W),
    "RH.4": _vocab(sex=False, age=_AGE_W),
    "RH.5": _vocab(sex=False, age=_AGE_W),
}

HEADINGS = {
    "sexe": "sex", "région": "region", "milieu de résidence": "residence", "age": "age",
    "niveau d'instruction de la mère": "education",
    "niveau d'instruction du chef de ménage": "household_head_education",
    "quintiles de bien-être économique du ménage": "wealth_quintile",
}

FRAG = set("Sexe Région Milieu de résidence Age Niveau d'instruction la mère Quintiles".split())

_U5 = "Children under age 5"
_EBF = "Living children age 0-5 months"
_V = "Children age 12-23 months"
_PNEU = "Children under age 5 with suspected pneumonia in the last 2 weeks"
_MARRIED = "Currently married women age 15-49"
_W2 = "Women age 15-49 with a live birth in the last 2 years"
_F = dict(sex="female", age_group="15-49")

SPECS = [
    # WAZ <-2, <-3 | HAZ <-2, <-3 | WHZ <-2, <-3, >+2 | N
    TableSpec("NU.1", "Pourcentage d", 8,
              [Col(0, "underweight", 7), Col(2, "stunting", 7), Col(4, "wasting", 7),
               Col(6, "overweight", 7)], population=_U5, age_group="0-59 months"),
    # 0-3 m: excl., N | 0-5 m: excl., N | 6-9 m, N | 12-15 m, N | 20-23 m, N
    TableSpec("NU.3", "Pourcentage d", 10, [Col(2, "exclusive_breastfeeding", 3)],
              population=_EBF, age_group="0-5 months"),
    # BCG, DTCHépB 1-3, Polio 1-3, Rougeole, Fièvre jaune, Tous, Aucun, % carnet (no N)
    TableSpec("CH.2", "Pourcentage d", 12,
              [Col(3, "vaccination_dtp3"), Col(7, "vaccination_mcv1"), Col(9, "fully_vaccinated_basic")],
              population=_V, age_group="12-23 months"),
    # % ARI, N children | 10 sources | any appropriate provider* (no N with ARI)
    TableSpec("CH.6", "Pourcentage d", 13, [Col(12, "ari_care_sought")],
              population=_PNEU, age_group="0-59 months"),
    # % any net, % ITN*, N households
    TableSpec("CH.10", "Pourcentage de ménages", 3, [Col(1, "itn_household_ownership", 2)],
              population="Households"),
    # net*, ITN, untreated, unknown whether treated, DK, no net (no N column)
    TableSpec("CH.11", "Pourcentage d", 6, [Col(1, "itn_use_children")],
              population=_U5, age_group="0-59 months"),
    # none, F.ster, pill, IUD, inj, condom, LAM, periodic, other, any modern, any trad., any*, N
    TableSpec("RH.1", "Pourcentage de femmes", 12,
              [Col(10, "contraceptive_prevalence_any", 11),
               Col(8, "contraceptive_prevalence_modern", 11)], population=_MARRIED, **_F),
    # doctor, nurse/midwife, TBA, relative/other, no ANC, Total, skilled*, N
    TableSpec("RH.4", "Pourcentage de femmes", 8, [Col(6, "anc_skilled_provider", 7)],
              population=_W2, **_F),
    # doctor, nurse/midwife, TBA, relative/other, none, Total, skilled*, facility, N
    TableSpec("RH.5", "Pourcentage de femmes", 9,
              [Col(6, "skilled_birth_attendance", 8), Col(7, "facility_delivery", 8)],
              population=_W2, **_F),
]


def parse(local_path: str):
    raw = read_mics_pages(local_path, lang="fr")
    recs: list[dict] = []
    for spec in SPECS:
        part = table_parts(raw, spec.table)[0]
        page = rebuild_vocab(part, spec.table, spec.title, spec.ncols, VOCAB[spec.table], FRAG,
                             total="Ensemble")
        recs.extend(parse_table([page], spec, HEADINGS))
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD, survey_type="mics")


PARSERS = {"cote_divoire_mics_2006": parse}
SOURCE_FILE = ("Cote_dIvoire", "cote_divoire_mics_2006_final_report.pdf")
CHECKS = {
    ("underweight", _U5): 20.2,
    ("stunting", _U5): 34.0,
    ("wasting", _U5): 6.9,
    ("overweight", _U5): 5.1,
    ("exclusive_breastfeeding", _EBF): 4.3,
    ("vaccination_dtp3", _V): 78.9,
    ("vaccination_mcv1", _V): 82.8,
    ("fully_vaccinated_basic", _V): 75.1,
    ("ari_care_sought", _PNEU): 35.1,
    ("itn_household_ownership", "Households"): 10.3,
    ("itn_use_children", _U5): 3.0,
    ("contraceptive_prevalence_any", _MARRIED): 12.9,
    ("contraceptive_prevalence_modern", _MARRIED): 8.0,
    ("anc_skilled_provider", _W2): 84.8,
    ("skilled_birth_attendance", _W2): 56.8,
    ("facility_delivery", _W2): 53.8,
}
