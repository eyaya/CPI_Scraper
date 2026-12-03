"""Congo DHS 2005 final report (CNSEE, with ORC Macro) -> tidy health rows.

Official name: "Enquête Démographique et de Santé du Congo (EDSC-I) 2005",
Centre National de la Statistique et des Études Économiques (CNSEE, Ministère
du Plan, now the Institut National de la Statistique) with ORC Macro (MEASURE
DHS); rapport final, 2006. French-language report, DHS-5 layout. Fieldwork
July - November 2005 -> period 2005, reference_period "2005".

SOURCE: the CNSEE never posted the final report (its site, cnsee.org, held
only the March 2006 preliminary report "Congo EDSC-1.pdf", 36 pages, and an
activity note), so the file is the DHS Program's FR182 -- FALLBACK copy (see
sources/congo_dhs_2005.yaml).

Geography: the report's 4 analytical regions (Brazzaville, Pointe-Noire, Sud,
Nord; heading "Région") -> breakdown `region`. Residence Urbain / Rural.

Topics: CPR any / modern (5.5), ANC from trained personnel (9.1), ANC 4+
(9.2, transposed, by residence only), assistance at delivery by trained
personnel (9.6), postnatal check of the mother within 2 days for the most
recent NON-INSTITUTIONAL birth (9.8), DTP3 / measles / all basic
vaccinations (9.10), care sought for ARI and/or fever (9.12), ORS (9.15), ITN
ownership (10.1), children under ITN (10.2), exclusive breastfeeding (11.2,
by age only), anaemia children / women (11.8, 11.9), stunting / wasting /
underweight (11.10), NMR by 5-year period (12.1) and 10-year by background
(12.2, 12.3), MMR 781 for the 7 years (0-6) preceding the survey (13.4).

CAUTION ON "TRAINED PERSONNEL": Tables 9.1 and 9.6 print "Ensemble du
personnel formé" = doctor, nurse, midwife AND matrone / aide-soignante /
community health agent (footnote 1). That is the only summary column the
report prints; it is kept as anc_skilled_provider / skilled_birth_attendance
as published (doctor + nurse + midwife would have to be summed: not done).

NOT IN THIS ROUND'S REPORT (nothing is derived):
* facility delivery -- Table 9.5 prints public and private sector separately,
  no "health facility" total;
* demand satisfied by modern methods -- Table 8.4 prints total demand
  satisfied only;
* HIV prevalence -- EDSC-I did not test (the 2009 ESIS-C did);
* low birth weight -- Table 9.7 prints size at birth / weight distribution
  without a "< 2.5 kg among weighed" figure by background;
* overweight, zinc, ORS+zinc, newborn PNC, health insurance, ANC 8+,
  national-schedule vaccination: not tabulated.

Workarounds kept in this module (shared engine unchanged):
* French report: read_pdf_lines(lang="fr"). Group headings wrapped over two
  lines ("Quintiles de bien-être" / "économique") are joined.
* Table 12.3 is printed beside a column of running text: on its page only
  the words right of the table's left edge are kept.
* Table 12.1 prints the calendar period as a label column ("0-4 2001-2005"):
  the label is cut to the years-before-survey band.
* "-" cells (no cases) are read as na. "( ) Basé sur ..." / "* Basé sur ..."
  legends end a table.
* Table 9.2 is transposed (rows = visit counts, columns Urbain / Rural /
  Total): its "4+" and "Effectif de femmes" lines are read directly.
  Table 13.4's MMR line is read directly.
* Table 11.2 is by age only: EBF kept for <2, 2-3, 4-5 months; the "<6" row
  is the national figure (age 0-5 months).
* Table 12.3's "Grosseur à la naissance" rows are 5-year rates in a 10-year
  table (footnote 3): dropped.

Indices are 0-based among the row's numeric columns; each comment lists the
printed header order.
"""
from __future__ import annotations

import re

from .dhs_report import HEADINGS as ENGINE_HEADINGS
from .dhs_report import (_FR_DECIMAL, Col, TableSpec, _group_lines, _norm_heading,
                         parse_table, read_pdf_lines, to_frame)

SURVEY = "Congo DHS 2005"
PERIOD = "2005"
REFERENCE_PERIOD = "2005"

