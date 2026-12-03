"""Chad MICS 2010 final report (INSEED) -> tidy health rows.

Official name: "Enquête par grappes à indicateurs multiples (MICS) Tchad 2010,
Rapport final, mai 2011" (MICS4). Carried out by the Institut National de la
Statistique, des Études Économiques et Démographiques (INSEED) - every table
is sourced "INSEED, MICS, Tchad, 2010" - with UNICEF technical and financial
support. Source: UNICEF's MICS copy via its Wayback `id_` capture - the
UNICEF MICS FALLBACK (no inseed.td copy of the 2010 report found); see
sources/chad_mics_2010.yaml. Fieldwork 2010 -> period 2010.

TWO-PAGE TABLES: most tables print some groups on the first page and the
rest on a "(suite)" page, and BOTH pages print the national Total row. The
module reads each page with parsers/_mics_rows.rebuild_vocab and keeps the
Total once: the reprint on the "(suite)" page must carry exactly the same
cells as the first page's Total (else it raises), so only an identical
repeated Total is de-duplicated. A group printed on both pages raises.

Layout: group headings on their own lines, Total last; rows are paired with
the labels declared in the vocabulary of their group. Region names are
printed with variant spellings across tables ("Ouaddaï"/"Ouaddai", "Wadi
Fira"/"Wad Fira", "N'Djamena"/"N'Ddjamena") - kept as printed.

RH.6 FIXES: the mother's-age labels "20-34" and "35-49" extract as "20" and
"35"; the fixes restore the labels printed in RH.5 / RH.8. No figure is
changed.

ROW NOT EMITTED: RH.8's "Inférieur à 20" row extracts with only 8 of its 11
cells ("Inférieur à 20 1 2.8 27.2 3.1 1.3 26.6 2.0 1340"), so its columns
cannot be told; it is not a data row for the reader and is not emitted.

Geography: the 22 regions -> breakdown `region`.

Topic notes: DTP3 = "DTC 3", measles, "Toutes" -> fully_vaccinated_basic
(CH.2). ARI care sought = children with suspected pneumonia taken to an
appropriate provider (CH.7). ITN households (CH.11), children under an ITN
among those who spent the previous night in the household (CH.12).

NOT IN THIS ROUND: anthropometry by region beyond what NU.1 prints; ORS
(CH.4 packet and pre-packaged separate), zinc, NMR (indirect), demand
satisfied, ANC 8+, PNC, insurance, LBW (estimate), anaemia, HIV, MMR.
"""
from __future__ import annotations

from ._mics_rows import rebuild_vocab, table_parts, total_cells
from .mics_report import Col, TableSpec, parse_table, read_mics_pages, to_frame

SURVEY = "Chad MICS 2010"
REFERENCE_PERIOD = "2010"
PERIOD = "2010"

_REG = ["Batha", "BET", "Chari Baguirmi", "Guéra", "Hadjer Lamis", "Kanem", "Lac", "Logone Occidental",
        "Logone Oriental", "Mandoul", "Mayo Kebbi Est", "Mayo Kebbi Ouest", "Moyen Chari", "Ouaddaï",
        "Ouaddai", "Salamat", "Tandjilé", "Wadi Fira", "Wad Fira", "N'Djamena", "N'Ddjamena",
        "Barh El Gazal", "Sila"]
_EDU = ["Aucune", "Aucun", "Primaire", "Secondaire et plus", "Manquant/NSP"]
_WQ = ["Le plus pauvre", "Plus pauvre", "Second", "Moyen", "Quatrième", "Le plus riche", "Plus riche"]
_REL = ["Animiste", "Catholique", "Protestant", "Musulmane", "Autre religion", "Pas de religion/Manquant",
        "Pas de religion/Manqu.", "Pas de religion/M.", "Pas de rel./Manq.", "Pas de religion/"]
_AGE_C6 = ["0-5 mois", "6-11 mois", "12-23 mois", "24-35 mois", "36-47 mois", "48-59 mois"]
_AGE_C11 = ["0-11 mois", "12-23 mois", "24-35 mois", "36-47 mois", "48-59 mois"]
_AGE_W = ["15-19", "20-24", "25-29", "30-34", "35-39", "40-44", "45-49"]
_MAGE = ["Inférieur à 20", "20-34", "35-49"]


