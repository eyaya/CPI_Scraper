"""Central African Republic MICS 2018-19 final report (ICASEES) -> tidy health rows.

Official name: "Enquête par grappes à indicateurs multiples (MICS6-RCA) 2018-2019,
Rapport final des résultats de l'enquête" (MICS6). Conducted by the Institut
Centrafricain des Statistiques et des Etudes Economiques et Sociales (ICASEES),
under the Ministère de l'Economie, du Plan et de la Coopération, as part of the
Global MICS Programme; technical support from UNICEF.
Source: no ICASEES-hosted copy exists (the Wayback CDX index of icasees.org holds
price bulletins, EHCVM and census reports, no MICS report); the report is read from
UNICEF's MICS copy via its Wayback `id_` capture - the UNICEF MICS FALLBACK; see
sources/central_african_republic_mics_2018.yaml. Fieldwork 2018-2019 -> period
2018, reference_period "2018/19", survey_type "mics". Report in French: read with
lang="fr"; labels kept as printed, populations in English.

Geography: the 7 "Régions" (statutory regions grouping the prefectures, the
report's only sub-national level) -> breakdown `region`.

Report quirks: every page carries a running chapter footer "<CHAPITRE> | Page n",
which ends a table (END_PATTERNS). French typography that clashes with the shared
reader is neutralised before the tables are located (_pages): an elided capital
("N'a aucune difficulté") would read as a footnote, count labels "0", "1" under
"Nombre d'enfants vivants" come back from the decimal-comma reader as "0.0",
"1.0", and suppressed cells print "(*)". Misprinted / overprinted rows are
repaired typographically in FIXES (no figure changed): a split cell (TM.3.3), a
quote mark for a bracket (TC.7.3), overprinted labels whose text layer is
interleaved (EQ.2.1W), wrapped rows of EQ.2.1M, and a height-for-age base
misprinted "-2" (TC.8.1, read as no base_n). EQ.2.3 prints its religion rows
without their heading: they get the heading every other table prints.
TC.1.2.1.1 (12-23 months) has DTP3 (Penta 3), MCV1 (measles) and full basic
vaccination; TC.1.2.2 (24-35 months) basic antigens and all antigens (national
schedule). CS.2 and CS.3 print the same national 5-year neonatal rate; kept
once (CS.2).

NOT IN THIS ROUND: anaemia, HIV prevalence, maternal mortality (no biomarker,
HIV-testing or sisterhood module).
"""
from __future__ import annotations

import re

from .mics_report import Col, TableSpec, parse_table, read_mics_pages, to_frame

SURVEY = "Central African Republic MICS 2018"
REFERENCE_PERIOD = "2018/19"
PERIOD = "2018"