HEADINGS = {
    "âge de la mère à la naissance de l'enfant": "mother_age",
    "âge de la mère à la naissance": "mother_age",
    "âge à la naissance": "mother_age",
    "âge de l'enfant en mois": "age",
    "âge des enfants en mois": "age",
    "âge en années": "age",
    "nombre d'enfants vivants": "living_children",
    "intervalle avec la naissance précédente": "birth_interval",
    "intervalle intergénésique en mois": "birth_interval",
    "grosseur à la naissance": "size_at_birth",
    "sexe de l'enfant": "sex",
    "âge de la mère": "mother_age",
    "niveau d'instruction de la mère": "education",
    "statut d'enquête de la mère": "mother_interview_status",
    "situation de la mère": "mother_interview_status",
    "état de la femme": "maternity_status",
    "nombre d'enfants nés vivants": "children_ever_born",
    "enfants nés vivants": "children_ever_born",
}
WRAPPED = {"secondaire ii cycle", "secondaire 2nd cycle", "mère non enquêtée mais",
           "mère non enquêtée, pas"}

_CMW = "Currently married women age 15-49"
_W5 = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_LB5 = "Live births in the 5 years preceding the survey"
_PNC = ("Women age 15-49 with a non-institutional live birth in the 5 years preceding the survey "
        "(most recent non-institutional birth)")