def _vocab(sex: bool = True, age: list | None = None, edu: str = "Instruction de la mère",
           extra: dict | None = None) -> dict:
    v = {"Sexe": ["Masculin", "Féminin", "Feminin"]} if sex else {}
    v.update({"Région": _REG, "Milieu de résidence": ["Urbain", "Rural"]})
    if age:
        v["Groupe d'âges"] = age
    v.update(extra or {})
    v[edu] = _EDU
    v["Quintile du bien-être économique"] = _WQ
    v["Religion du chef de ménage"] = _REL
    return v


_MAGE_G = {"Age de la mère à la naissance": _MAGE}
VOCAB = {
    "NU.1": _vocab(age=_AGE_C6),
    "NU.3": _vocab(),
    "CH.2": _vocab(),
    "CH.7": _vocab(age=_AGE_C11),
    "CH.11": _vocab(sex=False, edu="Instruction du chef de ménage"),
    "CH.12": _vocab(age=_AGE_C11),
    "RH.3": _vocab(sex=False, age=_AGE_W, edu="Instruction de la femme",
                   extra={"Nombre d'enfants vivants": ["0", "1", "2", "3", "4+"]}),
    "RH.5": _vocab(sex=False, edu="Instruction de la femme", extra=_MAGE_G),
    "RH.6": _vocab(sex=False, edu="Instruction de la femme", extra=_MAGE_G),
    "RH.8": _vocab(sex=False, edu="Instruction de la femme", extra={**_MAGE_G, "Lieu d'accouchement": [
        "Secteur public de santé", "Secteur médical privé", "Domicile", "Autre", "Manquant/NSP"]}),
    "RH.9": _vocab(sex=False, edu="Instruction de la femme", extra={**_MAGE_G, "Nombre de visites prénatales": [
        "Aucune visite prénatale", "1-3 visites", "4+ visites", "Manquant/NSP"]}),
}

HEADINGS = {
    "sexe": "sex", "région": "region", "milieu de résidence": "residence", "groupe d'âges": "age",
    "instruction de la mère": "education", "instruction de la femme": "education",
    "instruction du chef de ménage": "household_head_education",
    "quintile du bien-être économique": "wealth_quintile", "religion du chef de ménage": "religion",
    "nombre d'enfants vivants": "living_children", "age de la mère à la naissance": "mother_age",
    "lieu d'accouchement": "place_of_delivery", "nombre de visites prénatales": "anc_visits",
}

FRAG = set("""Sexe Région Milieu de résidence Groupe d'âges d’âges Instruction Niveau d'instruction
d’instruction la mère femme du chef ménage Quintile bien-être économique Religion Nombre d'enfants
d’enfants vivants Age à naissance Lieu""".split())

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
    # 0-5 m: excl., predominant, N | 12-15 m: %, N | 20-23 m: %, N
    TableSpec("NU.3", "Allaitement au sein", 7, [Col(0, "exclusive_breastfeeding", 2)],
              population=_EBF, age_group="0-5 months"),
    # BCG, Polio 0-3, DTC 1-3, Rougeole, HepB 0-3, Fièvre jaune, Aucune, Toutes, carte, N
    TableSpec("CH.2", "Vaccinations selon des caractéristiques de base", 18,
              [Col(7, "vaccination_dtp3", 17), Col(8, "vaccination_mcv1", 17),
               Col(15, "fully_vaccinated_basic", 17)], population=_V, age_group="12-23 months"),
    # % suspected pneumonia, N | 15 sources | any appropriate provider, antibiotics, N
    TableSpec("CH.7", "Recours au traitement", 20, [Col(17, "ari_care_sought", 19)],
              population=_PNEU, age_group="0-59 months"),
    # any net, LLIN, ITN [1], N households
    TableSpec("CH.11", "Disponibilité de moustiquaires imprégnées", 4,
              [Col(2, "itn_household_ownership", 3)], population="Households"),
    # % stayed, N | any net [1], ITN [2], N | in hh with ITN: % ITN, N
    TableSpec("CH.12", "Enfants ayant dormi sous moustiquaire", 7,
              [Col(3, "itn_use_children", 4)], population=_ITNC, age_group="0-59 months"),
    # none, F.ster, inj, pill, condom, LAM, periodic, other, any modern, any trad., any [1], N
    TableSpec("RH.3", "Utilisation de la contraception", 12,
              [Col(10, "contraceptive_prevalence_any", 11),
               Col(8, "contraceptive_prevalence_modern", 11)], population=_MARRIED, **_F),
    # doctor, nurse/midwife, aux. midwife, TBA, CHW, other, no ANC, any skilled [1], N
    TableSpec("RH.5", "Couverture des soins prénatals", 9, [Col(7, "anc_skilled_provider", 8)],
              population=_W2, **_F),
    # none, 1, 2, 3, 4+ [1], missing, N
    TableSpec("RH.6", "Nombre de visites prénatales", 7, [Col(4, "anc_4plus_visits", 6)],
              population=_W2, **_F),
    # doctor, nurse/midwife, aux. midwife, TBA, CHW, relative, other, none, skilled [1],
    # C-section, N
    TableSpec("RH.8", "Assistance au cours de l", 11, [Col(8, "skilled_birth_attendance", 10)],
              population=_W2, **_F),
    # public, private, home, other, missing, health facility [1], N
    TableSpec("RH.9", "Lieu de l", 7, [Col(5, "facility_delivery", 6)], population=_W2, **_F),
]

