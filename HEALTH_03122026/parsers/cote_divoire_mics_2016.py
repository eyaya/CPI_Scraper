"""Côte d'Ivoire MICS 2016 final report (INS) -> tidy health rows.

Official name: "Enquête par grappes à indicateurs multiples (MICS5) Côte
d'Ivoire 2016, Rapport final" (MICS5). Implemented by the Institut National
de la Statistique (INS), Ministère du Plan et du Développement, as part of
the Global MICS Programme, with technical and financial support from UNICEF.
Source: the UNICEF MICS copy (FALLBACK): INS's site (www.ins.ci) holds only
the MICS5 leaflet, presentation and "Rapport résultats clés" (its only Wayback
capture is truncated at 1 MB), not the final report; the full report is read
from UNICEF's file (mics-surveys-prod S3 bucket, via its Wayback `id_`
capture of 2020-02-12); see sources/cote_divoire_mics_2016.yaml. Fieldwork
23 April - 22 July 2016 -> period 2016, reference_period "2016", survey_type
"mics".

Geography: the 11 regional domains of the survey as printed (Centre,
Centre-Est, Centre-Nord, Centre-Ouest, Nord, Nord-Est, Nord-Ouest, Ouest,
Sud sans Abidjan, Sud-Ouest, Ville d'Abidjan) -> breakdown `region`.

Read with the shared MICS reader (lang="fr") after _prep normalises the
French title lines. Total printed FIRST, labelled "Ensemble".

Topic notes: CH.2 prints the 12-23 months antigens (DTP3 = Penta 3; no
measles column for 12-23 months) and, for children 24-35 months, measles and
"Complètement vaccinés" [a] (BCG, Polio 3, DTCoq 3, HepB 3, Hib 3, measles)
-> vaccination_mcv1 and fully_vaccinated_basic for "Children age 24-35
months". CM.2 and CM.3 print the same national 5-year neonatal rate; it is
kept once (CM.2).

NOT IN THIS ROUND: low birth weight (NU.1 prints an ESTIMATED share below
2,500 g for all last births); demand satisfied by MODERN methods (RH.6 prints
only demand satisfied by any method); ANC 8+, health insurance (not
tabulated); anaemia, HIV prevalence, maternal mortality (not measured).
"""
from __future__ import annotations

import re

from .mics_report import Col, TableSpec, parse_table, read_mics_pages, to_frame

SURVEY = "Côte d'Ivoire MICS 2016"
REFERENCE_PERIOD = "2016"
PERIOD = "2016"
READ_KW: dict = {}

HEADINGS = {
    "milieu de résidence de résidence": "residence",      # sic: heading repeated over two lines
    "groupe ethnique du chef de ménage": "ethnicity",
    "pourcentage de femmes qui ont fait :": "anc_visits",   # RH.11: number of ANC visits
}
WRAPPED = {"sud sans ville", "secondaire et", "autre/ne sait", "accouchement par"}
END_PATTERNS: list = [r"^\[\w{1,2}\]\s"]
SIDEBAR: set = set()
def ROUND_LINES(lines: list[str]) -> list[str]:
    """",9" (a cell printed without its leading "0") -> "0.9"."""
    return [re.sub(r"(?<=\s),(\d)\b", r"0.\1", l) for l in lines]

_W2 = "Women age 15-49 with a live birth in the last 2 years"
_F = dict(sex="female", age_group="15-49")
_MARRIED = "Currently married women age 15-49"
_U5 = "Children under age 5"
_MORT = "Births in the 5-year period preceding the survey"
_DIA = "Children under age 5 with diarrhoea in the last 2 weeks"
_ARI = "Children under age 5 with symptoms of ARI in the last 2 weeks"
_ITNC = "Children under age 5 who stayed in the household the night before the survey"
_V1 = "Children age 12-23 months"
_V2 = "Children age 24-35 months"

