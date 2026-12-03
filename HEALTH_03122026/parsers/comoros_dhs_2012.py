"""Comoros DHS 2012 final report (DGSP, now INSEED, with ICF International) -> tidy health rows.

Official name: "Enquête Démographique et de Santé et à Indicateurs Multiples
(EDSC-MICS II) 2012", a combined DHS-6 / MICS round, report in French
(February 2014). Fieldwork August 2012 - December 2012, so period = 2012,
reference_period = "2012".

SOURCE -- DHS PROGRAM FALLBACK (no NSO-hosted copy of the full report is
retrievable): dhsprogram.com/pubs/pdf/FR278/FR278.pdf. INSEED (inseed.km)
posted the report as (a) a RAR archive ("Rapport EDS-MICS 2012.pdf") whose
only Wayback capture is truncated at exactly 1 MiB, and (b) chapter PDFs that
are slide-style summaries without the report tables; the live inseed.km site
is a maintenance page. See sources/comoros.yaml.

Geography: the three autonomous islands, printed under "Région/Ile" as
Mwali, Ndzuwani, Ngazidja -> breakdown `region`. Residence is printed as
Moroni / Autres villes / Ensemble urbain / Rural.

NOT IN THIS ROUND'S REPORT (nothing is derived):
* HIV prevalence -- EDSC-MICS II did not test for HIV;
* anaemia -- no haemoglobin testing;
* health insurance -- Tables 3.8.1/3.8.2 print the distribution by insurer
  without an "any insurance" column;
* ORS + zinc, the national-schedule vaccination indicator, ANC 8+.

Module-level workarounds (no engine change):
* French report: read_pdf_lines(lang="fr").
* Wide tables typeset sideways on portrait pages (text direction (0,-1), no
  /Rotate flag) are re-read from PyMuPDF character boxes turned 90 degrees
  and grouped by the engine's own _group_lines.
* Captions wrap onto a line starting "caractéristiques sociodémographiques,
  Comores 2012", which the default header end would match; the header end
  used here excludes caption lines.
* "( ) ...", "* ...", "na =" legends and footnote markers printed on a line of
  their own become "Note:" lines; "À suivre…" lines are dropped.
* A group heading wrapped over two lines whose first line is itself a heading
  is joined.
* Table 8.2 (ANC visits) is transposed, by residence only: its "4+" line is
  read directly. Table 13.3's MMR line (with its confidence interval) is read
  directly.
* Table 12.3's "Taille à la naissance" rows are 5-year rates in a 10-year
  table: dropped.
* Table 11.3 (breastfeeding) has no background breakdown: the 0-1, 2-3, 4-5
  month rows are kept as age rows and the 0-5 row is the national figure.

Indices are 0-based among the row's numeric columns; each comment lists the
printed header order.
"""
from __future__ import annotations

import re

from .dhs_report import HEADINGS as ENGINE_HEADINGS
from .dhs_report import (_FR_DECIMAL, Col, TableSpec, _group_lines, _norm_heading,
                         parse_table, read_pdf_lines, to_frame)

SURVEY = "Comoros DHS 2012"
PERIOD = "2012"
REFERENCE_PERIOD = "2012"

HEADINGS = {
    "région/ile": "region",
    "région/île": "region",
    "nombre d'enfants vivants": "living_children",
    "age de la mère à la naissance": "mother_age",
    "age de la mère à la naissance de l'enfant": "mother_age",
    "âge de la mère à la naissance de l'enfant": "mother_age",
    "age en mois": "age",
    "age (en années)": "age",
    "âge (en années)": "age",
    "lieu d'accouchement": "place_of_delivery",
    "consommation de tabac/ cigarettes par la mère": "smoking_status",
    "consommation de tabac/cigarettes par la mère": "smoking_status",
    "combustible pour cuisiner": "cooking_fuel",
    "type de diarrhée": "diarrhoea_type",
    "intervalle intergénésique en mois": "birth_interval",
    "grosseur à la naissance": "size_at_birth",
    "interview de la mère": "mother_interview_status",
    "intervalle avec la naissance précédente": "birth_interval",
}
WRAPPED = {"mère non interviewée", "secondaire ou", "établissement de", "établissement",
           "moyen ou plus gros que la", "moyen ou plus gros", "ne sait pas/", "pas de présence de",
           "présence de", "normal (imc 18.5-", "en surpoids/obèse"}

_WOMEN_5Y = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_WOMEN_2Y = "Women age 15-49 with a live birth in the 2 years preceding the survey (most recent birth)"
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
_HDR = r"^(caract[ée]ristiques?\s+)?sociod[ée]mographiques?\b(?!.*Comores)"

