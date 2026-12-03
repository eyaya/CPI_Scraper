"""Guinea MICS 2016 final report (INS) -> tidy health rows.

Official name: "Enquête par grappes à indicateurs multiples (MICS, 2016),
Rapport final" (Guinée, INS 2017; MICS5). Implemented by the Institut
National de la Statistique (INS), Ministère du Plan et de la Coopération
Internationale, as part of the Global MICS Programme, with technical support
from UNICEF. Source: INS's own file, served live at www.stat-guinee.org/
images/Documents/Publications/INS/rapports_enquetes/Rapport_MICS_2016.pdf
(page "Rapports d'enquêtes"); see sources/guinea_mics_2016.yaml. Fieldwork
3 August - 15 November 2016 -> period 2016, reference_period "2016",
survey_type "mics".

Geography: the 8 administrative regions ("Région administrative": Boké,
Conakry, Faranah, Kankan, Kindia, Labé, Mamou, N'Zérékoré) -> `region`.

Read with the shared MICS reader (lang="fr") after _prep normalises the
French title lines ("Tableau NU.2 (suite): ..." continuation pages
included). Total printed FIRST ("Ensemble"; "Total" in RH.10/RH.11).

Topic notes: "Toutes" (CH.2, footnote a: BCG, Polio 3, Penta 3, measles) ->
fully_vaccinated_basic; DTP3 = Penta 3. CH.7 prints a single ORS column
("Sachet SRO (ORASEL)") -> diarrhoea_ors. The "personnel qualifié" of RH.7 /
RH.10 includes the "Agent Technique de Santé (ATS)" column, as printed. CM.2
and CM.3 print the same national 5-year neonatal rate; it is kept once. The
maternal mortality ratio is read from the one-line statement under Table
RH.20 ("Rapport de mortalité maternelle 550", sisterhood method, 7 years
preceding the survey, no CI printed).

NOT IN THIS ROUND: low birth weight (NU.1 prints an ESTIMATED share below
2,500 g for all last births); demand satisfied by MODERN methods (RH.6 prints
only demand satisfied by any method); ANC 8+, health insurance (not
tabulated); anaemia and HIV prevalence (not measured).
"""
from __future__ import annotations

import re

from .mics_report import Col, TableSpec, parse_table, read_mics_pages, to_frame

SURVEY = "Guinea MICS 2016"
REFERENCE_PERIOD = "2016"
PERIOD = "2016"
READ_KW: dict = {}

HEADINGS = {"région administrative": "region", "région naturelle": "natural_region",
            "age de la mère": "mother_age", "âge de la mère": "mother_age"}
WRAPPED: set = set()
END_PATTERNS: list = [r"^\[\w{1,2}(?:,\s?\w{1,2})*\]\s"]
SIDEBAR: set = set()
_NUMS = re.compile(r"^[\d(*-][\d.,()*\s-]*$")
_AGE = re.compile(r"^(?:\d+-\d+|Moins de \d+|\d+\+?|\d+ ou plus) (?:mois|ans)$")


def ROUND_LINES(lines: list[str]) -> list[str]:
    """Guinea MICS5 typography: an age label printed on its own line above its
    figures ("0-11 mois" / "13.4 4.9 ...") -> one row; a stray "100.0" (a Total
    cell) printed on a group heading line is dropped; a running-text line naming
    the "caractéristiques" below a table (it would be taken for the header) is
    dropped."""
    out, i = [], 0
    while i < len(lines):
        l = re.sub(r"^(\D+?) 100\.0$", r"\1", lines[i])
        nxt = lines[i + 1] if i + 1 < len(lines) else ""
        if _AGE.match(l) and _NUMS.match(nxt):
            out.append(f"{l} {nxt}")
            i += 2
            continue
        if len(l) > 60 and re.search(r"caract[ée]ristiques", l) and not re.search(r"\d", l):
            i += 1
            continue
        out.append(l)
        i += 1
    return out