_V = "Children age 12-23 months"
_ARI = "Children under age 5 with symptoms of ARI and/or fever in the 2 weeks preceding the survey"
_DIAR = "Children under age 5 with diarrhoea in the 2 weeks preceding the survey"
_ITNC = "Children under age 5 who stayed in the household the night before the survey"
_EBF = "Youngest children age 0-5 months living with their mother"
_ANAC = "Children age 6-59 months tested for anaemia"
_ANAW = "Women age 15-49 tested for anaemia"
_ANTH = "Children under age 5 (de facto, measured)"
_NMR5 = "Births in the 5-year period indicated"
_NMR10 = "Births in the 10-year period preceding the survey"
_MMR = "Live births in the 7 years preceding the survey"
_W = dict(sex="female", age_group="15-49")
_NMR = [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")]
_PY = "based on 250-499 person-months of exposure"

SPECS = [
    # Any, Modern, F.ster, Pill, IUD, Inj, M.condom, Other modern, Any trad, LAM,
    # Periodic abstinence, Withdrawal, Other, Not using, Total, N
    TableSpec("5.5", "Utilisation actuelle de la contraception par", 16,
              [Col(0, "contraceptive_prevalence_any", 15),
               Col(1, "contraceptive_prevalence_modern", 15)], population=_CMW, **_W),
    # Doctor, Midwife, Nurse, Matrone/aide/CHW, Trained personnel (sum), Other/ND,
    # No one, Total, N women
    TableSpec("9.1", "Soins prénatals", 9, [Col(4, "anc_skilled_provider", 8)],
              population=_W5, **_W),
    # Doctor, Midwife, Nurse, Matrone/aide, Trained (sum), TBA, Relative/other,
    # No one/ND, Total, N births
    TableSpec("9.6", "Assistance lors de l", 10, [Col(4, "skilled_birth_attendance", 9)],
              population=_LB5),
    # 0-2 days, 3-6 days, 7+ days, No visit, Total, N women (non-institutional births)
    TableSpec("9.8", "Examens postnatals", 6, [Col(0, "postnatal_check_mother_2days", 5)],
              population=_PNC, paren_flag="based on 25-49 unweighted cases", **_W),
    # BCG, DTC1-3, Polio0-3, Measles, All basic (excl. yellow fever), None, Yellow fever,
    # All incl. yellow fever, % card seen, N
    TableSpec("9.10", "Vaccinations selon certaines", 15,
              [Col(3, "vaccination_dtp3", 14), Col(8, "vaccination_mcv1", 14),
               Col(9, "fully_vaccinated_basic", 14)], population=_V, age_group="12-23 months"),
    # % ARI, % fever, N children, % treatment sought, N with ARI and/or fever
    TableSpec("9.12", "Prévalence et traitement des Infections", 5,
              [Col(3, "ari_care_sought", 4)], population=_ARI, age_group="0-59 months"),
    # Treatment sought, ORS packets, Home solution, ORS or home, Increased fluids,
    # ORT, Pills/syrup, Injection, Home remedy, No treatment, N
    TableSpec("9.15", "Traitement de la diarrhée", 11, [Col(1, "diarrhoea_ors", 10)],
              population=_DIAR, age_group="0-59 months"),
    # Any net: >=1, >1, mean | treated: >=1, >1, mean | ITN: >=1, >1, mean | N hh
    TableSpec("10.1", "Possession de moustiquaires", 10,
              [Col(6, "itn_household_ownership", 9)], population="Households"),
    # Any net, Treated net, ITN, N children
    TableSpec("10.2", "Utilisation des moustiquaires par les enfants", 4,
              [Col(2, "itn_use_children", 3)], population=_ITNC, age_group="0-59 months"),
    # Not bf, Exclusive, +water, +water-based/juice, +other milk, +complementary, Total,
    # N youngest, % bottle, N all <3
    TableSpec("11.2", "Type d", 10, [Col(1, "exclusive_breastfeeding", 7)], population=_EBF,
              header_end=r"^mois allaité", default_breakdown=("age", "Âge en mois")),
    # Mild, Moderate, Severe, Any, N
    TableSpec("11.8", "Prévalence de l", 5, [Col(3, "anaemia_children", 4)],
              population=_ANAC, age_group="6-59 months"),
    TableSpec("11.9", "Prévalence de l", 5, [Col(3, "anaemia_women", 4)], population=_ANAW, **_W),
    # HAZ <-3, <-2 | WHZ <-3, <-2 | WAZ <-3, <-2 | N
    TableSpec("11.10", "État nutritionnel des enfants", 7,
              [Col(1, "stunting", 6), Col(3, "wasting", 6), Col(5, "underweight", 6)],
              population=_ANTH, age_group="0-59 months"),
    # NN, PNN, 1q0, 4q1, 5q0
    TableSpec("12.1", "Mortalité des enfants de moins", 5, _NMR, population=_NMR5,
              header_end=r"^précédant l.enquête",
              default_breakdown=("years_preceding_survey", "Nombre d'années précédant l'enquête")),
    TableSpec("12.2", "Mortalité des enfants selon", 5, _NMR, population=_NMR10, paren_flag=_PY),
    TableSpec("12.3", "Taux de mortalité des enfants", 5, _NMR, population=_NMR10,
              paren_flag=_PY, header_end=r"^démographique\b"),
]

_ALLH = {**ENGINE_HEADINGS, **HEADINGS}
_EBF_AGES = {"<2", "2-3", "4-5"}


def _crop_right(path: str, pages: list[list[str]], table: str) -> None:
    """Rebuild the (last) page carrying the title "Tableau <table>" from the
    words right of the title's left edge and below it (the list of tables
    also prints the title, so the last occurrence is the table itself)."""
    import pymupdf
    hit = None
    with pymupdf.open(path) as doc:
        for i, p in enumerate(doc):
            ws = p.get_text("words")
            for k in range(len(ws) - 1):
                if ws[k][4] == "Tableau" and ws[k + 1][4] == table:
                    hit = (i, ws, ws[k][0] - 1, ws[k][1] - 1)
    if hit is None:
        raise ValueError(f"Tableau {table}: page not found for cropping")
    i, ws, x0, y0 = hit
    keep = [w for w in ws if w[0] >= x0 and w[1] >= y0]
    pages[i] = [_FR_DECIMAL.sub(r"\1.\2", l) for l in _group_lines(keep, merge_thousands=True)]


def _prep(pages: list[list[str]]) -> list[list[str]]:
    out = []
    for lines in pages:
        new: list[str] = []
        for s in lines:
            t = s.strip()
            if not t:
                continue
            t = re.sub(r"(?<=\s)-(?=\s|$)", "na", t)          # "-" = no cases
            if re.match(r"^(\( ?\)|\*) ?(B|b)as|^[A-Z]{2,5} = ", t):
                t = "Note: " + t
            # footnote markers after a heading: "Rang de naissance1, 2", "en mois2 , 3"
            bare = re.sub(r"(?<=[^\W\d_])\s?\d(?:\s?,\s?\d)*$", "", t)
            if bare != t and not re.search(r"\d", bare) and (
                    _ALLH.get(_norm_heading(bare))
                    or (new and _ALLH.get(_norm_heading(f"{new[-1]} {bare}")))):
                t = bare
            if new and not re.search(r"\d", t) and not re.search(r"\d\S*$", new[-1]):
                joined = f"{new[-1]} {t}"
                if _ALLH.get(_norm_heading(joined)) and not _ALLH.get(_norm_heading(t)):
                    new[-1] = joined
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
    lines = _last_page(pages, "Tableau 9.2 Nombre de visites")
    n = r"(\d+(?:\.\d+)?)"
    four = next((m for s in lines if (m := re.match(rf"^4\+ {n} {n} {n}$", s))), None)
    nw = next((m for s in lines if (m := re.match(rf"^Effectif de femmes {n} {n} {n}$", s))), None)
    if not (four and nw):
        raise ValueError("Table 9.2: '4+' or 'Effectif de femmes' row not found")
    out = []
    for i, lab in enumerate(("Urbain", "Rural", "Total")):
        bd = None if lab == "Total" else ("residence", "Résidence", lab)
        out.append(_rec("anc_4plus_visits", _W5, float(four.group(i + 1)), "9.2", "T9.2:4+",
                        base=float(nw.group(i + 1)), breakdown=bd, **_W))
    return out


def _mmr(pages) -> list[dict]:
    lines = _last_page(pages, "Tableau 13.4 Estimation directe")
    for s in lines:
        m = re.match(r"^Taux de mortalité maternelle \(TMM\)\d?\s+(\d+)$", s)
        if m:
            return [_rec("maternal_mortality_ratio", _MMR, float(m.group(1)), "13.4",
                         "T13.4:mmr", unit="per_100000_live_births", **_W)]
    raise ValueError("Table 13.4: MMR line not found")


def _fix(r: dict) -> dict | None:
    t, v = r["table_ref"], r["breakdown_value"]
    if t == "Table 12.3" and r["breakdown"] == "size_at_birth":
        return None
    if r["breakdown"] == "mother_interview_status":
        r["breakdown_value"] = re.sub(r" \d$", "", v)       # footnote "ménage 5"
    if t == "Table 12.1":
        r["breakdown_value"] = v.split()[0]
    if t == "Table 11.2":
        if v == "<6":
            r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total",
                     age_group="0-5 months")
        elif v in _EBF_AGES:
            r["age_group"] = f"{v} months"
        else:
            return None
    return r