FIXES = {
    "RH.6": {"20 44.5 3.6 10.7 16.5 23.3 1.5 4142": "20-34 44.5 3.6 10.7 16.5 23.3 1.5 4142",
             "35 47.2 4.8 11.1 14.8 21.4 0.9 744": "35-49 47.2 4.8 11.1 14.8 21.4 0.9 744"},
}


def parse(local_path: str):
    raw = read_mics_pages(local_path, lang="fr")
    recs: list[dict] = []
    for spec in SPECS:
        parts = [[l.strip() for l in p] for p in table_parts(raw, spec.table)]
        fx = dict(FIXES.get(spec.table, {}))
        first = rebuild_vocab(parts[0], spec.table, spec.title, spec.ncols, VOCAB[spec.table], FRAG,
                              fixes={k: v for k, v in fx.items() if k in parts[0]} or None)
        page = list(first)
        heads = {l for l in first if l in VOCAB[spec.table]}
        tot = total_cells(first, spec.ncols)
        for part in parts[1:]:
            more = rebuild_vocab(part, spec.table, spec.title, spec.ncols, VOCAB[spec.table], FRAG,
                                 repeat_total=tot,
                                 fixes={k: v for k, v in fx.items() if k in part} or None)
            body = more[2:]
            again = heads & {l for l in body if l in VOCAB[spec.table]}
            if again:
                raise ValueError(f"Table {spec.table}: group(s) {sorted(again)} printed on two pages")
            page = page[:-1] + body + page[-1:]     # Total stays last
        used = {k for k in fx if any(k in p for p in parts)}
        if used != set(fx):
            raise ValueError(f"Table {spec.table}: fix(es) never applied: {sorted(set(fx) - used)}")
        recs.extend(parse_table([page], spec, HEADINGS))
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD, survey_type="mics")


PARSERS = {"chad_mics_2010": parse}
SOURCE_FILE = ("Chad", "chad_mics_2010_final_report.pdf")
CHECKS = {
    ("underweight", _U5): 30.3,
    ("stunting", _U5): 38.7,
    ("wasting", _U5): 15.7,
    ("overweight", _U5): 2.8,
    ("exclusive_breastfeeding", _EBF): 3.4,
    ("vaccination_dtp3", _V): 19.7,
    ("vaccination_mcv1", _V): 36.0,
    ("fully_vaccinated_basic", _V): 7.5,
    ("ari_care_sought", _PNEU): 26.1,
    ("itn_household_ownership", "Households"): 42.0,
    ("itn_use_children", _ITNC): 9.8,
    ("contraceptive_prevalence_any", _MARRIED): 4.8,
    ("contraceptive_prevalence_modern", _MARRIED): 1.6,
    ("anc_skilled_provider", _W2): 53.2,
    ("anc_4plus_visits", _W2): 23.1,
    ("skilled_birth_attendance", _W2): 22.7,
    ("facility_delivery", _W2): 15.8,
}