HEADINGS = {
    "difficultés fonctionnelles (2-4 ans) [a]": "functional_difficulty",
    "difficultés fonctionnelles (5-17 ans)": "functional_difficulty",
    "difficultés fonctionnelles (2-4 ans)": "functional_difficulty",
    "difficultés fonctionnelles (2-17 ans)": "functional_difficulty",
    "difficultés fonctionnelles de l'enfant (2-4 ans)": "functional_difficulty",
    "difficultés fonctionnelles de la mère (18-49 ans)": "functional_difficulty",
    "statut matrimonial": "marital_status",
    "situation matrimoniale": "marital_status",
    "état matrimonial": "marital_status",
    "niveau d'instruction de l'homme": "education",
    "fréquentation scolaire": "school_attendance",
    "niveau d'instruction de l'enfant": "education",
    "l'âge de la mère à la naissance": "mother_age",
    "age (en mois)": "age",
    "âge (en mois)": "age",
    "age en mois": "age",
    "lieu de résidence": "residence",
    "intervalle avec la naissance précédente b": "birth_interval",
    "age de la mère à la naissance": "mother_age",
    "rang de naissance": "birth_order",
    "intervalle intergénésique précédent": "birth_interval",
    "intervalle avec la naissance antérieure": "birth_interval",
    "age à l'accouchement de la mère": "mother_age",
    "âge à l'accouchement de la mère": "mother_age",
    "age de la mère": "mother_age",
    "type d'établissement de santé": "place_of_delivery",
    "sexe des nouveau-nés": "sex",
    "sexe du nouveau-né": "sex",
    "sexe de l'enfant": "sex",
    "sexe du chef de ménage": "household_head_sex",
    "niveau d'instruction du chef de ménage": "household_head_education",
    "fréquentation scolaire": "school_attendance",
    "difficultés fonctionnelles de la mère (âge 18-49 ans)": "functional_difficulty",
    "difficultés fonctionnelles de la mère (18-49 ans)": "functional_difficulty",
    "difficultés fonctionnelles de la mère": "functional_difficulty",
    "difficultés fonctionnelles de l'enfant (âge 2-4 ans)": "functional_difficulty",
    "difficultés fonctionnelles de l'enfant": "functional_difficulty",
    "difficultés fonctionnelles (âge 18-49 ans)": "functional_difficulty",
    "difficultés fonctionnelles (âge 2-17 ans)": "functional_difficulty",
    "difficultés fonctionnelles (âge 5-17 ans)": "functional_difficulty",
    "difficultés fonctionnelles (âge 2-4 ans)": "functional_difficulty",
    "intervalle avec la naissance précédente": "birth_interval",
    "âge": "age",
    "groupe d'âge": "age",
    "ordre de naissance": "birth_order",
    "age de la mère à l'accouchement": "mother_age",
    "lieu d'accouchement": "place_of_delivery",
    "lieu de l'accouchement": "place_of_delivery",
    "type d'accouchement": "delivery_type",
    "sexe": "sex",
    "sexe de l'enfant": "sex",
    "âge en mois": "age",
    "age en mois": "age",
    "nombre de visites prénatales": "anc_visits",
    "age à la naissance": "mother_age",
    "niveau d'instruction de la femme": "education",
    "niveau d'instruction de la mère": "education",
    "niveau d'instruction": "education",
    "nombre d'enfants vivants": "living_children",
    "difficultés fonctionnelles (18-49 ans)": "functional_difficulty",
    "difficultés fonctionnelles": "functional_difficulty",
    "religion du chef de ménage": "religion",
    "groupe ethnique du chef de ménage": "ethnicity",
}
WRAPPED: set = set()
END_PATTERNS = [r".*\|\s*Page\s+\d+\s*$"]

_W2 = "Women age 15-49 with a live birth in the last 2 years"
_F = dict(sex="female", age_group="15-49")
_MARRIED = "Currently married women age 15-49"
_U5 = "Children under age 5"
_LBW = "Last live births in the last 2 years with a reported birth weight"
_NMR = "Births in the 5-year period preceding the survey"
_DIA = "Children under age 5 with diarrhoea in the last 2 weeks"
_ARI = "Children under age 5 with symptoms of ARI in the last 2 weeks"
_ITN = "Children under age 5 who stayed in the household the night before the survey"
_EBF = "Living children age 0-5 months"

