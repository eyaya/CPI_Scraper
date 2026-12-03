"""Tunisia MICS 2011-12 final report (MDCI with INS) -> tidy health rows.

Official name: "Suivi de la situation des enfants et des femmes - Enquête par
grappes à indicateurs multiples 2011-2012" (MICS4-Tunisie, June 2013).
"Réalisée en 2011-2012 par le Ministère du Développement et de la
Coopération Internationale avec l'Institut National de la Statistique"
(report, p. 2); UNICEF, UNFPA and Swiss Cooperation support. Source: the
INS's own file (www.ins.nat.tn/sites/default/files/publication/pdf/mics4-fr.pdf,
via its Wayback `id_` capture); see sources/tunisia_mics_2011.yaml.
Fieldwork 2011-2012 -> period 2011, reference_period "2011-2012".

WHY THIS MODULE REBUILDS ITS ROWS. The report was typeset from SPSS output
with the group headings ("Sexe", "Milieu", "Quintile du bien-être
économique", ...) printed VERTICALLY or broken over several lines, so in the
text layer the heading words land in the middle of the rows ("Région
Kasserine 13.5 ...", "du économique Moyen 2.5 ...", "Primaire et" / numbers /
"la 1er cycle"). The shared reader needs each group heading on its own line
above the group, so for every table read here the module:

  1. takes the data rows of the table (lines ending in exactly `ncols`
     numeric cells), from the title to the Total row;
  2. pairs them, IN ORDER, with the row labels printed in the table
     (ROWS below, transcribed from the report) and checks every word of the
     row's own extracted label text that is not a heading fragment against
     the expected label -- a missing, extra or re-ordered row raises;
  3. hands the table to the shared reader as clean lines: title, a
     "Caractéristiques" header marker, each group heading followed by its
     rows ("<label> <cells>"), Total last.

SPSS also prints values below 1 without the leading zero and with a comma
(",9" = 0.9, "-,3" = -0.3); these are written as decimals. No figure is
changed.

Geography: the 7 statistical regions (District Tunis, Nord Est, Nord Ouest,
Centre Est, Sud Est, Sud Ouest) with the Centre Ouest shown as its three
governorates (Kasserine, Kairouan, Sidi Bouzid), as printed -> breakdown
`zone` (as for Tunisia MICS 2018: statistical regions, not the first-level
unit).

Topic notes: vaccination is printed for children age 18-29 months (CH.2),
kept with that population; "Toutes" (all vaccinations of the table) ->
fully_vaccinated_basic, as for the other MICS4 rounds. ARI care sought is
"children with suspected pneumonia taken to an appropriate provider" (CH.7,
MICS indicator 3.9). ORS = "SRO (sachet ou liquide préemballé)" (CH.4).

NOT IN THIS ROUND: neonatal mortality (indirect estimates, IMR/U5MR only);
demand satisfied by MODERN methods (RH.4 prints any method only); ANC 8+,
ORS+zinc, health insurance (not tabulated); post-natal checks within 2 days
(RH.10 prints visits within 6 days); low birth weight (NU.11 is an estimate
for all births); ITN (no malaria programme); anaemia, HIV, MMR (not measured).
"""
from __future__ import annotations

import re

from .mics_report import Col, TableSpec, parse_table, read_mics_pages, to_frame

SURVEY = "Tunisia MICS 2011"
REFERENCE_PERIOD = "2011-2012"
PERIOD = "2011"

# ---------------------------------------------------------------- printed row labels
_SEX = ("Sexe", ["Masculin", "Féminin"])
_ZONE = ("Région", ["District Tunis", "Nord Est", "Nord Ouest", "Centre Est", "Kasserine",
                    "Kairouan", "Sidi Bouzid", "Sud Est", "Sud Ouest"])
_RES = ("Milieu", ["Urbain", "Rural"])
_AGE_M = ("Age (en mois)", ["0-5", "6-11", "12-23", "24-35", "36-47", "48-59"])
_AGE_M11 = ("Age (en mois)", ["0-11", "12-23", "24-35", "36-47", "48-59"])
_EDU_LONG = ["Néant", "Primaire et 1er cycle enseignement de base",
             "Secondaire et 2ème cycle enseignement de base", "Supérieur"]
