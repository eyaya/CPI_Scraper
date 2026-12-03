"""Benin MICS 2021-22 survey findings report (INStaD) -> tidy health rows.

Official name: "Enquête par Grappes à Indicateurs Multiples, Bénin,
2021-2022, Rapport des résultats de l'enquête" (MICS6; INStaD, 2023).
Implemented by the Institut National de la Statistique et de la Démographie
(INStaD, formerly INSAE) as part of the Global MICS Programme, with technical
support from UNICEF. Source: INStaD's own file (instad.bj/images/docs/insae-
statistiques/enquetes-recensements/MICS/Benin MICS 2021-2022 SFR 20231222_
ECDI&Malaria Adjusted.pdf, via its Wayback `id_` capture of 2024-07-29; the
2024-03-01 capture is truncated at 1 MB and the live site answers 503); see
sources/benin_mics_2021.yaml. Fieldwork October 2021 - January 2022 ->
period 2021, reference_period "2021/22", survey_type "mics".

Geography: the 12 départements -> breakdown `region`.

Read with the shared MICS reader (lang="fr") after _prep normalises the
French title lines. Total printed FIRST (MICS6).

Column choices: TC.1.2 carries both age groups in one table: 12-23 months
(DTP3 = Penta 3; MCV1 = the "Rougeole" column, MICS TC.10, not the
measles-rubella column; basic antigens) and 24-35 months (basic antigens and
"Tous les antigènes" = national schedule). Skilled ANC / SBA are the report's
"personnel de santé qualifié" columns. CS.2 and CS.3 print the same national
5-year neonatal rate; it is kept once (CS.2).

NOT IN THIS ROUND: low birth weight (TM.7.1 prints only the percentage of
newborns WEIGHED at birth); anaemia, HIV prevalence and maternal mortality
(no biomarker, HIV-testing or sisterhood module).
"""
from __future__ import annotations

import re

from .mics_report import Col, TableSpec, parse_table, read_mics_pages, to_frame

SURVEY = "Benin MICS 2021"
REFERENCE_PERIOD = "2021/22"
PERIOD = "2021"
READ_KW: dict = {}

HEADINGS = {"département": "region", "departement": "region", "mileu de résidence": "residence"}
WRAPPED: set = set()
END_PATTERNS: list = []
SIDEBAR: set = set()
ROUND_LINES = None

_W2 = "Women age 15-49 with a live birth in the last 2 years"
_F = dict(sex="female", age_group="15-49")
_MARRIED = "Currently married women age 15-49"
_U5 = "Children under age 5"
_MORT = "Births in the 5-year period preceding the survey"
_DIA = "Children under age 5 with diarrhoea in the last 2 weeks"
_ARI = "Children under age 5 with symptoms of ARI in the last 2 weeks"
_ITNC = "Children under age 5 who stayed in the household the night before the survey"