SPECS = [
    # Pas de méthode, F.ster, M.ster, DIU, Inj, Implants, Pilule, Préservatif M/F, Diaphragme,
    # LAM, Rythme, Retrait, Autre, Toute moderne, Toute trad., Toute méthode [1], N
    TableSpec("TM.3.1", "Utilisation de la contraception (actuellement mariée", 18,
              [Col(16, "contraceptive_prevalence_any", 17),
               Col(14, "contraceptive_prevalence_modern", 17)],
              population=_MARRIED, **_F),
    # Besoins non satisfaits (espacement, limitation, total), satisfaits (x3), demande (x3),
    # N femmes, % demande satisfaite toute méthode, méthodes modernes [1], N avec besoin
    TableSpec("TM.3.3", "Besoins en matière de contraception (Actuellement mariées", 13,
              [Col(11, "fp_demand_satisfied_modern", 12)], population=_MARRIED, **_F),
    # Médecin, Infirmière/sage-femme, Assistante accoucheuse, Matrone/assistante de santé,
    # Accoucheuse traditionnelle, Agent de santé communautaire, Autre/manquant, Pas de soins,
    # Total, % personnel qualifié [1], N
    TableSpec("TM.4.1", "Couverture des soins prénatals", 12,
              [Col(10, "anc_skilled_provider", 11)], population=_W2, **_F),
    # Visites: aucune, 1-3, 4+ [1], 8+ [2], NSP/manquant | mois à la 1re visite: pas de visite,
    # <4, 4-5, 6-7, 8+, NSP/manquant, Total | N, mois médian, N avec visite
    TableSpec("TM.4.2", "Nombre de consultations prénatales", 15,
              [Col(2, "anc_4plus_visits", 12), Col(3, "anc_8plus_visits", 12)],
              population=_W2, **_F),
    # Public, Privé, Domicile, Autre, NSP/manquant, Total, % établissement de santé [1], N
    TableSpec("TM.6.1", "Lieu de l", 8, [Col(6, "facility_delivery", 7)], population=_W2, **_F),
    # Médecin, Inf./sage-femme, Assistante accoucheuse, Assistante de santé, Matrone,
    # Accoucheuse trad., ASC, Autre/manquant, Aucune, Total, % qualifié [1], césarienne
    # (avant / après le début du travail, total [2]), N
    TableSpec("TM.6.2", "Assistance à l", 15,
              [Col(10, "skilled_birth_attendance", 14)], population=_W2, **_F),
    # % pesés: carte, rappel, total [1], N | % < 2500 g: carte, rappel, total [B], N pesés
    TableSpec("TM.7.1", "Enfants pesés à la naissance", 8,
              [Col(6, "low_birth_weight", 7)], population=_LBW),
    # Examen avant la sortie [A], visite EPN: même jour, 1 jour, 2 jours, 3-6 jours, après
    # la 1re semaine, pas de visite, NSP/manquant, Total, % EPN [1], N
    TableSpec("TM.8.2", "Examens de santé post-natals des nouveau-nés", 11,
              [Col(9, "postnatal_check_newborn_2days", 10)],
              population="Last live births in the last 2 years"),
    # idem for mothers
    TableSpec("TM.8.7", "Examens de santé post-natals des mères", 11,
              [Col(9, "postnatal_check_mother_2days", 10)], population=_W2, **_F),
    # NN, PNN, IMR, CMR, U5MR (five-year period)
    TableSpec("CS.2", "Mortalité de la petite enfance par caractéristiques socio", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")], population=_NMR),
    TableSpec("CS.3", "Mortalité de la petite enfance par caractéristiques démo", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")], population=_NMR),
    # BCG, VPO naissance, VPO 1-3, Penta 1-3, PCV 1-3, Rougeole (MCV1), Vaccins basiques [D],
    # Aucun, Carnets, Carnets vus, N  (12-23 months)
    TableSpec("TC.1.2.1.1", "Vaccinations selon les caractéristiques de base", 17,
              [Col(7, "vaccination_dtp3", 16), Col(11, "vaccination_mcv1", 16),
               Col(12, "fully_vaccinated_basic", 16)],
              population="Children age 12-23 months", age_group="12-23 months"),
    # Rougeole 2, Fièvre jaune, Vaccins basiques [B], Aucun, Tous les vaccins [E] (national
    # schedule), Carnets, Carnets vus, N  (24-35 months)
    TableSpec("TC.1.2.2", "Vaccinations selon les caractéristiques de base", 8,
              [Col(2, "fully_vaccinated_basic", 7), Col(4, "fully_vaccinated_national", 7)],
              population="Children age 24-35 months", age_group="24-35 months"),
    # Liquide d'un paquet, liquide tout prêt, SRO [1], LMR, SRO ou LMR, Zinc, SRO et zinc [2], N
    TableSpec("TC.3.3", "Solutions de réhydration orale", 8,
              [Col(2, "diarrhoea_ors", 7), Col(5, "diarrhoea_zinc", 7), Col(6, "diarrhoea_ors_zinc", 7)],
              population=_DIA, age_group="0-59 months"),
    # Conseil/traitement: Public, Privé, ASC, Autre, Etablissement ou prestataire [1], Pas de
    # conseil; % antibiotiques [2], N | source des antibiotiques: Public, Privé, ASC, Autre,
    # Etablissement, N
    TableSpec("TC.5.1", "Recherche de soins et traitement antibiotique", 14,
              [Col(4, "ari_care_sought", 7)], population=_ARI, age_group="0-59 months"),
    # % toute moustiquaire, % MII [1], moyenne toute, MII, % 1 pour 2: toute, MII [2], N ménages
    TableSpec("TC.6.1", "Possession de moustiquaires par les ménages", 7,
              [Col(1, "itn_household_ownership", 6)], population="Households"),
    # % passé la nuit, N | toute moustiquaire, MII [1], N | dans ménages avec MII: % MII, N
    TableSpec("TC.6.7", "Enfants ayant dormi sous une moustiquaire", 7,
              [Col(3, "itn_use_children", 4)], population=_ITN, age_group="0-59 months"),
    # 0-5 m: % exclusif [1], % prédominant [2], N | 12-15 m: %, N | 20-23 m: %, N
    TableSpec("TC.7.3", "Statut d", 7, [Col(0, "exclusive_breastfeeding", 2)],
              population=_EBF, age_group="0-5 months"),
    # P/A: <-2, <-3, moyenne, N | T/A: <-2, <-3, moyenne, N | P/T: <-2, <-3, >+2, >+3, moy., N
    TableSpec("TC.8.1", "Etat nutritionnel des enfants", 14,
              [Col(0, "underweight", 3), Col(4, "stunting", 7), Col(8, "wasting", 13),
               Col(10, "overweight", 13)], population=_U5, age_group="0-59 months"),
    # % assurance [1], N | parmi les assurés: communautaire, employeur, sécurité sociale,
    # privée, autre, N assurés
    TableSpec("EQ.2.1W", "Couverture d", 8, [Col(0, "health_insurance_coverage", 1)],
              population="Women age 15-49", **_F),
    TableSpec("EQ.2.1M", "Couverture d", 8, [Col(0, "health_insurance_coverage", 1)],
              population="Men age 15-49", sex="male", age_group="15-49"),
    TableSpec("EQ.2.2", "Couverture d", 8, [Col(0, "health_insurance_coverage", 1)],
              population="Children age 5-17", age_group="5-17"),
    TableSpec("EQ.2.3", "Couverture d", 8, [Col(0, "health_insurance_coverage", 1)],
              population=_U5, age_group="0-59 months"),
]

# Misprinted / mis-extracted rows as extracted -> as meant. Only typography is
# repaired; no figure is changed.
FIXES = {
    "TM.3.3": {
        # the met-need total "(23.4)" is printed on two lines around its row
        "(23.4": None,
        ")": None,
        "Sans religion (31.9) (12.3) (44.2) (21.1) (2.3) (53.0) (14.6) (67.6) 26 * * 16":
            "Sans religion (31.9) (12.3) (44.2) (21.1) (2.3) (23.4) (53.0) (14.6) (67.6) 26 * * 16",
    },
    "TC.8.1": {
        # the height-for-age base is misprinted "-2": read as not available (no base_n)
        "N’a aucune difficulté fonctionnelle 21.2 6.8 -1.0 6952 39.8 20.1 -1.5 -2 5.2 1.4 3.3 1.0 -0.2 6952":
            "N’a aucune difficulté fonctionnelle 21.2 6.8 -1.0 6952 39.8 20.1 -1.5 na 5.2 1.4 3.3 1.0 -0.2 6952",
    },
    "TC.7.3": {
        # opening bracket printed as a quote mark
        "Haoussa (32.5) ‘43.7) 20 (69.5) 24 * 11": "Haoussa (32.5) (43.7) 20 (69.5) 24 * 11",
    },
    "EQ.2.1W": {
        # overprinted labels (two label lines printed on top of each other, the
        # text layer interleaves their letters): labels restored as printed in
        # the same table for men / the other EQ tables; figures unchanged
        "Préscolaire ou 0.1 3280 * * * * * 4": "Préscolaire ou aucun 0.1 3280 * * * * * 4",
        "A déjà été 0.5 7353 (30.0) (51.0) (19.0) (3.9) (0.0) 39":
            "A déjà été mariée/en union avec un homme 0.5 7353 (30.0) (51.0) (19.0) (3.9) (0.0) 39",
        "N’a ié jamais / été i": None,
        "1.6 1846 (13.7) (15.2) (71.1) (0.0) (0.0) 29":
            "Jamais mariée/en union avec un homme 1.6 1846 (13.7) (15.2) (71.1) (0.0) (0.0) 29",
        "ié / i": None,
        "A des difficultés 0.6 1093 * * * * * 7": "A des difficultés fonctionnelles 0.6 1093 * * * * * 7",
        "f N'a aucune ti ll": None,
        "0.6 7067 28.2 43.4 28.4 3.3 0.0 45":
            "N’a aucune difficulté fonctionnelle 0.6 7067 28.2 43.4 28.4 3.3 0.0 45",
        "diffi lté": None,
    },
    "EQ.2.1M": {
        # wrapped labels whose suppressed cells (*) print on the first label line and
        # whose figures print on a line of their own: put each row back together
        "Secondaire ou * * * * *": "Secondaire ou plus 1.7 578 * * * * * 10",
        "1.7 578 10": None,
        "plus": None,
        "A déjà été * * * * *": "A déjà été mariée/ vécu avec une femme 0.4 2482 * * * * * 11",
        "mariée/ vécu": None,
        "0.4 2482 11": None,
        "avec une": None,
        "femme": None,
        "Jamais * * * * *": "Jamais mariée/vécu avec une femme 0.3 1390 * * * * * 5",
        "mariée/vécu": None,
        "0.3 1390 5": None,
        "A des difficultés * * * * *": "A des difficultés fonctionnelles 0.4 166 * * * * * 1",
        "0.4 166 1": None,
        "fonctionnelles": None,
    },
}


_ELIDED = re.compile(r"^([A-Z])'(?=[a-zà-ÿ])")         # "N'a aucune difficulté"
_COUNT_LABEL = re.compile(r"^(\d)\.0(?= )")             # "0.0 90.7 ..." printed "0 90,7 ..."
_SUPPRESSED = re.compile(r"(?<=\s)\(\*\)")               # a "(*)" cell = "*" (suppressed)
_COUNT_HEADINGS = ("Nombre d'enfants vivants",)


def _curly(m: re.Match) -> str:
    return m.group(1) + "’"


def _pages(path: str) -> list[list[str]]:
    """The reader's pages, with two French typographic clashes removed before
    the tables are located: (1) an elided capital ("N'a", "L'") would match the
    reader's footnote pattern "A 'Sexually active'..." and end the table: its
    apostrophe is printed curly instead (the label comes out unchanged, the
    engine straightens it); (2) a count label "0", "1", ... under "Nombre
    d'enfants vivants" was turned into "0.0" by the decimal-comma reader: it is
    restored; (3) a suppressed cell printed "(*)" is read as "*". No figure is
    changed."""
    out = []
    for lines in read_mics_pages(path, lang="fr"):
        new, count = [], False
        for l in lines:
            l = _SUPPRESSED.sub("*", _ELIDED.sub(_curly, l))
            if l.replace("\u2019", "'") in _COUNT_HEADINGS:
                count = True
            elif count and _COUNT_LABEL.match(l):
                l = _COUNT_LABEL.sub(r"\1", l)
            elif not l[:1].isdigit():
                count = False
            new.append(l)
        out.append(new)
    return out


_RELIGIONS = {"Catholique", "Protestante", "Musulmane", "Animiste", "Autre religion", "Sans religion"}


def parse(local_path: str):
    pages = _pages(local_path)
    recs = []
    for spec in SPECS:
        recs.extend(parse_table(pages, spec, HEADINGS, WRAPPED, FIXES.get(spec.table), END_PATTERNS))
    # EQ.2.3 prints its religion rows without the "Religion du chef de ménage"
    # heading (p441): give them the heading every other table prints
    for r in recs:
        if (r["table_ref"] == "Table EQ.2.3" and r["breakdown"] == "functional_difficulty"
                and r["breakdown_value"] in _RELIGIONS):
            r["breakdown"], r["breakdown_label"] = "religion", "Religion du chef de ménage"
    # CS.2 and CS.3 both print the same national 5-year rate: keep it once (from CS.2)
    recs = [r for r in recs if not (r["table_ref"] == "Table CS.3" and r["breakdown"] == "total")]
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD, survey_type="mics")


PARSERS = {"central_african_republic_mics_2018": parse}
SOURCE_FILE = ("Central_African_Republic", "central_african_republic_mics_2018_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_any", "Currently married women age 15-49"): 17.8,
    ("contraceptive_prevalence_modern", "Currently married women age 15-49"): 14.4,
    ("fp_demand_satisfied_modern", "Currently married women age 15-49"): 25.9,
    ("anc_skilled_provider", "Women age 15-49 with a live birth in the last 2 years"): 51.8,
    ("anc_4plus_visits", "Women age 15-49 with a live birth in the last 2 years"): 41.4,
    ("anc_8plus_visits", "Women age 15-49 with a live birth in the last 2 years"): 3.3,
    ("facility_delivery", "Women age 15-49 with a live birth in the last 2 years"): 58.3,
    ("skilled_birth_attendance", "Women age 15-49 with a live birth in the last 2 years"): 42.9,
    ("low_birth_weight", "Last live births in the last 2 years with a reported birth weight"): 13.0,
    ("postnatal_check_newborn_2days", "Last live births in the last 2 years"): 58.6,
    ("postnatal_check_mother_2days", "Women age 15-49 with a live birth in the last 2 years"): 57.4,
    ("neonatal_mortality_rate", "Births in the 5-year period preceding the survey"): 28.0,
    ("vaccination_dtp3", "Children age 12-23 months"): 35.1,
    ("vaccination_mcv1", "Children age 12-23 months"): 40.6,
    ("fully_vaccinated_basic", "Children age 12-23 months"): 15.1,
    ("fully_vaccinated_basic", "Children age 24-35 months"): 13.2,
    ("fully_vaccinated_national", "Children age 24-35 months"): 9.4,
    ("diarrhoea_ors", "Children under age 5 with diarrhoea in the last 2 weeks"): 23.4,
    ("diarrhoea_zinc", "Children under age 5 with diarrhoea in the last 2 weeks"): 13.0,
    ("diarrhoea_ors_zinc", "Children under age 5 with diarrhoea in the last 2 weeks"): 7.9,
    ("ari_care_sought", "Children under age 5 with symptoms of ARI in the last 2 weeks"): 34.7,
    ("itn_household_ownership", "Households"): 60.7,
    ("itn_use_children", "Children under age 5 who stayed in the household the night before the survey"): 50.6,
    ("exclusive_breastfeeding", "Living children age 0-5 months"): 36.2,
    ("underweight", "Children under age 5"): 21.5,
    ("stunting", "Children under age 5"): 39.8,
    ("wasting", "Children under age 5"): 5.4,
    ("overweight", "Children under age 5"): 3.2,
    ("health_insurance_coverage", "Women age 15-49"): 0.7,
    ("health_insurance_coverage", "Men age 15-49"): 0.4,
    ("health_insurance_coverage", "Children age 5-17"): 1.8,
    ("health_insurance_coverage", "Children under age 5"): 0.5,
}
