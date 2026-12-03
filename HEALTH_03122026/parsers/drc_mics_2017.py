"""DR Congo MICS 2017-18 final report (INS) -> tidy health rows.

Official name: "Enquête par grappes à indicateurs multiples avec volet
paludisme (MICS-Palu, RDC, 2017-2018), Rapport de résultats de l'enquête"
(MICS6). Conducted by the Institut National de la Statistique (INS) of the
Ministère du Plan, in collaboration with UNICEF, as part of the Global MICS
Programme; technical support from UNICEF, additional technical assistance
from ICF for the malaria parasitaemia tests; funding from UNICEF, the Global
Fund and USAID.
Source: INS published the report at ins.cd/wp-content/uploads/2021/01/
MICS6-RDC__SFR_-_20200102_sans_suivi__1_-1.pdf, but the only Wayback capture
of it is truncated at 1 MiB (no live copy answers); the report is therefore
read from UNICEF's MICS copy - the UNICEF MICS FALLBACK; see
sources/drc_mics_2017.yaml. Fieldwork 2017-2018 -> period 2017,
reference_period "2017/18", survey_type "mics". Report in French: lang="fr".

Geography: the 26 provinces -> breakdown `region`.

Layout: most tables are printed on two pages with DIFFERENT ids - "TM.3.1" (all
background characteristics but province) and "TM.3.1.1" (Total + province) -
read as two specs; the Total row printed again in the ".1" part is dropped
(TC.1.2.1 even misprints its 12-23 months base, 4287 vs 2874). Some pages
print two tables (CS.1 and CS.2): _pages starts a new page at every further
table title, as the shared reader reads one title per page. French typography
that clashes with the reader is neutralised there too (elided capitals,
"(*)" cells). No figure is changed.

TC.1.2 (12-23 months): DTP3 = Penta 3, MCV1 = measles (VAR), full basic
("Antigènes de base") and all antigens ("Complètement vaccinés", national
schedule); 24-35 months: basic antigens and all antigens. CS.2 and CS.3 print
the same national 5-year neonatal rate: kept once (CS.2); CS.2.1 adds the
provinces.

NOT IN THIS ROUND: anaemia (TC.6.15 prints only SEVERE anaemia, haemoglobin
< 8.0 g/dl, not the < 11 g/dl prevalence of anaemia_children); HIV
prevalence and maternal mortality (not measured).
"""
from __future__ import annotations

import re

from .mics_report import (HEADINGS as _SHARED_HEADINGS, MICS_HEADINGS, Col, TableSpec, parse_table,
                          read_mics_pages, to_frame)

SURVEY = "DR Congo MICS 2017"
REFERENCE_PERIOD = "2017/18"
PERIOD = "2017"

