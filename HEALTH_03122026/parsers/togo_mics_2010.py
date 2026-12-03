"""Togo MICS 2010 final report (DGSCN) -> tidy health rows.

Official name: "Suivi de la situation des enfants et des femmes - Enquête par
grappes à indicateurs multiples (MICS4) Togo 2010, Rapport final" (MICS4).
Implemented by the Direction Générale de la Statistique et de la
Comptabilité Nationale (DGSCN, now INSEED), Ministère de la Planification,
du Développement et de l'Aménagement du Territoire, with technical and
financial support from UNICEF. Source: the NSO's own file
(www.inseed.tg/contenu/pdf/mics4-final-togo-dgcn-2010.pdf, via its Wayback
`id_` capture; byte-identical to the file INSEED now serves at
inseed.tg/download/2721/); see sources/togo_mics_2010.yaml. Fieldwork 2010
-> period 2010, reference_period "2010", survey_type "mics".

Geography: the 6 "Région" domains (Maritime sans Lomé commune, Plateaux,
Centrale, Kara, Savanes, Lomé commune) -> breakdown `region`.

Read with the shared MICS reader (lang="fr") after _prep normalises the
French title lines ("Tableau CH.2 : ..." -> "Table CH.2: ...") and drops the
letters of the vertical "MICS Togo 2010" page sidebar, which extract as stray
lines or tokens ("To", "g", "o", "2", "010", "S", "C", "I", "M"; "To Total",
"... 3592 C"). MICS4 prints the Total row LAST.

Topic notes: DTP3 is the "DTC 3" column of CH.2 (Penta 3 is a separate,
much lower column); "Toutes" (all vaccinations: the report counts children
who received "toutes les doses de vaccins du PEV"; BCG, polio, DTC, measles,
Penta not included) -> fully_vaccinated_basic, as for the other MICS4
rounds. ARI care sought is "children with suspected pneumonia taken to a
health provider" (CH.7, MICS indicator 3.9). Zinc is the CH.6 "Pilule ou
sirop: Zinc" column.

NOT IN THIS ROUND: neonatal mortality (MICS4 mortality is indirect, IMR and
U5MR only); ORS (CH.4 prints ORS packet and pre-packaged liquid separately,
no "any ORS" column); ORS+zinc, ANC 8+, post-natal checks, health insurance
(not tabulated); demand satisfied by MODERN methods (RH.5 prints only demand
satisfied by any method); low birth weight (NU.11 prints an ESTIMATED share
below 2,500 g for all births, not the share of weighed births); anaemia, HIV
prevalence and maternal mortality (not measured).
"""
from __future__ import annotations

import re

from .mics_report import Col, TableSpec, parse_table, read_mics_pages, to_frame

SURVEY = "Togo MICS 2010"
REFERENCE_PERIOD = "2010"
PERIOD = "2010"
READ_KW: dict = {}

HEADINGS = {"nombre de visites pour soins prénatals": "anc_visits"}
WRAPPED = {"maritime (sans", "maritime (sans lomé", "secondaire et"}
END_PATTERNS: list = []
# letters of the vertical "MICS Togo 2010" page sidebar
SIDEBAR = {"To", "g", "o", "2", "010", "S", "C", "I", "M"}

_W2 = "Women age 15-49 with a live birth in the last 2 years"
_F = dict(sex="female", age_group="15-49")
_MARRIED = "Currently married women age 15-49"
_U5 = "Children under age 5"
_DIA = "Children under age 5 with diarrhoea in the last 2 weeks"
_PNEU = "Children under age 5 with suspected pneumonia in the last 2 weeks"
_ITNC = "Children under age 5 who stayed in the household the night before the survey"
_V = "Children age 12-23 months"

