"""Tunisia MICS 2018 final report (INS) -> tidy health rows.

Official name: "Enquête par grappes à indicateurs multiples (MICS6) Tunisie
2018, Rapport des résultats de l'enquête" (MICS6). Conducted by the Institut
National de la Statistique (INS) in 2017-2018 in close collaboration with the
sector ministries, as part of the Global MICS Programme, with technical and
financial support from UNICEF (citation: "Institut National de la Statistique
et UNICEF, 2019").
Source: no INS-hosted copy of the MICS6 report found (the Wayback CDX index of
ins.tn and ins.nat.tn holds the MICS4 report, the MICS6 launch press release
and the MICS 2023 booklet, but no MICS6 report); the report is read from
UNICEF's MICS copy (version of 2022-03-23) via its Wayback `id_` capture - the
UNICEF MICS FALLBACK; see sources/tunisia_mics_2018.yaml. Fieldwork March -
May 2018 -> period 2018, reference_period "2018", survey_type "mics". Report in
French: read with lang="fr".

Geography: the report's 7 "régions" (District Tunis, Nord-Est, Nord-Ouest,
Centre-Est, Centre-Ouest, Sud-Est, Sud-Ouest) are statistical regions grouping
the 24 governorates (the first-level unit), so they are kept as breakdown
`zone`, not `region`.

TC.1.2 (12-23 months): DTP3 = DTCoq-Hib 3, MCV1 = measles-rubella 1, full
basic; (24-35 months): basic antigens and all antigens of the national
schedule. Tunisia has no malaria programme indicators (no ITN tables). CS.2
and CS.3 print the same national 5-year neonatal rate: kept once (CS.2).
French typography that clashes with the shared reader is neutralised before
the tables are located (_prepare). No figure is changed.

NOT IN THIS ROUND: ITN indicators (not collected), anaemia, HIV prevalence and
maternal mortality (not measured).
"""
from __future__ import annotations

import re

from .mics_report import (HEADINGS as _SHARED_HEADINGS, MICS_HEADINGS, Col, TableSpec, parse_table,
                          read_mics_pages, to_frame)

SURVEY = "Tunisia MICS 2018"
REFERENCE_PERIOD = "2018"
PERIOD = "2018"

