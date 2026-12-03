"""Burkina Faso MICS 2006 final report (INSD) -> tidy health rows.

Official name: "Enquête par grappes à indicateurs multiples (MICS3) 2006,
Rapport final" (Burkina Faso, MICS3). Implemented by the Institut National de
la Statistique et de la Démographie (INSD), with financial and technical
support from UNICEF. Source: INSD's own file (www.insd.bf/contenu/
enquetes_recensements/enquete_mics/MICS3_BF_RAPPORT_FINAL.pdf, via its
Wayback `id_` capture); see sources/burkina_faso_mics_2006.yaml. Fieldwork
2006 -> period 2006, reference_period "2006", survey_type "mics".

Geography: the report tabulates by milieu de résidence (urban / rural), age,
education and wealth quintile only - there are NO regional rows.

Read with the shared MICS reader (lang="fr") after _prep normalises the
French title lines ("Tableau CH6 :", "Tableau RH.5 :"). MICS3 prints the
Total row LAST. A suppressed cell is printed "x" (fewer than 25 unweighted
cases); ROUND_LINES turns it into "*" so it is not emitted. NU.1 prints
"% below -2 SD" before "% below -3 SD". "Toutes vaccinations" (CH.2; BCG,
DTC 3, Polio 3, measles) -> fully_vaccinated_basic. ARI care sought is
"children with suspected pneumonia taken to an appropriate provider" (CH6,
MICS indicator 23). The "personnel qualifié" columns of RH3 / RH.5 include
the "accoucheuse auxiliaire / matrone" column, as printed.

NOT IN THIS ROUND: neonatal mortality (MICS3 mortality is indirect, CM.1);
ORS (CH.4 prints ORS packet and pre-packaged ORS separately, no "any ORS"
column); zinc, ANC 4+, post-natal checks, health insurance (not tabulated);
demand satisfied (RH2 prints demand satisfied by any method only); low birth
weight (NU.8 prints an ESTIMATED share for all births); anaemia, HIV
prevalence and maternal mortality (not measured).
"""
from __future__ import annotations

import re

from .mics_report import Col, TableSpec, parse_table, read_mics_pages, to_frame

SURVEY = "Burkina Faso MICS 2006"
REFERENCE_PERIOD = "2006"
PERIOD = "2006"
READ_KW: dict = {}

HEADINGS = {
    "quintiles de bien-être": "wealth_quintile",
    "niveau d'instruction de la": "education",
    "niveau d'instruction de la mère": "education",
    "niveau d'instruction du chef de ménage": "household_head_education",
    "nombre d'enfants en vie**": "living_children",
    "nombre d'enfants en vie": "living_children",
}
WRAPPED = {"secondaire ou", "le plus"}
END_PATTERNS: list = [r"^\*+\s?[Ii]ndicateur\b", r"^\*+\s?MICS\b"]
SIDEBAR: set = set()

_W2 = "Women age 15-49 with a live birth in the last 2 years"
_F = dict(sex="female", age_group="15-49")
_MARRIED = "Currently married women age 15-49"
_U5 = "Children under age 5"
_PNEU = "Children under age 5 with suspected pneumonia in the last 2 weeks"
_ITNC = "Children under age 5 who stayed in the household the night before the survey"
_V = "Children age 12-23 months"

