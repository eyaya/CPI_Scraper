"""Chad MICS 2019 final report (INSEED) -> tidy health rows.

Official name: "MICS6-Tchad, 2019, Enquête par grappes à indicateurs
multiples 2019, Rapport des résultats de l'enquête" (INSEED and UNICEF,
January 2021; MICS6). Implemented by the Institut National de la
Statistique, des Etudes Economiques et Démographiques (INSEED) as part of the
Global MICS Programme, with technical and financial support from UNICEF.
Source: INSEED's own file (www.inseed.td/index.php/blog-with-right-sidebar/
document/send/7-documents-et-publications-demographique/401-rapport-mics-
tchad-2019, via its Wayback `id_` capture); see sources/chad_mics_2019.yaml.
Fieldwork May - December 2019 -> period 2019, reference_period "2019",
survey_type "mics".

Geography: the 23 provinces ("Province") -> breakdown `region`.

Read with the shared MICS reader (lang="fr") after _prep normalises the
French title lines. Several tables print their title at the BOTTOM of the
page before the table (TC.6.1, EQ.2.x); ROUND_PAGES moves such a title to
the top of the next page, where the table is printed. Total printed FIRST.
CS.2 and CS.3 print the same national 5-year neonatal rate; it is kept once.

NOT IN THIS ROUND: ANC skilled / 4+ / 8+ (the report states that a CAPI
error made Tables TM.4.1-TM.4.3 impossible to produce); vaccination (the
TC.1.x tables are not published; the annex AV.2A covers only children whose
card was seen - a different population - and is not read); low birth weight
(not tabulated as a share of weighed births); anaemia, HIV prevalence and
maternal mortality (not measured).
"""
from __future__ import annotations

import re

from .mics_report import Col, TableSpec, parse_table, read_mics_pages, to_frame

SURVEY = "Chad MICS 2019"
REFERENCE_PERIOD = "2019"
PERIOD = "2019"
READ_KW: dict = {}

HEADINGS = {
    "province": "region",
    "fréquentation scolaire a": "school_attendance",
    "religion du chef de menage": "religion",
    "religin duchef de menage": "religion",          # sic (TM.3.1, TM.6.2)
}
WRAPPED = {"actuellement marié / en", "a une difficulté", "pas de difficultés", "autres religions (à"}
END_PATTERNS: list = [r"^.*\|\s?page \d+$"]
SIDEBAR: set = set()

_W2 = "Women age 15-49 with a live birth in the last 2 years"
_F = dict(sex="female", age_group="15-49")
_MARRIED = "Currently married women age 15-49"
_U5 = "Children under age 5"
_MORT = "Births in the 5-year period preceding the survey"
_DIA = "Children under age 5 with diarrhoea in the last 2 weeks"
_ARI = "Children under age 5 with symptoms of ARI in the last 2 weeks"
_ITNC = "Children under age 5 who stayed in the household the night before the survey"