HEADINGS = {
    "âge à la mère à la naissance la plus récente": "mother_age",
    "âge de la mère à la naissance la plus récente": "mother_age",
    "instruction de la mère": "education",
    "instruction du chef de ménage": "household_head_education",
    "instruction de la femme": "education",
    "instruction de l'homme": "education",
    'difficultés fonctionnelles (2-4 ans) [a]': 'functional_difficulty',
    'difficultés fonctionnelles (5-17 ans)': 'functional_difficulty',
    'difficultés fonctionnelles (2-4 ans)': 'functional_difficulty',
    'difficultés fonctionnelles (2-17 ans)': 'functional_difficulty',
    "difficultés fonctionnelles de l'enfant (2-4 ans)": 'functional_difficulty',
    'difficultés fonctionnelles de la mère (18-49 ans)': 'functional_difficulty',
    'statut matrimonial': 'marital_status',
    'situation matrimoniale': 'marital_status',
    'état matrimonial': 'marital_status',
    "niveau d'instruction de l'homme": 'education',
    'fréquentation scolaire': 'school_attendance',
    "niveau d'instruction de l'enfant": 'education',
    "l'âge de la mère à la naissance": 'mother_age',
    'age (en mois)': 'age',
    'âge (en mois)': 'age',
    'age en mois': 'age',
    'lieu de résidence': 'residence',
    'intervalle avec la naissance précédente b': 'birth_interval',
    'age de la mère à la naissance': 'mother_age',
    'rang de naissance': 'birth_order',
    'intervalle intergénésique précédent': 'birth_interval',
    'intervalle avec la naissance antérieure': 'birth_interval',
    "age à l'accouchement de la mère": 'mother_age',
    "âge à l'accouchement de la mère": 'mother_age',
    'age de la mère': 'mother_age',
    "type d'établissement de santé": 'place_of_delivery',
    'sexe des nouveau-nés': 'sex',
    'sexe du nouveau-né': 'sex',
    "sexe de l'enfant": 'sex',
    'sexe du chef de ménage': 'household_head_sex',
    "niveau d'instruction du chef de ménage": 'household_head_education',
    'difficultés fonctionnelles de la mère (âge 18-49 ans)': 'functional_difficulty',
    'difficultés fonctionnelles de la mère': 'functional_difficulty',
    "difficultés fonctionnelles de l'enfant (âge 2-4 ans)": 'functional_difficulty',
    "difficultés fonctionnelles de l'enfant": 'functional_difficulty',
    'difficultés fonctionnelles (âge 18-49 ans)': 'functional_difficulty',
    'difficultés fonctionnelles (âge 2-17 ans)': 'functional_difficulty',
    'difficultés fonctionnelles (âge 5-17 ans)': 'functional_difficulty',
    'difficultés fonctionnelles (âge 2-4 ans)': 'functional_difficulty',
    'intervalle avec la naissance précédente': 'birth_interval',
    'âge': 'age',
    "groupe d'âge": 'age',
    'ordre de naissance': 'birth_order',
    "age de la mère à l'accouchement": 'mother_age',
    "lieu d'accouchement": 'place_of_delivery',
    "lieu de l'accouchement": 'place_of_delivery',
    "type d'accouchement": 'delivery_type',
    'sexe': 'sex',
    'âge en mois': 'age',
    'nombre de visites prénatales': 'anc_visits',
    'age à la naissance': 'mother_age',
    "niveau d'instruction de la femme": 'education',
    "niveau d'instruction de la mère": 'education',
    "niveau d'instruction": 'education',
    'difficultés fonctionnelles': 'functional_difficulty',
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
    'âge de la mère à la naissance': 'mother_age',
    'rang de naissance la plus récente': 'birth_order',
    'sexe de la naissance la plus récente': 'sex',
    'lieu de la naissance la plus récente': 'place_of_delivery',
    "lieu d'accouchement de la naissance la plus récente": 'place_of_delivery',
    "type d'accouchement de la naissance la plus récente": 'delivery_type',
    'âge à la naissance la plus récente': 'mother_age',
    'age à la naissance la plus récente': 'mother_age',
    'age': 'age',
    'nombre de consultations prénatales': 'anc_visits',
    "instruction": "education",
    "province": "region",
    "nombre d'enfants vivants": "living_children",
    "difficultés fonctionnelles (18-49 ans)": "functional_difficulty",
    "indice de bien-être économique": "wealth_quintile",
}
WRAPPED: set = set()
END_PATTERNS = [r".*\|\s*page\s+\d+\s*$", r"^page\s+\d+\s*\|"]

_W2 = "Women age 15-49 with a live birth in the last 2 years"
_F = dict(sex="female", age_group="15-49")
_MARRIED = "Currently married women age 15-49"
_U5 = "Children under age 5"
_LBW = "Last live births in the last 2 years with a reported birth weight"
_NMR = "Births in the 5-year period preceding the survey"
_DIA = "Children under age 5 with diarrhoea in the last 2 weeks"
_ARI = "Children under age 5 with symptoms of ARI in the last 2 weeks"
_ITN = "Children under age 5 who stayed in the household the night before the survey"
_EBF = "Living children age 0-5 months"
_V12 = dict(population="Children age 12-23 months", age_group="12-23 months")
_V24 = dict(population="Children age 24-35 months", age_group="24-35 months")


CONT = {"CS.2.1", "CS.3"}      # parts whose Total row repeats one already read


def _both(tid, title, ncols, cols, **kw):
    """The table and its ".1" province part (same columns)."""
    CONT.add(tid + ".1")
    return [TableSpec(tid, title, ncols, cols, **kw), TableSpec(tid + ".1", title, ncols, cols, **kw)]


