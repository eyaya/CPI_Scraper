"""Togo MICS 2006 final report (DGSCN) -> tidy health rows.

Official name: "Enquête par grappes à indicateurs multiples (MICS3) Togo
2006, Rapport final" ("Suivi de la situation des enfants et des femmes",
MICS3). Implemented by the Direction Générale de la Statistique et de la
Comptabilité Nationale (DGSCN, now INSEED) with technical and financial
support from UNICEF. Source: the UNICEF MICS copy (FALLBACK): the NSO's own
file (www.inseed.tg/contenu/pdf/rapport-final-tg-mics-3-2006.pdf, also served
live as inseed.tg/download/2739/) is an abridged 234-page edition whose
table annex (printed pp. 83-200: all HH/CM/NU/CH/RH tables) is MISSING - its
"TABLEAUX" divider page is followed directly by the CP/HA tables. The full
304-page report is read from UNICEF's file (mics-surveys-prod S3 bucket, via
its Wayback `id_` capture of 2022-01-24); see sources/togo_mics_2006.yaml.
Fieldwork 2006 -> period 2006, reference_period "2006", survey_type "mics".

Geography: the 6 "Région" domains (Lomé commune, Maritime sans Lomé commune,
Plateaux, Centrale, Kara, Savanes) -> breakdown `region`.

MICS3 prints the Total row LAST and a "Caractéristiques" header line. Table
CH.2 prints two pages with the same title (children 12-23 months, then
18-29 months); ROUND_LINES tags the 18-29 page so the reader reads only the
12-23 table. NU.1 prints "% below -3 SD" BEFORE "% below -2 SD". "Tous"
(CH.2) is "all eight doses" (BCG, DTC 1-3, Polio 1-3, measles; report
summary) -> fully_vaccinated_basic. ARI care sought is "children with
suspected pneumonia taken to a public or private provider" (CH.6, MICS
indicator 23). The RH.1 caption says "femmes âgées de 15-59 ans" - a misprint
(the women's questionnaire covers 15-49, Table HH.4); the population is kept
as "Currently married women age 15-49". The sex value "Feminin" is printed
without its accent; the module sets sex = female for it.

NOT IN THIS ROUND: neonatal mortality (MICS3 mortality is indirect, CM.1);
ORS (CH.4 prints ORS from packet and pre-packaged ORS separately, no "any
ORS" column); zinc, ANC 4+/8+, post-natal checks, demand satisfied, health
insurance (not tabulated); low birth weight (NU.8 prints an ESTIMATED share
for all births, not the share of weighed births below 2,500 g); anaemia, HIV
prevalence and maternal mortality (not measured).
"""
from __future__ import annotations

import re

from .mics_report import Col, TableSpec, parse_table, read_mics_pages, to_frame

SURVEY = "Togo MICS 2006"
REFERENCE_PERIOD = "2006"
PERIOD = "2006"
READ_KW: dict = {}

HEADINGS = {
    "niveau d'éducation de la femme": "education",
    "effectif des enfants vivants": "living_children",
    "inde de richesse (quintiles)": "wealth_quintile",   # sic (RH.3)
}
WRAPPED: set = set()
END_PATTERNS: list = [r"^\*+\s?MICS\b", r"^\*+\s?(?:Indicateur|OMD)\b"]
SIDEBAR: set = set()

_W2 = "Women age 15-49 with a live birth in the last 2 years"
_F = dict(sex="female", age_group="15-49")
_MARRIED = "Currently married women age 15-49"
_U5 = "Children under age 5"
_PNEU = "Children under age 5 with suspected pneumonia in the last 2 weeks"
_ITNC = "Children under age 5 who stayed in the household the night before the survey"
_V = "Children age 12-23 months"

