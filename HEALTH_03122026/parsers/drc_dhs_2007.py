"""DR Congo DHS 2007 final report (Ministère du Plan, with INS and Macro) -> tidy health rows.

Official name: "Enquête Démographique et de Santé, République Démocratique du
Congo 2007" (EDS-RDC I), Ministère du Plan with the Ministère de la Santé and
Macro International (August 2008). The Institut National de la Statistique
(INS, an agency of the Ministry of Plan) "a abrité le projet et a assuré le
traitement informatique des données" (hosted the project and did the data
processing; double data entry and the reception of blood samples were at the
INS) -- a named implementing partner, so the round counts. French-language
report, DHS-5 layout. Fieldwork January - August 2007 -> period 2007,
reference_period "2007".

SOURCE: no INS-hosted copy exists (ins-rdc.org and ins.cd Wayback CDX hold
only the 2013-14 report), so the file is the DHS Program's FR208 -- FALLBACK
copy (see sources/drc_dhs_2007.yaml).

Geography: the 11 provinces of the time (heading "Province") -> breakdown
`region`. The HIV tables use 4 analysis regions ("Région EDS": Kinshasa,
Ouest, Est, Centre-Sud, groups of provinces) -> breakdown `zone`.

Topics: CPR any / modern (5.5), ANC from trained personnel (8.1), ANC 4+ (8.2,
transposed, by residence only), facility delivery (8.5), delivery by trained
personnel (8.6), PNC within 2 days for the most recent non-institutional
birth (8.7), low birth weight (9.1), DTP3 / measles / all basic (9.3), ARI
care sought (9.4), ORS (9.8), ITN ownership (10.1), children under ITN
(10.2), stunting / wasting / overweight / underweight (11.1), EBF (11.4, by
age only), anaemia children / women (11.8, 11.12.1), NMR by 5-year period
(12.1, incl. its 0-9 year row) and 10-year by background (12.2, 12.3; no
national row printed there), MMR 549 for the 5 years (0-4) preceding the
survey (13.4, no CI printed), HIV prevalence women / men / both 15-49 and men 15-59 (15.3 age,
15.4 socio-economic, 15.5 socio-demographic).

"Trained personnel" in 8.1 / 8.6 = doctor, nurse, midwife and accoucheuse
(footnote 2), as printed.

NOT IN THIS ROUND'S REPORT (nothing is derived):
* demand satisfied by modern methods -- Table 7.3 prints total demand
  satisfied only;
* zinc, ORS+zinc, newborn PNC, ANC 8+, national-schedule vaccination,
  health insurance: not tabulated.

Workarounds kept in this module (shared engine unchanged):
* French report: read_pdf_lines(lang="fr"); group headings wrapped over two
  lines are joined; footnote markers after headings are dropped; "-" cells
  are na; "( ) Basé sur" legends end a table.
* Table 5.5's title is printed without the word "Tableau" ("5.5 Utilisation
  actuelle ..."): restored.
* Table 8.2 is transposed and set beside running text: its "4+" and
  "Effectif de femmes" lines are read directly. Table 13.4's MMR line is
  read directly.
* Table 11.4 is by age only: EBF kept for 0-1, 2-3, 4-5 months; the "0-5"
  row is the national figure.
* Table 12.1 prints the calendar period as a label column: cut to the
  years-before-survey band. 12.3's "Grosseur à la naissance" rows (5-year
  rates) are dropped.
* HIV tables: "Ensemble 15-49 ans" is the Total (taken from 15.4 only),
  "Hommes 50-59 ans" (15.3) / "Ensemble 15-59 ans" (15.4) are men age 15-59.

Indices are 0-based among the row's numeric columns; each comment lists the
printed header order.
"""
from __future__ import annotations

import re

from .dhs_report import HEADINGS as ENGINE_HEADINGS
from .dhs_report import Col, TableSpec, _norm_heading, parse_table, read_pdf_lines, to_frame

SURVEY = "DR Congo DHS 2007"
PERIOD = "2007"
REFERENCE_PERIOD = "2007"

