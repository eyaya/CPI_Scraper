"""Togo MICS 2017 final report (INSEED) -> tidy health rows.

Official name: "Enquête par grappes à indicateurs multiples (MICS6) Togo,
2017, Rapport final des résultats de l'enquête" (MICS6). Implemented by the
Institut National de la Statistique et des Etudes Economiques et
Démographiques (INSEED), Ministère de la Planification du Développement, as
part of the Global MICS Programme, with technical and financial support from
UNICEF (and UNFPA, the World Bank, USAID / PMI among the partners). Source:
INSEED's own file, served by its download manager at inseed.tg/download/2726/
("Enquête par Grappes à Indicateurs Multiples (MICS6) 2017 - Rapport"); see
sources/togo_mics_2017.yaml. Fieldwork 2017 -> period 2017, reference_period
"2017", survey_type "mics".

Geography: the report's 7 "Région" domains - the five regions (Maritime
without Grand Lomé, Plateaux, Centrale, Kara, Savanes) plus Lomé commune and
Golfe urbain (Grand Lomé) - -> breakdown `region`, as printed.

Read with the shared MICS reader (mics_report) on French text (lang="fr").
French MICS prints "Tableau TC.1.2 : ..." and repeats the title on each
continuation page; the module normalises title lines before the reader
locates tables (_prep: "Tableau" -> "Table", "ID :" -> "ID:", a footnote
letter glued to "Total"), and ends table bodies at the French footnotes
("Indicateur MICS ...", lone footnote numbers / letters) via end_patterns.

Column choices (0-based among the numeric columns, read off each printed
header and checked against the Total row): DTP3 is the Penta (DTCoq-HepB-Hib)
3 column of TC.1.2 (78.7, as the report's indicator summary MICS TC.3; Table
TC.1.1 prints the PCV row's figures in its DTCoq row); TC.1.2 carries both
age groups in one table: 12-23 months (basic) and 24-35 months (basic and
"Tous antigènes" = national schedule). Skilled ANC / SBA are the report's
"personnel qualifié" columns. CS.2 and CS.3 print the same national 5-year
neonatal rate; it is kept once (CS.2).

NOT IN THIS ROUND: low birth weight (TM.7.1 prints only the percentage of
newborns WEIGHED at birth); anaemia, HIV prevalence and maternal mortality
(no biomarker, HIV-testing or sisterhood module).
"""
from __future__ import annotations

import re

from .mics_report import Col, TableSpec, parse_table, read_mics_pages, to_frame

SURVEY = "Togo MICS 2017"
REFERENCE_PERIOD = "2017"
PERIOD = "2017"
LANG = "fr"

HEADINGS = {
    "milieu de résidence": "residence",
    "région": "region",
    "instruction de la mère": "education",
    "instruction de la femme": "education",
    "instruction": "education",
    "instruction du chef de ménage": "household_head_education",
    "âge": "age",
    "age": "age",
    "âge en mois": "age",
    "age en mois": "age",
    "age de la mère à la naissance": "mother_age",
    "âge de la mère à la naissance": "mother_age",
    "indice de bien-être économique": "wealth_quintile",
    "quintile de l'indice de bien-être économique": "wealth_quintile",
    "ethnie du chef de ménage": "ethnicity",
    "religion du chef de ménage": "religion",
    "sexe": "sex",
    "sexe de l'enfant": "sex",
    "sexe du nouveau-né": "sex",
    "lieu de l'accouchement": "place_of_delivery",
    "type d'accouchement": "delivery_type",
    "statut matrimonial": "marital_status",
    "nombre d'enfants vivants": "living_children",
    "rang de naissance": "birth_order",
    "ordre de naissance": "birth_order",
    "age (en mois)": "age",
    "âge (en mois)": "age",
    "intervalle avec la naissance précédente": "birth_interval",
    "difficultés fonctionnelles (âge 18-49 ans)": "functional_difficulty",
    "difficultés fonctionnelles de la mère (âge 18-49 ans)": "functional_difficulty",
    "difficultés fonctionnelles de l'enfant (âge 2-4 ans)": "functional_difficulty",
    "difficultés fonctionnelles de l'enfant (âge 5-17 ans)": "functional_difficulty",
    "difficultés fonctionnelles de l'enfant (âge 2-17 ans)": "functional_difficulty",
    "difficultés fonctionnelles de l'enfant": "functional_difficulty",
    "difficultés fonctionnelles de la mère": "functional_difficulty",
    "difficultés fonctionnelles": "functional_difficulty",
    "difficultés fonctionnelles de la mère (age 18-49 ans)": "functional_difficulty",
    "difficultés fonctionnelles de l'enfant (age 2-4 ans)": "functional_difficulty",
    "difficultés fonctionnelles de l'enfant (age 5-17 ans)": "functional_difficulty",
    "difficultés fonctionnelles (age 18-49 ans)": "functional_difficulty",
    "fréquentation scolaire": "school_attendance",
    "nombre de visites prénatales": "anc_visits",
}
WRAPPED: set = set()

