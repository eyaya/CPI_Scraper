"""Madagascar DHS 2008-09 final report (INSTAT, with ICF Macro) -> tidy health rows.

Official name: "Enquête Démographique et de Santé de Madagascar (EDSMD-IV)
2008-2009", DHS-5, report in French (April 2010). Fieldwork November 2008 -
August 2009, so period = 2008, reference_period = "2008/09".

Source: INSTAT's own file
(www.instat.mg/documents/upload/main/INSTAT_EDSMD-IV_2008-2009_30-04-2010.pdf,
live on the INSTAT site; see sources/madagascar_dhs_2008.yaml).

Geography: 22 regions printed under "Région" -> breakdown `region`. Residence
is printed as Capitale / Autres Villes / Ensemble Urbain / Rural (kept as
printed under `residence`).

NOT IN THIS ROUND'S REPORT (nothing is derived):
* HIV prevalence -- EDSMD-IV did not test for HIV;
* health insurance -- Table 3.10 prints the distribution by type of insurance
  but no "any insurance" column;
* demand satisfied by modern methods -- Table 7.3 prints total demand
  satisfied only;
* postnatal check within 2 days -- Table 8.7 prints timing bands without the
  "within 2 days" summary column;
* wasting / overweight / underweight -- Table 11.12 prints height-for-age only;
* ORS + zinc, the national-schedule vaccination indicator, ANC 8+, newborn
  postnatal check: not tabulated.
* Child mortality by background characteristic is for the 10-year period only
  (Tables 12.2, 12.3); the 5-year national NMR is the 0-4 row of Table 12.1.

Module-level workarounds (no engine change):
* French report: read_pdf_lines(lang="fr").
* WIDE TABLES ARE TYPESET SIDEWAYS on portrait pages (text direction (0,-1),
  no /Rotate flag), so the engine reads them column by column. Those pages
  are re-read here from PyMuPDF character boxes with the coordinates turned
  90 degrees, then grouped into lines by the engine's own _group_lines (with
  French thousands merging) and decimal-comma conversion.
* Margin lines ("A suivre…") are dropped; "( ) Basé sur ..." / "* Basé sur ..."
  legends are turned into "Note:" lines so they end the table.
* A group heading wrapped over two lines whose first line is itself a heading
  ("Âge de la mère à la naissance" / "de l'enfant") is joined.
* Table 8.2 (ANC visits) is transposed, by residence only: its "4+" line is
  read directly. Table 13.4's MMR line ("(TMM)1 498") is read directly.
* Table 12.3's "Taille à la naissance" rows are 5-year rates (footnote 3) in a
  10-year table: dropped.
* Table 11.2 (breastfeeding) has no background breakdown: the 0-1, 2-3, 4-5
  month rows are kept as age rows and the 0-5 row is the national figure.

Indices are 0-based among the row's numeric columns; each comment lists the
printed header order.
"""
from __future__ import annotations

import re

from .dhs_report import HEADINGS as ENGINE_HEADINGS
from .dhs_report import (_FR_DECIMAL, Col, TableSpec, _group_lines, _norm_heading,
                         parse_table, read_pdf_lines, to_frame)

SURVEY = "Madagascar DHS 2008"
PERIOD = "2008"
REFERENCE_PERIOD = "2008/09"

HEADINGS = {
    "quintile de bien-être économique": "wealth_quintile",
    "âge de la mère à la naissance de l'enfant": "mother_age",
    "groupe d'âge en mois": "age",
    "mère fume": "smoking_status",
    "combustible utilisé pour cuisiner": "cooking_fuel",
    "type de diarrhée": "diarrhoea_type",
    "interview de la mère": "mother_interview_status",
    "état de la femme": "maternity_status",
    "consommation de cigarettes/ tabac": "smoking_status",
    "nombre d'enfants déjà nés": "children_ever_born",
    "intervalle intergénésique en mois": "birth_interval",
    "intervalle intergénésique précédent": "birth_interval",
    "lieu d'accouchement": "place_of_delivery",
    "nombre d'enfants vivants": "living_children",
}
WRAPPED = {"non enquêtée mais vivant dans", "non enquêtée et ne vivant pas",
           "enfants dont la mère n'a pas été", "établissement de", "ne sait pas/",
           "moyen ou plus gros", "normal (imc 18.5-", "maigre", "surpoids/obèse"}

