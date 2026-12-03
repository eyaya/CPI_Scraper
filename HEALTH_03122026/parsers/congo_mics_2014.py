"""Congo MICS 2014-15 final report (INS) -> tidy health rows.

Official name: "Enquête par grappes à indicateurs multiples (MICS5 Congo
2014-2015), Rapport final" (MICS5). Conducted by the Institut National de la
Statistique (INS, formerly CNSEE) in collaboration with UNICEF, as part of the
Global MICS Programme (citation: "Institut National de la Statistique et
UNICEF. 2015.").
Source: INS's own file (ins-congo.cg/download/congo-2014-15-mics/, via its
Wayback `id_` capture of 2024-07-11; see sources/congo_mics_2014.yaml).
Fieldwork 22 November 2014 - February 2015 -> period 2014, reference_period
"2014/15", survey_type "mics". Report in French: read with lang="fr".

Geography: the 12 départements -> breakdown `region`.

Layout: MICS5 tables are cut into parts that the report titles "(suite)",
"(suite 1)", "(Suite 2)": some parts continue the ROWS with the same columns
(NU.2, CH.10, CH.18, RH.13, RH.15), others carry the remaining COLUMNS for the
same rows (CH.2: antigens / MCV1 and all vaccinations; RH.5: the methods up to
the pill for Total and départements, then condoms to "any method" for them in
"(suite 1)"; the other characteristics follow in "(Suite 2)" and "(Suite 3)";
RH.10 likewise). Each part is read as its own spec ("Table RH.5: ... (suite 1)")
with its own columns; titles are normalised and pages printing two titles
are split before the tables are located (_prepare). French typography that
clashes with the shared reader is neutralised there too, and a few cells
printed without their leading zero (",7" for 0,7 - RH.8 Niari then sums to
100.0; also CH.7 Lékoumou ",3", NU.2 24-35 months ",0") are read as 0.7 / 0.3
/ 0.0. No other figure is changed. Labels are kept as printed ("Cuvette
ouest", "Cuvette-Ouest", "Aucun"/"Aucune" vary between tables).

CH.2 "Toutes" = all vaccinations of the national schedule (BCG, Polio 3, DTP
3, HepB 3, Hib 3, MCV1) -> fully_vaccinated_national; the report prints no
basic-antigen total. CM.2 and CM.3 print the same national 5-year neonatal
rate: kept once (CM.2). The maternal mortality ratio (RH.20, 7 years,
sisterhood method) is one printed line, read directly.

NOT IN THIS ROUND: demand satisfied by MODERN methods (RH.6 prints demand
satisfied by any method only); low birth weight (NU.1 prints an ESTIMATED
share for all births, adjusted for unweighed births, not the share of weighed
births); ANC 8+ visits, zinc alone, health insurance (not tabulated in
MICS5); anaemia and HIV prevalence (not measured).
"""
from __future__ import annotations

import re

from .mics_report import (HEADINGS as _SHARED_HEADINGS, MICS_HEADINGS, Col, TableSpec, parse_table,
                          read_mics_pages, to_frame)

SURVEY = "Congo MICS 2014"
REFERENCE_PERIOD = "2014/15"
PERIOD = "2014"

HEADINGS = {
    "ordre de naissance": "birth_order",
    "nombre de visites prénatales": "anc_visits",
    "nombre de consultations prénatales": "anc_visits",
    "instruction u chef de ménage": "household_head_education",
    "instruction du chef du ménage": "household_head_education",
    "sexe du chef de ménage": "household_head_sex",
    "taille du ménage": "household_size",
    "age de l'enfant": "age",
    "âge de l'enfant": "age",
    "age (en mois)": "age",
    "âge (en mois)": "age",
    "age en mois": "age",
    "âge en mois": "age",
    "groupe d'âges": "age",
    "age de la mère": "mother_age",
    "âge de la mère": "mother_age",
    "département": "region",
    "instruction": "education",
    "instruction de la mère": "education",
    "instruction du chef de ménage": "household_head_education",
    "indice de bien-être économique": "wealth_quintile",
    "sexe": "sex",
    "sexe de l'enfant": "sex",
    "age": "age",
    "âge": "age",
    "age de la mère à la naissance": "mother_age",
    "âge de la mère à la naissance": "mother_age",
    "rang de naissance": "birth_order",
    "intervalle avec la naissance précédente": "birth_interval",
    "lieu de l'accouchement": "place_of_delivery",
    "type d'accouchement": "delivery_type",
    "état matrimonial": "marital_status",
    "statut matrimonial": "marital_status",
    "nombre d'enfants vivants": "living_children",
    "ethnie du chef de ménage": "ethnicity",
    "religion du chef de ménage": "religion",
}
WRAPPED = {"moins de", "etablis. de", "etablissement de", "établissement de", "autre/nsp", "secondaire 2", "secondaire 2 ou",
           "cuvette-", "pointe-"}