HEADINGS = {
    "province": "region",
    "interview de la mère": "mother_interview_status",
    "consumation de tabac/cigarettes": "smoking_status",
    "nombre de séjours hors du ménage au cours des 12 derniers mois": "times_away",
    "séjours hors du ménage": "time_away",
    "actuellement enceinte": "pregnancy_status",
    "soins prénatals pour la dernière naissance au cours des 3 dernières années": "anc_last_birth",
    "circoncision": "circumcision",
    "intervalle intergénésique en mois": "birth_interval",
    "taille à la naissance de l'enfant": "size_at_birth",
    "combustible utilisé pour cuisiner": "cooking_fuel",
    "type de diarrhée": "diarrhoea_type",
    "statut tabagique de la mère": "smoking_status",
    "état nutritionnel de la mère": "mother_nutritional_status",
    "imc de la mère": "mother_nutritional_status",
    "mère fume": "smoking_status",
    "lieu d'accouchement": "place_of_delivery",
    "région eds": "zone",
    "âge de la mère à la naissance de l'enfant": "mother_age",
    "âge de la mère à la naissance": "mother_age",
    "âge en mois": "age",
    "groupe d'âges": "age",
    "nombre d'enfants vivants": "living_children",
    "nombre d'enfants déjà nés": "children_ever_born",
    "intervalle avec la naissance précédente": "birth_interval",
    "intervalle intergénésique": "birth_interval",
    "grosseur à la naissance": "size_at_birth",
    "taille à la naissance": "size_at_birth",
    "sexe de l'enfant": "sex",
    "niveau d'instruction de la mère": "education",
    "quintile de bien-être économique": "wealth_quintile",
    "état matrimonial": "marital_status",
    "type d'union": "union_type",
    "situation d'emploi (12 derniers mois)": "employment",
    "état de la femme": "maternity_status",
    "statut d'enquête de la mère": "mother_interview_status",
    "situation de la mère": "mother_interview_status",
}
WRAPPED = {"aucune", "séjours hors du ménage pendant", "pas de naissance au cours des", "établissement de", "mère non enquêtée mais", "mère non enquêtée, pas"}

_CMW = "Currently married women age 15-49"
_W5 = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_LB5 = "Live births in the 5 years preceding the survey"
_PNC = ("Women age 15-49 with a non-institutional live birth in the 5 years preceding the survey "
        "(most recent non-institutional birth)")
_LBW = "Live births in the 5 years preceding the survey with a reported birth weight"
_V = "Children age 12-23 months"
_ARI = "Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey"
_DIAR = "Children under age 5 with diarrhoea in the 2 weeks preceding the survey"
_ITNC = "Children under age 5 who stayed in the household the night before the survey"
_EBF = "Youngest children age 0-5 months living with their mother"
_ANAC = "Children age 6-59 months tested for anaemia"
_ANAW = "Women age 15-49 tested for anaemia"
_ANTH = "Children under age 5 (de facto, measured)"
_NMR5 = "Births in the 5-year period indicated"
_NMR10 = "Births in the 10-year period preceding the survey"
_MMR = "Live births in the 5-year period preceding the survey"
_HIV = {"female": "Women age 15-49 tested for HIV", "male": "Men age 15-49 tested for HIV",
        "total": "Women and men age 15-49 tested for HIV"}