SPECS = [
    # Pas de méthode, F.ster, M.ster, DIU, Inj, Implants, Pilule, Préservatif M/F, Diaphragme,
    # MAMA, Abstinence périodique, Retrait, Autre, Manquant, Toute moderne, Toute trad.,
    # Toute méthode [1], N
    *_both("TM.3.1", "Utilisation de la contraception", 19,
           [Col(17, "contraceptive_prevalence_any", 18), Col(15, "contraceptive_prevalence_modern", 18)],
           population=_MARRIED, **_F),
    # Besoins non satisfaits (x3), satisfaits (x3), demande (x3), N, % satisfaite toute
    # méthode, méthodes modernes [1], N avec besoin
    *_both("TM.3.3", "Besoins en matière de contraception", 13,
           [Col(11, "fp_demand_satisfied_modern", 12)], population=_MARRIED, **_F),
    # Médecin, Infirmier, Accoucheuse/sage-femme, Accoucheuse trad., ASC, Autre, Pas de soins,
    # Total, % qualifié [1], N
    TableSpec("TM.4.1", "Couverture des soins prénatals", 10,
              [Col(8, "anc_skilled_provider", 9)], population=_W2, **_F),
    # Visites: aucune, 1-3, 4+ [1], 8+ [2], NSP | mois: pas de visite, <4, 4-5, 6-7, 8+,
    # NSP, Total | N, mois médian, N avec visite
    *_both("TM.4.2", "Nombre de consultations prénatales", 15,
           [Col(2, "anc_4plus_visits", 12), Col(3, "anc_8plus_visits", 12)], population=_W2, **_F),
    # Public, Privé, Domicile, Autre, NSP/manquant, Total, % établissement [1], N
    TableSpec("TM.6.1", "Lieu de l", 8, [Col(6, "facility_delivery", 7)], population=_W2, **_F),
    # Médecin, Infirmier, Sage-femme, Acc. trad., ASC, Parent/ami, Autre, Pas d'assistance,
    # Total, % qualifiée [1], césarienne (avant, après, total [2]), N
    *_both("TM.6.2", "Assistance à l", 14,
           [Col(9, "skilled_birth_attendance", 13)], population=_W2, **_F),
    # % pesés: carte, rappel, total [1], N | % < 2500 g: carte, rappel, total, N pesés
    *_both("TM.7.1", "Enfants pesés à la naissance", 8,
           [Col(6, "low_birth_weight", 7)], population=_LBW),
    # Examen avant la sortie [A], visite: même jour, 1 jour, 2 jours, 3-6 jours, après la
    # 1re semaine, pas d'examen, NSP/manquant, Total, % EPN [1], N
    *_both("TM.8.2", "Examens de santé post-natals des nouveau-nés", 11,
           [Col(9, "postnatal_check_newborn_2days", 10)],
           population="Last live births in the last 2 years"),
    *_both("TM.8.7", "Examens de santé post-natals des mères", 11,
           [Col(9, "postnatal_check_mother_2days", 10)], population=_W2, **_F),
    # NN, PNN, IMR, CMR, U5MR (5 years)
    TableSpec("CS.2", "Mortalité de la petite enfance par caractéristiques socio", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")], population=_NMR),
    TableSpec("CS.2.1", "Mortalité de la petite enfance par caractéristiques socio", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")], population=_NMR),
    TableSpec("CS.3", "Mortalité de la petite enfance par caractéristiques démo", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")], population=_NMR),
    # 12-23 m: BCG, Polio naissance, P1-P3, VPI, P3+VPI, Penta 1-3, PCV 1-3, Rougeole (VAR),
    # Fièvre jaune, Aucune, Antigènes de base [A], Complètement vaccinés [12], Cartes, Cartes
    # vues, N | 24-35 m: Fièvre jaune, Rougeole, Antigènes de base, Complètement vaccinés,
    # Aucune, Cartes, Cartes vues, N
    *_both("TC.1.2", "Vaccinations par caractéristiques de base", 29,
           [Col(9, "vaccination_dtp3", 20), Col(13, "vaccination_mcv1", 20),
            Col(16, "fully_vaccinated_basic", 20), Col(17, "fully_vaccinated_national", 20)], **_V12),
    *_both("TC.1.2", "Vaccinations par caractéristiques de base", 29,
           [Col(23, "fully_vaccinated_basic", 28), Col(24, "fully_vaccinated_national", 28)], **_V24),
    # Sachet SRO, SRO prêt, SRO [1], LMR, SRO ou LMR, Zinc, SRO et zinc [2], N
    TableSpec("TC.3.3", "Solutions de réhydratation orale", 8,
              [Col(2, "diarrhoea_ors", 7), Col(5, "diarrhoea_zinc", 7), Col(6, "diarrhoea_ors_zinc", 7)],
              population=_DIA, age_group="0-59 months"),
    # Conseil: Public, Privé, ASC, Autre, Etablissement/prestataire [1], Pas de conseil;
    # % antibiotiques [2], N | source: Public, Privé, ASC, Autre, Etablissement, N
    *_both("TC.5.1", "Recherche de soins et traitement antibiotique", 14,
           [Col(4, "ari_care_sought", 7)], population=_ARI, age_group="0-59 months"),
    # % toute moustiquaire, % MII [1], moyenne toute, MII, % 1 pour 2: toute, MII [2], N
    TableSpec("TC.6.1", "Possession de moustiquaires par les ménages", 7,
              [Col(1, "itn_household_ownership", 6)], population="Households"),
    # % passé la nuit, N | toute moustiquaire, MII [1], N | dans ménages avec MII: %, N
    TableSpec("TC.6.7", "Enfants ayant dormi sous moustiquaires", 7,
              [Col(3, "itn_use_children", 4)], population=_ITN, age_group="0-59 months"),
    # 0-5 m: % exclusif [1], % prédominant [2], N | 12-15 m: %, N | 20-23 m: %, N
    TableSpec("TC.7.3", "Statut d", 7, [Col(0, "exclusive_breastfeeding", 2)],
              population=_EBF, age_group="0-5 months"),
    # P/A: <-2, <-3, moyenne, N | T/A: <-2, <-3, moyenne, N | P/T: <-2, <-3, >+2, >+3, moy., N
    *_both("TC.8.1", "Etat nutritionnel des enfants", 14,
           [Col(0, "underweight", 3), Col(4, "stunting", 7), Col(8, "wasting", 13),
            Col(10, "overweight", 13)], population=_U5, age_group="0-59 months"),
    # % assurance [1], N | parmi les assurés: communautaire, employeur, sécurité sociale,
    # privée, autre, N assurés
    TableSpec("EQ.2.1 W", "Couverture de l", 8, [Col(0, "health_insurance_coverage", 1)],
              population="Women age 15-49", **_F),
    TableSpec("EQ.2.1 M", "Couverture de l", 8, [Col(0, "health_insurance_coverage", 1)],
              population="Men age 15-49", sex="male", age_group="15-49"),
    TableSpec("EQ.2.2", "Couverture de l", 8, [Col(0, "health_insurance_coverage", 1)],
              population="Children age 5-17", age_group="5-17"),
    TableSpec("EQ.2.3", "Couverture de l", 8, [Col(0, "health_insurance_coverage", 1)],
              population=_U5, age_group="0-59 months"),
]

FIXES: dict = {}

_ANYTITLE = re.compile(r"^Tableau\s+[A-Z]{1,3}\.[\d.]+(?:\s?[WM])?\s*:")
_TITLE = re.compile(r"^Tableau\s+[A-Z]{1,3}\.\d[\w.]*\s*:")
_SUITE = re.compile(r"\s*\((?:[Ss]uite|SUITE)\)\s*$")
_ROW = re.compile(r"(?:\s\(?-?\d+(?:\.\d+)?\)?|\s\*|\s-){3,}$")
_ELIDED = re.compile(r"^([A-Z])'(?=[a-zà-ÿ])")
_LEADER = re.compile(r"[^\w\s]{5,}\s*\d*$")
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


REGIONS = {"Kinshasa", "Kongo Central", "Kwango", "Kwilu", "Maindombe", "Équateur", "Sud Ubangi",
           "Nord Ubangi", "Mongala", "Tshuapa", "Tshopo", "Bas Uele", "Haut Uele", "Ituri", "Nord Kivu",
           "Sud Kivu", "Maniema", "Haut Katanga", "Lualaba", "Haut Lomami", "Tanganyika", "Lomami",
           "Kasaï Oriental", "Sankuru", "Kasaï Central", "Kasaï"}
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
    lab = lambda l: bool(l) and not _ROW.search(l) and not _TITLE.match(l) and l.replace("’", "'").lower() not in hmap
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
    for lines in read_mics_pages(path, lang="fr"):
        if sum(1 for l in lines if _LEADER.search(l)) >= 5:
            out.append([])                  # list of tables
            continue
        new = []
        for l in lines:
            l = _SUPPRESSED.sub("*", _ELIDED.sub(_curly, l))
            if _ANYTITLE.match(l):
                l = re.sub(r"\s*:\s*", ": ", l, count=1)
            new.append(l)
        new = _join_down(_join_bare_rows(_join_headings(_join_soft_hyphens(new))))
        page: list[str] = []
        for l in new:                       # one table title per page for the shared reader
            if _ANYTITLE.match(l) and any(_ANYTITLE.match(x) for x in page):
                out.append(page)
                page = []
            page.append(l)
        out.append(page)
    return out


def parse(local_path: str):
    pages = _pages(local_path)
    recs = []
    for spec in SPECS:
        got = parse_table(pages, spec, HEADINGS, WRAPPED, FIXES.get(spec.table), END_PATTERNS)
        if spec.table in CONT:
            got = [r for r in got if r["breakdown"] != "total"]   # Total printed again
        recs.extend(got)
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD, survey_type="mics")


PARSERS = {"drc_mics_2017": parse}
SOURCE_FILE = ("DR_Congo", "drc_mics_2017_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_any", "Currently married women age 15-49"): 28.1,
    ("contraceptive_prevalence_modern", "Currently married women age 15-49"): 17.6,
    ("fp_demand_satisfied_modern", "Currently married women age 15-49"): 30.9,
    ("anc_skilled_provider", "Women age 15-49 with a live birth in the last 2 years"): 82.4,
    ("anc_4plus_visits", "Women age 15-49 with a live birth in the last 2 years"): 42.9,
    ("anc_8plus_visits", "Women age 15-49 with a live birth in the last 2 years"): 1.9,
    ("facility_delivery", "Women age 15-49 with a live birth in the last 2 years"): 81.5,
    ("skilled_birth_attendance", "Women age 15-49 with a live birth in the last 2 years"): 85.2,
    ("low_birth_weight", "Last live births in the last 2 years with a reported birth weight"): 7.1,
    ("postnatal_check_newborn_2days", "Last live births in the last 2 years"): 56.5,
    ("postnatal_check_mother_2days", "Women age 15-49 with a live birth in the last 2 years"): 49.5,
    ("neonatal_mortality_rate", "Births in the 5-year period preceding the survey"): 14.0,
    ("vaccination_dtp3", "Children age 12-23 months"): 47.6,
    ("vaccination_mcv1", "Children age 12-23 months"): 57.2,
    ("fully_vaccinated_basic", "Children age 12-23 months"): 37.5,
    ("fully_vaccinated_national", "Children age 12-23 months"): 35.0,
    ("fully_vaccinated_basic", "Children age 24-35 months"): 41.9,
    ("fully_vaccinated_national", "Children age 24-35 months"): 39.3,
    ("diarrhoea_ors", "Children under age 5 with diarrhoea in the last 2 weeks"): 24.1,
    ("diarrhoea_zinc", "Children under age 5 with diarrhoea in the last 2 weeks"): 21.8,
    ("diarrhoea_ors_zinc", "Children under age 5 with diarrhoea in the last 2 weeks"): 10.6,
    ("ari_care_sought", "Children under age 5 with symptoms of ARI in the last 2 weeks"): 34.2,
    ("itn_household_ownership", "Households"): 63.0,
    ("itn_use_children", "Children under age 5 who stayed in the household the night before the survey"): 51.0,
    ("exclusive_breastfeeding", "Living children age 0-5 months"): 53.5,
    ("underweight", "Children under age 5"): 23.1,
    ("stunting", "Children under age 5"): 41.8,
    ("wasting", "Children under age 5"): 6.5,
    ("overweight", "Children under age 5"): 3.8,
    ("health_insurance_coverage", "Women age 15-49"): 4.3,
    ("health_insurance_coverage", "Men age 15-49"): 4.1,
    ("health_insurance_coverage", "Children age 5-17"): 2.9,
    ("health_insurance_coverage", "Children under age 5"): 3.1,
}
