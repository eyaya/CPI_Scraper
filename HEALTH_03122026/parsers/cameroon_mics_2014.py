"""Cameroon MICS 2014 final report (INS) -> tidy health rows.

Official name: "Enquête par grappes à indicateurs multiples (MICS5), 2014,
Rapport final" (MICS5). Conducted by the Institut National de la Statistique
(INS) in collaboration with the Ministère de la Santé Publique, as part of the
Global MICS Programme, with technical and financial support from UNICEF.
Source: no INS-hosted copy found (the Wayback CDX index of ins-cameroun.cm
holds EDS-MICS 2011 / DHS 2018 chapters but no MICS5 report); the report is
read from UNICEF's MICS copy via its Wayback `id_` capture - the UNICEF MICS
FALLBACK; see sources/cameroon_mics_2014.yaml. Fieldwork June-August and
October 2014 -> period 2014,
reference_period "2014", survey_type "mics". Report in French: lang="fr".

Geography: the 12 "régions d'enquête" (the 10 regions, with Douala and
Yaoundé apart from Littoral and Centre) -> breakdown `region`.

Mortality: CM.2 / CM.3 give neonatal mortality for the 10 years preceding the
survey by background characteristics (CM.2 prints several row labels BELOW
their numbers: LABEL_BELOW); the 5-year national rate is one line of CM.1
(0-4 years preceding the survey, 28), read directly. CH.2 "Toutes" = BCG,
Polio 3, DTP-HepB-Hib 3 and measles by the national schedule ->
fully_vaccinated_national. French typography that clashes with the shared
reader is neutralised before the tables are located (_prepare). No figure is
changed.

NOT IN THIS ROUND: demand satisfied by MODERN methods (RH.6 prints demand
satisfied by any method only); low birth weight (NU.1 prints an estimated
share for all births, adjusted for unweighed births); ANC 8+, health
insurance (not tabulated); maternal mortality, anaemia, HIV prevalence (not
measured in this MICS).
"""
from __future__ import annotations

import re

from .mics_report import (HEADINGS as _SHARED_HEADINGS, MICS_HEADINGS, Col, TableSpec, parse_table,
                          read_mics_pages, to_frame)

SURVEY = "Cameroon MICS 2014"
REFERENCE_PERIOD = "2014"
PERIOD = "2014"

HEADINGS = {
    "groupe d'âge (ans)": "age",
    "âge (ans)": "age",
    "groupe d'âge de la mère à la naissance (ans)": "mother_age",
    "age de la mère à la naissance (ans)": "mother_age",
    "âge de la mère à la naissance (ans)": "mother_age",
    "groupe d'âge de l'enfant": "age",
    "groupe d'âge": "age",
    "groupe d'âges": "age",
    "groupe d'âge (en mois)": "age",
    "groupe d'âge de la mère": "mother_age",
    "groupe d'âge de la mère à la naissance": "mother_age",
    "région d'enquête": "region",
    "niveau d'instruction de la mère": "education",
    "niveau d'instruction de la femme": "education",
    "niveau d'instruction du chef de ménage": "household_head_education",
    "instruction": "education",
    "instruction de la mère": "education",
    "sexe": "sex",
    "sexe de l'enfant": "sex",
    "age": "age",
    "âge": "age",
    "age de l'enfant": "age",
    "âge de l'enfant": "age",
    "age (en mois)": "age",
    "âge (en mois)": "age",
    "age en mois": "age",
    "groupe d'âge de la mère à la naissance (ans)": "mother_age",
    "age de la mère à la naissance": "mother_age",
    "âge de la mère à la naissance": "mother_age",
    "rang de naissance": "birth_order",
    "intervalle avec la naissance précédente (ans)": "birth_interval",
    "lieu de l'accouchement": "place_of_delivery",
    "type d'accouchement": "delivery_type",
    "nombre d'enfants vivants": "living_children",
    "statut matrimonial": "marital_status",
    "état matrimonial": "marital_status",
    "nombre de visites prénatales": "anc_visits",
    "religion du chef de ménage": "religion",
    "ethnie du chef de ménage": "ethnicity",
    "sexe du chef de ménage": "household_head_sex",
}
WRAPPED = {"secondaire ou", "moins de", "formation", "autre/nsp", "centre (sans", "littoral (sans"}
REGIONS = {"Adamaoua", "Centre (sans Yaoundé)", "Douala", "Est", "Extrême-Nord", "Littoral (sans Douala)",
           "Nord", "Nord-Ouest", "Ouest", "Sud", "Sud-Ouest", "Yaoundé"}
LABEL_BELOW = {"CM.2"}
# Letter-spaced labels in CH.7 ("Autres v illes", "Moy en", "Le plus pauv re") are joined.
# A decimal printed without its leading zero (",0" for 0,0: CH.7 Douala, whose zinc
# columns 3.0 + 3.0 + 0.0 = 6.0): read as 0.0.
TYPO = {r"Autres v illes": "Autres villes", r"Moy en": "Moyen", r"pauv re": "pauvre",
        r"(?<=\s),(\d)(?=\s|$)": r"0.\1"}
