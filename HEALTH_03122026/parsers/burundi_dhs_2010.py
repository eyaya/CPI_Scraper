"""Burundi DHS 2010 final report (ISTEEBU and INSP, with ICF International) -> tidy health rows.

Official name: "Enquête Démographique et de Santé au Burundi 2010" (EDSB-II
2010), DHS-6, report in French (2012). Fieldwork August 2010 - January 2011,
so period = 2010, reference_period = "2010/11".

Source: ISTEEBU's own file
(www.isteebu.bi/wp-content/uploads/2020/10/Burundi-EDS-2010-FINAL-REPORT.pdf)
via its Wayback `id_` capture of 2021-12-28 (the ISTEEBU site was replaced by
insbu.bi and the file is 404 now); see sources/burundi_dhs_2010.yaml.

Geography: the 2010 report tabulates 5 regions (Bujumbura Mairie, Nord,
Centre-Est, Ouest, Sud) under "Région" -> breakdown `region`; provinces are
not tabulated.

HIV: Table 15.3 (by age) and Table 15.4 (residence, region, education,
wealth, religion, employment) for women, men and both sexes age 15-49. The
men-only 15-59 lines are dropped; "Ensemble 15-49" is the national row.
Cells printed "<0.1" are not a number and are not emitted.

NOT IN THIS ROUND'S REPORT (nothing is derived):
* health insurance -- Tables 3.8.1/3.8.2 print the distribution by insurer
  without an "any insurance" column;
* children under an ITN -- Table 11.4 prints use of LLINs (MIILDA) only;
* ORS + zinc, the national-schedule vaccination indicator, ANC 8+.

Module-level workarounds (no engine change):
* French report: read_pdf_lines(lang="fr").
* Wide tables typeset sideways on portrait pages (text direction (0,-1), no
  /Rotate flag: Tables 7.4 and 9.9) are re-read from PyMuPDF character boxes
  turned 90 degrees and grouped by the engine's own _group_lines.
* Headers end with a third line "et économique ..." (after "Caractéristique"
  / "sociodémographique"), so that is the header end used by default.
* "na-" cells (Table 12.3) become "na"; "( ) ...", "* ...", "na=..." legends
  and footnote markers printed on a line of their own become "Note:" lines.
* A group heading wrapped over two lines whose first line is itself a heading
  ("Niveau d'instruction de la" / "mère") is joined.
* Table 8.2 is transposed (by residence only): its "4+" line is read
  directly. Table 13.4's MMR line ("Rapport de mortalité maternelle (RMM)1
  500") is read directly.
* Table 12.3's "Taille à la naissance" rows are 5-year rates in a 10-year
  table: dropped.
* Table 10.3 (breastfeeding) has no background breakdown: the 0-1, 2-3, 4-5
  month rows are kept as age rows and the 0-5 row is the national figure.

Indices are 0-based among the row's numeric columns; each comment lists the
printed header order.
"""
from __future__ import annotations

import re

from .dhs_report import HEADINGS as ENGINE_HEADINGS
from .dhs_report import (_FR_DECIMAL, Col, TableSpec, _group_lines, _norm_heading,
                         parse_table, read_pdf_lines, to_frame)

SURVEY = "Burundi DHS 2010"
PERIOD = "2010"
REFERENCE_PERIOD = "2010/11"

HEADINGS = {
    "nombre d'enfants vivants": "living_children",
    "âge de la mère à la naissance de l'enfant": "mother_age",
    "lieu d'accouchement": "place_of_delivery",
    "consommation de tabac/ cigarettes par la mère": "smoking_status",
    "consommation de tabac/cigarettes": "smoking_status",
    "type de diarrhée": "diarrhoea_type",
    "intervalle intergénésique en mois": "birth_interval",
    "interview de la mère": "mother_interview_status",
    "effectif d'enfants nés vivants": "children_ever_born",
    "grossesse/allaitement": "maternity_status",
    "utilise un diu": "using_iud",
    "âge (en mois)": "age",
    "religion": "religion",
    "emploi (durant les 12 derniers mois)": "employment",
    "intervalle avec la naissance précédente": "birth_interval",
}
WRAPPED = {"mère non interviewée", "secondaire ou", "établissement de", "établissement",
           "moyen ou plus gros", "ne sait pas/", "normal (imc 18.5-", "en surpoids/"}