REGIONS = {"Kouilou", "Niari", "Lékoumou", "Bouenza", "Pool", "Plateaux", "Cuvette", "Cuvette-ouest",
           "Cuvette-Ouest", "Cuvette Ouest", "Sangha", "Likouala", "Brazzaville", "Pointe-Noire"}
# A decimal printed without its leading zero AND its point read as a comma:
# ",7" = 0.7 (RH.8, Niari: the row's distribution then sums to 100.0).
TYPO = {r"(?<=\s),(\d)(?=\s|$)": r"0.\1"}
END_PATTERNS = [r"^>>", r"^\d$", r"^[a-z]$", r"^[a-z]\s?[A-ZÉ]", r"^Indicateur\s+(MICS|OMD)", r"^\d{1,3}\s+ENQU[ÊE]TE PAR GRAPPES"]

_W2 = "Women age 15-49 with a live birth in the last 2 years"
_F = dict(sex="female", age_group="15-49")
_MARRIED = "Currently married women age 15-49"
_U5 = "Children under age 5"
_NMR = "Births in the 5-year period preceding the survey"
_DIA = "Children under age 5 with diarrhoea in the last 2 weeks"
_ARI = "Children under age 5 with symptoms of ARI in the last 2 weeks"
_ITN = "Children under age 5 who stayed in the household the night before the survey"
_EBF = "Living children age 0-5 months"
_MMR = "Live births in the 7 years preceding the survey"
_V12 = dict(population="Children age 12-23 months", age_group="12-23 months")
_CPR = [Col(9, "contraceptive_prevalence_any", 10), Col(7, "contraceptive_prevalence_modern", 10)]