SPECS = [
    # NN, PNN, IMR, CMR, U5MR (five-year period)
    TableSpec("CM.2", "Mortalité des enfants de moins de 5 ans par", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")], population=_MORT),
    TableSpec("CM.3", "Quotient de mortalité des enfants de moins de 5 ans", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")], population=_MORT),
    # WAZ: <-2, <-3, mean, N | HAZ: <-2, <-3, mean, N | WHZ: <-2, <-3, >+2, mean, N
    TableSpec("NU.2", "Etat nutritionnel des enfants", 13,
              [Col(0, "underweight", 3), Col(4, "stunting", 7), Col(8, "wasting", 12),
               Col(10, "overweight", 12)],
              population=_U5, age_group="0-59 months"),
    # 0-5m: % exclusive, % predominant, N | 12-15m: % bf, N | 20-23m: % bf, N
    TableSpec("NU.4", "Allaitement", 7, [Col(0, "exclusive_breastfeeding", 2)],
              population="Living children age 0-5 months", age_group="0-5 months"),
    # 12-23m: BCG, Polio birth, 1-3, HepB birth, Penta 1-3, PCV13 1-3, Rotateq 1-3, Yellow
    # fever, None, card seen, N | 24-35m: Measles, Fully vaccinated [a], None, card seen, N
    TableSpec("CH.2", "Vaccinations par caractéristiques de base", 24,
              [Col(8, "vaccination_dtp3", 18)], population=_V1, age_group="12-23 months"),
    TableSpec("CH.2", "Vaccinations par caractéristiques de base", 24,
              [Col(19, "vaccination_mcv1", 23), Col(20, "fully_vaccinated_basic", 23)],
              population=_V2, age_group="24-35 months"),
    # ORS packet, ORS pre-packaged, Any ORS, home fluids x6, any RHF, ORS or RHF | zinc
    # tablets, syrup, any zinc | ORS and zinc, N
    TableSpec("CH.7", "Solutions de réhydratation orale", 15,
              [Col(2, "diarrhoea_ors", 14), Col(12, "diarrhoea_zinc", 14), Col(13, "diarrhoea_ors_zinc", 14)],
              population=_DIA, age_group="0-59 months"),
    # Public, Private, CHW, Other, A health facility or provider, No advice, % antibiotics, N
    TableSpec("CH.10", "Recherche de soins et traitement antibiotique", 8,
              [Col(4, "ari_care_sought", 7)], population=_ARI, age_group="0-59 months"),
    # any net, ITN, LLIN | per 2 persons: any, ITN, LLIN | ITN or IRS, N households
    TableSpec("CH.14", "Disponibilité de moustiquaires imprégnées", 8,
              [Col(1, "itn_household_ownership", 7)], population="Households"),
    # % spent night, N | any net, ITN, LLIN, N | in hh with ITN: % ITN, N
    TableSpec("CH.18", "Enfants ayant dormi sous moustiquaire", 8,
              [Col(3, "itn_use_children", 5)], population=_ITNC, age_group="0-59 months"),
    # No method, F.ster, M.ster, IUD, Inj, Implants, Pills, LAM, Other modern, Periodic,
    # Withdrawal, Other, Any modern, Any traditional, Any, N
    TableSpec("RH.5", "Utilisation de la contraception", 16,
              [Col(14, "contraceptive_prevalence_any", 15),
               Col(12, "contraceptive_prevalence_modern", 15)],
              population=_MARRIED, **_F),
    # Doctor, Nurse/midwife, Nursing aide, TBA, CHW, Other/no answer, No ANC, Total,
    # % skilled, N
    TableSpec("RH.7", "Couverture des soins prénatals", 10,
              [Col(8, "anc_skilled_provider", 9)], population=_W2, **_F),
    # Visits: none, 1, 2, 3, 4+, DK, Total | first visit: none, 1st trimester, 4-5, 6-7, 8+,
    # DK, Total | N, median month, N with ANC
    TableSpec("RH.8", "Nombre de consultations prénatales", 17,
              [Col(4, "anc_4plus_visits", 14)], population=_W2, **_F),
    # Doctor, Nurse/midwife, Aux. midwife, TBA, CHW, Relative, Ward girl, Other, None, Total,
    # % skilled, C-section (before, after, total), N
    TableSpec("RH.10", "Assistance à l", 15,
              [Col(10, "skilled_birth_attendance", 14)], population=_W2, **_F),
    # Public, Private, Home, Other, Total, % in health facility, N
    TableSpec("RH.11", "Lieu de l", 7, [Col(5, "facility_delivery", 6)], population=_W2, **_F),
    # Check in facility/home, PNC visit: same day, 1 day, 2 days, 3-6 days, after 1st week,
    # none, DK, Total, % post-natal check, N
    TableSpec("RH.13", "Examens de santé post-natals des nouveau-nés", 11,
              [Col(9, "postnatal_check_newborn_2days", 10)],
              population="Last live births in the last 2 years"),
    TableSpec("RH.15", "Examens de santé post-natals des mères", 11,
              [Col(9, "postnatal_check_mother_2days", 10)], population=_W2, **_F),
]

FIXES = {
    "RH.8": {
        # "Non déclaré/Pas de réponse" (ethnicity) wrapped below its suppressed row
        "Non * * * * * * * * * * * * * * * * 0": "Non déclaré/Pas de réponse * * * * * * * * * * * * * * * * 0",
        "déclaré/Pas de": None,
        "réponse": None,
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
    if globals().get("ROUND_PAGES"):
        pages = ROUND_PAGES(pages)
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
    # CM.2 and CM.3 both print the same national 5-year rate: keep it once (from CM.2)
    recs = [r for r in recs if not (r["table_ref"] == "Table CM.3" and r["breakdown"] == "total")]
    # RH.8, RH.10, RH.15 reprint the "Ensemble" row at the top of their continuation page:
    # keep it once (the reprint must carry the same value)
    seen: dict = {}
    out = []
    for r in recs:
        if r["breakdown"] == "total":
            k = (r["table_ref"], r["topic"], r["population"])
            if k in seen:
                if seen[k] != r["value"]:
                    raise ValueError(f"{k}: reprinted total differs: {seen[k]}")
                continue
            seen[k] = r["value"]
        out.append(r)
    recs = out
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD, survey_type="mics")


PARSERS = {"cote_divoire_mics_2016": parse}
SOURCE_FILE = ("Cote_dIvoire", "cote_divoire_mics_2016_final_report.pdf")
CHECKS = {
    ("neonatal_mortality_rate", _MORT): 33.0,
    ("underweight", _U5): 12.8,
    ("stunting", _U5): 21.6,
    ("wasting", _U5): 6.0,
    ("overweight", _U5): 1.5,
    ("exclusive_breastfeeding", "Living children age 0-5 months"): 23.5,
    ("vaccination_dtp3", _V1): 67.9,
    ("vaccination_mcv1", _V2): 62.3,
    ("fully_vaccinated_basic", _V2): 38.4,
    ("diarrhoea_ors", _DIA): 16.5,
    ("diarrhoea_zinc", _DIA): 18.3,
    ("diarrhoea_ors_zinc", _DIA): 5.6,
    ("ari_care_sought", _ARI): 44.0,
    ("itn_household_ownership", "Households"): 75.8,
    ("itn_use_children", _ITNC): 59.7,
    ("contraceptive_prevalence_any", _MARRIED): 15.5,
    ("contraceptive_prevalence_modern", _MARRIED): 14.3,
    ("anc_skilled_provider", _W2): 93.2,
    ("anc_4plus_visits", _W2): 51.3,
    ("skilled_birth_attendance", _W2): 73.6,
    ("facility_delivery", _W2): 69.8,
    ("postnatal_check_newborn_2days", "Last live births in the last 2 years"): 83.1,
    ("postnatal_check_mother_2days", _W2): 80.3,
}
