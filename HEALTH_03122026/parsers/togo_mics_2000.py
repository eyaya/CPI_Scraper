"""Togo MICS 2000 final report (Direction de la Statistique) -> tidy health rows.

Official name: "Bilan de fin de décennie - Rapport des objectifs du Sommet
mondial pour les enfants, Rapport final MICS2" (Togo, décembre 2000; MICS2).
Implemented by the Direction de la Statistique (Ministère du Plan, de
l'Aménagement du Territoire, de l'Habitat et de l'Urbanisme; now INSEED) in
collaboration with the Unité de Recherche Démographique (URD) of the
Université de Lomé, with technical and financial support from UNICEF.
Source: the NSO's own file (www.inseed.tg/contenu/pdf/rapport-final-tg-mics-
2-2000.pdf, via its Wayback `id_` capture; byte-identical to the file INSEED
now serves at inseed.tg/download/2743/); see sources/togo_mics_2000.yaml.
Fieldwork 2000 -> period 2000, reference_period "2000", survey_type "mics".

Geography: the 6 regions as printed (Lomé, Maritime, Plateaux, Centrale,
Kara, Savanes) -> breakdown `region`.

MICS2 numbers tables by chapter ("[Tab.22 ] Tableau 9.1 :" + the title on the
next line), prints the Total row LAST ("TOTAL", "Ensemble Togo") and often
prints a region or age label on its own line above or below its figures;
misplaced labels and misprints are repaired in FIXES (typography only). The
report also reprints tables from the 1998 DHS (EDST-II: mortality, Table 5.x;
nutritional status, Table 8.1); those are NOT MICS figures and are not read.

Topic notes and populations as printed: exclusive breastfeeding is for
children 0-3 months (Table 8.2; no 0-5 months figure); ORS is "sachet ou
paquet SRO" (9.2); ARI care sought is "taken to an appropriate provider"
among children with ARI (9.4); "Toutes vaccinations" (9.1; BCG, DTC 1-3,
Polio 0-3, measles) -> fully_vaccinated_basic; ANC and delivery tables are
for women with a birth IN THE LAST YEAR (11.3, 11.4).

NOT IN THIS ROUND: stunting / wasting / underweight and mortality (only the
EDST-II 1998 tables are reprinted); ITN use (9.7 prints treated nets among
children who slept under a net, not the share of all children); ITN
household ownership, zinc, ANC 4+, facility delivery, post-natal checks,
demand satisfied, insurance (not tabulated); low birth weight (8.5 does not
state that the 15.5% is among weighed births: 34.6% were weighed, base = all
births); anaemia, HIV prevalence and maternal mortality (not measured).
"""
from __future__ import annotations

import re

from .mics_report import Col, TableSpec, parse_table, read_mics_pages, to_frame

SURVEY = "Togo MICS 2000"
REFERENCE_PERIOD = "2000"
PERIOD = "2000"
READ_KW: dict = {}

HEADINGS = {"niveau d'instruction": "education"}
WRAPPED = {"programme non", "secondaire &"}
END_PATTERNS: list = []
SIDEBAR: set = set()

_V = "Children age 12-23 months"
_DIA = "Children under age 5 with diarrhoea in the last 2 weeks"
_ARI = "Children under age 5 with ARI in the last 2 weeks"
_MARRIED = "Currently married women age 15-49"
_F = dict(sex="female", age_group="15-49")
_W1 = "Women age 15-49 with a live birth in the last year"

SPECS = [
    # 0-3m: % exclusive, N | 6-9m: % complementary, N | 12-15m: % bf, N | 20-23m: % bf, N |
    # children 0-59 m: N unweighted, N weighted
    TableSpec("8.2", "", 10, [Col(0, "exclusive_breastfeeding", 1)],
              population="Living children age 0-3 months", age_group="0-3 months"),
    # BCG, DTC1-3, Polio 0-3, Measles, All, None, % with card, N
    TableSpec("9.1", "", 13,
              [Col(3, "vaccination_dtp3", 12), Col(8, "vaccination_mcv1", 12),
               Col(9, "fully_vaccinated_basic", 12)],
              population=_V, age_group="12-23 months"),
    # % diarrhoea, N | breast milk, gruel, home solution, ORS packet, other milk, water,
    # recommended/acceptable treatment, no treatment, N with diarrhoea
    TableSpec("9.2", "", 11, [Col(5, "diarrhoea_ors", 10)], population=_DIA, age_group="0-59 months"),
    # % ARI, N | hospital, dispensary, health centre, village health, SMI/PMI, mobile clinic,
    # private doctor, traditional healer, other | appropriate providers, N with ARI
    TableSpec("9.4", "", 13, [Col(11, "ari_care_sought", 12)], population=_ARI, age_group="0-59 months"),
    # None, Any modern, Any traditional, Any, N
    TableSpec("11.1", "", 5,
              [Col(3, "contraceptive_prevalence_any", 4), Col(1, "contraceptive_prevalence_modern", 4)],
              population=_MARRIED, **_F),
    # Doctor, Nurse/midwife, Aux. midwife, TBA, Other, No one, Total, % medical personnel, N
    TableSpec("11.3", "", 9, [Col(7, "anc_skilled_provider", 8)], population=_W1, **_F),
    # None, Doctor, Midwife, Aux. midwife, TBA, Relative/friend, Other, Total, % skilled, N
    TableSpec("11.4", "Répartition", 10, [Col(8, "skilled_birth_attendance", 9)], population=_W1, **_F),
]