SPECS = [
    # NN, PNN, IMR, CMR, U5MR (5 years)
    TableSpec("CM.2", "Quotients de mortalité de la petite enfance par caractéristiques socio-", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")], population=_NMR),
    TableSpec("CM.3", "Quotients de mortalité de la petite enfance par caractéristiques socio d", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")], population=_NMR),
    # WAZ <-2, <-3, mean, N | HAZ <-2, <-3, mean, N | WHZ <-2, <-3, >+2, mean, N
    *[TableSpec("NU.2", t, 13, [Col(0, "underweight", 3), Col(4, "stunting", 7), Col(8, "wasting", 12),
                                Col(10, "overweight", 12)], population=_U5, age_group="0-59 months")
      for t in ("État nutritionnel des enfants", "État nutritionnel des enfants (suite)")],
    # 0-5 m: % exclusive, % predominant, N | 12-15 m: %, N | 20-23 m: %, N
    TableSpec("NU.4", "Allaitement", 7, [Col(0, "exclusive_breastfeeding", 2)],
              population=_EBF, age_group="0-5 months"),
    # BCG, Polio naissance, Polio 1-3, DTCoq 1-3  (no N column)
    TableSpec("CH.2", "Vaccinations par caractéristiques de base", 8,
              [Col(7, "vaccination_dtp3")], **_V12),
    # HepB naissance, HepB 1-3, Hib 1-3, Fièvre jaune, Rougeole (MCV1), Toutes [a], Aucune,
    # carte vue, N
    TableSpec("CH.2", "Vaccinations par caractéristiques de base (suite)", 13,
              [Col(8, "vaccination_mcv1", 12), Col(9, "fully_vaccinated_national", 12)], **_V12),
    # SRO: paquet, tout prêt, any [ORS]; LMR x4; SRO ou LMR; zinc; SRO et zinc [1]; N
    TableSpec("CH.7", "Solutions de réhydratation orale", 11,
              [Col(2, "diarrhoea_ors", 10), Col(8, "diarrhoea_zinc", 10), Col(9, "diarrhoea_ors_zinc", 10)],
              population=_DIA, age_group="0-59 months"),
    # Conseil: Public, Privé, ASC, Autre, Etablissement/prestataire [1], Pas de conseil;
    # % antibiotiques [2], N | source: Public, Privé, ASC, Autre, Etablissement, N
    *[TableSpec("CH.10", t, 14, [Col(4, "ari_care_sought", 7)], population=_ARI, age_group="0-59 months")
      for t in ("Recherche de soins et traitement antibiotique des symptômes d'infection respiratoire aigüe (IRA)",
                "Recherche de soins et traitement antibiotique des symptômes d'infection respiratoire aigüe (IRA) (suite)")],
    # any net, LLIN, ITN [1], | per 2 persons: any, LLIN, ITN [2] | N households
    TableSpec("CH.14", "Disponibilité de moustiquaires", 7,
              [Col(2, "itn_household_ownership", 6)], population="Households"),
    # % spent night, N | any net, ITN [1], N | in hh with ITN: %, N
    *[TableSpec("CH.18", t, 7, [Col(3, "itn_use_children", 4)], population=_ITN, age_group="0-59 months")
      for t in ("Enfants ayant dormi sous moustiquaires", "Enfants ayant dormi sous moustiquaires (suite)")],
    # (suite 1: Total + départements) condom M, F, diaphragme, MAMA, abst. périodique, retrait,
    # autre, any modern, any trad., any method [1], N
    TableSpec("RH.5", "Utilisation de la contraception (suite 1)", 11, _CPR, population=_MARRIED, **_F),
    # (suite 3: other characteristics) abst. périodique, retrait, autre, modern, trad., any, N
    TableSpec("RH.5", "Utilisation de la contraception (suite 3)", 7,
              [Col(5, "contraceptive_prevalence_any", 6), Col(3, "contraceptive_prevalence_modern", 6)],
              population=_MARRIED, **_F),
    # Médecin, Inf./SF, SF auxiliaire, Acc. trad., ASC, Autre, Pas de soins, Total,
    # % qualifié [1], N
    TableSpec("RH.7", "Couverture des soins prénatals", 10,
              [Col(8, "anc_skilled_provider", 9)], population=_W2, **_F),
    # Aucune, 1, 2, 3, 4+ [1], NSP, Total | pas de visite, 1er trim., 4-5, 6-7, 8+, NSP, Total |
    # N, mois médian, N avec visite
    TableSpec("RH.8", "Nombre de consultations prénatales", 17,
              [Col(4, "anc_4plus_visits", 14)], population=_W2, **_F),
    # Médecin, Inf./SF, SF aux., Acc. trad., ASC, Parent/ami, Autre, Pas d'assistance, Total,
    # % qualifiée [1], césarienne (avant, après, total [2]), N
    TableSpec("RH.10", "Assistance à l'accouchement et accouchement par césarienne", 14,
              [Col(9, "skilled_birth_attendance", 13)], population=_W2, **_F),
    # (suite 2: other characteristics) Pas d'assistance, Total, % qualifiée [1], césarienne x3, N
    TableSpec("RH.10", "Assistance à l'accouchement et accouchement par césarienne (suite 2)", 7,
              [Col(2, "skilled_birth_attendance", 6)], population=_W2, **_F),
    # Public, Privé, Domicile, Autre, NSP/manquant, Total, % établissement [1], N
    TableSpec("RH.11", "Lieu de l", 8, [Col(6, "facility_delivery", 7)], population=_W2, **_F),
    # Examen avant la sortie [a], visite: même jour, 1 jour, 2 jours, 3-6 jours, après la 1re
    # semaine, pas d'examen, NSP/manquant, Total, % EPN [1], N
    *[TableSpec("RH.13", t, 11, [Col(9, "postnatal_check_newborn_2days", 10)],
                population="Last live births in the last 2 years")
      for t in ("Examens de santé post-natals des nouveau-nés",
                "Examens de santé post-natals des nouveau-nés (suite)")],
    *[TableSpec("RH.15", t, 11, [Col(9, "postnatal_check_mother_2days", 10)], population=_W2, **_F)
      for t in ("Examens de santé post-natals des mères", "Examens de santé post-natals des mères (suite)")],
]

CONT = {"CM.3"}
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
                        or below[:1].islower()):
                out.append(f"{two} {l}")
                i += 2
                continue
            out.append(f"{above} {l}")
        else:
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
    """A group heading printed over up to four short lines becomes one line."""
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
        new = _join_down(_join_bare_rows(_join_headings(_join_soft_hyphens(new)), hmap))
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


def _mmr(pages: list[list[str]], tid: str, pattern: str) -> list[dict]:
    """The maternal mortality ratio, printed on one line of its table."""
    got = []
    for lines in pages:
        if lines and any(l.startswith(f"Table {tid}:") for l in lines[:3]):
            for l in lines:
                if (m := re.match(pattern, l)):
                    got.append({"topic": "maternal_mortality_ratio", "population": _MMR,
                                "sex": "total", "age_group": "Total", "breakdown": "total",
                                "breakdown_label": "Total", "breakdown_value": "Total",
                                "geography": "Total country", "value": float(m.group(1)),
                                "unit": "per_100000_live_births", "ci_low": None, "ci_high": None,
                                "base_n": None, "flag": "", "table_ref": f"Table {tid}",
                                "series_code": f"T{tid}:MMR"})
    if len(got) != 1:
        raise ValueError(f"{tid}: expected one MMR line, found {len(got)}")
    return got


def parse(local_path: str):
    pages = _prepare(read_mics_pages(local_path, lang="fr"))
    recs = _read(SPECS, pages)
    recs.extend(_mmr(pages, "RH.20", r"^Ratio de mortalité maternelle[\d,a-z]*\s+(\d+)$"))
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD, survey_type="mics")