_HIV_M59 = "Men age 15-59 tested for HIV"
_W = dict(sex="female", age_group="15-49")
_NMR = [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")]
_PY = "based on 250-499 person-months of exposure"


def _hiv(table, title, **kw):
    """Women / men / both sexes: % HIV positive and number tested."""
    return [TableSpec(table, title, 6, [Col(2 * i, "hiv_prevalence", 2 * i + 1)],
                      population=_HIV[sex], sex=sex, age_group="15-49", **kw)
            for i, sex in enumerate(("female", "male", "total"))]


SPECS = [
    # Any, Modern, F.ster, Pill, Injectables, M.condom, Other modern, Any trad,
    # Periodic abstinence, Withdrawal, Folk, Not using, Total, N
    TableSpec("5.5", "Utilisation actuelle de la contraception par", 14,
              [Col(0, "contraceptive_prevalence_any", 13),
               Col(1, "contraceptive_prevalence_modern", 13)], population=_CMW,
              header_end=r"^Caractéristique conque", **_W),
    # Doctor, Nurse, Midwife, Accoucheuse, Matrone/healer, Other, No one, Total,
    # % trained personnel, N women
    TableSpec("8.1", "Soins prénatals", 10, [Col(8, "anc_skilled_provider", 9)],
              population=_W5, **_W),
    # Public, Private, Home, Other, Total, % in facility, N births
    TableSpec("8.5", "Lieu de l", 7, [Col(5, "facility_delivery", 6)], population=_LB5),
    # Doctor, Nurse, Midwife, Accoucheuse, Matrone, Relative/other, No one, Total,
    # % trained, % caesarean, N births
    TableSpec("8.6", "Assistance lors de l", 11, [Col(8, "skilled_birth_attendance", 10)],
              population=_LB5),
    # % facility delivery, N women | non-facility: 0-2d, 3-6d, 7-41d, DK, None, Total, N
    TableSpec("8.7", "Soins postnatals", 9, [Col(2, "postnatal_check_mother_2days", 8)],
              population=_PNC, **_W),
    # <2.5 kg, 2.5+, Total, N weighed, % weight reported | size: very small, smaller,
    # average+, Total, N births
    TableSpec("9.1", "Taille et poids à la naissance", 10, [Col(0, "low_birth_weight", 3)],
              population=_LBW),
    # BCG, DTC1-3, Polio0-3, Measles, All basic, None, Vit A, Yellow fever, % card, N
    TableSpec("9.3", "Vaccinations selon les caractéristiques", 15,
              [Col(3, "vaccination_dtp3", 14), Col(8, "vaccination_mcv1", 14),
               Col(9, "fully_vaccinated_basic", 14)], population=_V, age_group="12-23 months"),
    # % ARI, N children, % treatment sought, N with ARI
    TableSpec("9.4", "Prévalence et traitement des symptômes", 4,
              [Col(2, "ari_care_sought", 3)], population=_ARI, age_group="0-59 months"),
    # Treatment sought, ORS, Home solution, ORS or home, Increased fluids, ORT or
    # increased, Pills/syrup, IV, Home remedy, No treatment, N
    TableSpec("9.8", "Traitement de la diarrhée", 11, [Col(1, "diarrhoea_ors", 10)],
              population=_DIAR, age_group="0-59 months"),
    # Any net: >=1, >1, mean | treated: >=1, >1, mean | ITN: >=1, >1, mean | N hh
    TableSpec("10.1", "Possession de moustiquaires", 10,
              [Col(6, "itn_household_ownership", 9)], population="Households"),
    # Any net, Treated net, ITN, N children
    TableSpec("10.2", "Utilisation des moustiquaires par les enfants", 4,
              [Col(2, "itn_use_children", 3)], population=_ITNC, age_group="0-59 months"),
    # HAZ <-3, <-2 | WHZ <-3, <-2, >+2 | WAZ <-3, <-2, >+2 | N
    TableSpec("11.1", "État nutritionnel des enfants", 9,
              [Col(1, "stunting", 8), Col(3, "wasting", 8), Col(4, "overweight", 8),
               Col(6, "underweight", 8)], population=_ANTH, age_group="0-59 months"),
    # Not bf, Exclusive, +water, +non-milk liquids, +other milk, +complementary, Total,
    # % currently bf, N youngest <3, % bottle, N all <3
    TableSpec("11.4", "Type d", 11, [Col(1, "exclusive_breastfeeding", 8)], population=_EBF,
              header_end=r"^mois allaité", default_breakdown=("age", "Âge en mois")),
    # Mild, Moderate, Severe, Any, N
    TableSpec("11.8", "Prévalence de l", 5, [Col(3, "anaemia_children", 4)],
              population=_ANAC, age_group="6-59 months"),
    TableSpec("11.12.1", "Prévalence de l", 5, [Col(3, "anaemia_women", 4)],
              population=_ANAW, **_W),
    # NN, PNN, 1q0, 4q1, 5q0
    TableSpec("12.1", "Taux de mortalité des enfants de moins", 5, _NMR, population=_NMR5,
              header_end=r"^l.enquête Période",
              default_breakdown=("years_preceding_survey", "Nombre d'années précédant l'enquête")),
    TableSpec("12.2", "Taux de mortalité des enfants selon", 5, _NMR, population=_NMR10,
              paren_flag=_PY),
    TableSpec("12.3", "Taux de mortalité des enfants selon", 5, _NMR, population=_NMR10,
              paren_flag=_PY, header_end=r"^démographique\b"),
    *_hiv("15.3", "Prévalence du VIH selon l", header_end=r"^Groupe d.âges positifs",
          default_breakdown=("age", "Groupe d'âges")),
    *_hiv("15.4", "Prévalence du VIH selon certaines caractéristiques socio-éco",
          header_end=r"^socio-économique\b"),
    *_hiv("15.5", "Prévalence du VIH selon certaines caractéristiques sociod"),
]

_ALLH = {**ENGINE_HEADINGS, **HEADINGS}
_EBF_AGES = {"0-1", "2-3", "4-5"}


def _title_fix(pages: list[list[str]]) -> list[list[str]]:
    """'5.5 Utilisation actuelle ...' is printed without 'Tableau' at a page top."""
    for pg in pages:
        if pg and re.match(r"^5\.5 Utilisation actuelle de la contraception par", pg[0]):
            pg[0] = "Tableau " + pg[0]
    return pages


def _prep(pages: list[list[str]]) -> list[list[str]]:
    out = []
    for lines in pages:
        new: list[str] = []
        for s in lines:
            t = s.strip()
            if not t:
                continue
            t = re.sub(r"(?<=\s)-(?=\s|$)", "na", t)          # "-" = no cases
            if re.match(r"^(\( ?\)|\*) ?(B|b)as|^[A-Z]{2,5} = |^na ?=", t):
                t = "Note: " + t
            # a footnote "1 Y compris ..." (the engine wants a lower-case 2nd letter)
            if re.match(r"^\d{1,2} [A-ZÀ-Ý]", t) and len(t) > 30 and not re.search(r"\d\)?$", t):
                t = "Note: " + t
            # footnote markers after a heading: "Rang de naissance1, 2", "en mois2 , 3"
            bare = re.sub(r"(?<=[^\W\d_])\s?\d(?:\s?,\s?\d)*$", "", t)
            if bare != t and not re.search(r"\d", bare) and (
                    _ALLH.get(_norm_heading(bare))
                    or (new and _ALLH.get(_norm_heading(f"{new[-1]} {bare}")))):
                t = bare
            if new and not re.search(r"\d", t) and not re.search(r"\d\S*$", new[-1]):
                joined = new[-1] + t if new[-1].endswith("-") else f"{new[-1]} {t}"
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
            if sum("...." in l for l in p) < 3 and any(title in l for l in p)]
    if not hits:
        raise ValueError(f"{title!r} not found")
    return pages[hits[-1]]


