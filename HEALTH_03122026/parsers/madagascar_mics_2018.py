"""Madagascar MICS 2018 final report (INSTAT) -> tidy health rows.

Official name: "Enquête par grappes à indicateurs multiples - MICS Madagascar,
2018, Rapport final" (MICS6). Conducted by the Institut National de la
Statistique (INSTAT) in collaboration with UNICEF, as part of the Global MICS
Programme; technical support from UNICEF; funding from UNICEF, the World Bank,
USAID, the Government of Japan (Japan Trust Fund for Scaling Up Nutrition) and
the Government of Madagascar.
Source: INSTAT's own file (instat.mg/documents/upload/main/
INSTAT_MICS-2018VF1_08-2019.pdf, live; see sources/madagascar_mics_2018.yaml).
Fieldwork August-November 2018 -> period 2018, reference_period "2018",
survey_type "mics".
Report in French: read with lang="fr"; labels as printed, populations in English.

Geography: the 22 regions -> breakdown `region`.

Layout: the PDF holds two printed pages per landscape sheet (spreads=True), and
most tables run over BOTH halves of a sheet with the title printed on the
first half only, then continue on later sheets with "(Suite)" titles. _pages
prepares the reader's pages before the tables are located: the title is
carried onto an untitled half holding table rows, "(Suite)" is dropped from
titles (so all pages of a table share one title line), the list of tables
(dot leaders glued to page numbers) is blanked, French typography that
clashes with the shared reader is neutralised (an elided capital "N'a" read as
a footnote; suppressed cells printed "(*)"; a ";" for a decimal point), and
row labels are put back together: rotated tables print each label on the line
ABOVE its numbers (a wrapped region name around them, joined with the 22
known region names), labels broken by a soft hyphen, headings over up to four
lines, and labels wrapped downwards after a WRAPPED prefix. No figure is
changed. FIXES repair two rows (a thousands figure split "11 14", a base cell
displaced to the next line) and a misprinted stunting cell (TC.8.1, 36-47
months, printed "2421" = its base: read as not available).

Mortality: CS.2 prints its region rows (and, as its Total 22 shows - CS.1 gives
21 for 0-4 years - its Total) for the 10 years preceding the survey and all
other rows for 5 years (note to CS.2); populations are set accordingly. CS.3
(5 years) keeps its own Total 21. TC.1.2 is split by columns: part 1 (12-23
months: DTP3 = Penta 3, MCV1, full basic, all antigens) and "(Suite)" (24-35
months: basic antigens, all antigens = national schedule). The maternal
mortality ratio (TM.9.3, sisterhood method, 7 years preceding the survey) is
a single printed line, read directly. Misprints repaired typographically are
listed in FIXES.

NOT IN THIS ROUND: anaemia and HIV prevalence (not measured).
"""
from __future__ import annotations

import re

from .mics_report import (HEADINGS as _SHARED_HEADINGS, MICS_HEADINGS, Col, TableSpec, parse_table,
                          read_mics_pages, to_frame)

SURVEY = "Madagascar MICS 2018"
REFERENCE_PERIOD = "2018"
PERIOD = "2018"