HEADINGS = {
    "rang dans la fratrie": "birth_order",
    "répondant du questionnaire enfant de moins de 5 ans": "respondent",
    "répondant du questionnaire 5-17 ans": "respondent",
    "répondant du questionnaire": "respondent",
    "difficultés fonctionnelles (âge 18-49ans)": "functional_difficulty",
    "difficultés fonctionnelles (18-49ans)": "functional_difficulty",
    "difficultés fonctionnelles (âge 2-17ans)": "functional_difficulty",
    "difficultés fonctionnelles (âge 2-4ans)": "functional_difficulty",
    "difficultés fonctionnelles (âge 5-17ans)": "functional_difficulty",
    'difficultés fonctionnelles (2-4 ans) [a]': 'functional_difficulty',
    'difficultés fonctionnelles (5-17 ans)': 'functional_difficulty',
    'difficultés fonctionnelles (2-4 ans)': 'functional_difficulty',
    'difficultés fonctionnelles (2-17 ans)': 'functional_difficulty',
    "difficultés fonctionnelles de l'enfant (2-4 ans)": 'functional_difficulty',
    'difficultés fonctionnelles de la mère (18-49 ans)': 'functional_difficulty',
    'situation matrimoniale': 'marital_status',
    'état matrimonial': 'marital_status',
    'fréquentation scolaire': 'school_attendance',
    "niveau d'instruction de l'enfant": 'education',
    "l'âge de la mère à la naissance": 'mother_age',
    'lieu de résidence': 'residence',
    'intervalle avec la naissance précédente b': 'birth_interval',
    'intervalle intergénésique précédent': 'birth_interval',
    'intervalle avec la naissance antérieure': 'birth_interval',
    "age à l'accouchement de la mère": 'mother_age',
    "âge à l'accouchement de la mère": 'mother_age',
    'age de la mère': 'mother_age',
    "type d'établissement de santé": 'place_of_delivery',
    'sexe des nouveau-nés': 'sex',
    'sexe du nouveau-né': 'sex',
    'sexe du chef de ménage': 'household_head_sex',
    'difficultés fonctionnelles de la mère (âge 18-49 ans)': 'functional_difficulty',
    "difficultés fonctionnelles de l'enfant (âge 2-4 ans)": 'functional_difficulty',
    'difficultés fonctionnelles (âge 2-17 ans)': 'functional_difficulty',
    'difficultés fonctionnelles (âge 5-17 ans)': 'functional_difficulty',
    'difficultés fonctionnelles (âge 2-4 ans)': 'functional_difficulty',
    "groupe d'âge": 'age',
    'ordre de naissance': 'birth_order',
    "age de la mère à l'accouchement": 'mother_age',
    "lieu d'accouchement": 'place_of_delivery',
    'age à la naissance': 'mother_age',
    'religion du chef de ménage': 'religion',
    'groupe ethnique du chef de ménage': 'ethnicity',
    "difficultés fonctionnelles de l'enfant (âge 2-4 ans)a": 'functional_difficulty',
    'age de la mère (en années)': 'mother_age',
    'âge de la mère (en années)': 'mother_age',
    "niveau d'instruction du chef du ménage": 'household_head_education',
    'sexe du chef du ménage': 'household_head_sex',
    'taille du ménage': 'household_size',
    'nombre de membres du ménage': 'household_size',
    "niveau d'instruction de la mère/gardienne": 'education',
    "niveau d'instruction de la mère/ gardienne": 'education',
    "statut d'interview de la mère": 'mother_interview_status',
    'intervalle avec la naissance précédenteb': 'birth_interval',
    'rang de naissance la plus récente': 'birth_order',
    'sexe de la naissance la plus récente': 'sex',
    'lieu de la naissance la plus récente': 'place_of_delivery',
    "lieu d'accouchement de la naissance la plus récente": 'place_of_delivery',
    "type d'accouchement de la naissance la plus récente": 'delivery_type',
    'âge à la naissance la plus récente': 'mother_age',
    'age à la naissance la plus récente': 'mother_age',
    'nombre de consultations prénatales': 'anc_visits',
    'âge à la mère à la naissance la plus récente': 'mother_age',
    'âge de la mère à la naissance la plus récente': 'mother_age',
    'instruction de la femme': 'education',
    "instruction de l'homme": 'education',
    'instruction u chef de ménage': 'household_head_education',
    'instruction du chef du ménage': 'household_head_education',
    "age de l'enfant": 'age',
    "âge de l'enfant": 'age',
    "groupe d'âges": 'age',
    'âge de la mère': 'mother_age',
    'ethnie du chef de ménage': 'ethnicity',
    "groupe d'âge (ans)": 'age',
    'âge (ans)': 'age',
    "groupe d'âge de la mère à la naissance (ans)": 'mother_age',
    'age de la mère à la naissance (ans)': 'mother_age',
    'âge de la mère à la naissance (ans)': 'mother_age',
    "groupe d'âge de l'enfant": 'age',
    "groupe d'âge (en mois)": 'age',
    "groupe d'âge de la mère": 'mother_age',
    "groupe d'âge de la mère à la naissance": 'mother_age',
    'intervalle avec la naissance précédente (ans)': 'birth_interval',
    "instruction": "education",
    "instruction de la mère": "education",
    "instruction du chef de ménage": "household_head_education",
    "indice de richesse": "wealth_quintile",
    "quintile de richesse": "wealth_quintile",
    "région": "zone",
    "niveau d'instruction": "education",
    "niveau d'instruction de la mère": "education",
    "niveau d'instruction de la femme": "education",
    "niveau d'instruction de l'homme": "education",
    "niveau d'instruction du chef de ménage": "household_head_education",
    "quintile de l'indice de richesse": "wealth_quintile",
    "quintiles de l'indice de richesse": "wealth_quintile",
    "indice de bien-être économique": "wealth_quintile",
    "sexe": "sex",
    "sexe de l'enfant": "sex",
    "age": "age",
    "âge": "age",
    "age (en mois)": "age",
    "âge (en mois)": "age",
    "age en mois": "age",
    "âge en mois": "age",
    "age de la mère à la naissance": "mother_age",
    "âge de la mère à la naissance": "mother_age",
    "rang de naissance": "birth_order",
    "intervalle avec la naissance précédente": "birth_interval",
    "lieu de l'accouchement": "place_of_delivery",
    "type d'accouchement": "delivery_type",
    "nombre d'enfants vivants": "living_children",
    "statut matrimonial": "marital_status",
    "nombre de visites prénatales": "anc_visits",
    "difficultés fonctionnelles (18-49 ans)": "functional_difficulty",
    "difficultés fonctionnelles (âge 18-49 ans)": "functional_difficulty",
    "difficultés fonctionnelles de la mère": "functional_difficulty",
    "difficultés fonctionnelles de l'enfant": "functional_difficulty",
    "difficultés fonctionnelles": "functional_difficulty",
}
WRAPPED = {"secondaire ou", "pré-primaire ou", "autre principale personne en", "a des difficultés", "n'a aucune difficulté", "pas de difficulté"}
REGIONS: set = set()
TYPO = {r"\)\(": ") ("}      # glued bracketed cells "(100.0)(95.4)"
END_PATTERNS = [r"^\d{1,3}\s*\|\s*Page", r"^Page\s*\d+", r"^.*\|\s*Page\s*\d+\s*$"]