FIXES = {
    "9.2": {
        # "1 9.3": a space inside the first cell
        "Plateaux 1 9.3 797 49.0 38.9 9.2 9.4 2.3 78.5 96.2 3.8 154":
            "Plateaux 19.3 797 49.0 38.9 9.2 9.4 2.3 78.5 96.2 3.8 154",
    },
}
_NUMS = re.compile(r"^[\d(][\d.,()*\s-]*$")


def ROUND_LINES(lines: list[str]) -> list[str]:
    """MICS2 typography: a row label printed on its own line ABOVE its figures
    ("Kara" / "28.8 42 ...") -> one row; "20 ,4" -> "20.4"; the national row
    "Ensemble Togo" -> "Ensemble" (the reader's Total label)."""
    out: list[str] = []
    i = 0
    while i < len(lines):
        l = re.sub(r"(?<=\d) ,(?=\d)", ".", lines[i])
        l = re.sub(r"^Ensemble Togo(?= )", "Ensemble", l)
        nxt = lines[i + 1] if i + 1 < len(lines) else ""
        if (l and nxt and _NUMS.match(nxt) and not _NUMS.match(l) and not re.search(r"\d$", l)
                and (l[:1].isupper() or l[:1].isdigit()) and _norm_lbl(l) not in FR_HEADINGS and _norm_lbl(l) not in HEADINGS
                and not l.startswith(("Table", "Source", "Rapport"))):
            out.append(f"{l} {nxt}")
            i += 2
            continue
        out.append(l)
        i += 1
    return out


def _norm_lbl(s: str) -> str:
    return re.sub(r"\s+", " ", s.replace("’", "'")).strip().lower()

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
    "fréquentation scolaire": "school_attendance",
    "age de l'enfant": "age",
    "âge de l'enfant": "age",
    "age de la femme": "age",
    "âge de la femme": "age",
    "nombre de visites prénatales": "anc_visits",
}

# French MICS footnotes / notes / sources that end a table body (non-row lines only)
FR_END_PATTERNS = [
    r"^Indicateur\b",
    r"^\d{1,3}$",          # footnote number or page number on its own line
    r"^[A-H]$",            # footnote letter on its own line
    r"^\(\s?\*?\s?\)\s?:",  # "(*): Basé sur ...", "(): ..."
    r"^Source\s?:",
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
        if sum(bool(re.search(r"\.{5,}", l)) for l in lines) >= 5:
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
    ends = FR_END_PATTERNS + END_PATTERNS
    recs: list[dict] = []
    for spec in specs:
        recs.extend(parse_table(pages, spec, heads, WRAPPED, FIXES.get(spec.table), ends))
    return recs




def parse(local_path: str):
    recs = parse_pages(local_path, SPECS)
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD, survey_type="mics")


PARSERS = {"togo_mics_2000": parse}
SOURCE_FILE = ("Togo", "togo_mics_2000_final_report.pdf")
CHECKS = {
    ("exclusive_breastfeeding", "Living children age 0-3 months"): 22.9,
    ("vaccination_dtp3", _V): 56.6,
    ("vaccination_mcv1", _V): 56.7,
    ("fully_vaccinated_basic", _V): 40.8,
    ("diarrhoea_ors", _DIA): 13.0,
    ("ari_care_sought", _ARI): 29.6,
    ("contraceptive_prevalence_any", _MARRIED): 25.7,
    ("contraceptive_prevalence_modern", _MARRIED): 9.3,
    ("anc_skilled_provider", _W1): 72.9,
    ("skilled_birth_attendance", _W1): 48.6,
}