SPECS = [
    # WAZ <-2, <-3, mean, N | HAZ <-2, <-3, mean, N | WHZ <-2, <-3, >+2, mean, N
    TableSpec("NU.1", "État nutritionnel des enfants", 13,
              [Col(0, "underweight", 3), Col(4, "stunting", 7), Col(8, "wasting", 12),
               Col(10, "overweight", 12)],
              population=_U5, age_group="0-59 months"),
    # 0-5m: % exclusive, % predominant, N | 12-15m: % bf, N | 20-23m: % bf, N
    TableSpec("NU.3", "Allaitement au sein", 7, [Col(0, "exclusive_breastfeeding", 2)],
              population="Living children age 0-5 months", age_group="0-5 months"),
    # BCG, Polio birth, 1-3, DTC 1-3, Measles, HepB birth, 1-3, Penta 1-3, Yellow fever,
    # None, All, % card seen, N
    TableSpec("CH.2", "Vaccinations selon des caractéristiques de base", 21,
              [Col(7, "vaccination_dtp3", 20), Col(8, "vaccination_mcv1", 20),
               Col(18, "fully_vaccinated_basic", 20)],
              population=_V, age_group="12-23 months"),
    # ORS or more fluids, ORT, ORT + continued feeding | pill/syrup: antibiotic, anti-motility,
    # zinc, other, unknown | injection: antibiotic, non-antibiotic, unknown | IV, home remedy,
    # other, no treatment, N with diarrhoea
    TableSpec("CH.6", "Thérapie de réhydratation orale avec poursuite", 16,
              [Col(5, "diarrhoea_zinc", 15)], population=_DIA, age_group="0-59 months"),
    # % suspected pneumonia, N | taken to: public / private / other sources (15) | any
    # provider [MICS 3.9], % antibiotics [3.10], N with suspected pneumonia
    TableSpec("CH.7", "Recours au traitement d", 20,
              [Col(17, "ari_care_sought", 19)], population=_PNEU, age_group="0-59 months"),
    # % any net, % LLIN, % ITN [3.12], % ITN or IRS, N households
    TableSpec("CH.11", "Disponibilité de moustiquaires imprégnées", 5,
              [Col(2, "itn_household_ownership", 4)], population="Households"),
    # % spent last night, N | any net, ITN, N | in hh with ITN: % ITN, N
    TableSpec("CH.12", "Enfants ayant dormi sous des moustiquaires", 7,
              [Col(3, "itn_use_children", 4)], population=_ITNC, age_group="0-59 months"),
    # Not using, F.ster, M.ster, IUD, Inj, Implants, Pill, M.condom, F.condom, Diaphragm,
    # LAM, Periodic, Withdrawal, Other, Any modern, Any traditional, Any, N
    TableSpec("RH.4", "Utilisation de contraception", 18,
              [Col(16, "contraceptive_prevalence_any", 17),
               Col(14, "contraceptive_prevalence_modern", 17)],
              population=_MARRIED, **_F),
    # Doctor, Nurse/midwife, Aux. midwife, TBA, CHW, Other, No ANC, Total, % skilled, N
    TableSpec("RH.6", "Couverture des soins prénatals", 10,
              [Col(8, "anc_skilled_provider", 9)], population=_W2, **_F),
    # None, 1, 2, 3, 4+, Missing, Total, N
    TableSpec("RH.7", "Nombre de visites prénatales", 8,
              [Col(4, "anc_4plus_visits", 7)], population=_W2, **_F),
    # Doctor, Nurse/midwife, Aux. midwife, TBA, CHW, Relative/other, No attendant, Other/
    # missing, Total, % skilled, % C-section, N
    TableSpec("RH.9", "Assistance au cours de l", 12,
              [Col(9, "skilled_birth_attendance", 11)], population=_W2, **_F),
    # Public, Private, Home, Other, Missing, Total, % in health facility, N
    TableSpec("RH.10", "Lieu d", 8,
              [Col(6, "facility_delivery", 7)], population=_W2, **_F),
]

FIXES = {
    "CH.12": {
        # a sidebar "2" printed after the last cell
        "Quatrième 98.0 851 51.4 49.5 834 69.8 592 2": "Quatrième 98.0 851 51.4 49.5 834 69.8 592",
    },
}


def ROUND_LINES(lines: list[str]) -> list[str]:
    """"Maritime" / "(sans Lomé <cells>" / "commune)": the region label printed
    over three lines around its cells -> one row (the reader cannot take the
    line above when the group heading sits directly over it)."""
    out, i = [], 0
    while i < len(lines):
        if (lines[i] == "Maritime" and i + 2 < len(lines) and lines[i + 1].startswith("(sans Lomé ")
                and lines[i + 2] in ("commune)", "Commune)")):
            out.append("Maritime (sans Lomé commune)" + lines[i + 1][len("(sans Lomé"):])
            i += 3
            continue
        out.append(lines[i])
        i += 1
    return out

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
    lines / tokens of a vertical page sidebar (SIDEBAR) are dropped."""
    out, prev = [], set()
    side = SIDEBAR
    for lines in pages:
        new, ids = [], set()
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


PARSERS = {"togo_mics_2010": parse}
SOURCE_FILE = ("Togo", "togo_mics_2010_final_report.pdf")
CHECKS = {
    ("underweight", _U5): 16.6,
    ("stunting", _U5): 29.7,
    ("wasting", _U5): 4.8,
    ("overweight", _U5): 1.6,
    ("exclusive_breastfeeding", "Living children age 0-5 months"): 62.4,
    ("vaccination_dtp3", _V): 72.4,
    ("vaccination_mcv1", _V): 68.3,
    ("fully_vaccinated_basic", _V): 43.7,
    ("diarrhoea_zinc", _DIA): 1.5,
    ("ari_care_sought", _PNEU): 32.1,
    ("itn_household_ownership", "Households"): 56.7,
    ("itn_use_children", _ITNC): 57.1,
    ("contraceptive_prevalence_any", _MARRIED): 15.2,
    ("contraceptive_prevalence_modern", _MARRIED): 13.1,
    ("anc_skilled_provider", _W2): 71.6,
    ("anc_4plus_visits", _W2): 54.9,
    ("skilled_birth_attendance", _W2): 59.4,
    ("facility_delivery", _W2): 66.5,
}