END_PATTERNS = [r"^P a g e\b", r"^\d$", r"^[a-z]$", r"^[a-z]\s?[A-ZÉ]", r"^Indicateur\s+(MICS|OMD)",
                r"^NB\.", r"^Inclus\s?:"]

_W2 = "Women age 15-49 with a live birth in the last 2 years"
_F = dict(sex="female", age_group="15-49")
_MARRIED = "Currently married women age 15-49"
_U5 = "Children under age 5"
_NMR5 = "Births in the 5-year period preceding the survey"
_NMR10 = "Births in the 10-year period preceding the survey"
_DIA = "Children under age 5 with diarrhoea in the last 2 weeks"
_ARI = "Children under age 5 with symptoms of ARI in the last 2 weeks"
_ITN = "Children under age 5 who stayed in the household the night before the survey"
_EBF = "Living children age 0-5 months"
_V12 = dict(population="Children age 12-23 months", age_group="12-23 months")

SPECS = [
    # NN, PNN, IMR, CMR, U5MR (10 years)
    TableSpec("CM.2", "Mortalité des enfants", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")], population=_NMR10),
    TableSpec("CM.3", "Mortalité des enfants", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")], population=_NMR10),
    # WAZ <-2, <-3, mean, N | HAZ <-2, <-3, mean, N | WHZ <-2, <-3, >+2, mean, N
    TableSpec("NU.2", "Etat nutritionnel des enfants", 13,
              [Col(0, "underweight", 3), Col(4, "stunting", 7), Col(8, "wasting", 12),
               Col(10, "overweight", 12)], population=_U5, age_group="0-59 months"),
    # 0-5 m: % exclusive, % predominant, N | 12-15 m: %, N | 20-23 m: %, N
    TableSpec("NU.4", "Allaitement", 7, [Col(0, "exclusive_breastfeeding", 2)],
              population=_EBF, age_group="0-5 months"),
    # BCG, Polio naissance, Polio 1-3, DTCoq+Hep+Hib 1-3, Pneumo 1-3, Fièvre jaune, Rougeole
    # (MCV1), Toutes [a], Aucune, carte vue, N
    TableSpec("CH.2", "Vaccinations par caractéristiques de base", 17,
              [Col(7, "vaccination_dtp3", 16), Col(12, "vaccination_mcv1", 16),
               Col(13, "fully_vaccinated_national", 16)], **_V12),
    # SRO: sachet, tout prêt, any [ORS]; LMR: eau salée sucrée, eau de riz, any; SRO ou LMR;
    # zinc: comprimés, sirop, SRO associé au zinc, any zinc; SRO et zinc [1]; N
    TableSpec("CH.7", "Solutions de réhydratation orale", 13,
              [Col(2, "diarrhoea_ors", 12), Col(10, "diarrhoea_zinc", 12), Col(11, "diarrhoea_ors_zinc", 12)],
              population=_DIA, age_group="0-59 months"),
    # Conseil: Public, Privé, ASC, Autre, Etablissement/prestataire [1], Pas de conseil;
    # % antibiotiques [2], N | source: Public, Privé, ASC, Autre, Etablissement, N
    TableSpec("CH.10", "Recherche de soins et traitement antibiotique", 14,
              [Col(4, "ari_care_sought", 7)], population=_ARI, age_group="0-59 months"),
    # any net, LLIN, ITN [1] | per 2 persons: any, LLIN, ITN [2] | N households
    TableSpec("CH.14", "Disponibilité de moustiquaires", 7,
              [Col(2, "itn_household_ownership", 6)], population="Households"),
    # % spent night, N | any net, ITN [1], LLIN, N | in hh with ITN: %, N
    TableSpec("CH.18", "Enfants ayant dormi sous moustiquaires", 8,
              [Col(3, "itn_use_children", 5)], population=_ITN, age_group="0-59 months"),
    # Pas de méthode, F.ster, M.ster, DIU, Inj, Implants, Pilule, condom M, F, Diaphragme, MAMA,
    # abst. périodique, retrait, autre, manquant, any modern, any trad., any [1], N
    TableSpec("RH.5", "Utilisation de la contraception", 19,
              [Col(17, "contraceptive_prevalence_any", 18), Col(15, "contraceptive_prevalence_modern", 18)],
              population=_MARRIED, **_F),
    # Médecin, Inf./SF/aide-soignante, ASC, Autre/manquant, Pas de soins, Total, % qualifié [1], N
    TableSpec("RH.7", "Couverture des soins prénatals", 8,
              [Col(6, "anc_skilled_provider", 7)], population=_W2, **_F),
    # Aucune, 1, 2, 3, 4+ [1], NSP, Total | pas de visite, 1er trim., 4-5, 6-7, 8+, NSP, Total |
    # N, mois médian, N avec visite
    TableSpec("RH.8", "Nombre de consultations prénatales", 17,
              [Col(4, "anc_4plus_visits", 14)], population=_W2, **_F),
    # Médecin, Inf./SF/aide-soignant(e), Acc. trad., ASC, Parent/ami, Autre, Pas d'assistance,
    # Total, % qualifiée [1], césarienne (avant, après, total [2]), N
    TableSpec("RH.10", "Assistance à l", 13,
              [Col(8, "skilled_birth_attendance", 12)], population=_W2, **_F),
    # Public, Privé, Domicile, Autre, Manquant/NSP, Total, % établissement [1], N
    TableSpec("RH.11", "Lieu de l", 8, [Col(6, "facility_delivery", 7)], population=_W2, **_F),
    # Consultation avant la sortie [a], visite: même jour, 1 jour, 2 jours, 3-6 jours, après la
    # 1re semaine, pas de soins, manquant/NSP, Total, % consultations post-natales [1], N
    TableSpec("RH.13", "Consultations post-natales des nouveau-nés", 11,
              [Col(9, "postnatal_check_newborn_2days", 10)],
              population="Last live births in the last 2 years"),
    # idem for mothers, without a NSP column
    TableSpec("RH.15", "Consultations post-natales des mères", 10,
              [Col(8, "postnatal_check_mother_2days", 9)], population=_W2, **_F),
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


def _nmr5(pages: list[list[str]]) -> list[dict]:
    """CM.1: "2009 – 2014 0-4 28 32 60 46 103" - the neonatal rate for the 5 years
    preceding the survey."""
    got = []
    for lines in pages:
        if lines and any(l.startswith("Table CM.1:") for l in lines[:3]):
            for l in lines:
                if (m := re.match(r"^\d{4}\s*[–-]\s*\d{4}\s+0-4\s+(\d+)\s+\d+\s+\d+\s+\d+\s+\d+$", l)):
                    got.append({"topic": "neonatal_mortality_rate", "population": _NMR5,
                                "sex": "total", "age_group": "Total", "breakdown": "total",
                                "breakdown_label": "Total", "breakdown_value": "Total",
                                "geography": "Total country", "value": float(m.group(1)),
                                "unit": "per_1000_live_births", "ci_low": None, "ci_high": None,
                                "base_n": None, "flag": "", "table_ref": "Table CM.1",
                                "series_code": "TCM.1:NN"})
    if len(got) != 1:
        raise ValueError(f"CM.1: expected one 0-4 years line, found {len(got)}")
    return got


def parse(local_path: str):
    pages = _prepare(read_mics_pages(local_path, lang="fr"))
    recs = _read(SPECS, pages)
    recs.extend(_nmr5(pages))
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD, survey_type="mics")


PARSERS = {"cameroon_mics_2014": parse}
SOURCE_FILE = ("Cameroon", "cameroon_mics_2014_final_report.pdf")
CHECKS = {
    ("neonatal_mortality_rate", "Births in the 10-year period preceding the survey"): 31.0,
    ("underweight", "Children under age 5"): 14.8,
    ("stunting", "Children under age 5"): 31.7,
    ("wasting", "Children under age 5"): 5.2,
    ("overweight", "Children under age 5"): 6.7,
    ("exclusive_breastfeeding", "Living children age 0-5 months"): 28.2,
    ("vaccination_dtp3", "Children age 12-23 months"): 81.7,
    ("vaccination_mcv1", "Children age 12-23 months"): 85.8,
    ("fully_vaccinated_national", "Children age 12-23 months"): 75.3,
    ("diarrhoea_ors", "Children under age 5 with diarrhoea in the last 2 weeks"): 15.8,
    ("diarrhoea_zinc", "Children under age 5 with diarrhoea in the last 2 weeks"): 12.0,
    ("diarrhoea_ors_zinc", "Children under age 5 with diarrhoea in the last 2 weeks"): 8.2,
    ("ari_care_sought", "Children under age 5 with symptoms of ARI in the last 2 weeks"): 28.1,
    ("itn_household_ownership", "Households"): 70.9,
    ("itn_use_children", "Children under age 5 who stayed in the household the night before the survey"): 54.8,
    ("contraceptive_prevalence_any", "Currently married women age 15-49"): 34.4,
    ("contraceptive_prevalence_modern", "Currently married women age 15-49"): 21.0,
    ("anc_skilled_provider", "Women age 15-49 with a live birth in the last 2 years"): 82.8,
    ("anc_4plus_visits", "Women age 15-49 with a live birth in the last 2 years"): 58.8,
    ("skilled_birth_attendance", "Women age 15-49 with a live birth in the last 2 years"): 64.7,
    ("facility_delivery", "Women age 15-49 with a live birth in the last 2 years"): 61.3,
    ("postnatal_check_newborn_2days", "Last live births in the last 2 years"): 68.5,
    ("postnatal_check_mother_2days", "Women age 15-49 with a live birth in the last 2 years"): 65.0,
    ("neonatal_mortality_rate", "Births in the 5-year period preceding the survey"): 28.0,
}