_W2 = "Women age 15-49 with a live birth in the last 2 years"
_F = dict(sex="female", age_group="15-49")
_MARRIED = "Currently married women age 15-49"
_U5 = "Children under age 5"
_LBW = "Last live births in the last 2 years with a reported birth weight"
_NMR = "Births in the 5-year period preceding the survey"
_DIA = "Children under age 5 with diarrhoea in the last 2 weeks"
_ARI = "Children under age 5 with symptoms of ARI in the last 2 weeks"
_EBF = "Living children age 0-5 months"
_V12 = dict(population="Children age 12-23 months", age_group="12-23 months")
_V24 = dict(population="Children age 24-35 months", age_group="24-35 months")

SPECS = [
    # Pas de méthode, F.ster, M.ster, DIU, Inj, Implants, Pilule, condom M, F, Diaphragme,
    # mousse, MAMA, abst. périodique, retrait, autre, any modern, any trad., any [1], N
    TableSpec("TM.3.1", "Utilisation de la contraception", 19,
              [Col(17, "contraceptive_prevalence_any", 18), Col(15, "contraceptive_prevalence_modern", 18)],
              population=_MARRIED, **_F),
    # Besoins non satisfaits (x3), satisfaits (x3), demande (x3), CPR any, modern, N,
    # % satisfaite toute méthode, méthodes modernes [1], N avec besoin
    TableSpec("TM.3.3", "Besoins en matière de contraception", 15,
              [Col(13, "fp_demand_satisfied_modern", 14)], population=_MARRIED, **_F),
    # Médecin, Inf./SF, Acc. trad., Pas de soins, Total, % qualifié [1], N
    TableSpec("TM.4.1", "Couverture des soins prénatals", 7,
              [Col(5, "anc_skilled_provider", 6)], population=_W2, **_F),
    # Visites: aucune, 1-3, 4+ [1], 5+, 6+, 8+ [2] | mois: pas de visite, <4, 4-5, 6-7, 8+,
    # NSP, Total | N, mois médian, N avec visite
    TableSpec("TM.4.2", "Nombre de consultations prénatales", 16,
              [Col(2, "anc_4plus_visits", 13), Col(5, "anc_8plus_visits", 13)], population=_W2, **_F),
    # Public, Privé, Domicile, Total, % établissement [1], N
    TableSpec("TM.6.1", "Lieu de l", 6, [Col(4, "facility_delivery", 5)], population=_W2, **_F),
    # Médecin, Inf./SF, Acc. trad., Parent/ami, Total, % qualifiée [1], césarienne x3 [2], N
    TableSpec("TM.6.2", "Assistance à l", 10,
              [Col(5, "skilled_birth_attendance", 9)], population=_W2, **_F),
    # % pesés: carte, mère, total [1], N | % < 2500 g: carte, mère, total, N pesés
    TableSpec("TM.7.1", "Enfants pesés à la naissance", 8,
              [Col(6, "low_birth_weight", 7)], population=_LBW),
    # Examen avant la sortie [A], visite: même jour, 1 jour, 2 jours, 3-6 jours, après la 1re
    # semaine, pas d'examen, Total, % EPN [1], N
    TableSpec("TM.8.2", "Examens de santé post-natals des nouveau-nés", 10,
              [Col(8, "postnatal_check_newborn_2days", 9)],
              population="Last live births in the last 2 years"),
    TableSpec("TM.8.7", "Examens de santé post-natals des mères", 10,
              [Col(8, "postnatal_check_mother_2days", 9)], population=_W2, **_F),
    # NN, PNN, IMR, CMR, U5MR (5 years)
    TableSpec("CS.2", "Mortalité des enfants par caractéristiques socio-", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")], population=_NMR),
    TableSpec("CS.3", "Mortalité des enfants par caractéristiques socio d", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")], population=_NMR),
    # 12-23 m: BCG, VPO 1-3, VPI 1-2, 3 doses de polio, DTCoq-Hib 1-3, HepB 0-3, PCV 1-4,
    # Rota 1-2, HepA 1-2, RR1 (MCV1), Complète de base [A], cartes, cartes vues, N |
    # 24-35 m: RR2, DTC4, Complète de base, Toutes [D] (national schedule), cartes, vues, N
    TableSpec("TC.1.2", "Vaccinations par caractéristiques de base", 34,
              [Col(9, "vaccination_dtp3", 26), Col(22, "vaccination_mcv1", 26),
               Col(23, "fully_vaccinated_basic", 26)], **_V12),
    TableSpec("TC.1.2", "Vaccinations par caractéristiques de base", 34,
              [Col(29, "fully_vaccinated_basic", 33), Col(30, "fully_vaccinated_national", 33)], **_V24),
    # Liquide d'un paquet, tout prêt, SRO [1], LMR, SRO ou LMR, Zinc, SRO et zinc [2], N
    TableSpec("TC.3.3", "Traitement de la diarrhée par solutions", 8,
              [Col(2, "diarrhoea_ors", 7), Col(5, "diarrhoea_zinc", 7), Col(6, "diarrhoea_ors_zinc", 7)],
              population=_DIA, age_group="0-59 months"),
    # Conseil: Public, Privé, ASC, Autre, Etablissement/prestataire [1], Pas de conseil;
    # % antibiotiques [2], N | source: Public, Privé, ASC, Autre, Etablissement, N
    TableSpec("TC.5.1", "Recherche de soins et traitement antibiotique", 14,
              [Col(4, "ari_care_sought", 7)], population=_ARI, age_group="0-59 months"),
    # 0-5 m: % exclusive [1], % predominant [2], N | 12-15 m: %, N | 20-23 m: %, N
    TableSpec("TC.7.3", "Statut d", 7, [Col(0, "exclusive_breastfeeding", 2)],
              population=_EBF, age_group="0-5 months"),
    # WAZ <-2, <-3, mean, N | HAZ <-2, <-3, mean, N | WHZ <-2, <-3, >+1, >+2, >+3, mean, N
    TableSpec("TC.8.1", "Etat nutritionnel des enfants", 15,
              [Col(0, "underweight", 3), Col(4, "stunting", 7), Col(8, "wasting", 14),
               Col(11, "overweight", 14)], population=_U5, age_group="0-59 months"),
    # % assurance [1], N | among insured: 4-5 schemes, N insured
    TableSpec("EQ.2.1W", "Couverture d", 8, [Col(0, "health_insurance_coverage", 1)],
              population="Women age 15-49", **_F),
    TableSpec("EQ.2.1M", "Couverture d", 8, [Col(0, "health_insurance_coverage", 1)],
              population="Men age 15-49", sex="male", age_group="15-49"),
    TableSpec("EQ.2.2", "Couverture d", 8, [Col(0, "health_insurance_coverage", 1)],
              population="Children age 5-17", age_group="5-17"),
    TableSpec("EQ.2.3", "Couverture d", 8, [Col(0, "health_insurance_coverage", 1)],
              population=_U5, age_group="0-59 months"),
]

CONT = {"CS.3"}
FIXES: dict = {}

# ---------------------------------------------------------------- page preparation
# French MICS reports clash with the shared reader in a few typographic ways;
# the pages are prepared here before the tables are located. Labels are put
# back together and markup normalised; no figure is changed.
_TITLE = re.compile(r"^Table(?:au)?\s+[A-Z]{1,3}\.?\s?\d[\w.]*(?:\s?[WM])?\s*(?:\((?:suite|Suite|SUITE)[^)]*\)\s*)?:")
_ROW = re.compile(r"(?:\s\(?-?\d+(?:\.\d+)?\)?|\s\*|\s-){3,}$")
_ELIDED = re.compile(r"^([A-Z])'(?=[a-zà-ÿ])")
_LEADER = re.compile(r"[^\w\s]{5,}\s*\d*$")
_SUPPRESSED = re.compile(r"(?<=\s)\(\s?\*\s?\)")
_SOFT = re.compile(r"^(\D*?[^\W\d_])­\s*((?:\s\(?-?[\d*].*)?)$")
_BARE = re.compile(r"^\(?-?[\d*][\d.]*\)?(?:\s+(?:\(?-?[\d*][\d.]*\)?|na|-))+$")
_LABEL_NUMS = re.compile(r"^(.*?(?:[^\W\d_)]|[^\W\d_]-|/))((?:\s+(?:\(?-?[\d*][\d.]*\)?|na|-))+)$")


def _curly(m: re.Match) -> str:
    return m.group(1) + "’"


def _norm_title(l: str) -> str:
    """"Tableau RH.10 (suite 1) : Assistance ..." -> "Table RH.10: Assistance ... (suite 1)"
    (the shared reader prefers an exact "Table <id>: <title>" when titles share a prefix)."""
    m = re.match(r"^Table(?:au)?\s+([A-Z]{1,3})\.?\s?(\d[\w.]*?)(\s?[WM])?\s*(\((?:suite|Suite|SUITE)[^)]*\))?\s*:\s*(.*)$", l)
    if not m:
        return l
    code, num, sfx, suite, rest = m.groups()
    rest = rest.strip()
    s2 = re.search(r"\s*(\((?:suite|Suite|SUITE)[^)]*\))\s*$", rest)
    if s2 and not suite:
        suite, rest = s2.group(1), rest[:s2.start()]
    rest = re.sub(r"[^\w\s]{5,}\s*\d*$", "", rest).strip()
    t = f"Table {code}.{num}{(sfx or '').strip()}: {rest}"
    return f"{t} {suite.lower()}" if suite else t


def _glue(a: str, b: str) -> str:
    if a.endswith("-"):
        for c in (a + b, a[:-1] + b, a + b.capitalize()):
            if c.replace("’", "'") in REGIONS:
                return c
        return a + b if b[:1].isupper() else a[:-1] + b
    return f"{a} {b}"


def _is_label(l: str, hmap: dict) -> bool:
    return (bool(l) and not _ROW.search(l) and not _TITLE.match(l)
            and l.replace("’", "'").lower() not in hmap)


def _join_soft_hyphens(lines: list[str]) -> list[str]:
    """A row label broken by a soft hyphen takes its lower-case tail from the line below."""
    out: list[str] = []
    i = 0
    while i < len(lines):
        l = lines[i]
        m = _SOFT.match(l)
        if m and i + 1 < len(lines) and re.match(r"^[a-zà-ÿ][^\d]*$", lines[i + 1]):
            out.append(f"{m.group(1)}{lines[i + 1]}{m.group(2)}")
            i += 2
            continue
        out.append(l.replace("­", "-") if l.endswith("­") else l)
        i += 1
    return out


def _join_bare_rows(lines: list[str], hmap: dict) -> list[str]:
    """A numbers-only line takes the label line above it ("Cuvette-" / numbers /
    "ouest"), plus the line below when the halves make a known region name, or
    the upper half ends in "-" or "/" or the lower half starts in lower case."""
    out: list[str] = []
    i = 0
    while i < len(lines):
        l = lines[i]
        if _BARE.match(l) and out and _is_label(out[-1], hmap):
            above = out.pop()
            below = lines[i + 1] if i + 1 < len(lines) else ""
            two = _glue(above, below) if _is_label(below, hmap) else None
            if two and (two.replace("’", "'") in REGIONS or re.search(r"[-/]$", above)
                        or below[:1].islower() or above.replace("’", "'").lower() in WRAPPED):
                out.append(f"{two} {l}")
                i += 2
                continue
            out.append(f"{above} {l}")
        else:
            out.append(l)
        i += 1
    return out


def _join_label_below(lines: list[str], hmap: dict) -> list[str]:
    """In the tables listed in LABEL_BELOW the label of a row is printed on the
    line BELOW its numbers ("31 34 66 50 112" / "Total"): put it back in front."""
    out: list[str] = []
    i = 0
    while i < len(lines):
        l = lines[i]
        nxt = lines[i + 1] if i + 1 < len(lines) else ""
        if _BARE.match(l) and _is_label(nxt, hmap):
            out.append(f"{nxt} {l}")
            i += 2
            continue
        out.append(l)
        i += 1
    return out


def _join_down(lines: list[str]) -> list[str]:
    """A row whose label is a WRAPPED prefix takes the label tail printed below it."""
    out: list[str] = []
    i = 0
    while i < len(lines):
        m = _LABEL_NUMS.match(lines[i])
        nxt = lines[i + 1] if i + 1 < len(lines) else ""
        if (m and m.group(1).replace("’", "'").lower() in WRAPPED
                and re.match(r"^[^\d(]*$", nxt) and nxt and not _TITLE.match(nxt)
                and nxt.replace("’", "'").lower() not in HEADINGS
                and (nxt[:1].islower() or nxt[:1] in "/(+" or m.group(1).endswith(("-", "/")))):
            out.append(f"{_glue(m.group(1), nxt)}{m.group(2)}")
            i += 2
            continue
        out.append(lines[i])
        i += 1
    return out


def _join_headings(lines: list[str]) -> list[str]:
    """A group heading printed over up to four short lines becomes one line; a
    heading carrying a lower-case footnote letter ("... de la mèrea") loses it."""
    hmap = {**_SHARED_HEADINGS, **MICS_HEADINGS, **HEADINGS}
    lines = [l[:-1] if (re.search(r"[^\W\d_][a-f]$", l) and not _ROW.search(l)
                        and l.replace("’", "'").lower() not in hmap
                        and l[:-1].replace("’", "'").lower() in hmap) else l for l in lines]
    out, i = [], 0
    while i < len(lines):
        for w in (4, 3, 2):
            grp = lines[i:i + w]
            if len(grp) == w and not any(_ROW.search(g) for g in grp):
                text = re.sub(r"\s+", " ", " ".join(grp)).replace("’", "'")
                if text.lower() in HEADINGS:
                    out.append(text)
                    i += w
                    break
        else:
            out.append(lines[i])
            i += 1
    return out


def _prepare(raw: list[list[str]]) -> list[list[str]]:
    hmap = {**_SHARED_HEADINGS, **MICS_HEADINGS, **HEADINGS}
    out: list[list[str]] = []
    for lines in raw:
        if (sum(1 for l in lines if _LEADER.search(l)) >= 5
                or sum(1 for l in lines if re.match(r"^(?:LISTE DES )?TABLEAU\s", l)) >= 3):
            out.append([])                  # list of tables / contents
            continue
        new = []
        for l in lines:
            l = _SUPPRESSED.sub("*", _ELIDED.sub(_curly, l))
            for a, b in TYPO.items():
                l = re.sub(a, b, l)
            if _TITLE.match(l):
                l = _norm_title(l)
            new.append(l)
        new = _join_headings(_join_soft_hyphens(new))
        if any(l.startswith(f"Table {t}:") for t in globals().get("LABEL_BELOW", ()) for l in new[:8]):
            new = _join_label_below(new, hmap)
        new = _join_down(_join_bare_rows(new, hmap))
        page: list[str] = []
        for l in new:                       # one table title per page for the shared reader
            if _TITLE.match(l) and any(_TITLE.match(x) for x in page):
                out.append(page)
                page = []
            page.append(l)
        out.append(page)
    return out


def _read(spec_list, pages):
    recs = []
    for spec in spec_list:
        got = parse_table(pages, spec, HEADINGS, WRAPPED, FIXES.get((spec.table, spec.title), FIXES.get(spec.table)),
                          END_PATTERNS)
        if spec.table in CONT or (spec.table, spec.title) in CONT:
            got = [r for r in got if r["breakdown"] != "total"]   # Total printed again
        recs.extend(got)
    return recs


def parse(local_path: str):
    pages = _prepare(read_mics_pages(local_path, lang="fr"))
    recs = _read(SPECS, pages)
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD, survey_type="mics")


PARSERS = {"tunisia_mics_2018": parse}
SOURCE_FILE = ("Tunisia", "tunisia_mics_2018_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_any", "Currently married women age 15-49"): 50.7,
    ("contraceptive_prevalence_modern", "Currently married women age 15-49"): 44.3,
    ("fp_demand_satisfied_modern", "Currently married women age 15-49"): 62.8,
    ("anc_skilled_provider", "Women age 15-49 with a live birth in the last 2 years"): 95.3,
    ("anc_4plus_visits", "Women age 15-49 with a live birth in the last 2 years"): 84.1,
    ("anc_8plus_visits", "Women age 15-49 with a live birth in the last 2 years"): 37.4,
    ("facility_delivery", "Women age 15-49 with a live birth in the last 2 years"): 99.7,
    ("skilled_birth_attendance", "Women age 15-49 with a live birth in the last 2 years"): 99.5,
    ("low_birth_weight", "Last live births in the last 2 years with a reported birth weight"): 7.4,
    ("postnatal_check_newborn_2days", "Last live births in the last 2 years"): 96.8,
    ("postnatal_check_mother_2days", "Women age 15-49 with a live birth in the last 2 years"): 88.8,
    ("neonatal_mortality_rate", "Births in the 5-year period preceding the survey"): 9.0,
    ("vaccination_dtp3", "Children age 12-23 months"): 85.1,
    ("vaccination_mcv1", "Children age 12-23 months"): 86.7,
    ("fully_vaccinated_basic", "Children age 12-23 months"): 79.1,
    ("fully_vaccinated_basic", "Children age 24-35 months"): 74.6,
    ("fully_vaccinated_national", "Children age 24-35 months"): 51.7,
    ("diarrhoea_ors", "Children under age 5 with diarrhoea in the last 2 weeks"): 39.6,
    ("diarrhoea_zinc", "Children under age 5 with diarrhoea in the last 2 weeks"): 3.9,
    ("diarrhoea_ors_zinc", "Children under age 5 with diarrhoea in the last 2 weeks"): 1.6,
    ("ari_care_sought", "Children under age 5 with symptoms of ARI in the last 2 weeks"): 97.5,
    ("exclusive_breastfeeding", "Living children age 0-5 months"): 13.5,
    ("underweight", "Children under age 5"): 1.5,
    ("stunting", "Children under age 5"): 8.3,
    ("wasting", "Children under age 5"): 2.1,
    ("overweight", "Children under age 5"): 17.2,
    ("health_insurance_coverage", "Women age 15-49"): 78.2,
    ("health_insurance_coverage", "Men age 15-49"): 62.3,
    ("health_insurance_coverage", "Children age 5-17"): 86.6,
    ("health_insurance_coverage", "Children under age 5"): 82.0,
}