_W2 = "Women age 15-49 with a live birth in the last 2 years"
_F = dict(sex="female", age_group="15-49")
_MARRIED = "Currently married women age 15-49"
_U5 = "Children under age 5"
_MORT = "Births in the 5-year period preceding the survey"
_MMR = "Live births in the 7 years preceding the survey"
_DIA = "Children under age 5 with diarrhoea in the last 2 weeks"
_ARI = "Children under age 5 with symptoms of ARI in the last 2 weeks"
_ITNC = "Children under age 5 who stayed in the household the night before the survey"
_V = "Children age 12-23 months"

SPECS = [
    # NN, PNN, IMR, CMR, U5MR (five-year period)
    TableSpec("CM.2", "Quotients de mortalité de la petite enfance par caractéristiques socio", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")], population=_MORT),
    TableSpec("CM.3", "Quotients de mortalité de la petite enfance par caractéristiques", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")], population=_MORT),
    # WAZ: <-2, <-3, mean, N | HAZ: <-2, <-3, mean, N | WHZ: <-2, <-3, >+2, mean, N
    TableSpec("NU.2", "État nutritionnel des enfants", 13,
              [Col(0, "underweight", 3), Col(4, "stunting", 7), Col(8, "wasting", 12),
               Col(10, "overweight", 12)],
              population=_U5, age_group="0-59 months"),
    # 0-5m: % exclusive, % predominant, N | 12-15m: % bf, N | 20-23m: % bf, N
    TableSpec("NU.4", "Allaitement", 7, [Col(0, "exclusive_breastfeeding", 2)],
              population="Living children age 0-5 months", age_group="0-5 months"),
    # BCG, Polio birth, 1-3, IPV, Penta 1-3, Measles, Yellow fever, All [a], None, card, N
    TableSpec("CH.2", "Vaccinations par caractéristiques de base", 15,
              [Col(8, "vaccination_dtp3", 14), Col(9, "vaccination_mcv1", 14),
               Col(11, "fully_vaccinated_basic", 14)],
              population=_V, age_group="12-23 months"),
    # ORS packet | home fluids: sugar-salt water, groundnut milk, carrot juice, rice water,
    # tea, any RHF | ORS or RHF | zinc tablets, syrup, any zinc | ORS and zinc, N
    TableSpec("CH.7", "Solutions de réhydratation orale", 13,
              [Col(0, "diarrhoea_ors", 12), Col(10, "diarrhoea_zinc", 12), Col(11, "diarrhoea_ors_zinc", 12)],
              population=_DIA, age_group="0-59 months"),
    # Public, Private, Other, A health facility or provider, No advice, % antibiotics, N |
    # antibiotic source x4, N given antibiotics
    TableSpec("CH.10", "Recherche de soins et traitement antibiotique", 12,
              [Col(3, "ari_care_sought", 6)], population=_ARI, age_group="0-59 months"),
    # any net, ITN, LLIN | per 2 persons: any, ITN, LLIN | IRS, ITN or IRS, ITN/2 or IRS, N
    TableSpec("CH.14", "Disponibilité de moustiquaires imprégnées", 10,
              [Col(1, "itn_household_ownership", 9)], population="Households"),
    # % spent night, N | any net, ITN, LLIN, ITN or IRS, N | in hh with ITN: % ITN, N
    TableSpec("CH.18", "Enfants ayant dormi sous moustiquaires", 9,
              [Col(3, "itn_use_children", 6)], population=_ITNC, age_group="0-59 months"),
    # No method, Injectable, Implant, Pill, LAM, Periodic, Other, Not stated, Any modern,
    # Any traditional, Any, N
    TableSpec("RH.5", "Utilisation de la contraception", 12,
              [Col(10, "contraceptive_prevalence_any", 11),
               Col(8, "contraceptive_prevalence_modern", 11)],
              population=_MARRIED, **_F),
    # Doctor, Nurse, Midwife, ATS, Matron, TBA, No ANC, Total, % skilled, N
    TableSpec("RH.7", "Couverture des soins prénatals", 10,
              [Col(8, "anc_skilled_provider", 9)], population=_W2, **_F),
    # Visits: none, 1, 2, 3, 4+, not stated, Total | first visit: none, 1st trimester, 4-5,
    # 6-7, 8+, DK, Total | N, median month, N with ANC
    TableSpec("RH.8", "Nombre de consultations prénatales", 17,
              [Col(4, "anc_4plus_visits", 14)], population=_W2, **_F),
    # Doctor, Nurse, Midwife, ATS, Matron, TBA, Relative, Not stated, None, Total, % skilled,
    # C-section (before, after, total), N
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

FIXES: dict = {}

_MMR_RE = re.compile(r"^(?:Rapport|Ratio) de mortalité maternelle[\[\]\d, a-e]*?\s(\d{2,4})$")


def _mmr(path: str) -> list[dict]:
    """The MMR printed on one line under Table RH.20 (no CI)."""
    pages = _prep(read_mics_pages(path, lang="fr", **READ_KW))
    found, intable = [], False
    for lines in pages:
        for l in lines:
            if l.startswith("Table "):
                intable = l.startswith("Table RH.20:")
            if intable and (m := _MMR_RE.match(l)):
                found.append(float(m.group(1)))
    if len(found) != 1:
        raise ValueError(f"Table RH.20: maternal mortality ratio line not found once: {found}")
    return [{"topic": "maternal_mortality_ratio", "population": _MMR, "sex": "female",
             "age_group": "15-49", "breakdown": "total", "breakdown_label": "Total",
             "breakdown_value": "Total", "geography": "Total country", "value": found[0],
             "unit": "per_100000_live_births", "ci_low": None, "ci_high": None, "base_n": None,
             "flag": "", "table_ref": "Table RH.20", "series_code": "RH.20:mmr"}]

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
_SUITE = re.compile(r"^(?:\[\s*Tab[^\]]*\]\s*)?(?:Tableau|TABLEAU|Table)\s+([A-Z]{1,4}\s?\.?\s?\d[\dA-Za-z.-]*)\s*\(\s*suite\s*\)\s*:")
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
            ms = _SUITE.match(l)
            if ms:                          # "Tableau NU.1 (suite): ..." -> continuation
                tid = re.sub(r"\s+", "", ms.group(1))
                l = f"Table {tid} (cont\x27d)"
                ids.add(tid)
            m = None if ms else _TITLE.match(l)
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
    # a total reprinted on a continuation page is kept once (it must carry the same value)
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
    recs = out + _mmr(local_path)
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD, survey_type="mics")


PARSERS = {"guinea_mics_2016": parse}
SOURCE_FILE = ("Guinea", "guinea_mics_2016_final_report.pdf")
CHECKS = {
    ("neonatal_mortality_rate", _MORT): 20.0,
    ("underweight", _U5): 18.3,
    ("stunting", _U5): 32.4,
    ("wasting", _U5): 8.1,
    ("overweight", _U5): 4.0,
    ("exclusive_breastfeeding", "Living children age 0-5 months"): 35.2,
    ("vaccination_dtp3", _V): 39.6,
    ("vaccination_mcv1", _V): 42.9,
    ("fully_vaccinated_basic", _V): 26.3,
    ("diarrhoea_ors", _DIA): 34.3,
    ("diarrhoea_zinc", _DIA): 27.5,
    ("diarrhoea_ors_zinc", _DIA): 16.3,
    ("ari_care_sought", _ARI): 29.6,
    ("itn_household_ownership", "Households"): 83.8,
    ("itn_use_children", _ITNC): 67.9,
    ("contraceptive_prevalence_any", _MARRIED): 8.7,
    ("contraceptive_prevalence_modern", _MARRIED): 7.8,
    ("anc_skilled_provider", _W2): 84.3,
    ("anc_4plus_visits", _W2): 50.6,
    ("skilled_birth_attendance", _W2): 62.7,
    ("facility_delivery", _W2): 57.2,
    ("postnatal_check_newborn_2days", "Last live births in the last 2 years"): 63.5,
    ("postnatal_check_mother_2days", _W2): 57.4,
    ("maternal_mortality_ratio", _MMR): 550.0,
}