SPECS = [
    # No method, F.ster, M.ster, IUD, Inj, Implants, Pill, M.condom, F.condom, Diaphragm,
    # LAM, Morning-after pill, Periodic, Withdrawal, Other, Missing, Any modern, Any
    # traditional, Any, N
    TableSpec("TM.3.1", "Utilisation de la contraception (Actuellement mari", 20,
              [Col(18, "contraceptive_prevalence_any", 19),
               Col(16, "contraceptive_prevalence_modern", 19)],
              population=_MARRIED, **_F),
    # Unmet (x3), Met (x3), Demand (x3), N, % satisfied any, % satisfied modern, N with need
    TableSpec("TM.3.3", "Besoin et demande en matière de contraception", 13,
              [Col(11, "fp_demand_satisfied_modern", 12)], population=_MARRIED, **_F),
    # Public, Private, Home, Other, Missing, Total, % in health facility, N
    TableSpec("TM.6.1", "Lieu de l", 8, [Col(6, "facility_delivery", 7)], population=_W2, **_F),
    # Doctor, Nurse/midwife, Matron/aide, Trained TBA, Untrained TBA, CHW, Relative, Other,
    # None, Total, % skilled, C-section (before, after, total), N
    TableSpec("TM.6.2", "Assistance à l", 15,
              [Col(10, "skilled_birth_attendance", 14)], population=_W2, **_F),
    # Check in facility/home, PNC visit: same day, 1 day, 2 days, 3-6 days, after 1st week,
    # none, DK, Total, % post-natal check, N
    TableSpec("TM.8.2", "Examens de santé post-natals des nouveau-nés", 11,
              [Col(9, "postnatal_check_newborn_2days", 10)],
              population="Last live births in the last 2 years"),
    # (as TM.8.2 without the DK column)
    TableSpec("TM.8.7", "Examens de santé post-natals des mères", 10,
              [Col(8, "postnatal_check_mother_2days", 9)], population=_W2, **_F),
    # NN, PNN, IMR, CMR, U5MR (five-year period)
    TableSpec("CS.2", "Mortalité de la petite enfance par caractéristiques socio", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")], population=_MORT),
    TableSpec("CS.3", "Mortalité de la petite enfance par caractéristiques démo", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")], population=_MORT),
    # ORS packet, ORS liquid, Any ORS, RHF, ORS or RHF, Zinc, ORS and zinc, additional
    # fluids: rice water, carrot, cereal, guava leaf, fluids, N
    TableSpec("TC.3.3", "Solutions de réhydration orale", 13,
              [Col(2, "diarrhoea_ors", 12), Col(5, "diarrhoea_zinc", 12), Col(6, "diarrhoea_ors_zinc", 12)],
              population=_DIA, age_group="0-59 months"),
    # Public, Private, CHW, Other, A health facility or provider, No advice; % antibiotics,
    # N with ARI | antibiotic source x5, N given antibiotics
    TableSpec("TC.5.1", "Recherche de soins et traitement antibiotique", 14,
              [Col(4, "ari_care_sought", 7)], population=_ARI, age_group="0-59 months"),
    # % any net, % ITN, avg any, avg ITN, % net per 2 persons any, ITN, N households
    TableSpec("TC.6.1", "Possession de moustiquaires par les ménages", 7,
              [Col(1, "itn_household_ownership", 6)], population="Households"),
    # % spent night, N | % any net, % ITN, N | in hh with ITN: % ITN, N
    TableSpec("TC.6.7", "Enfants ayant dormi sous une moustiquaire", 7,
              [Col(3, "itn_use_children", 4)], population=_ITNC, age_group="0-59 months"),
    # 0-5m: % exclusive, % predominant, N | 12-15m: % bf, N | 20-23m: % bf, N
    TableSpec("TC.7.3", "Statut d", 7, [Col(0, "exclusive_breastfeeding", 2)],
              population="Living children age 0-5 months", age_group="0-5 months"),
    # WAZ: <-2, <-3, mean, N | HAZ: <-2, <-3, mean, N | WHZ: <-2, <-3, >+2, >+3, mean, N
    TableSpec("TC.8.1", "Etat nutritionnel des enfants", 14,
              [Col(0, "underweight", 3), Col(4, "stunting", 7), Col(8, "wasting", 13),
               Col(10, "overweight", 13)],
              population=_U5, age_group="0-59 months"),
    # % with health insurance, N | among insured: mutual, employer, social security,
    # private, other, N insured
    TableSpec("EQ.2.1W", "Couverture d", 8,
              [Col(0, "health_insurance_coverage", 1)], population="Women age 15-49", **_F),
    TableSpec("EQ.2.1M", "Couverture d", 8,
              [Col(0, "health_insurance_coverage", 1)], population="Men age 15-49",
              sex="male", age_group="15-49"),
    TableSpec("EQ.2.2", "Couverture d", 8,
              [Col(0, "health_insurance_coverage", 1)], population="Children age 5-17", age_group="5-17"),
    TableSpec("EQ.2.3", "Couverture d", 8,
              [Col(0, "health_insurance_coverage", 1)], population=_U5, age_group="0-59 months"),
]

FIXES = {
    "CS.3": {
        # heading over two lines, its footnote letter glued to the second
        "Intervalle avec la naissance": "Intervalle avec la naissance précédente",
        "précédenteb": None,
    },
    "EQ.2.2": {
        # the last cell (0) printed on the label line below
        "0.0 519 - - - - -": "Animiste 0.0 519 - - - - - 0",
        "Animiste 0": None,
    },
    "TM.3.3": {
        # "Mesmedje/massalat" wrapped after the slash
        "Mesmedje 21.3 3.9 25.1 0.9 1.6 2.5 22.2 5.4 27.6 75 * * 21":
            "Mesmedje/massalat 21.3 3.9 25.1 0.9 1.6 2.5 22.2 5.4 27.6 75 * * 21",
        "/massalat": None,
    },
    "TM.6.2": {
        "8+ visites": None,           # a category printed with no figures
        # the Total cell printed on the line below the row
        "Pas de difficultés 2.4 32.3 4.4 8.1 27.0 1.5 20.2 1.6 2.6 47.1 0.4 0.7 1.1 7628":
            "Pas de difficultés 2.4 32.3 4.4 8.1 27.0 1.5 20.2 1.6 2.6 100.0 47.1 0.4 0.7 1.1 7628",
        "100.0": None,
    },
    "TM.8.2": {
        # label printed between the cells and a cell broken over two lines ("(5," / "5)")
        "(19.6) (3.5) (5, (0.0) (5.3) (0.0) (85.7) (0.0) 100.0 (19.6) 32":
            "Autre/NSP/Manquant (19.6) (3.5) (5.5) (0.0) (5.3) (0.0) (85.7) (0.0) 100.0 (19.6) 32",
        ("Autre/NSP/Manquant", 1): None,
        "5)": None,
        "(32.2) (6.7) (5, (4.7) (0.0) (4.9) (78.4) (0.0) 100.0 (33.6) 47":
            "Autres religions (32.2) (6.7) (5.3) (4.7) (0.0) (4.9) (78.4) (0.0) 100.0 (33.6) 47",
        "Autres religions": None,
        "3)": None,
    },
    "TC.5.1": {
        # heading over two lines with a footnote letter
        "Difficultés Fonctionnelles": "Difficultés fonctionnelles de la mère",
        "de la mère D": None,
        # religion label printed below its cells, at the top of the next page
        "* * * * * * * 31 * * * * * 4": "Sans religion * * * * * * * 31 * * * * * 4",
        "Sans religion": None,
    },
}
_NUMS = re.compile(r"^[\d(*-][\d.,()*\s-]*$")


def ROUND_LINES(lines: list[str]) -> list[str]:
    """Religion rows printed with their label BELOW the figures (TC.6.1,
    EQ.2.3): "86.3 82.8 ..." / "Animiste" -> "Animiste 86.3 82.8 ..."."""
    out, i, inrel = [], 0, False
    while i < len(lines):
        l = lines[i]
        if l.startswith("Religion du chef de"):
            inrel = True
            out.append(l)
            i += 1
            continue
        if l.startswith("La catégorie «"):     # a note naming a "caractéristique" below the rows
            i += 1
            continue
        if inrel and l in ("ménage", "menage") and out and out[-1] == "Religion du chef de":
            out[-1] = "Religion du chef de ménage"
            i += 1
            continue
        nxt = lines[i + 1] if i + 1 < len(lines) else ""
        if inrel and _NUMS.match(l) and nxt and not _NUMS.match(nxt) and not re.search(r"\d", nxt) \
                and nxt.lower() not in HEADS_LOWER:
            out.append(f"{nxt} {l}")
            i += 2
            continue
        inrel = False if not _NUMS.match(l) else inrel
        out.append(l)
        i += 1
    return out


HEADS_LOWER = {"indice de bien-être", "indice de bien-être économique", "ethnie du chef de ménage"}


def ROUND_PAGES(pages: list[list[str]]) -> list[list[str]]:
    """A table title printed at the bottom of a page (no data row after it)
    whose table starts on the next, untitled page -> moved to that page."""
    out = [list(p) for p in pages]
    for i in range(len(out) - 1):
        idx = [k for k, l in enumerate(out[i]) if l.startswith("Table ") and re.match(r"^Table \S+: ", l)]
        if not idx:
            continue
        k = idx[-1]
        after = out[i][k + 1:]
        has_row = any(re.search(r"\d+(?:\.\d+)?\s+\d+(?:\.\d+)?\s+\d", l) for l in after)
        nxt_titled = any(re.match(r"^Table \S+: ", l) for l in out[i + 1][:5])
        if not has_row and not nxt_titled and any(l.startswith(("Total ", "Ensemble ")) for l in out[i + 1]):
            out[i + 1] = [out[i][k]] + out[i + 1]
            out[i] = out[i][:k] + out[i][k + 1:]
    # an untitled page that starts with table rows continues the last table of the page before
    last = None
    for i, p in enumerate(out):
        titles = [re.match(r"^Table (\S+?):", l) for l in p]
        titles = [m.group(1) for m in titles if m]
        lead = [l for l in p[:3] if l.strip()]
        if not titles and last and lead and _ROWISH.match(lead[0]):
            out[i] = [f"Table {last} (cont\x27d)"] + p
        elif titles:
            last = titles[-1]
        elif lead and not _ROWISH.match(lead[0]):
            last = None
    return out


_ROWISH = re.compile(r"^.*?(?:\S+\s+){0,6}?[-(]?\d[\d.]*\)?(?:\s+[-(*]?[\d.]*\)?\*?){2,}$")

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
    # CS.2 and CS.3 both print the same national 5-year rate: keep it once (from CS.2)
    recs = [r for r in recs if not (r["table_ref"] == "Table CS.3" and r["breakdown"] == "total")]
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD, survey_type="mics")


PARSERS = {"chad_mics_2019": parse}
SOURCE_FILE = ("Chad", "chad_mics_2019_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_any", _MARRIED): 8.1,
    ("contraceptive_prevalence_modern", _MARRIED): 6.7,
    ("fp_demand_satisfied_modern", _MARRIED): 17.4,
    ("facility_delivery", _W2): 27.2,
    ("skilled_birth_attendance", _W2): 47.2,
    ("postnatal_check_newborn_2days", "Last live births in the last 2 years"): 27.0,
    ("postnatal_check_mother_2days", _W2): 25.9,
    ("neonatal_mortality_rate", _MORT): 33.0,
    ("diarrhoea_ors", _DIA): 17.4,
    ("diarrhoea_zinc", _DIA): 20.5,
    ("diarrhoea_ors_zinc", _DIA): 10.4,
    ("ari_care_sought", _ARI): 17.6,
    ("itn_household_ownership", "Households"): 65.8,
    ("itn_use_children", _ITNC): 54.3,
    ("exclusive_breastfeeding", "Living children age 0-5 months"): 16.2,
    ("underweight", _U5): 29.2,
    ("stunting", _U5): 37.8,
    ("wasting", _U5): 13.9,
    ("overweight", _U5): 2.3,
    ("health_insurance_coverage", "Women age 15-49"): 0.3,
}