SPECS = [
    # WAZ <-2, <-3 | HAZ <-2, <-3 | WHZ <-2, <-3, >+2 | N
    TableSpec("NU.1", "Malnutrition infantile", 8,
              [Col(0, "underweight", 7), Col(2, "stunting", 7), Col(4, "wasting", 7),
               Col(6, "overweight", 7)],
              population=_U5, age_group="0-59 months"),
    # 0-3m: % excl, N | 0-5m: % excl, N | 6-9m: % bm+solid, N | 12-15m: % bf, N | 20-23m: % bf, N
    TableSpec("NU.3", "Allaitement maternel", 10, [Col(2, "exclusive_breastfeeding", 3)],
              population="Living children age 0-5 months", age_group="0-5 months"),
    # BCG, DTC1-3, Polio 0-3, Measles, All, None, % with card, N
    TableSpec("CH.2", "Vaccinations selon les caractéristiques sociodémographiques", 13,
              [Col(3, "vaccination_dtp3", 12), Col(8, "vaccination_mcv1", 12),
               Col(9, "fully_vaccinated_basic", 12)],
              population=_V, age_group="12-23 months"),
    # % ARI, N | CMA, CSPS, dispensary, pharmacy depot, other public, relative/friend, shop,
    # informal vendor | appropriate provider [23], N with suspected pneumonia
    TableSpec("CH6", "Recherche de soins pour présomption", 12,
              [Col(10, "ari_care_sought", 11)], population=_PNEU, age_group="0-59 months"),
    # % any net, % ITN [36], N households
    TableSpec("CH.10", "Pourcentage de ménages avec au moins une moustiquaire", 3,
              [Col(1, "itn_household_ownership", 2)], population="Households"),
    # any net, ITN, untreated, DK if treated, DK if slept, did not sleep, N
    TableSpec("CH.11", "Enfants dormant sous une moustiquaire", 7,
              [Col(1, "itn_use_children", 6)], population=_ITNC, age_group="0-59 months"),
    # None, F.ster, Pill, IUD, Inj, Implants, Condom, Diaphragm, LAM, Periodic, Withdrawal,
    # Other, Any modern, Any traditional, Any, N   (16 cells printed)
    TableSpec("RH.1", "Utilisation de contraceptifs", 16,
              [Col(14, "contraceptive_prevalence_any", 15),
               Col(12, "contraceptive_prevalence_modern", 15)],
              population=_MARRIED, **_F),
    # Doctor, Midwife, Nurse, Aux. midwife/matron, TBA, CHW, No one, Total, % skilled, N
    TableSpec("RH3", "Personnel dispensant les soins prénatals", 10,
              [Col(8, "anc_skilled_provider", 9)], population=_W2, **_F),
    # Doctor, Midwife, Nurse, Aux. midwife/matron, TBA, CHW, Relative, Other/DK, None, Total,
    # % skilled, % in health facility, N
    TableSpec("RH.5", "Assistance pendant l", 13,
              [Col(10, "skilled_birth_attendance", 12), Col(11, "facility_delivery", 12)],
              population=_W2, **_F),
]

FIXES = {
    "CH6": {
        # "Secondaire ou plus" printed around its cells, the cells split over two lines
        "Secondaire ou x x x x x x x x": None,
        "4.6 222 * 10": "Secondaire ou plus 4.6 222 * * * * * * * * * 10",
        "plus": None,
        # ten suppressed cells printed for nine columns
        "Le plus riche 2.3 848 * * * * * * * * * * 20": "Le plus riche 2.3 848 * * * * * * * * * 20",
    },
}


def ROUND_LINES(lines: list[str]) -> list[str]:
    """A suppressed cell printed "x" -> "*"."""
    return [re.sub(r"(?<!\S)x(?!\S)", "*", l) if re.search(r"\d", l) or re.fullmatch(r"[x\s]+", l) else l
            for l in lines]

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
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD, survey_type="mics")


PARSERS = {"burkina_faso_mics_2006": parse}
SOURCE_FILE = ("Burkina_Faso", "burkina_faso_mics_2006_final_report.pdf")
CHECKS = {
    ("underweight", _U5): 37.4,
    ("stunting", _U5): 34.6,
    ("wasting", _U5): 23.1,
    ("overweight", _U5): 3.9,
    ("exclusive_breastfeeding", "Living children age 0-5 months"): 6.8,
    ("vaccination_dtp3", _V): 78.5,
    ("vaccination_mcv1", _V): 75.3,
    ("fully_vaccinated_basic", _V): 66.8,
    ("ari_care_sought", _PNEU): 38.5,
    ("itn_household_ownership", "Households"): 23.3,
    ("itn_use_children", _ITNC): 9.6,
    ("contraceptive_prevalence_any", _MARRIED): 17.4,
    ("contraceptive_prevalence_modern", _MARRIED): 13.3,
    ("anc_skilled_provider", _W2): 85.0,
    ("skilled_birth_attendance", _W2): 53.5,
    ("facility_delivery", _W2): 50.5,
}