_WOMEN_5Y = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_WOMEN_2Y = "Women age 15-49 with a live birth in the 2 years preceding the survey (most recent birth)"
_BIRTHS_5Y = "Live births in the 5 years preceding the survey"
_CMW = "Currently married women age 15-49"
_ANTH = "Children under age 5 (de facto, measured)"
_V = "Children age 12-23 months"
_EBF = "Youngest children age 0-5 months living with their mother"
_MORT10 = "Births in the 10-year period preceding the survey"
_MMR_POP = "Live births in the 7 years preceding the survey"
_HIV = {"female": "Women age 15-49 tested for HIV", "male": "Men age 15-49 tested for HIV",
        "total": "Women and men age 15-49 tested for HIV"}
_MORT = dict(unit="per_1000_live_births")
_PY = "based on 250-499 unweighted person-years"
_W = dict(sex="female", age_group="15-49")
_HDR = r"^et économique\b"


def _hiv(tid, title, **kw):
    return [TableSpec(tid, title, 6, [Col(i, "hiv_prevalence", i + 1)], population=_HIV[sex],
                      sex=sex, age_group="15-49", **kw)
            for i, sex in ((0, "female"), (2, "male"), (4, "total"))]


SPECS = [
    # Any, Modern, F.ster, Pill, IUD, Inj, Impl, M.condom, Other, Trad, Rhythm, Withdrawal,
    # Not using, Total, N
    TableSpec("7.4", "Utilisation actuelle de la contraception par", 15,
              [Col(0, "contraceptive_prevalence_any", 14),
               Col(1, "contraceptive_prevalence_modern", 14)], population=_CMW, **_W),
    # Unmet (x3), Met (x3), Demand (x3), % satisfied, % satisfied modern, N
    TableSpec("7.8", "Besoins en matière de planification familiale", 12,
              [Col(10, "fp_demand_satisfied_modern", 11)], population=_CMW, **_W),
    # Doctor, Nurse/midwife, Other, No one, Total, % health provider, N women
    TableSpec("8.1", "Soins prénatals", 7, [Col(5, "anc_skilled_provider", 6)],
              population=_WOMEN_5Y, **_W),
    # Public, Private, Home, Other, Total, % facility, N births
    TableSpec("8.5", "Lieu de l", 7, [Col(5, "facility_delivery", 6)], population=_BIRTHS_5Y),
    # Doctor, Nurse/midwife, TBA, Relative/other, No one, Total, % health provider,
    # % caesarean, N births
    TableSpec("8.6", "Assistance lors de l", 9, [Col(6, "skilled_birth_attendance", 8)],
              population=_BIRTHS_5Y),
    # <4h, 4-23h, 1-2d, 3-6d, 7-41d, No PNC, Total, % in 2 days, N women
    TableSpec("8.7", "Soins postnatals", 9, [Col(7, "postnatal_check_mother_2days", 8)],
              population=_WOMEN_2Y, **_W),
    # <1h, 1-3h, 4-23h, 1-2d, 3-6d, No PNC, Total, % in 2 days, N births
    TableSpec("8.9", "Moment où les premiers soins postnatals ont été dispensés au nouveau", 9,
              [Col(7, "postnatal_check_newborn_2days", 8)],
              population="Most recent live births in the 2 years preceding the survey"),
    # % weighed | weight: <2.5, 2.5+, Total, N weighed | size: v.small, smaller, average+,
    # DK, Total, N births
    TableSpec("9.1", "Taille et poids de l", 11, [Col(1, "low_birth_weight", 4)],
              population="Live births in the 5 years preceding the survey with a reported birth weight"),
    # BCG, Penta1-3, Polio0-3, Measles, All, None, % card, N
    TableSpec("9.3", "Vaccinations selon certaines", 13,
              [Col(3, "vaccination_dtp3", 12), Col(8, "vaccination_mcv1", 12),
               Col(9, "fully_vaccinated_basic", 12)], population=_V, age_group="12-23 months",
              header_end=r"^sociodémographique\b"),
    # % ARI, N, % taken to facility/provider, % antibiotics, N with ARI
    TableSpec("9.5", "Prévalence et traitement des Infections", 5, [Col(2, "ari_care_sought", 4)],
              population="Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # Facility, ORS, RHF, ORS or RHF, Increased fluids, ORT or increased, Antibiotics,
    # Antimotility, Zinc, IV, Home remedy, Missing, No treatment, N
    TableSpec("9.9", "Traitement de la diarrhée", 14,
              [Col(1, "diarrhoea_ors", 13), Col(8, "diarrhoea_zinc", 13)],
              population="Children under age 5 with diarrhoea in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # HAZ: <-3, <-2, mean | WHZ: <-3, <-2, >+2, mean | WAZ: <-3, <-2, >+2, mean | N
    TableSpec("10.1", "État nutritionnel des enfants", 12,
              [Col(1, "stunting", 11), Col(4, "wasting", 11), Col(5, "overweight", 11),
               Col(8, "underweight", 11)], population=_ANTH, age_group="0-59 months"),
    # Not bf, Exclusive, +water, +non-milk, +other milk, +complementary, Total, % bf,
    # N youngest <2, % bottle, N all <2
    TableSpec("10.3", "Type d", 11, [Col(1, "exclusive_breastfeeding", 8)], population=_EBF,
              header_end=r"^Âge en mois", default_breakdown=("age", "Âge en mois")),
    # Any, mild, moderate, severe, N
    TableSpec("10.7", "Prévalence de l", 5, [Col(0, "anaemia_children", 4)],
              population="Children age 6-59 months tested for anaemia", age_group="6-59 months",
              header_end=r"^sociodémographique\b"),
    TableSpec("10.11.1", "Prévalence de l", 5, [Col(0, "anaemia_women", 4)],
              population="Women age 15-49 tested for anaemia", header_end=r"^sociodémographique\b",
              **_W),
    # Any net: >=1, >1, avg | ITN: >=1, >1, avg | LLIN: >=1, >1, avg | N hh
    TableSpec("11.1", "Possession de moustiquaires", 10, [Col(3, "itn_household_ownership", 9)],
              population="Households"),
    # (label carries the period, e.g. "0-4 2006-2011") NN, PNN, 1q0, 4q1, 5q0
    TableSpec("12.1", "Quotients de mortalité des enfants de moins", 5,
              [Col(0, "neonatal_mortality_rate", **_MORT)],
              population="Births in the 5-year period indicated", header_end=r"^précédé l.enquête",
              default_breakdown=("years_preceding_survey", "Nombre d'années ayant précédé l'enquête")),
    TableSpec("12.2", "Quotients de mortalité des enfants selon certaines caractéristiques socio", 5,
              [Col(0, "neonatal_mortality_rate", **_MORT)], population=_MORT10, paren_flag=_PY),
    TableSpec("12.3", "Quotients de mortalité des enfants selon certaines caractéristiques démo", 5,
              [Col(0, "neonatal_mortality_rate", **_MORT)], population=_MORT10, paren_flag=_PY,
              header_end=r"^\(NN\)"),
    # Women: %, N | Men: %, N | Total: %, N
    *_hiv("15.3", "Prévalence du VIH selon l", header_end=r"^Groupe d.âges\b",
          default_breakdown=("age", "Groupe d'âges")),
    *_hiv("15.4", "Prévalence du VIH selon certaines caractéristiques socio",
          header_end=r"^(sociodémographique|socio-économique|et économique)\b(?!.*Burundi)"),
]

_DEFAULT_HDR = TableSpec("", "", 0, []).header_end
for _s in SPECS:
    if _s.header_end == _DEFAULT_HDR:
        _s.header_end = _HDR

_ALLH = {**ENGINE_HEADINGS, **HEADINGS}
_EBF_AGES = {"0-1", "2-3", "4-5"}
_HIV_TABLES = ("15.3", "15.4")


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
        new, tid = [], None
        for s in lines:
            t = re.sub(r"\s*(À|A) suivre\s?(…|\.\.\.)$", "", s.strip())
            if not t:
                continue
            m = re.match(r"^Tableau (\d+\.\d+(?:\.\d+)?)", t)
            if m:
                tid = m.group(1)
            t = re.sub(r"(?<=\s)na-(?=\s|$)", "na", t)
            # legends and footnotes end a table: "( ) Basé sur ...", "* ...",
            # "na=Non applicable", and footnote markers printed on their own
            # line ("1") or before a sentence ("1 Y compris les manquants.")
            if (re.match(r"^(\( \)|\*) |^na\s?=|^\d{1,2}$|^Les besoins (non )?satisfaits", t)
                    or re.match(r"^\d{1,2} [A-ZÀ-Ý][^\d]*$", t)):
                t = "Note: " + t
            if tid in _HIV_TABLES:
                t = re.sub(r"(?<=\s)\(?<0\.1\)?(?=\s|$)", "na", t)
                if t.startswith(("50-5", "55-59 ", "Ensemble 15-59 ")):
                    continue
                t = re.sub(r"^Ensemble 15-49 ", "Ensemble ", t)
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
    """Table 8.2 is transposed (rows = visit counts, columns = Urbain, Rural, Ensemble)."""
    lines = _last_page(pages, "Tableau 8.2 Nombre de visites")
    n = r"(\d+(?:\.\d+)?)"
    four = next((m for s in lines if (m := re.match(rf"^4\+ {n} {n} {n}$", s))), None)
    nw = next((m for s in lines if (m := re.match(rf"^Effectif de femmes {n} {n} {n}$", s))), None)
    if not (four and nw):
        raise ValueError("Table 8.2: '4+' or 'Effectif de femmes' row not found")
    out = []
    for i, lab in enumerate(("Urbain", "Rural", "Total")):
        bd = None if lab == "Total" else ("residence", "Résidence", lab)
        out.append(_rec("anc_4plus_visits", _WOMEN_5Y, float(four.group(i + 1)), "8.2", "T8.2:4+",
                        base=float(nw.group(i + 1)), breakdown=bd, **_W))
    return out


def _mmr(pages) -> list[dict]:
    lines = _last_page(pages, "Tableau 13.4 Estimation directe")
    for s in lines:
        m = re.match(r"^Rapport de mortalité maternelle \(RMM\)\d?\s+(\d+)$", s)
        if m:
            return [_rec("maternal_mortality_ratio", _MMR_POP, float(m.group(1)), "13.4",
                         "T13.4:mmr", unit="per_100000_live_births", **_W)]
    raise ValueError("Table 13.4: MMR line not found")


def _fix(r: dict) -> dict | None:
    t, v = r["table_ref"], r["breakdown_value"]
    if t == "Table 12.3" and r["breakdown"] in ("size_at_birth", "total"):
        return None          # 5-year rows; the national row repeats Table 12.2's
    if t == "Table 15.3" and r["breakdown"] == "total":
        return None          # the same national figure is kept from Table 15.4
    if t == "Table 10.3":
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


PARSERS = {"burundi_dhs_2010": parse}
SOURCE_FILE = ("Burundi", "burundi_dhs_2010_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_modern", _CMW): 17.7,
    ("fp_demand_satisfied_modern", _CMW): 33.0,
    ("anc_skilled_provider", _WOMEN_5Y): 98.9,
    ("anc_4plus_visits", _WOMEN_5Y): 33.4,
    ("facility_delivery", _BIRTHS_5Y): 59.5,
    ("skilled_birth_attendance", _BIRTHS_5Y): 60.3,
    ("postnatal_check_mother_2days", _WOMEN_2Y): 29.8,
    ("fully_vaccinated_basic", _V): 83.0,
    ("stunting", _ANTH): 57.7,
    ("anaemia_children", "Children age 6-59 months tested for anaemia"): 44.5,
    ("hiv_prevalence", _HIV["female"]): 1.7,
    ("hiv_prevalence", _HIV["male"]): 1.0,
    ("hiv_prevalence", _HIV["total"]): 1.4,
    ("maternal_mortality_ratio", _MMR_POP): 500.0,
}