_EDU4 = ["Néant", "Primaire", "Secondaire", "Supérieur"]
_WQ = ("Quintile du bien-être économique",
       ["Le plus pauvre", "Second", "Moyen", "Quatrième", "Le plus riche"])
_MAGE = ("Age de la mère à la naissance (années)", ["Moins de 20", "20-34", "35-49"])

ROWS = {
    "NU.1": [_SEX, _RES, _ZONE, _AGE_M,
             ("Education de la mère", ["Néant", "Primaire et 1er cycle", "Secondaire et 2ème cycle",
                                       "Supérieur"]), _WQ],
    "NU.3": [_SEX, _ZONE, _RES,
             ("Education de la mère", ["Néant", "Primaire et 1er cycle", "Secondaire et 2ème cycle",
                                       "Supérieur"]), _WQ],
    "CH.2": [_SEX, _ZONE, _RES, ("Education de la mère", _EDU4), _WQ],
    "CH.4": [_SEX, _ZONE, _RES, _AGE_M11, ("Education de la mère", _EDU_LONG), _WQ],
    "CH.6": [("Sexe", ["Masculin", "Feminin"]), _RES, ("Age (en mois)", ["0-11", "12-23", "24-59"]),
             ("Education de la mère", ["Néant et primaire", "Secondaire et plus"]),
             ("Quintile du bien-être économique", ["Le plus pauvre", "Second", "Le reste"])],
    "CH.7": [_SEX, _ZONE, _RES, _AGE_M11, ("Education de la mère", _EDU4), _WQ],
    "RH.3": [_ZONE, _RES,
             ("Age (années)", ["15-19", "20-24", "25-29", "30-34", "35-39", "40-44", "45-49"]),
             ("Nombre d'enfants vivants", ["0", "1", "2", "3", "4+"]),
             ("Education de la femme", ["Néant", "Primaire et 1er cycle",
                                        "Secondaire et 2ème cycle enseignement de base",
                                        "Supérieur"]), _WQ],
    "RH.5": [_ZONE, _RES, _MAGE, ("Education de la femme", _EDU4), _WQ],
    "RH.6": [_ZONE, _RES, _MAGE, ("Education de la femme", _EDU4), _WQ],
    "RH.8": [_ZONE, _RES, _MAGE,
             ("Lieu d'accouchement", ["Structure sanitaire du secteur public",
                                      "Structure sanitaire du secteur privé", "A domicile"]),
             ("Education de la femme", _EDU4), _WQ],
    "RH.9": [_ZONE, _RES, _MAGE,
             ("Nombre de visites pour soins prénatals", ["Aucune", "1-3 visites", "4+ visites", "Manquant"]),
             ("Education de la femme", _EDU4), _WQ],
}

HEADINGS = {
    "sexe": "sex",
    "région": "zone",
    "milieu": "residence",
    "age (en mois)": "age",
    "age (années)": "age",
    "age de la mère à la naissance (années)": "mother_age",
    "education de la mère": "education",
    "education de la femme": "education",
    "quintile du bien-être économique": "wealth_quintile",
    "nombre d'enfants vivants": "living_children",
    "lieu d'accouchement": "place_of_delivery",
    "nombre de visites pour soins prénatals": "anc_visits",
}

# words of the scattered group headings (and the hyphen-broken halves of
# labels) that land inside a row's extracted label
_FRAG = {w.lower() for w in """
Sexe Région Milieu Age (en mois) (années) Education Educa- tion de la du mère femme Quintile
bien-être bien- être économique éco- nomique écono- mique Nombre d'enfants vivants Lieu d'accou-
chement d'ac- couche- ment naissance à ans
""".split()}