SPECS = [
    # WAZ <-3, <-2 | HAZ <-3, <-2 | WHZ <-3, <-2, >+2 | N
    TableSpec("NU.1", "Malnutrition infantile", 8,
              [Col(1, "underweight", 7), Col(3, "stunting", 7), Col(5, "wasting", 7),
               Col(6, "overweight", 7)],
              population=_U5, age_group="0-59 months"),
    # 0-3m: % excl, N | 0-5m: % excl, N | 6-9m: % bm+solid, N | 12-15m: % bf, N | 20-23m: % bf, N
    TableSpec("NU.3", "Allaitement maternel", 10, [Col(2, "exclusive_breastfeeding", 3)],
              population="Living children age 0-5 months", age_group="0-5 months"),
    # BCG, DTC1-3, Polio 0-3, Measles, All, None, % with card, N
    TableSpec("CH.2", "Vaccinations selon les caractéristiques contextuelles", 13,
              [Col(3, "vaccination_dtp3", 12), Col(8, "vaccination_mcv1", 12),
               Col(9, "fully_vaccinated_basic", 12)],
              population=_V, age_group="12-23 months"),
    # % suspected pneumonia, N | public: hospital, health centre, health post, village
    # auxiliary, other public, mobile | private: hospital/clinic, mobile, other private,
    # pharmacy | other: relative/friend, shop, traditional, other | public or private [23], N
    TableSpec("CH.6", "Recherche de soins pour des cas de pneumonie", 19,
              [Col(17, "ari_care_sought", 18)], population=_PNEU, age_group="0-59 months"),
    # % any net, % ITN, N households
    TableSpec("CH.10", "Disponibilité de moustiquaires imprégnées", 3,
              [Col(1, "itn_household_ownership", 2)], population="Households"),
    # any net, ITN, untreated, DK if treated, DK if slept, did not sleep, N
    TableSpec("CH.11", "Enfants dormant dans un lit avec moustiquaire", 7,
              [Col(1, "itn_use_children", 6)], population=_ITNC, age_group="0-59 months"),
    # None, F.ster, M.ster, Pill, IUD, Inj, Implants, M.condom, F.condom, Diaphragm, LAM,
    # Periodic, Withdrawal, Total, Any modern, Any traditional, Any, N
    TableSpec("RH.1", "Utilisation de la contraception", 18,
              [Col(16, "contraceptive_prevalence_any", 17),
               Col(14, "contraceptive_prevalence_modern", 17)],
              population=_MARRIED, **_F),
    # Doctor, Nurse/midwife, Aux. midwife, Midwife, Med. assistant, TBA, CHW, Relative,
    # Other, No ANC, Total, % skilled, N
    TableSpec("RH.3", "Prestataires de soins prénatals", 13,
              [Col(11, "anc_skilled_provider", 12)], population=_W2, **_F),
    # Doctor, Nurse/midwife, Aux. midwife, TBA, CHW, Relative, Other, None, Total, % skilled,
    # % in health facility, N
    TableSpec("RH.5", "Assistance pendant l", 12,
              [Col(9, "skilled_birth_attendance", 11), Col(10, "facility_delivery", 11)],
              population=_W2, **_F),
]

FIXES: dict = {}


def ROUND_LINES(lines: list[str]) -> list[str]:
    """CH.2 prints a second page with the same title for children 18-29 months:
    tag its title so the 12-23 months table is a run of its own."""
    if (lines and lines[0].startswith("Table CH.2: ")
            and any("enfants de 18-29 mois" in l for l in lines[1:4])):
        return [lines[0] + " (18-29 mois)"] + lines[1:]
    return lines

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

_TITLE = re.compile(r"^(?:\[\s*Tab[^\]]*\]\s*)?(?:Tableau|TABLEAU|Table)\s+([A-Z]{1,4}\s?\.?\s?[\dA-Za-z.-]*?)\s*:\s*(.*)$")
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
    for r in recs:                      # "Feminin" printed without its accent
        if r["breakdown"] == "sex" and r["breakdown_value"].lower() == "feminin":
            r["sex"] = "female"
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD, survey_type="mics")


PARSERS = {"togo_mics_2006": parse}
SOURCE_FILE = ("Togo", "togo_mics_2006_final_report.pdf")
CHECKS = {
    ("underweight", _U5): 26.0,
    ("stunting", _U5): 23.7,
    ("wasting", _U5): 14.3,
    ("overweight", _U5): 2.9,
    ("exclusive_breastfeeding", "Living children age 0-5 months"): 28.4,
    ("vaccination_dtp3", _V): 65.0,
    ("vaccination_mcv1", _V): 63.1,
    ("fully_vaccinated_basic", _V): 49.2,
    ("ari_care_sought", _PNEU): 22.7,
    ("itn_household_ownership", "Households"): 40.2,
    ("itn_use_children", _ITNC): 38.4,
    ("contraceptive_prevalence_any", _MARRIED): 16.8,
    ("contraceptive_prevalence_modern", _MARRIED): 11.1,
    ("anc_skilled_provider", _W2): 84.1,
    ("skilled_birth_attendance", _W2): 62.0,
    ("facility_delivery", _W2): 62.9,
}