def _anc4(pages) -> list[dict]:
    """Table 8.2 is transposed (Urbain / Rural / Ensemble) and set beside text."""
    lines = _last_page(pages, "Tableau 8.2 Nombre de visites")
    n = r"(\d+(?:\.\d+)?)"
    four = [m for s in lines if (m := re.search(rf"(?:^|\s)4\+ {n} {n} {n}$", s))]
    nw = [m for s in lines if (m := re.search(rf"(?:^|\s)Effectif de femmes {n} {n} {n}$", s))]
    if len(four) != 1 or len(nw) != 1:
        raise ValueError("Table 8.2: '4+' or 'Effectif de femmes' row not found exactly once")
    out = []
    for i, lab in enumerate(("Urbain", "Rural", "Total")):
        bd = None if lab == "Total" else ("residence", "Milieu de résidence", lab)
        out.append(_rec("anc_4plus_visits", _W5, float(four[0].group(i + 1)), "8.2", "T8.2:4+",
                        base=float(nw[0].group(i + 1)), breakdown=bd, **_W))
    return out


def _mmr(pages) -> list[dict]:
    lines = _last_page(pages, "Tableau 13.4 Estimation directe")
    for s in lines:
        m = re.search(r"\(TMM\)[a-z\d]?\s+(\d+)$", s)
        if m:
            return [_rec("maternal_mortality_ratio", _MMR, float(m.group(1)), "13.4",
                         "T13.4:mmr", unit="per_100000_live_births", **_W)]
    raise ValueError("Table 13.4: MMR line not found")