# French MICS footnotes / notes that end a table body (non-row lines only)
END_PATTERNS = [
    r"^Indicateur\b",
    r"^\d{1,3}$",          # footnote number or page number on its own line
    r"^[A-H]$",
    r"^(?:Le|La|Les|Ce|Cette|Dans|Inclus)\s+\S+\s+\S+\s+\S+\s+\S+",
]

_W2 = "Women age 15-49 with a live birth in the last 2 years"
_F = dict(sex="female", age_group="15-49")
_MARRIED = "Currently married women age 15-49"
_U5 = "Children under age 5"
_MORT = "Births in the 5-year period preceding the survey"
_DIA = "Children under age 5 with diarrhoea in the last 2 weeks"
_ARI = "Children under age 5 with symptoms of ARI in the last 2 weeks"
_ITNC = "Children under age 5 who stayed in the household the night before the survey"

SPECS = [
    # No method, F.ster, M.ster, IUD, Inj, Implants, Pill/morning-after, M.condom, F.condom,
    # Diaphragm/foam/jelly, LAM, Periodic abst., Withdrawal, Other, (2 further traditional /
    # other columns as printed), Any modern, Any traditional, Any method, N women
    TableSpec("TM.3.1", "Utilisation de la contraception (Actuellement mari", 20,
              [Col(18, "contraceptive_prevalence_any", 19),
               Col(16, "contraceptive_prevalence_modern", 19)],
              population=_MARRIED, **_F),
    # Unmet (spacing, limiting, total), Met (x3), Demand (x3), N women, % satisfied any,
    # % satisfied modern, N with need
    TableSpec("TM.3.3", "Besoins en matière de contraception (Actuellement mari", 13,
              [Col(11, "fp_demand_satisfied_modern", 12)],
              population=_MARRIED, **_F),
    # Doctor, Nurse/midwife, Medical assistant, Auxiliary midwife, Matron, TBA, CHW,
    # Other/missing, No ANC, Total, % skilled, N women
    TableSpec("TM.4.1", "Couverture des soins prénatals", 12,
              [Col(10, "anc_skilled_provider", 11)], population=_W2, **_F),
    # Visits: None, 1-3, 4+, 8+, DK/missing; months at first: No ANC, <4, 4-5, 6-7, 8+, DK, Total;
    # N women, median months, N with ANC
    TableSpec("TM.4.2", "Nombre de consultations prénatales", 15,
              [Col(2, "anc_4plus_visits", 12), Col(3, "anc_8plus_visits", 12)],
              population=_W2, **_F),
    # Public, Private, Home, Other, Total, % in health facility, N women
    TableSpec("TM.6.1", "Lieu de l", 7,
              [Col(5, "facility_delivery", 6)], population=_W2, **_F),
    # Doctor, Nurse/midwife, Med. assistant, Aux. midwife, Matron, TBA, CHW, Relative/friend,
    # Other, No attendant, Total, % skilled, C-section (before, after, total), N women
    TableSpec("TM.6.2", "Assistance à l", 16,
              [Col(11, "skilled_birth_attendance", 15)], population=_W2, **_F),
    # Check in facility/home, PNC visit: same day, 1 day, 2 days, 3-6 days, after 1st week,
    # no PNC, DK/missing, Total, % post-natal health check, N last live births
    TableSpec("TM.8.2", "Examens de santé post-natals des nouveau-nés", 11,
              [Col(9, "postnatal_check_newborn_2days", 10)],
              population="Last live births in the last 2 years"),
    TableSpec("TM.8.7", "Examens de santé post-natals des mères", 11,
              [Col(9, "postnatal_check_mother_2days", 10)], population=_W2, **_F),
    # NN, PNN, IMR, CMR, U5MR (five-year period)
    TableSpec("CS.2", "Mortalité de la petite enfance selon", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")], population=_MORT),
    TableSpec("CS.3", "Mortalité de la petite enfance par", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")], population=_MORT),
    # 12-23m: BCG, Polio birth, OPV1-3, Penta1-3, PCV1-3, Rota1-2, Measles, Basic [A], None,
    # cards, cards seen, N | 24-35m: Yellow fever, Basic [B], All antigens [C], None, cards,
    # cards seen, N
    TableSpec("TC.1.2", "Vaccinations par caractéristiques de base", 26,
              [Col(7, "vaccination_dtp3", 18), Col(13, "vaccination_mcv1", 18),
               Col(14, "fully_vaccinated_basic", 18)],
              population="Children age 12-23 months", age_group="12-23 months"),
    TableSpec("TC.1.2", "Vaccinations par caractéristiques de base", 26,
              [Col(20, "fully_vaccinated_basic", 25), Col(21, "fully_vaccinated_national", 25)],
              population="Children age 24-35 months", age_group="24-35 months"),
    # ORS packet, ORS pre-packaged liquid, Any ORS, Recommended homemade fluid, ORS or RHF,
    # Zinc, ORS and zinc, N with diarrhoea
    TableSpec("TC.3.3", "Solutions de réhydratation orale", 8,
              [Col(2, "diarrhoea_ors", 7), Col(5, "diarrhoea_zinc", 7), Col(6, "diarrhoea_ors_zinc", 7)],
              population=_DIA, age_group="0-59 months"),
    # Public, Private, CHW, Other, A health facility or provider, No advice; % antibiotics,
    # N with ARI | antibiotic source x5, N given antibiotics
    TableSpec("TC.5.1", "Recherche de soins et traitement antibiotique", 14,
              [Col(4, "ari_care_sought", 7)], population=_ARI, age_group="0-59 months"),
    # % any net, % ITN, avg any, avg ITN, % net per 2 persons any, ITN, N households
    TableSpec("TC.6.1", "Possession des ménages de moustiquaires", 7,
              [Col(1, "itn_household_ownership", 6)], population="Households"),
    # % spent last night in hh, N | % any net, % ITN, N | in hh with ITN: % ITN, N
    TableSpec("TC.6.7", "Enfants ayant dormi sous moustiquaires", 7,
              [Col(3, "itn_use_children", 4)], population=_ITNC, age_group="0-59 months"),
    # 0-5m: % exclusive, % predominant, N | 12-15m: % bf, N | 20-23m: % bf, N
    TableSpec("TC.7.3", "Status d", 7,
              [Col(0, "exclusive_breastfeeding", 2)],
              population="Living children age 0-5 months", age_group="0-5 months"),
    # WAZ: <-2, <-3, mean, N | HAZ: <-2, <-3, mean, N | WHZ: <-2, <-3, >+2, >+3, mean, N
    TableSpec("TC.8.1", "Etat nutritionel des enfants", 14,
              [Col(0, "underweight", 3), Col(4, "stunting", 7), Col(8, "wasting", 13),
               Col(10, "overweight", 13)],
              population=_U5, age_group="0-59 months"),
    # % with health insurance, N | among insured: community/mutual, employer, social
    # security, private, other, N insured
    TableSpec("EQ.2.1W", "Couverture d", 8,
              [Col(0, "health_insurance_coverage", 1)], population="Women age 15-49", **_F),
    TableSpec("EQ.2.1M", "Couverture d", 8,
              [Col(0, "health_insurance_coverage", 1)], population="Men age 15-49",
              sex="male", age_group="15-49"),
    TableSpec("EQ.2.2", "Couverture d", 8,
              [Col(0, "health_insurance_coverage", 1)], population="Children age 5-17",
              age_group="5-17"),
    TableSpec("EQ.2.3", "Couverture d", 8,
              [Col(0, "health_insurance_coverage", 1)], population=_U5, age_group="0-59 months"),
]

# Misprinted rows as extracted -> as meant. Only typography is repaired (a stray
# cell, a broken decimal, a row with no figures); no figure is changed.
FIXES = {
    "TM.6.1": {
        # the heading carries a stray "100.0" (the Total cell of the suppressed NSP row above)
        "Difficultés Fonctionnelles (âge 18-49 ans) 100.0": "Difficultés Fonctionnelles (âge 18-49 ans)",
    },
    "TM.6.2": {
        # label and Total cell on one line, the other cells on the next
        "Autre/NSP/Manquant 100.0": None,
        "(3.9) (24.0) (0.0) (1.9) (13.7) (0.0) (4.7) (25.0) (6.4) (20.3) (29.9) (0.0) (0.0) (0.0) 24":
            "Autre/NSP/Manquant (3.9) (24.0) (0.0) (1.9) (13.7) (0.0) (4.7) (25.0) (6.4) (20.3) 100.0 "
            "(29.9) (0.0) (0.0) (0.0) 24",
    },
    "CS.3": {
        "Intervalle avec la naissance précédenteb": "Intervalle avec la naissance précédente",
    },
    "TC.1.2": {
        # a DK/missing education row printed with three cells only
        "NSP/Manqua": None, "2.6 0 0": None, "nt": None,
        # Ana-Ife and "Autres togolais": parenthesised cells broken over two lines in the
        # narrow columns ("(80." / "1)"), so the cells cannot be assigned to columns with
        # certainty: the two rows are dropped (not read), never guessed
        "(80. (80. (88. (62. (44. (80. (72. (74. (80. (72. (72. (72. (66. (51. (25. (56.": None,
        "Ana-Ife (11.8) (64.6) 42 * * * * * * 33": None,
        "1) 1) 2) 0) 7) 1) 1) 0) 1) 1) 1) 3) 2) 0) 6) 5)": None,
        "Autres (93. (83. (93. (60. (47. (81. (75. (55. (77. (68. (54. (73. (66. (69. (43. (57.": None,
        "(3.3) (64.3) 39 (82.9) (82.9) (53.3) (9.6) (76.9) (76.9) 45": None,
        "togolais 0) 8) 2) 4) 7) 3) 8) 8) 6) 1) 6) 4) 4) 9) 5) 0)": None,
        # "4(9.8)": the opening bracket printed after the first digit
        "91.5 90.3 90.4 78.9 66.5 91.0 83.5 69.2 89.1 81.5 64.4 86.1 69.1 60.6 49.4 5.0 84.8 79.9 72 "
        "(76.8) 4(9.8) (48.0) (2.2) (62.6) (55.2) 53":
            "91.5 90.3 90.4 78.9 66.5 91.0 83.5 69.2 89.1 81.5 64.4 86.1 69.1 60.6 49.4 5.0 84.8 79.9 72 "
            "(76.8) (49.8) (48.0) (2.2) (62.6) (55.2) 53",
    },
    "EQ.2.1M": {
        # ethnic group labels printed BELOW their figures: label put on its row
        "8.3 84 * * * * * 7": "Akposso/Akebou 8.3 84 * * * * * 7",
        "Akposso/Akebou": None,
        "(1.2) 74 * * * * * 1": "Ifè/Ana (1.2) 74 * * * * * 1",
        "Ifè/Ana": None,
        "4.7 425 * * * * * 20": "Paragourma 4.7 425 * * * * * 20",
        "Paragourma": None,
        "3.6 101 * * * * * 4": "Autres togolais 3.6 101 * * * * * 4",
        "Autres togolais": None,
        "1.6 157 * * * * * 3": "Autres Nationalités 1.6 157 * * * * * 3",
        "Autres Nationalités": None,
    },
    "TC.5.1": {
        # "()" printed for a suppressed "(*)" cell
        "Urbain * * * * * * () 25 * * * * * 10": "Urbain * * * * * * * 25 * * * * * 10",
    },
    "EQ.2.2": {
        "Secondaire et plus (1.6) 26 6.8 83.8 0.1 8.5 3 ,5 116":
            "Secondaire et plus (1.6) 26 6.8 83.8 0.1 8.5 3.5 116",
    },
}

_TITLE = re.compile(r"^(?:\[\s*Tab[^\]]*\]\s*)?(?:Tableau|TABLEAU|Table)\s+([A-Z]{1,4}\s?\.?\s?[\dA-Za-z.-]*?)\s*:\s*(.*)$")
_TOTAL_LETTER = re.compile(r"^(Total|Ensemble)[A-F](?=\s)")
_SUPP = re.compile(r"(?<!\S)\(\*\)(?!\S)")


def _prep(pages: list[list[str]]) -> list[list[str]]:
    """French MICS title lines -> the reader's form: "Tableau TC.1.2 : x" ->
    "Table TC.1.2: x"; a title repeated with "(suite)" on the page after the
    table's first page -> "Table TC.1.2 (cont'd)"; "TotalD" -> "Total"; a suppressed cell
    printed "(*)" -> "*"."""
    out, prev = [], set()
    for lines in pages:
        new, ids = [], set()
        for l in lines:
            m = _TITLE.match(l)
            if m:
                tid = re.sub(r"\s+", "", m.group(1))
                rest = m.group(2)
                if re.search(r"\(?\bsuite\b\)?\s*$", rest, re.I) and tid in prev:
                    l = f"Table {tid} (cont'd)"
                else:
                    l = f"Table {tid}: {rest}"
                ids.add(tid)
            l = _TOTAL_LETTER.sub(r"\1", l)
            new.append(_SUPP.sub("*", l))
        out.append(new)
        prev = ids
    return out


def parse_pages(path: str, specs: list[TableSpec]) -> list[dict]:
    pages = _prep(read_mics_pages(path, lang=LANG))
    recs: list[dict] = []
    for spec in specs:
        recs.extend(parse_table(pages, spec, HEADINGS, WRAPPED, FIXES.get(spec.table), END_PATTERNS))
    return recs


def parse(local_path: str):
    recs = parse_pages(local_path, SPECS)
    # CS.2 and CS.3 both print the same national 5-year rate: keep it once (from CS.2)
    recs = [r for r in recs if not (r["table_ref"] == "Table CS.3" and r["breakdown"] == "total")]
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD, survey_type="mics")


PARSERS = {"togo_mics_2017": parse}
SOURCE_FILE = ("Togo", "togo_mics_2017_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_any", _MARRIED): 23.8,
    ("contraceptive_prevalence_modern", _MARRIED): 21.4,
    ("fp_demand_satisfied_modern", _MARRIED): 36.9,
    ("anc_skilled_provider", _W2): 77.9,
    ("anc_4plus_visits", _W2): 54.8,
    ("anc_8plus_visits", _W2): 3.3,
    ("facility_delivery", _W2): 80.0,
    ("skilled_birth_attendance", _W2): 69.4,
    ("postnatal_check_newborn_2days", "Last live births in the last 2 years"): 80.2,
    ("postnatal_check_mother_2days", _W2): 80.8,
    ("neonatal_mortality_rate", _MORT): 27.0,
    ("vaccination_dtp3", "Children age 12-23 months"): 78.7,
    ("vaccination_mcv1", "Children age 12-23 months"): 73.3,
    ("fully_vaccinated_basic", "Children age 12-23 months"): 54.4,
    ("fully_vaccinated_basic", "Children age 24-35 months"): 46.4,
    ("fully_vaccinated_national", "Children age 24-35 months"): 40.3,
    ("diarrhoea_ors", _DIA): 13.6,
    ("diarrhoea_zinc", _DIA): 10.4,
    ("diarrhoea_ors_zinc", _DIA): 5.1,
    ("ari_care_sought", _ARI): 39.0,
    ("itn_household_ownership", "Households"): 71.0,
    ("itn_use_children", _ITNC): 60.7,
    ("exclusive_breastfeeding", "Living children age 0-5 months"): 64.3,
    ("underweight", _U5): 15.2,
    ("stunting", _U5): 23.8,
    ("wasting", _U5): 5.7,
    ("overweight", _U5): 1.5,
    ("health_insurance_coverage", "Women age 15-49"): 4.5,
    ("health_insurance_coverage", "Men age 15-49"): 5.3,
    ("health_insurance_coverage", "Children age 5-17"): 4.8,
    ("health_insurance_coverage", _U5): 3.9,
}