HEADINGS = {
    "difficultés fonctionnelles de l'enfant (âge 2-4 ans)a": "functional_difficulty",
    "age de la mère (en années)": "mother_age",
    "âge de la mère (en années)": "mother_age",
    "niveau d'instruction du chef du ménage": "household_head_education",
    "niveau d'instruction du chef de ménage": "household_head_education",
    "sexe du chef de ménage": "household_head_sex",
    "sexe du chef du ménage": "household_head_sex",
    "taille du ménage": "household_size",
    "nombre de membres du ménage": "household_size",
    "difficultés fonctionnelles de la mère": "functional_difficulty",
    "difficultés fonctionnelles de l'enfant": "functional_difficulty",
    "difficultés fonctionnelles de l'enfant (âge 2-4 ans)": "functional_difficulty",
    "difficultés fonctionnelles de la mère (âge 18-49 ans)": "functional_difficulty",
    "niveau d'instruction de la mère/gardienne": "education",
    "niveau d'instruction de la mère/ gardienne": "education",
    "statut d'interview de la mère": "mother_interview_status",
    "intervalle avec la naissance précédenteb": "birth_interval",
    "âge de la mère à la naissance": "mother_age",
    "age (en mois)": "age",
    "âge (en mois)": "age",
    "âge": "age",
    "rang de naissance la plus récente": "birth_order",
    "rang de naissance": "birth_order",
    "sexe de la naissance la plus récente": "sex",
    "lieu de la naissance la plus récente": "place_of_delivery",
    "lieu d'accouchement de la naissance la plus récente": "place_of_delivery",
    "type d'accouchement de la naissance la plus récente": "delivery_type",
    "âge à la naissance la plus récente": "mother_age",
    "difficultés fonctionnelles (âge 18-49 ans)": "functional_difficulty",
    "difficultés fonctionnelles (18-49 ans)": "functional_difficulty",
    "difficultés fonctionnelles de la mère (âge 18-49 ans)": "functional_difficulty",
    "difficultés fonctionnelles de l'enfant (âge 2-4 ans)": "functional_difficulty",
    "difficultés fonctionnelles (âge 2-4 ans)": "functional_difficulty",
    "difficultés fonctionnelles (âge 5-17 ans)": "functional_difficulty",
    "difficultés fonctionnelles (âge 2-17 ans)": "functional_difficulty",
    "difficultés fonctionnelles": "functional_difficulty",
    "nombre d'enfants vivants": "living_children",
    "âge à la naissance la plus récente": "mother_age",
    "age à la naissance la plus récente": "mother_age",
    "âge de la mère à la naissance": "mother_age",
    "age de la mère à la naissance": "mother_age",
    "ordre de naissance": "birth_order",
    "rang de naissance": "birth_order",
    "lieu de l'accouchement": "place_of_delivery",
    "lieu d'accouchement": "place_of_delivery",
    "type d'accouchement": "delivery_type",
    "sexe": "sex",
    "sexe de l'enfant": "sex",
    "sexe du nouveau-né": "sex",
    "âge en mois": "age",
    "âge (en mois)": "age",
    "age": "age",
    "statut matrimonial": "marital_status",
    "situation matrimoniale": "marital_status",
    "religion du chef de ménage": "religion",
    "fréquentation scolaire": "school_attendance",
    "niveau d'instruction du chef de ménage": "household_head_education",
    "intervalle avec la naissance précédente": "birth_interval",
    "nombre de visites prénatales": "anc_visits",
    "nombre de consultations prénatales": "anc_visits",
    "niveau d'instruction": "education",
    "niveau d'instruction de la mère": "education",
    "indice de bien-être économique": "wealth_quintile",
}
WRAPPED = {"secondaire ou", "a des difficultés", "pas de difficulté", "pas de difficultés"}
END_PATTERNS = [r"^A suivre", r"^\d{1,3}\s+MICS-\s", r"^MICS-\s.*\s\d{1,3}$"]

_W2 = "Women age 15-49 with a live birth in the last 2 years"
_F = dict(sex="female", age_group="15-49")
_MARRIED = "Currently married women age 15-49"
_U5 = "Children under age 5"
_LBW = "Last live births in the last 2 years with a reported birth weight"
_NMR5 = "Births in the 5-year period preceding the survey"
_NMR10 = "Births in the 10-year period preceding the survey"
_DIA = "Children under age 5 with diarrhoea in the last 2 weeks"
_ARI = "Children under age 5 with symptoms of ARI in the last 2 weeks"
_ITN = "Children under age 5 who stayed in the household the night before the survey"
_EBF = "Living children age 0-5 months"
_MMR = "Live births in the 7 years preceding the survey"