SPECS = [
    # No method, F.ster, M.ster, IUD, Inj, Implants, Pill, M.condom, F.condom, Diaphragm/foam,
    # LAM, Periodic/standard days, Withdrawal, Other, Any modern, Any traditional, Any, N
    TableSpec("TM.3.1", "Utilisation de la contraception (actuellement mari", 18,
              [Col(16, "contraceptive_prevalence_any", 17),
               Col(14, "contraceptive_prevalence_modern", 17)],
              population=_MARRIED, **_F),
    # Unmet (spacing, limiting, total), Met (x3), Demand (x3), N, % satisfied any,
    # % satisfied modern, N with need
    TableSpec("TM.3.3", "Besoin et demande en matière de contraception", 13,
              [Col(11, "fp_demand_satisfied_modern", 12)], population=_MARRIED, **_F),
    # Doctor, Nurse/midwife, Nursing aide, Trained TBA, CHW, Other/missing, No ANC, Total,
    # % skilled, N
    TableSpec("TM.4.1", "Couverture des soins prénatals", 10,
              [Col(8, "anc_skilled_provider", 9)], population=_W2, **_F),
    # Visits: none, 1-3, 4+, 8+, DK | first visit: none, <4, 4-5, 6-7, 8+, DK, Total |
    # N, median month, N with ANC
    TableSpec("TM.4.2", "Nombre de consultations prénatales", 15,
              [Col(2, "anc_4plus_visits", 12), Col(3, "anc_8plus_visits", 12)],
              population=_W2, **_F),
    # Public, Private, Home, Other, DK/missing, Total, % in health facility, N
    TableSpec("TM.6.1", "Lieu de l", 8, [Col(6, "facility_delivery", 7)], population=_W2, **_F),
    # Doctor, Nurse/midwife, Other qualified, Trained TBA, CHW, Relative, Other/missing,
    # None, Total, % skilled, C-section (before, after, total), N
    TableSpec("TM.6.2", "Assistance à l", 14,
              [Col(9, "skilled_birth_attendance", 13)], population=_W2, **_F),
    # Check in facility/home, PNC visit: same day, 1 day, 2 days, 3-6 days, after 1st week,
    # none, DK/missing, Total, % post-natal check, N
    TableSpec("TM.8.2", "Examens de santé post-natals des nouveau-nés", 11,
              [Col(9, "postnatal_check_newborn_2days", 10)],
              population="Last live births in the last 2 years"),
    TableSpec("TM.8.7", "Examens de santé post-natals des mères", 11,
              [Col(9, "postnatal_check_mother_2days", 10)], population=_W2, **_F),
    # NN, PNN, IMR, CMR, U5MR (five-year period)
    TableSpec("CS.2", "Mortalité de la petite enfance par caractéristiques socio", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")], population=_MORT),
    TableSpec("CS.3", "Mortalité de la petite enfance par caractéristiques démo", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")], population=_MORT),
    # 12-23m: BCG, Polio birth, OPV1-3, IPV, OPV3+IPV, Penta1-3, PCV1-3, MR, Measles, Basic,
    # None, card, card seen, N | 24-35m: Yellow fever, Basic, All antigens, None, card,
    # card seen, N
    TableSpec("TC.1.2", "Vaccinations selon les caractéristiques de base", 27,
              [Col(9, "vaccination_dtp3", 19), Col(14, "vaccination_mcv1", 19),
               Col(15, "fully_vaccinated_basic", 19)],
              population="Children age 12-23 months", age_group="12-23 months"),
    TableSpec("TC.1.2", "Vaccinations selon les caractéristiques de base", 27,
              [Col(21, "fully_vaccinated_basic", 26), Col(22, "fully_vaccinated_national", 26)],
              population="Children age 24-35 months", age_group="24-35 months"),
    # ORS, Recommended homemade fluid, ORS or RHF, Zinc, ORS and zinc, N
    TableSpec("TC.3.3", "Solutions de réhydratation orale", 6,
              [Col(0, "diarrhoea_ors", 5), Col(3, "diarrhoea_zinc", 5), Col(4, "diarrhoea_ors_zinc", 5)],
              population=_DIA, age_group="0-59 months"),
    # Public, Private, CHW, Other, A health facility or provider, No advice; % antibiotics,
    # N with ARI | antibiotic source x5, N given antibiotics
    TableSpec("TC.5.1", "Recherche de soins et traitement antibiotique", 14,
              [Col(4, "ari_care_sought", 7)], population=_ARI, age_group="0-59 months"),
    # % any net, % ITN, avg any, avg ITN, % net per 2 persons any, ITN, N households
    TableSpec("TC.6.1", "Possession de moustiquaires par le ménage", 7,
              [Col(1, "itn_household_ownership", 6)], population="Households"),
    # % spent night, N | % any net, % ITN, N | in hh with ITN: % ITN, N
    TableSpec("TC.6.7", "Utilisation de moustiquaires par les enfants", 7,
              [Col(3, "itn_use_children", 4)], population=_ITNC, age_group="0-59 months"),
    # 0-5m: % exclusive, % predominant, N | 12-15m: % bf, N | 20-23m: % bf, N
    TableSpec("TC.7.3", "Statut d", 7, [Col(0, "exclusive_breastfeeding", 2)],
              population="Living children age 0-5 months", age_group="0-5 months"),
    # WAZ: <-2, <-3, mean, N | HAZ: <-2, <-3, mean, N | WHZ: <-2, <-3, >+2, >+3, mean, N
    TableSpec("TC.8.1", "État nutritionnel des enfants", 14,
              [Col(0, "underweight", 3), Col(4, "stunting", 7), Col(8, "wasting", 13),
               Col(10, "overweight", 13)],
              population=_U5, age_group="0-59 months"),
    # % with health insurance, N | among insured: community/mutual, employer, social
    # security, private, ARCH, other, N insured
    TableSpec("EQ.2.1W", "Couverture d", 9,
              [Col(0, "health_insurance_coverage", 1)], population="Women age 15-49", **_F),
    TableSpec("EQ.2.1M", "Couverture d", 9,
              [Col(0, "health_insurance_coverage", 1)], population="Men age 15-49",
              sex="male", age_group="15-49"),
    TableSpec("EQ.2.2", "Couverture d", 9,
              [Col(0, "health_insurance_coverage", 1)], population="Children age 5-17", age_group="5-17"),
    TableSpec("EQ.2.3", "Couverture d", 9,
              [Col(0, "health_insurance_coverage", 1)], population=_U5, age_group="0-59 months"),
]

FIXES = {
    "CS.2": {
        # "(3)3": the closing bracket printed inside the cell
        "Protestant méthodiste (24) (22) (45) (3)3 (77)": "Protestant méthodiste (24) (22) (45) (33) (77)",
    },
    "TM.4.1": {
        # the heading carries a stray "100.0" (the Total cell of the row above)
        "Difficultés fonctionnelles (âge 18-49 ans) 100.0": "Difficultés fonctionnelles (âge 18-49 ans)",
    },
    "TC.7.3": {
        # the row label printed around its cells, the cells split over two lines
        "A une difficulté": None,
        "64 (94.5) 31 (20.9) 43": None,
        "fonctionnelle 19.5 72.2": "A une difficulté fonctionnelle 19.5 72.2 64 (94.5) 31 (20.9) 43",
    },
}

# ---------------------------------------------------------------- French MICS
# (kept in the module so it is self-contained; the shared reader is not edited)
FR_HEADINGS = {
    "milieu de résidence": "residence",
    "milieu de residence": "residence",
    "milieu": "residence",
    "région": "region",
    "region": "region",
    "instruction de la mère": "education",
    "niveau d'instruction de la mère": "education",
    "niveau d'éducation de la mère": "education",
    "instruction de la femme": "education",
    "niveau d'instruction de la femme": "education",
    "niveau d'instruction": "education",
    "instruction": "education",
    "éducation": "education",
    "niveau d'instruction du chef de ménage": "household_head_education",
    "instruction du chef de ménage": "household_head_education",
    "âge": "age",
    "age": "age",
    "âge en mois": "age",
    "age en mois": "age",
    "age (en mois)": "age",
    "âge (en mois)": "age",
    "groupe d'âges": "age",
    "age de la mère à la naissance": "mother_age",
    "âge de la mère à la naissance": "mother_age",
    "indice de bien-être économique": "wealth_quintile",
    "quintile de l'indice de bien-être économique": "wealth_quintile",
    "quintile du bien-être économique": "wealth_quintile",
    "quintiles du bien-être économique": "wealth_quintile",
    "quintile de bien-être économique": "wealth_quintile",
    "quintiles de bien-être économique": "wealth_quintile",
    "quintiles de l'indice de bien-être économique": "wealth_quintile",
    "indice de richesse (quintiles)": "wealth_quintile",
    "quintile de richesse": "wealth_quintile",
    "quintiles de richesse": "wealth_quintile",
    "indice de richesse": "wealth_quintile",
    "ethnie du chef de ménage": "ethnicity",
    "ethnie": "ethnicity",
    "religion du chef de ménage": "religion",
    "religion": "religion",
    "langue du chef de ménage": "language",
    "sexe": "sex",
    "sexe de l'enfant": "sex",
    "sexe du nouveau-né": "sex",
    "sexe du chef de ménage": "household_head_sex",
    "lieu de l'accouchement": "place_of_delivery",
    "lieu d'accouchement": "place_of_delivery",
    "type d'accouchement": "delivery_type",
    "mode d'accouchement": "delivery_type",
    "statut matrimonial": "marital_status",
    "état matrimonial": "marital_status",
    "nombre d'enfants vivants": "living_children",
    "rang de naissance": "birth_order",
    "ordre de naissance": "birth_order",
    "intervalle avec la naissance précédente": "birth_interval",
    "intervalle avec la naissance antérieure": "birth_interval",
    "difficultés fonctionnelles (âge 18-49 ans)": "functional_difficulty",
    "difficultés fonctionnelles (age 18-49 ans)": "functional_difficulty",
    "difficultés fonctionnelles de la mère (âge 18-49 ans)": "functional_difficulty",
    "difficultés fonctionnelles de la mère (age 18-49 ans)": "functional_difficulty",
    "difficultés fonctionnelles de l'enfant (âge 2-4 ans)": "functional_difficulty",
    "difficultés fonctionnelles de l'enfant (age 2-4 ans)": "functional_difficulty",
    "difficultés fonctionnelles de l'enfant (âge 5-17 ans)": "functional_difficulty",
    "difficultés fonctionnelles de l'enfant (age 5-17 ans)": "functional_difficulty",
    "difficultés fonctionnelles de l'enfant (âge 2-17 ans)": "functional_difficulty",
    "difficultés fonctionnelles de l'enfant (age 2-17 ans)": "functional_difficulty",
    "difficultés fonctionnelles de l'enfant": "functional_difficulty",
    "difficultés fonctionnelles de la mère": "functional_difficulty",
    "difficultés fonctionnelles": "functional_difficulty",
    "difficultés fonctionnelles (18-49 ans)": "functional_difficulty",
    "fréquentation scolaire": "school_attendance",
    "âge à la naissance la plus récente": "mother_age",
    "age à la naissance la plus récente": "mother_age",
    "age (mois)": "age",
    "âge (mois)": "age",
    "situation matrimoniale": "marital_status",
    "age de l'enfant": "age",
    "âge de l'enfant": "age",
    "age de la femme": "age",
    "âge de la femme": "age",
    "nombre de visites prénatales": "anc_visits",
}

# French MICS footnotes / notes / sources that end a table body (non-row lines only)
FR_END_PATTERNS = [
    r"^Indicateur\b",
    r"^\d{1,3}\s?[Ii]ndicateur\b",  # "1 indicateur MICS TC.1 ..."
    r"^\d{1,3}$",          # footnote number or page number on its own line
    r"^[A-H]$",            # footnote letter on its own line
    r"^\(\s?\*?\s?\)\s?:",  # "(*): Basé sur ...", "(): ..."
    r"^Source\s?:",
    r"^[a-h]\s+[A-ZÉÀ]",    # "a Inclus : BCG, ..." (lower-case footnote letter)
    r"^(?:Le|La|Les|Ce|Cette|Dans|Inclus|Pour)\s+\S+\s+\S+\s+\S+\s+\S+",
]

_TITLE = re.compile(r"^(?:\[\s*Tab[^\]]*\]\s*)?(?:Tableau|TABLEAU|Table)\s+((?:[A-Z]{1,4}\s?\.?\s?)?\d[\dA-Za-z.-]*?|[A-Z]{1,4}\s?\.?\s?[\dA-Za-z.-]*?)\s*:\s*(.*)$")
_TOTAL_LETTER = re.compile(r"^(Total|Ensemble|TOTAL)[A-F](?=\s)")
_SUPP = re.compile(r"(?<!\S)\(\*\)(?!\S)")


def _prep(pages: list[list[str]]) -> list[list[str]]:
    """French MICS title lines -> the reader's form: "Tableau TC.1.2 : x" ->
    "Table TC.1.2: x" (a "[Tab.22 ]" prefix dropped); a title repeated with
    "(suite)" on the page after the table's first page -> "Table TC.1.2
    (cont'd)"; "TotalD" -> "Total"; a suppressed cell printed "(*)" -> "*";
    lines / tokens of a vertical page sidebar (SIDEBAR) are dropped; pages of
    the list of tables (dotted leaders) are emptied."""
    out, prev = [], set()
    side = SIDEBAR
    for lines in pages:
        new, ids = [], set()
        if sum(bool(re.search(r"\.{5,}|(?:\. ){4}", l)) for l in lines) >= 5:
            out.append([])              # list of tables (dotted leaders): not read
            prev = ids
            continue
        for l in lines:
            if side:
                if l.strip() in side:
                    continue
                toks = l.split()
                if len(toks) > 1 and toks[0] in side and re.match(r"[A-ZÀ-Ý(]", toks[1]):
                    l = " ".join(toks[1:])
                elif len(toks) > 1 and toks[-1] in side and toks[-1].isalpha() and re.match(r"[\d)*]", toks[-2][-1:]):
                    l = " ".join(toks[:-1])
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
    pages = _prep(read_mics_pages(path, lang="fr", **READ_KW))
    if ROUND_LINES:
        pages = [ROUND_LINES(p) for p in pages]
    heads = {**FR_HEADINGS, **HEADINGS}
    # a group heading carrying a lower-case footnote letter ("... précédenteb")
    pages = [[l[:-1] if (l[-1:] in "abcdef" and not re.search(r"\d", l)
                         and re.sub(r"\s+", " ", l[:-1].replace("’", "'")).strip().lower() in heads
                         and re.sub(r"\s+", " ", l.replace("’", "'")).strip().lower() not in heads)
              else l for l in p] for p in pages]
    ends = FR_END_PATTERNS + END_PATTERNS
    recs: list[dict] = []
    for spec in specs:
        recs.extend(parse_table(pages, spec, heads, WRAPPED, FIXES.get(spec.table), ends))
    return recs




def parse(local_path: str):
    recs = parse_pages(local_path, SPECS)
    # CS.2 and CS.3 both print the same national 5-year rate: keep it once (from CS.2)
    recs = [r for r in recs if not (r["table_ref"] == "Table CS.3" and r["breakdown"] == "total")]
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD, survey_type="mics")


PARSERS = {"benin_mics_2021": parse}
SOURCE_FILE = ("Benin", "benin_mics_2021_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_any", _MARRIED): 23.1,
    ("contraceptive_prevalence_modern", _MARRIED): 16.9,
    ("fp_demand_satisfied_modern", _MARRIED): 31.8,
    ("anc_skilled_provider", _W2): 78.1,
    ("anc_4plus_visits", _W2): 52.6,
    ("anc_8plus_visits", _W2): 6.4,
    ("facility_delivery", _W2): 90.6,
    ("skilled_birth_attendance", _W2): 80.8,
    ("postnatal_check_newborn_2days", "Last live births in the last 2 years"): 77.1,
    ("postnatal_check_mother_2days", _W2): 76.0,
    ("neonatal_mortality_rate", _MORT): 23.0,
    ("vaccination_dtp3", "Children age 12-23 months"): 67.3,
    ("vaccination_mcv1", "Children age 12-23 months"): 53.7,
    ("fully_vaccinated_basic", "Children age 12-23 months"): 27.6,
    ("fully_vaccinated_basic", "Children age 24-35 months"): 19.6,
    ("fully_vaccinated_national", "Children age 24-35 months"): 12.8,
    ("diarrhoea_ors", _DIA): 14.8,
    ("diarrhoea_zinc", _DIA): 16.9,
    ("diarrhoea_ors_zinc", _DIA): 10.1,
    ("ari_care_sought", _ARI): 34.9,
    ("itn_household_ownership", "Households"): 58.4,
    ("itn_use_children", _ITNC): 50.4,
    ("exclusive_breastfeeding", "Living children age 0-5 months"): 44.9,
    ("underweight", _U5): 21.0,
    ("stunting", _U5): 36.5,
    ("wasting", _U5): 8.3,
    ("overweight", _U5): 2.9,
    ("health_insurance_coverage", "Women age 15-49"): 1.0,
    ("health_insurance_coverage", "Men age 15-49"): 1.2,
    ("health_insurance_coverage", "Children age 5-17"): 0.9,
    ("health_insurance_coverage", _U5): 0.8,
}