_W2 = "Women age 15-49 with a live birth in the last 2 years"
_F = dict(sex="female", age_group="15-49")
_MARRIED = "Currently married women age 15-49"
_U5 = "Children under age 5"
_DIA = "Children under age 5 with diarrhoea in the last 2 weeks"
_PNEU = "Children under age 5 with suspected pneumonia in the last 2 weeks"
_V = "Children age 18-29 months"
_EBF = "Living children age 0-5 months"

SPECS = [
    # WAZ <-2, <-3, mean, N | HAZ <-2, <-3, mean, N | WHZ <-2, <-3, >+2, mean, N
    TableSpec("NU.1", "Etat nutritionnel des enfants", 13,
              [Col(0, "underweight", 3), Col(4, "stunting", 7), Col(8, "wasting", 12),
               Col(10, "overweight", 12)], population=_U5, age_group="0-59 months"),
    # 0-5 m: % exclusive [1], % predominant [2], N | 12-15 m: %, N | 20-23 m: %, N
    TableSpec("NU.3", "Allaitement au sein", 7, [Col(0, "exclusive_breastfeeding", 2)],
              population=_EBF, age_group="0-5 months"),
    # BCG, Polio 1-3, DTC 1-3, Rougeole, HepB 1-3, Aucune, Toutes, % carte vue, N
    TableSpec("CH.2", "Vaccinations selon", 15,
              [Col(6, "vaccination_dtp3", 14), Col(7, "vaccination_mcv1", 14),
               Col(12, "fully_vaccinated_basic", 14)], population=_V, age_group="18-29 months"),
    # % diarrhoea, N children | % ORS (packet or pre-packaged), N with diarrhoea
    TableSpec("CH.4", "Solutions de Réhydratation Orale", 4, [Col(2, "diarrhoea_ors", 3)],
              population=_DIA, age_group="0-59 months"),
    # SRO or more fluids, TRO + feeding [1] | pill/syrup: antibiotic, anti-motility, zinc,
    # other, unknown | injection: antibiotic, non-antibiotic, unknown | IV, home remedy,
    # other, no treatment, N with diarrhoea
    TableSpec("CH.6", "Thérapie de Réhydratation Orale", 15, [Col(4, "diarrhoea_zinc", 14)],
              population=_DIA, age_group="0-59 months"),
    # % suspected pneumonia, N | 11 sources | any appropriate provider [1], % antibiotics, N
    TableSpec("CH.7", "Recours au traitement", 16, [Col(13, "ari_care_sought", 15)],
              population=_PNEU, age_group="0-59 months"),
    # Aucune, F.ster, M.ster, DIU, Inj, Implants, Pilule, cond. M, cond. F, diaphragme/mousse,
    # MAMA, abst. périodique, retrait, autre, any modern, any trad, any [1], N
    TableSpec("RH.3", "Utilisation de la contraception", 18,
              [Col(16, "contraceptive_prevalence_any", 17),
               Col(14, "contraceptive_prevalence_modern", 17)], population=_MARRIED, **_F),
    # Doctor, nurse/midwife, aux. midwife, TBA, no ANC, Total, any skilled [1], N
    TableSpec("RH.5", "Couverture des soins prénatals", 8,
              [Col(6, "anc_skilled_provider", 7)], population=_W2, **_F),
    # None, 1, 2, 3, 4+ [1], missing, Total, N
    TableSpec("RH.6", "Nombre de visites pour soins prénatals", 8,
              [Col(4, "anc_4plus_visits", 7)], population=_W2, **_F),
    # Doctor, nurse/midwife, aux. midwife, TBA, relative, missing, Total, skilled [1],
    # C-section [2], N
    TableSpec("RH.8", "Assistance à l", 10,
              [Col(7, "skilled_birth_attendance", 9)], population=_W2, **_F),
    # Public, private, home, other, Total, health facility [1], N
    TableSpec("RH.9", "Lieu d", 7, [Col(5, "facility_delivery", 6)], population=_W2, **_F),
]

# ---------------------------------------------------------------- row rebuilding
_NUM = re.compile(r"^\(?(?:-?\d+(?:\.\d+)?|-?,\d+|\*)\)?$")
_TITLE = re.compile(r"^Table(?:au)?\s+([A-Z]{2}\.\d+[A-Z]?)\s*:")