SPECS = [
    # Pas de méthode, F.ster, M.ster, DIU, Inj, Implants, Pilule, Préservatif M/F, Diaphragme,
    # LAM, Rythme, Retrait, Autre, Toute moderne, Toute trad., Toute méthode [1], N
    TableSpec("TM.3.1", "Utilisation de la contraception (actuellement mariées", 18,
              [Col(16, "contraceptive_prevalence_any", 17),
               Col(14, "contraceptive_prevalence_modern", 17)],
              population=_MARRIED, **_F),
    # Besoins non satisfaits (espacement, limitation, total), satisfaits (x3), demande (x3),
    # N femmes, % demande satisfaite toute méthode, méthodes modernes [1], N avec besoin
    TableSpec("TM.3.3", "Besoins en matière de contraception (actuellement mariées", 13,
              [Col(11, "fp_demand_satisfied_modern", 12)], population=_MARRIED, **_F),
    # Médecin, Infirmière/sage-femme, Autre qualifié, Accoucheuse trad., Agent de santé
    # communautaire, Autre, Pas de soins, Total, % personnel qualifié [1], N
    TableSpec("TM.4.1", "Couverture des soins prénatals", 10,
              [Col(8, "anc_skilled_provider", 9)], population=_W2, **_F),
    # Consultations: aucune, 1-3, 4+ [1], 8+ [2], NSP/manquant | mois à la 1re: pas de
    # consultation, <4, 4-5, 6-7, 8+, NSP/manquant, Total | N, mois médian, N avec consultation
    TableSpec("TM.4.2", "Nombre de consultations prénatales", 15,
              [Col(2, "anc_4plus_visits", 12), Col(3, "anc_8plus_visits", 12)],
              population=_W2, **_F),
    # Public, Privé, Domicile, Autre, Manquant, Total, % établissement de santé [1], N
    TableSpec("TM.6.1", "Lieu de l", 8, [Col(6, "facility_delivery", 7)], population=_W2, **_F),
    # Médecin, Inf./sage-femme, Autre qualifié, Accoucheuse trad., ASC, Parent/ami,
    # Autre/manquant, Aucune, Total, % qualifié [1], césarienne (avant, après, total [2]), N
    TableSpec("TM.6.2", "Assistance à l", 14,
              [Col(9, "skilled_birth_attendance", 13)], population=_W2, **_F),
    # % pesés: carte, mémoire, total [1], N | % < 2500 g: carte, mémoire, total [B], N pesés
    TableSpec("TM.7.1", "Enfants pesés à la naissance", 8,
              [Col(6, "low_birth_weight", 7)], population=_LBW),
    # Examen avant la sortie [A], visite: même jour, 1 jour, 2 jours, 3-6 jours, après la
    # 1re semaine, pas d'examen, NSP/manquant, Total, % examens postnatals [1], N
    TableSpec("TM.8.2", "Examens de santé postnatals des nouveau-nés", 11,
              [Col(9, "postnatal_check_newborn_2days", 10)],
              population="Last live births in the last 2 years"),
    TableSpec("TM.8.7", "Examens de santé postnatals des mères", 11,
              [Col(9, "postnatal_check_mother_2days", 10)], population=_W2, **_F),
    # NN, PNN, IMR, CMR, U5MR
    TableSpec("CS.2", "Mortalité de la petite enfance par caractéristiques socio", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")], population=_NMR5),
    TableSpec("CS.3", "Mortalité de la petite enfance par caractéristique", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")], population=_NMR5),
    # BCG, Polio naissance, VPO 1-3, VPO3 & VPI, Penta 1-3, PCV 1-3, Rota 1-2, Rougeole (MCV1),
    # Vaccins de base [A], Tous les vaccins [B], Cartes, Cartes vues, N  (12-23 months)
    TableSpec("TC.1.2", "Vaccinations par caractéristiques de base", 20,
              [Col(8, "vaccination_dtp3", 19), Col(14, "vaccination_mcv1", 19),
               Col(15, "fully_vaccinated_basic", 19), Col(16, "fully_vaccinated_national", 19)],
              population="Children age 12-23 months", age_group="12-23 months"),
    # (Suite) 24-35 months: Vaccins de base [A], Tous les vaccins [B] (national schedule),
    # Cartes, Cartes vues, N
    TableSpec("TC.1.2", "Vaccinations par caractéristique de base", 5,
              [Col(0, "fully_vaccinated_basic", 4), Col(1, "fully_vaccinated_national", 4)],
              population="Children age 24-35 months", age_group="24-35 months"),
    # Sachet SRO, SRO prêt, SRO [1], LMR, SRO ou LMR, Zinc, SRO et zinc [2], N
    TableSpec("TC.3.3", "Solutions de réhydratation orale", 8,
              [Col(2, "diarrhoea_ors", 7), Col(5, "diarrhoea_zinc", 7), Col(6, "diarrhoea_ors_zinc", 7)],
              population=_DIA, age_group="0-59 months"),
    # Conseil: Public, Privé, ASC, Autre, Etablissement/prestataire [1], Pas de conseil;
    # % antibiotiques [2], N | source: Public, Privé, ASC, Autre, Etablissement, N
    TableSpec("TC.5.1", "Recherche de soins et traitement antibiotique", 14,
              [Col(4, "ari_care_sought", 7)], population=_ARI, age_group="0-59 months"),
    # % toute moustiquaire, % MII [1], moyenne toute, MII, % 1 pour 2: toute, MII [2], N
    TableSpec("TC.6.1", "Possession de moustiquaires par les ménages", 7,
              [Col(1, "itn_household_ownership", 6)], population="Households"),
    # % passé la nuit, N | toute moustiquaire, MII [1], N | dans ménages avec MII: %, N
    TableSpec("TC.6.7", "Enfants dormant sous une moustiquaire", 7,
              [Col(3, "itn_use_children", 4)], population=_ITN, age_group="0-59 months"),
    # 0-5 m: % exclusif [1], % prédominant [2], N | 12-15 m: %, N | 20-23 m: %, N
    TableSpec("TC.7.3", "Statut d", 7, [Col(0, "exclusive_breastfeeding", 2)],
              population=_EBF, age_group="0-5 months"),
    # P/A: <-2, <-3, moyenne, N | T/A: <-2, <-3, moyenne, N | P/T: <-2, <-3, >+2, >+3, moy., N
    TableSpec("TC.8.1", "Etat nutritionnel des enfants", 14,
              [Col(0, "underweight", 3), Col(4, "stunting", 7), Col(8, "wasting", 13),
               Col(10, "overweight", 13)], population=_U5, age_group="0-59 months"),
    # % assurance [1], N | parmi les assurés: communautaire, employeur, sécurité sociale,
    # privée, autre, N assurés
    TableSpec("EQ.2.1W", "Couverture d", 8, [Col(0, "health_insurance_coverage", 1)],
              population="Women age 15-49", **_F),
    TableSpec("EQ.2.1M", "Couverture d", 8, [Col(0, "health_insurance_coverage", 1)],
              population="Men age 15-49", sex="male", age_group="15-49"),
    TableSpec("EQ.2.2", "Couverture d", 8, [Col(0, "health_insurance_coverage", 1)],
              population="Children age 5-17", age_group="5-17"),
    TableSpec("EQ.2.3", "Couverture d", 8, [Col(0, "health_insurance_coverage", 1)],
              population=_U5, age_group="0-59 months"),
]

FIXES = {
    "TC.8.1": {
        '36-47 30.0 5.8 -1.5 2421 2421 16.1 -1.9 2416 6.0 0.6 0.5 0.4 -0.6 2417':
            '36-47 30.0 5.8 -1.5 2421 na 16.1 -1.9 2416 6.0 0.6 0.5 0.4 -0.6 2417',
        '1814':
            None,
        'Le plus riche 19.9 4.3 -1.1 35.5 10.2 -1.6 1818 4.1 0.9 3.1 0.1 -0.3 1810':
            'Le plus riche 19.9 4.3 -1.1 1814 35.5 10.2 -1.6 1818 4.1 0.9 3.1 0.1 -0.3 1810',
    },
    "TM.4.1": {
        'Second 16.0 67.1 0.0 2.4 0.2 0.0 14.3 100.0 83.1 11 14':
            'Second 16.0 67.1 0.0 2.4 0.2 0.0 14.3 100.0 83.1 1114',
    },
}

_TITLE = re.compile(r"^Tableau\s+[A-Z]{1,3}\.\d[\w.]*\s*:")
_SUITE = re.compile(r"\s*\((?:[Ss]uite|SUITE)\)\s*$")
_ROW = re.compile(r"(?:\s\(?-?\d+(?:\.\d+)?\)?|\s\*|\s-){3,}$")
_ELIDED = re.compile(r"^([A-Z])'(?=[a-zà-ÿ])")
_LEADER = re.compile(r"\.{5,}\s*\d*$")
_SUPPRESSED = re.compile(r"(?<=\s)\(\*\)")


def _curly(m: re.Match) -> str:
    return m.group(1) + "’"


_SOFT = re.compile(r"^(\D*?[^\W\d_])­\s*((?:\s\(?-?[\d*].*)?)$")


def _join_soft_hyphens(lines: list[str]) -> list[str]:
    """A row label broken by a soft hyphen ("Vatovavy Fitovi­ 14.2 ..." over
    "nany") takes its lower-case tail from the line below."""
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


REGIONS = {"Analamanga", "Vakinankaratra", "Itasy", "Bongolava", "Haute Matsiatra", "Amoron'i Mania",
           "Vatovavy Fitovinany", "Ihorombe", "Atsimo Atsinanana", "Atsinanana", "Analanjirofo",
           "Alaotra Mangoro", "Boeny", "Sofia", "Betsiboka", "Melaky", "Atsimo Andrefana", "Androy",
           "Anosy", "Menabe", "Diana", "Sava"}
_BARE = re.compile(r"^\(?-?[\d*][\d.]*\)?(?:\s+(?:\(?-?[\d*][\d.]*\)?|na|-))+$")


def _glue(a: str, b: str) -> str:
    return a[:-1] + b if re.search(r"[^\W\d_]-$", a) and b[:1].islower() else f"{a} {b}"


def _join_bare_rows(lines: list[str]) -> list[str]:
    """Rotated tables print each row label on the line ABOVE its numbers, and a
    wrapped label around them ("Vatovavy" / numbers / "Fitovinany", "Atsimo Atsi-"
    / numbers / "nanana"). A numbers-only line takes the label line above it,
    plus the line below when the two halves make a known region name, or the
    upper half ends in "-" or "/" or the lower half starts in lower case."""
    hmap = {**_SHARED_HEADINGS, **MICS_HEADINGS, **HEADINGS}
    lab = lambda l: bool(l) and not _ROW.search(l) and not _TITLE.match(l)         and l.replace("’", "'").lower() not in hmap
    out: list[str] = []
    i = 0
    while i < len(lines):
        l = lines[i]
        if _BARE.match(l) and out and lab(out[-1]):
            above = out.pop()
            below = lines[i + 1] if i + 1 < len(lines) else ""
            two = _glue(above, below) if lab(below) else None
            if two and (two.replace("’", "'") in REGIONS or re.search(r"[-/]$", above)
                        or below[:1].islower()):
                out.append(f"{two} {l}")
                i += 2
                continue
            out.append(f"{above} {l}")
        else:
            out.append(l)
        i += 1
    return out


_LABEL_NUMS = re.compile(r"^(\D*?[^\W\d_])((?:\s+(?:\(?-?[\d*][\d.]*\)?|na|-))+)$")


def _join_down(lines: list[str]) -> list[str]:
    """A row whose label is a WRAPPED prefix ("A des difficultés 13.6 ...") takes
    the lower-case label tail printed below it ("fonctionnelles"), before the
    shared reader can give that tail to the next row."""
    out: list[str] = []
    i = 0
    while i < len(lines):
        m = _LABEL_NUMS.match(lines[i])
        nxt = lines[i + 1] if i + 1 < len(lines) else ""
        if (m and m.group(1).lower() in WRAPPED and re.match(r"^[a-zà-ÿ][^\d]*$", nxt)):
            out.append(f"{m.group(1)} {nxt}{m.group(2)}")
            i += 2
            continue
        out.append(lines[i])
        i += 1
    return out


def _join_headings(lines: list[str]) -> list[str]:
    """A group heading printed over up to four short lines ("Difficultés" /
    "fonctionnelles" / "(âge 18-49" / "ans)") becomes one line when the joined
    text is a heading of this module (the shared reader joins at most three)."""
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


def _pages(path: str) -> list[list[str]]:
    out: list[list[str]] = []
    last_title = None
    for lines in read_mics_pages(path, lang="fr", spreads=True):
        if sum(1 for l in lines if _LEADER.search(l)) >= 5:
            out.append([])                  # list of tables (dot leaders, no space before the page)
            last_title = None
            continue
        new = []
        for l in lines:
            l = _SUPPRESSED.sub("*", _ELIDED.sub(_curly, l))
            l = re.sub(r"(?<=\s\d\d);(?=\d\s)", ".", l)      # "54;9" (TC.1.2 Total): decimal point
            if _TITLE.match(l):
                l = re.sub(r"\s*:\s*", ": ", _SUITE.sub("", l), count=1)   # "TM.7.1 :" = "TM.7.1:"
            new.append(l)
        new = _join_down(_join_bare_rows(_join_headings(_join_soft_hyphens(new))))
        titled = [l for l in new[:15] if _TITLE.match(l)]
        if titled:
            last_title = titled[0]
        elif last_title and sum(1 for l in new if _ROW.search(l)) >= 3:
            new = [last_title] + new        # untitled half of a table spread over a sheet
        else:
            last_title = None
        out.append(new)
    return out


def _mmr(pages: list[list[str]]) -> list[dict]:
    """TM.9.3 prints the MMR on one line: "Ratio de mortalité maternelle1,E 426"."""
    got = []
    for lines in pages:
        if lines and any(l.startswith("Tableau TM.9.3") for l in lines[:3]):
            for l in lines:
                if (m := re.match(r"^Ratio de mortalité maternelle[\d,A-Z]* (\d+)$", l)):
                    got.append({"topic": "maternal_mortality_ratio", "population": _MMR,
                                "sex": "total", "age_group": "Total", "breakdown": "total",
                                "breakdown_label": "Total", "breakdown_value": "Total",
                                "geography": "Total country", "value": float(m.group(1)),
                                "unit": "per_100000_live_births", "ci_low": None, "ci_high": None,
                                "base_n": None, "flag": "", "table_ref": "Table TM.9.3",
                                "series_code": "TTM.9.3:MMR"})
    if len(got) != 1:
        raise ValueError(f"TM.9.3: expected one MMR line, found {len(got)}")
    return got


def parse(local_path: str):
    pages = _pages(local_path)
    recs = []
    for spec in SPECS:
        recs.extend(parse_table(pages, spec, HEADINGS, WRAPPED, FIXES.get(spec.table), END_PATTERNS))
    for r in recs:      # CS.2: region rows and Total are 10-year rates (note to CS.2)
        if r["table_ref"] == "Table CS.2" and r["breakdown"] in ("region", "total"):
            r["population"] = _NMR10
    recs.extend(_mmr(pages))
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD, survey_type="mics")


PARSERS = {"madagascar_mics_2018": parse}
SOURCE_FILE = ("Madagascar", "madagascar_mics_2018_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_any", "Currently married women age 15-49"): 44.4,
    ("contraceptive_prevalence_modern", "Currently married women age 15-49"): 40.5,
    ("fp_demand_satisfied_modern", "Currently married women age 15-49"): 64.5,
    ("anc_skilled_provider", "Women age 15-49 with a live birth in the last 2 years"): 85.1,
    ("anc_4plus_visits", "Women age 15-49 with a live birth in the last 2 years"): 50.6,
    ("anc_8plus_visits", "Women age 15-49 with a live birth in the last 2 years"): 1.7,
    ("facility_delivery", "Women age 15-49 with a live birth in the last 2 years"): 38.7,
    ("skilled_birth_attendance", "Women age 15-49 with a live birth in the last 2 years"): 46.1,
    ("low_birth_weight", "Last live births in the last 2 years with a reported birth weight"): 12.6,
    ("postnatal_check_newborn_2days", "Last live births in the last 2 years"): 77.8,
    ("postnatal_check_mother_2days", "Women age 15-49 with a live birth in the last 2 years"): 72.1,
    ("neonatal_mortality_rate", "Births in the 10-year period preceding the survey"): 22.0,
    ("neonatal_mortality_rate", "Births in the 5-year period preceding the survey"): 21.0,
    ("vaccination_dtp3", "Children age 12-23 months"): 58.9,
    ("vaccination_mcv1", "Children age 12-23 months"): 54.9,
    ("fully_vaccinated_basic", "Children age 12-23 months"): 41.1,
    ("fully_vaccinated_national", "Children age 12-23 months"): 32.7,
    ("fully_vaccinated_basic", "Children age 24-35 months"): 41.2,
    ("fully_vaccinated_national", "Children age 24-35 months"): 31.6,
    ("diarrhoea_ors", "Children under age 5 with diarrhoea in the last 2 weeks"): 18.7,
    ("diarrhoea_zinc", "Children under age 5 with diarrhoea in the last 2 weeks"): 10.6,
    ("diarrhoea_ors_zinc", "Children under age 5 with diarrhoea in the last 2 weeks"): 6.4,
    ("ari_care_sought", "Children under age 5 with symptoms of ARI in the last 2 weeks"): 40.4,
    ("itn_household_ownership", "Households"): 77.5,
    ("itn_use_children", "Children under age 5 who stayed in the household the night before the survey"): 62.3,
    ("exclusive_breastfeeding", "Living children age 0-5 months"): 50.6,
    ("underweight", "Children under age 5"): 26.4,
    ("stunting", "Children under age 5"): 41.6,
    ("wasting", "Children under age 5"): 6.4,
    ("overweight", "Children under age 5"): 1.4,
    ("health_insurance_coverage", "Women age 15-49"): 3.3,
    ("health_insurance_coverage", "Men age 15-49"): 4.0,
    ("health_insurance_coverage", "Children age 5-17"): 1.7,
    ("health_insurance_coverage", "Children under age 5"): 2.2,
    ("maternal_mortality_ratio", "Live births in the 7 years preceding the survey"): 426.0,
}