SPECS = [
    # Any, Modern, F.ster, Pill, IUD, Inj, Impl, M.condom, MAMA, Trad, Rhythm, Withdrawal,
    # Other, Not using, Total, N
    TableSpec("7.4", "Utilisation actuelle de la contraception par", 16,
              [Col(0, "contraceptive_prevalence_any", 15),
               Col(1, "contraceptive_prevalence_modern", 15)], population=_CMW, **_W),
    # Unmet (x3), Met (x3), Demand (x3), % satisfied, % satisfied modern, N
    TableSpec("7.10.1", "Besoins en matière de planification familiale des femmes", 12,
              [Col(10, "fp_demand_satisfied_modern", 11)], population=_CMW, **_W),
    # Doctor, Nurse, Midwife, TBA, Matrone, Other, Missing, No ANC, Total, % trained, N women
    TableSpec("8.1", "Soins prénatals", 11, [Col(9, "anc_skilled_provider", 10)],
              population=_WOMEN_5Y, **_W),
    # Public, Private, Home, Other, Missing, Total, % facility, N births
    TableSpec("8.5", "Lieu de l", 8, [Col(6, "facility_delivery", 7)], population=_BIRTHS_5Y),
    # Doctor, Nurse, Midwife, TBA, Matrone, Other, No one, DK, Total, % trained,
    # % caesarean, N births
    TableSpec("8.6", "Assistance durant l", 12, [Col(9, "skilled_birth_attendance", 11)],
              population=_BIRTHS_5Y),
    # <4h, 4-23h, 1-2d, 3-6d, 7-41d, DK, No PNC, Total, % in 2 days, N women
    TableSpec("8.7", "Moment où les premiers soins postnatals ont été dispensés à la mère", 10,
              [Col(8, "postnatal_check_mother_2days", 9)], population=_WOMEN_2Y, **_W),
    # <1h, 1-3h, 4-23h, 1-2d, 3-6d, DK, No PNC, Total, % in 2 days, N births
    TableSpec("8.9", "Moment où les premiers soins postnatals ont été dispensés au nouveau", 10,
              [Col(8, "postnatal_check_newborn_2days", 9)],
              population="Most recent live births in the 2 years preceding the survey"),
    # % weighed | weight: <2.5, 2.5+, Total, N weighed | size: v.small, smaller, average+,
    # DK, Total, N births
    TableSpec("9.1", "Taille et poids de l", 11, [Col(1, "low_birth_weight", 4)],
              population="Live births in the 5 years preceding the survey with a reported birth weight"),
    # BCG, DTC1-3, Polio0-3, Measles, All, None, % card, N
    TableSpec("9.3", "Vaccinations selon certaines", 13,
              [Col(3, "vaccination_dtp3", 12), Col(8, "vaccination_mcv1", 12),
               Col(9, "fully_vaccinated_basic", 12)], population=_V, age_group="12-23 months"),
    # % ARI, N, % taken to facility/provider, % antibiotics, N with ARI
    TableSpec("9.4", "Prévalence et traitement des symptômes", 5, [Col(2, "ari_care_sought", 4)],
              population="Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # Facility, ORS, RHF, ORS or RHF, Increased fluids, ORT or increased, Antibiotics,
    # Antimotility, Zinc, Home remedy/other, Missing, No treatment, N
    TableSpec("9.7", "Traitement de la diarrhée", 13,
              [Col(1, "diarrhoea_ors", 12), Col(8, "diarrhoea_zinc", 12)],
              population="Children under age 5 with diarrhoea in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # % any net, ITN, LLIN | avg any, ITN, LLIN | N hh | 1 per 2: any, ITN, LLIN | N hh
    TableSpec("10.1", "Possession de moustiquaires par les ménages", 11,
              [Col(1, "itn_household_ownership", 6)], population="Households"),
    # Any net, ITN, LLIN, ITN or IRS, N | in hh with ITN: ITN, N
    TableSpec("10.5", "Utilisation des moustiquaires par les enfants", 7,
              [Col(1, "itn_use_children", 4)], population=_ITNC, age_group="0-59 months"),
    # HAZ: <-3, <-2, mean | WHZ: <-3, <-2, >+2, mean | WAZ: <-3, <-2, >+2, mean | N
    TableSpec("11.1", "État nutritionnel des enfants", 12,
              [Col(1, "stunting", 11), Col(4, "wasting", 11), Col(5, "overweight", 11),
               Col(8, "underweight", 11)], population=_ANTH, age_group="0-59 months"),
    # Not bf, Exclusive, +water, +non-milk, +other milk, +complementary, Total, % bf,
    # N youngest <2, % bottle, N all <2
    TableSpec("11.3", "Type d", 11, [Col(1, "exclusive_breastfeeding", 8)], population=_EBF,
              header_end=r"^Âge en mois", default_breakdown=("age", "Âge en mois")),
    # NN, PNN, 1q0, 4q1, 5q0
    TableSpec("12.1", "Quotients de mortalité des enfants de moins", 5,
              [Col(0, "neonatal_mortality_rate", **_MORT)],
              population="Births in the 5-year period indicated", header_end=r"^ayant précédé l",
              default_breakdown=("years_preceding_survey", "Nombre d'années ayant précédé l'enquête")),
    TableSpec("12.2", "Quotients de mortalité des enfants selon certaines caractéristiques socio", 5,
              [Col(0, "neonatal_mortality_rate", **_MORT)], population=_MORT10, paren_flag=_PY,
              header_end=r"^économique\b"),
    TableSpec("12.3", "Quotients de mortalité des enfants selon certaines caractéristiques démo", 5,
              [Col(0, "neonatal_mortality_rate", **_MORT)], population=_MORT10, paren_flag=_PY,
              header_end=r"^démographique\b"),
]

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
            t = re.sub(r"\s*(À|Á|A) suivre\s?(…|\.\.\.)$", "", s.strip())
            if not t:
                continue
            # legends and footnotes end a table: "( ) Basé sur ...", "* ...",
            # "na=Non applicable", a footnote marker on its own line ("1"), or a
            # footnote sentence ("2 Y compris 2 femmes pour lesquelles ...")
            if (re.match(r"^(\( \)|\*) |^na\s?=|^\d{1,2}$", t)
                    or re.match(r"^\d{1,2} [A-ZÀ-Ý][a-zé'’]* [a-zéà]", t)):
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
    """Table 8.2 is transposed: columns Moroni, Autres villes, Ensemble urbain, Rural, Ensemble."""
    lines = _last_page(pages, "Tableau 8.2 Nombre de visites")
    n = r"(\d+(?:\.\d+)?)"
    four = next((m for s in lines if (m := re.match(rf"^4\+ {n} {n} {n} {n} {n}$", s))), None)
    nw = next((m for s in lines if (m := re.match(rf"^Effectif de femmes {n} {n} {n} {n} {n}$", s))), None)
    if not (four and nw):
        raise ValueError("Table 8.2: '4+' or 'Effectif de femmes' row not found")
    out = []
    for i, lab in enumerate(("Moroni", "Autres villes", "Ensemble urbain", "Rural", "Total")):
        bd = None if lab == "Total" else ("residence", "Milieu de résidence", lab)
        out.append(_rec("anc_4plus_visits", _WOMEN_5Y, float(four.group(i + 1)), "8.2", "T8.2:4+",
                        base=float(nw.group(i + 1)), breakdown=bd, **_W))
    return out


def _mmr(pages) -> list[dict]:
    lines = _last_page(pages, "Tableau 13.3 Mortalité maternelle")
    for s in lines:
        m = re.match(r"^Rapport de mortalité maternelle \(RMM\)\s*\d?\s+(\d+)\s+\[(\d+)\s*;\s*(\d+)\]", s)
        if m:
            return [_rec("maternal_mortality_ratio", _MMR_POP, float(m.group(1)), "13.3",
                         "T13.3:mmr", unit="per_100000_live_births",
                         ci_low=float(m.group(2)), ci_high=float(m.group(3)), **_W)]
    raise ValueError("Table 13.3: MMR line not found")


def _fix(r: dict) -> dict | None:
    t, v = r["table_ref"], r["breakdown_value"]
    if t == "Table 12.3" and r["breakdown"] == "size_at_birth":
        return None          # 5-year rates (footnote 3) in a 10-year table
    if t == "Table 11.3":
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


PARSERS = {"comoros_dhs_2012": parse}
SOURCE_FILE = ("Comoros", "comoros_dhs_2012_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_modern", _CMW): 14.2,
    ("fp_demand_satisfied_modern", _CMW): 27.8,
    ("anc_skilled_provider", _WOMEN_5Y): 92.1,
    ("anc_4plus_visits", _WOMEN_5Y): 48.9,
    ("facility_delivery", _BIRTHS_5Y): 76.1,
    ("skilled_birth_attendance", _BIRTHS_5Y): 82.2,
    ("postnatal_check_mother_2days", _WOMEN_2Y): 48.8,
    ("vaccination_dtp3", _V): 72.7,
    ("fully_vaccinated_basic", _V): 61.9,
    ("itn_use_children", _ITNC): 41.1,
    ("stunting", _ANTH): 30.1,
    ("exclusive_breastfeeding", _EBF): 12.1,
    ("maternal_mortality_ratio", _MMR_POP): 172.0,
}