def parse_records(local_path: str) -> list[dict]:
    pages = read_pdf_lines(local_path, lang="fr")
    _crop_right(local_path, pages, "12.3")
    pages = _prep(pages)
    recs: list[dict] = []
    for spec in SPECS:
        for r in parse_table(pages, spec, HEADINGS, WRAPPED):
            r = _fix(r)
            if r is not None:
                recs.append(r)
    return recs + _anc4(pages) + _mmr(pages)


def parse(local_path: str):
    return to_frame(parse_records(local_path), SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"congo_dhs_2005": parse}
SOURCE_FILE = ("Congo", "congo_dhs_2005_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_any", _CMW): 44.3,
    ("contraceptive_prevalence_modern", _CMW): 12.7,
    ("anc_skilled_provider", _W5): 88.2,
    ("anc_4plus_visits", _W5): 74.7,
    ("skilled_birth_attendance", _LB5): 86.1,
    ("postnatal_check_mother_2days", _PNC): 24.0,
    ("vaccination_dtp3", _V): 68.4,
    ("vaccination_mcv1", _V): 66.2,
    ("fully_vaccinated_basic", _V): 52.1,
    ("ari_care_sought", _ARI): 43.9,
    ("diarrhoea_ors", _DIAR): 18.2,
    ("itn_household_ownership", "Households"): 8.0,
    ("itn_use_children", _ITNC): 6.1,
    ("anaemia_children", _ANAC): 64.7,
    ("anaemia_women", _ANAW): 57.0,
    ("stunting", _ANTH): 26.0,
    ("wasting", _ANTH): 6.5,
    ("underweight", _ANTH): 14.4,
    ("neonatal_mortality_rate", _NMR10): 35.0,
    ("maternal_mortality_ratio", _MMR): 781.0,
}