_WOMEN_5Y = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_BIRTHS_5Y = "Live births in the 5 years preceding the survey"
_CMW = "Currently married women age 15-49"
_ANTH = "Children under age 5 (de facto, measured)"
_ITNC = "Children under age 5 who stayed in the household the night before the survey"
_V = "Children age 12-23 months"
_EBF = "Youngest children age 0-5 months living with their mother"
_MORT10 = "Births in the 10-year period preceding the survey"
_MMR_POP = "Live births in the 7 years preceding the survey"
_MORT = dict(unit="per_1000_live_births")
_PY = "based on 250-499 unweighted person-years"
_W = dict(sex="female", age_group="15-49")

SPECS = [
    # Any, Modern, F.ster, M.ster, Pill, IUD, Inj, Impl, M.condom, MAMA, Trad, Periodic
    # abstinence, Withdrawal, Folk, Not using, Total, N
    TableSpec("5.5", "Utilisation actuelle de la contraception par", 17,
              [Col(0, "contraceptive_prevalence_any", 16),
               Col(1, "contraceptive_prevalence_modern", 16)], population=_CMW, **_W),
    # Doctor, Nurse/midwife/medical assistant, TBA, Other, No one, Total, % trained, N women
    TableSpec("8.1", "Soins prénatals", 8, [Col(6, "anc_skilled_provider", 7)],
              population=_WOMEN_5Y, **_W),
    # Public, Private, Home, Other, Missing, Total, % facility, N births
    TableSpec("8.5", "Lieu de l", 8, [Col(6, "facility_delivery", 7)], population=_BIRTHS_5Y),
    # Doctor, Nurse/midwife, TBA, Relative/other, No one, DK, Total, % professional,
    # % caesarean, N births
    TableSpec("8.6", "Assistance lors de l", 10, [Col(7, "skilled_birth_attendance", 9)],
              population=_BIRTHS_5Y),
    # Weight: <2.5, 2.5+, Total, N weighed | % weighed | size: very small, smaller,
    # average+, DK, Total, N births
    TableSpec("9.1", "Taille et poids à la naissance", 11, [Col(0, "low_birth_weight", 3)],
              population="Live births in the 5 years preceding the survey with a reported birth weight"),
    # BCG, DTCoq1-3, Polio0-3, Measles, All, None, % card, N
    TableSpec("9.3", "Vaccinations selon les caractéristiques", 13,
              [Col(3, "vaccination_dtp3", 12), Col(8, "vaccination_mcv1", 12),
               Col(9, "fully_vaccinated_basic", 12)], population=_V, age_group="12-23 months"),
    # % ARI, N children, % taken to a facility/provider, N with ARI
    TableSpec("9.5", "Prévalence et traitement des symptômes", 4, [Col(2, "ari_care_sought", 3)],
              population="Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # Facility, ORS packets, RHF, ORS or RHF, Increased fluids, ORT or increased, Antibiotics,
    # Antimotility, Zinc, IV, Home remedy, Missing, No treatment, N with diarrhoea
    TableSpec("9.9", "Traitement de la diarrhée", 14,
              [Col(1, "diarrhoea_ors", 13), Col(8, "diarrhoea_zinc", 13)],
              population="Children under age 5 with diarrhoea in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # Any net: >=1, >1, avg | treated: >=1, >1, avg | ITN: >=1, >1, avg | LLIN: >=1, >1, avg | N hh
    TableSpec("10.1", "Possession de moustiquaires", 13, [Col(6, "itn_household_ownership", 12)],
              population="Households"),
    # Any net, Treated net, ITN, N children | in hh with LLIN: LLIN, N
    TableSpec("10.2", "Utilisation des moustiquaires par les enfants", 6,
              [Col(2, "itn_use_children", 3)], population=_ITNC, age_group="0-59 months"),
    # Not bf, Exclusive, +water, +non-milk, +other milk, +complementary, Total, % bf,
    # N youngest <3, % bottle, N all <3
    TableSpec("11.2", "Type d", 11, [Col(1, "exclusive_breastfeeding", 8)], population=_EBF,
              header_end=r"^Âge en mois", default_breakdown=("age", "Âge en mois")),
    # Mild, Moderate, Severe, Any (<11.0), N
    TableSpec("11.9", "Prévalence de l", 5, [Col(3, "anaemia_children", 4)],
              population="Children age 6-59 months tested for anaemia", age_group="6-59 months"),
    TableSpec("11.10", "Prévalence de l", 5, [Col(3, "anaemia_women", 4)],
              population="Women age 15-49 tested for anaemia", **_W),
    # HAZ < -3, < -2, N
    TableSpec("11.12", "État nutritionnel des enfants", 3, [Col(1, "stunting", 2)],
              population=_ANTH, age_group="0-59 months"),
    # NN, PNN, 1q0, 4q1, 5q0
    TableSpec("12.1", "Quotients de mortalité des enfants de moins", 5,
              [Col(0, "neonatal_mortality_rate", **_MORT)],
              population="Births in the 5-year period indicated", header_end=r"^l.enquête\b",
              default_breakdown=("years_preceding_survey", "Nombre d'années ayant précédé l'enquête")),
    TableSpec("12.2", "Quotients de mortalité des enfants selon certaines caractéristiques socio", 5,
              [Col(0, "neonatal_mortality_rate", **_MORT)], population=_MORT10, paren_flag=_PY,
              header_end=r"^socio-économique\b"),
    TableSpec("12.3", "Quotients de mortalité des enfants selon certaines caractéristiques démo", 5,
              [Col(0, "neonatal_mortality_rate", **_MORT)], population=_MORT10, paren_flag=_PY,
              header_end=r"^démographique\b"),
]

# Captions wrap onto a line starting "caractéristiques sociodémographiques,
# EDSMD-IV Madagascar 2008-2009", which the default header end would match.
_HDR = r"^(caract[ée]ristiques?\s+)?sociod[ée]mographiques?\b(?!.*EDSMD)"
_DEFAULT_HDR = TableSpec("", "", 0, []).header_end
for _s in SPECS:
    if _s.header_end == _DEFAULT_HDR:
        _s.header_end = _HDR

_ALLH = {**ENGINE_HEADINGS, **HEADINGS}
_EBF_AGES = {"0-1", "2-3", "4-5"}


def _vertical_lines(page) -> list[str]:
    """Lines of a page whose text runs bottom-to-top (dir (0,-1)): character
    boxes are turned 90 degrees (x' = -y, y' = x) and grouped by the engine."""
    words = []
    for b in page.get_text("rawdict")["blocks"]:
        for l in b.get("lines", []):
            if tuple(round(x) for x in l["dir"]) != (0, -1):
                continue
            cur: list = []

            def flush():
                if cur:
                    words.append((-max(c["bbox"][3] for c in cur), min(c["bbox"][0] for c in cur),
                                  -min(c["bbox"][1] for c in cur), max(c["bbox"][2] for c in cur),
                                  "".join(c["c"] for c in cur)))
                    cur.clear()
            for s in l["spans"]:
                for c in s["chars"]:
                    if c["c"].isspace():
                        flush()
                    else:
                        cur.append(c)
            flush()
    return [_FR_DECIMAL.sub(r"\1.\2", x) for x in _group_lines(words, merge_thousands=True)]


def _read(path: str) -> list[list[str]]:
    import pymupdf
    pages = read_pdf_lines(path, lang="fr")
    with pymupdf.open(path) as doc:
        for i, p in enumerate(doc):
            dirs: dict = {}
            for b in p.get_text("dict")["blocks"]:
                for l in b.get("lines", []):
                    k = tuple(round(x) for x in l["dir"])
                    dirs[k] = dirs.get(k, 0) + sum(len(s["text"]) for s in l["spans"])
            if dirs.get((0, -1), 0) > 0.5 * (sum(dirs.values()) or 1):
                pages[i] = _vertical_lines(p)
    return pages


def _prep(pages: list[list[str]]) -> list[list[str]]:
    out = []
    for lines in pages:
        new = []
        for s in lines:
            t = re.sub(r"\s*(À|A) suivre\s?(…|\.\.\.)$", "", s.strip())
            if not t:
                continue
            t = re.sub(r"(?<=\s)-(?=\s|$)", "na", t)   # "-" = no cases
            if re.match(r"^(\( \)|\*) Bas", t):
                t = "Note: " + t
            if new and _ALLH.get(_norm_heading(new[-1])) and _ALLH.get(
                    _norm_heading(f"{new[-1]} {t}")):
                new[-1] = f"{new[-1]} {t}"
                continue
            new.append(t)
        out.append(new)
    return out


def _rec(topic, population, value, table, code, base=None, breakdown=None, **kw):
    slug, label, val = breakdown or ("total", "Total", "Total")
    r = {"topic": topic, "population": population, "sex": "total", "age_group": "Total",
         "breakdown": slug, "breakdown_label": label, "breakdown_value": val,
         "geography": "Total country", "value": value, "unit": "percent",
         "ci_low": None, "ci_high": None, "base_n": base, "flag": "",
         "table_ref": f"Table {table}", "series_code": code}
    r.update(kw)
    return r


def _last_page(pages, title):
    hits = [pi for pi, p in enumerate(pages)
            if sum("...." in l for l in p) < 3 and any(l.startswith(title) for l in p)]
    if not hits:
        raise ValueError(f"{title!r} not found")
    return pages[hits[-1]]


def _anc4(pages) -> list[dict]:
    """Table 8.2 is transposed: columns Capitale, Autres Villes, Ensemble Urbain, Rural, Ensemble."""
    lines = _last_page(pages, "Tableau 8.2 Nombre de visites")
    n = r"(\d+(?:\.\d+)?)"
    four = next((m for s in lines if (m := re.match(rf"^4\+ {n} {n} {n} {n} {n}$", s))), None)
    nw = next((m for s in lines if (m := re.match(rf"^Effectif de femmes {n} {n} {n} {n} {n}$", s))), None)
    if not (four and nw):
        raise ValueError("Table 8.2: '4+' or 'Effectif de femmes' row not found")
    out = []
    for i, lab in enumerate(("Capitale", "Autres Villes", "Ensemble Urbain", "Rural", "Total")):
        bd = None if lab == "Total" else ("residence", "Milieu de résidence", lab)
        out.append(_rec("anc_4plus_visits", _WOMEN_5Y, float(four.group(i + 1)), "8.2", "T8.2:4+",
                        base=float(nw.group(i + 1)), breakdown=bd, **_W))
    return out


def _mmr(pages) -> list[dict]:
    lines = _last_page(pages, "Tableau 13.4 Estimation directe")
    for s in lines:
        m = re.match(r"^\(TMM\)\d?\s+(\d+)$", s)
        if m:
            return [_rec("maternal_mortality_ratio", _MMR_POP, float(m.group(1)), "13.4",
                         "T13.4:mmr", unit="per_100000_live_births", **_W)]
    raise ValueError("Table 13.4: MMR line not found")


def _fix(r: dict) -> dict | None:
    t, v = r["table_ref"], r["breakdown_value"]
    if t == "Table 12.3" and r["breakdown"] == "size_at_birth":
        return None
    if t == "Table 11.2":
        if v == "0-5":
            r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total",
                     age_group="0-5 months")
        elif v not in _EBF_AGES:
            return None
    return r


def parse_records(local_path: str) -> list[dict]:
    pages = _prep(_read(local_path))
    recs: list[dict] = []
    for spec in SPECS:
        for r in parse_table(pages, spec, HEADINGS, WRAPPED):
            r = _fix(r)
            if r is not None:
                recs.append(r)
    return recs + _anc4(pages) + _mmr(pages)


def parse(local_path: str):
    return to_frame(parse_records(local_path), SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"madagascar_dhs_2008": parse}
SOURCE_FILE = ("Madagascar", "madagascar_dhs_2008_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_modern", _CMW): 29.2,
    ("contraceptive_prevalence_any", _CMW): 39.9,
    ("anc_skilled_provider", _WOMEN_5Y): 86.3,
    ("anc_4plus_visits", _WOMEN_5Y): 49.3,
    ("facility_delivery", _BIRTHS_5Y): 35.3,
    ("skilled_birth_attendance", _BIRTHS_5Y): 43.9,
    ("vaccination_dtp3", _V): 72.8,
    ("fully_vaccinated_basic", _V): 61.6,
    ("stunting", _ANTH): 50.1,
    ("anaemia_children", "Children age 6-59 months tested for anaemia"): 50.3,
    ("anaemia_women", "Women age 15-49 tested for anaemia"): 35.3,
    ("exclusive_breastfeeding", _EBF): 50.7,
    ("itn_use_children", _ITNC): 45.8,
    ("maternal_mortality_ratio", _MMR_POP): 498.0,
}