def _cell(tok: str) -> str:
    """',9' -> '0.9', '-,3' -> '-0.3', '(,0)' -> '(0.0)'; anything else as printed."""
    return re.sub(r"(^|\(|-),(\d)", r"\g<1>0.\2", tok)


def _split(line: str, ncols: int) -> tuple[str, list[str]] | None:
    toks = line.split()
    n = 0
    while n < len(toks) and _NUM.match(toks[-1 - n]):
        n += 1
    if n < ncols:       # a numeric label ("0", "1": living children) stays in the label
        return None
    n = ncols
    return " ".join(toks[:len(toks) - n]), [_cell(t) for t in toks[len(toks) - n:]]


def _words(s: str) -> list[str]:
    return [w for w in re.split(r"\s+", s.replace("’", "'").lower()) if w]


def _table_lines(pages: list[list[str]], tid: str) -> list[str]:
    """Lines of the (single-page) table from its title to its Total row."""
    for lines in pages:
        for i, l in enumerate(lines):
            m = _TITLE.match(l)
            if (m and m.group(1) == tid and re.search(r":\s*\S", l)
                    and not re.search(r"\s\d{1,3}$", l)):
                return lines[i:]
    raise ValueError(f"Table {tid} not found")


def _rebuild(pages: list[list[str]], spec: TableSpec) -> list[str]:
    lines = _table_lines(pages, spec.table)
    rows = []
    for l in lines[1:]:
        got = _split(l, spec.ncols)
        if got:
            rows.append(got)
            if got[0].split()[-1:] == ["Total"]:
                break
    expected = [(h, lab) for h, labs in ROWS[spec.table] for lab in labs] + [(None, "Total")]
    if len(rows) != len(expected):
        raise ValueError(f"Table {spec.table}: {len(rows)} rows printed, {len(expected)} expected")
    out = [f"Table {spec.table}: {spec.title}", "Caractéristiques"]
    prev = None
    for (label, cells), (head, want) in zip(rows, expected):
        want_w = set(_words(want.replace("-", " - "))) | set(_words(want))
        stray = [w for w in _words(label) if w not in _FRAG and w not in want_w
                 and not any(w.rstrip("-") and x.startswith(w.rstrip("-")) for x in want_w)]
        if stray:
            raise ValueError(f"Table {spec.table}: row {label!r} does not match {want!r} ({stray})")
        if head and head != prev:
            out.append(head)
            prev = head
        out.append(f"{want} {' '.join(cells)}")
    return out


def parse(local_path: str):
    raw = read_mics_pages(local_path, lang="fr")
    recs: list[dict] = []
    for spec in SPECS:
        page = _rebuild(raw, spec)
        recs.extend(parse_table([page], spec, HEADINGS))
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD, survey_type="mics")


PARSERS = {"tunisia_mics_2011": parse}
SOURCE_FILE = ("Tunisia", "tunisia_mics_2011_final_report.pdf")
CHECKS = {
    ("underweight", _U5): 2.3,
    ("stunting", _U5): 10.1,
    ("wasting", _U5): 2.8,
    ("overweight", _U5): 14.3,
    ("exclusive_breastfeeding", _EBF): 8.5,
    ("vaccination_dtp3", _V): 95.9,
    ("vaccination_mcv1", _V): 94.3,
    ("fully_vaccinated_basic", _V): 86.4,
    ("diarrhoea_ors", _DIA): 65.1,
    ("diarrhoea_zinc", _DIA): 0.0,
    ("ari_care_sought", _PNEU): 59.5,
    ("contraceptive_prevalence_any", _MARRIED): 62.5,
    ("contraceptive_prevalence_modern", _MARRIED): 50.0,
    ("anc_skilled_provider", _W2): 98.1,
    ("anc_4plus_visits", _W2): 85.1,
    ("skilled_birth_attendance", _W2): 98.6,
    ("facility_delivery", _W2): 98.5,
}