def _hiv_rows(r: dict) -> dict | None:
    v = r["breakdown_value"].replace("–", "-")
    t = r["table_ref"]
    if v == "Ensemble 15-49 ans":
        if t != "Table 15.4":
            return None
        r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total",
                 geography="Total country")
    elif v == "Ensemble 15-59 ans":
        if t != "Table 15.4":
            return None
        r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total",
                 geography="Total country", population=_HIV_M59, age_group="15-59")
    elif v == "Hommes 50-59 ans":
        if t != "Table 15.3":
            return None
        r.update(breakdown="age", breakdown_label="Groupe d'âges", breakdown_value="50-59",
                 population=_HIV_M59, age_group="50-59", geography="Total country")
    return r


def _fix(r: dict) -> dict | None:
    t, v = r["table_ref"], r["breakdown_value"]
    if t == "Table 12.3" and r["breakdown"] == "size_at_birth":
        return None
    if r["breakdown"] == "mother_interview_status":
        r["breakdown_value"] = re.sub(r" \d$", "", v)       # footnote "ménage 5"
    if t == "Table 12.1":
        r["breakdown_value"] = v.split()[0]
    if t == "Table 11.4":
        if v == "0-5":
            r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total",
                     age_group="0-5 months")
        elif v in _EBF_AGES:
            r["age_group"] = f"{v} months"
        else:
            return None
    if r["topic"] == "hiv_prevalence":
        return _hiv_rows(r)
    return r


def parse_records(local_path: str) -> list[dict]:
    pages = _prep(_title_fix(read_pdf_lines(local_path, lang="fr")))
    recs: list[dict] = []
    for spec in SPECS:
        for r in parse_table(pages, spec, HEADINGS, WRAPPED):
            r = _fix(r)
            if r is not None:
                recs.append(r)
    return recs + _anc4(pages) + _mmr(pages)


def parse(local_path: str):
    return to_frame(parse_records(local_path), SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"drc_dhs_2007": parse}
SOURCE_FILE = ("DR_Congo", "drc_dhs_2007_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_any", _CMW): 20.6,
    ("contraceptive_prevalence_modern", _CMW): 5.8,
    ("anc_skilled_provider", _W5): 85.3,
    ("anc_4plus_visits", _W5): 46.7,
    ("facility_delivery", _LB5): 70.1,
    ("skilled_birth_attendance", _LB5): 74.0,
    ("postnatal_check_mother_2days", _PNC): 7.9,
    ("low_birth_weight", _LBW): 7.7,
    ("vaccination_dtp3", _V): 45.0,
    ("vaccination_mcv1", _V): 62.9,
    ("fully_vaccinated_basic", _V): 30.6,
    ("ari_care_sought", _ARI): 41.9,
    ("diarrhoea_ors", _DIAR): 30.8,
    ("itn_household_ownership", "Households"): 9.2,
    ("itn_use_children", _ITNC): 5.8,
    ("stunting", _ANTH): 45.5,
    ("wasting", _ANTH): 10.0,
    ("underweight", _ANTH): 25.1,
    ("anaemia_children", _ANAC): 71.4,
    ("anaemia_women", _ANAW): 52.9,
    ("hiv_prevalence", _HIV["female"]): 1.6,
    ("hiv_prevalence", _HIV["male"]): 0.9,
    ("hiv_prevalence", _HIV["total"]): 1.3,
    ("hiv_prevalence", _HIV_M59): 0.9,
    ("maternal_mortality_ratio", _MMR): 549.0,
}