PARSERS = {"congo_mics_2014": parse}
SOURCE_FILE = ("Congo", "congo_mics_2014_final_report.pdf")
CHECKS = {
    ("neonatal_mortality_rate", "Births in the 5-year period preceding the survey"): 21.0,
    ("underweight", "Children under age 5"): 12.3,
    ("stunting", "Children under age 5"): 21.2,
    ("wasting", "Children under age 5"): 8.2,
    ("overweight", "Children under age 5"): 5.9,
    ("exclusive_breastfeeding", "Living children age 0-5 months"): 32.9,
    ("vaccination_dtp3", "Children age 12-23 months"): 67.3,
    ("vaccination_mcv1", "Children age 12-23 months"): 66.7,
    ("fully_vaccinated_national", "Children age 12-23 months"): 22.3,
    ("diarrhoea_ors", "Children under age 5 with diarrhoea in the last 2 weeks"): 26.9,
    ("diarrhoea_zinc", "Children under age 5 with diarrhoea in the last 2 weeks"): 16.0,
    ("diarrhoea_ors_zinc", "Children under age 5 with diarrhoea in the last 2 weeks"): 7.8,
    ("ari_care_sought", "Children under age 5 with symptoms of ARI in the last 2 weeks"): 28.2,
    ("itn_household_ownership", "Households"): 65.2,
    ("itn_use_children", "Children under age 5 who stayed in the household the night before the survey"): 60.5,
    ("contraceptive_prevalence_any", "Currently married women age 15-49"): 30.1,
    ("contraceptive_prevalence_modern", "Currently married women age 15-49"): 18.5,
    ("anc_skilled_provider", "Women age 15-49 with a live birth in the last 2 years"): 93.2,
    ("anc_4plus_visits", "Women age 15-49 with a live birth in the last 2 years"): 79.0,
    ("skilled_birth_attendance", "Women age 15-49 with a live birth in the last 2 years"): 94.4,
    ("facility_delivery", "Women age 15-49 with a live birth in the last 2 years"): 91.5,
    ("postnatal_check_newborn_2days", "Last live births in the last 2 years"): 86.0,
    ("postnatal_check_mother_2days", "Women age 15-49 with a live birth in the last 2 years"): 79.9,
    ("maternal_mortality_ratio", "Live births in the 7 years preceding the survey"): 436.0,
}
