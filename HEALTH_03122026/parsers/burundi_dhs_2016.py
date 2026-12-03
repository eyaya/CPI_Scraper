"""Burundi DHS 2016-17 final report (ISTEEBU, with MSPLS and ICF) -> tidy health rows.

Official name: "Troisième Enquête Démographique et de Santé au Burundi
(EDSB-III) 2016-2017", DHS-7, report in French (2017). Fieldwork October 2016 -
March 2017, so period = 2016, reference_period = "2016/17". (No later EDSB
final report was published as of November 2026.)

Source: ISTEEBU's own file (www.isteebu.bi/wp-content/uploads/2020/10/EDS-III.pdf)
via its Wayback `id_` capture of 2021-12-29 (the ISTEEBU site was replaced by
insbu.bi and the file is 404 now); see sources/burundi.yaml.

Geography: 18 provinces printed under "Province" (incl. Bujumbura Mairie and
Rumonge) -> breakdown `region`.

HIV: blood was tested. Table 14.3 (by age) and Table 14.4 (by residence,
province, education, wealth, religion, employment) are read for women, men
and both sexes, age 15-49. Cells printed "<0.1" (and "(<0.1)") are not a
number and are not emitted. The men-only 15-59 lines ("50-54", "55-59",
"Ensemble 15-59") are dropped; "Ensemble 15-49" is the national row.
Table 14.5 (demographic characteristics) is not read: several of its labels
wrap across value lines.

NOT IN THIS ROUND: ANC 8+ (DHS-7 tables stop at 4+; Table 9.2 is transposed
and its "4+" line is read directly, by residence only).

Module-level workarounds (no engine change):
* French report: read_pdf_lines(lang="fr").
* Bold "Ensemble" rows are printed a hair above their values, so the label
  comes out alone on its line; it is joined with the following number line.
* Captions that wrap onto a line starting "caractéristiques
  sociodémographiques, EDS-III ..." would match the default header end; the
  header end used here excludes caption lines.
* A group heading wrapped over two lines whose first line is itself a heading
  ("Niveau d'instruction" / "de la mère") is joined.
* Table 3.9.2 (men) ends "Ensemble 15-49", "50-59", "Ensemble 15-59": the first is the
  national row; the other two are kept as men age 15-59.
* Table 8.3's "Taille à la naissance" rows are 5-year rates in a 10-year
  table: dropped.
* Table 11.3 (breastfeeding) has no background breakdown: the 0-1, 2-3, 4-5
  month rows are kept as age rows and the 0-5 row is the national figure.
* Legend lines ("SRO = ...") are turned into "Note:" lines.
* Table 16.5's MMR line (with its confidence interval) is read directly.

Indices are 0-based among the row's numeric columns; each comment lists the
printed header order.
"""
from __future__ import annotations

import re

from .dhs_report import HEADINGS as ENGINE_HEADINGS
from .dhs_report import Col, TableSpec, _norm_heading, parse_table, read_pdf_lines, to_frame

SURVEY = "Burundi DHS 2016"
PERIOD = "2016"
REFERENCE_PERIOD = "2016/17"

HEADINGS = {
    "province": "region",
    "nombre d'enfants vivants": "living_children",
    "niveau d'instruction de la mère": "education",
    "quintiles de bien- être économique": "wealth_quintile",
    "lieu de l'accouchement": "place_of_delivery",
    "statut tabagique de la mère": "smoking_status",
    "statut tabagique": "smoking_status",
    "combustible pour cuisiner": "cooking_fuel",
    "intervalle intergénésique en mois": "birth_interval",
    "intervalle intergénésique en mois 3": "birth_interval",   # spaced footnote
    "grosseur à la naissance": "size_at_birth",
    "interview de la mère": "mother_interview_status",
    "nombre d'enfants déjà nés": "children_ever_born",
    "maternité": "maternity_status",
    "utilise un diu": "using_iud",
    "religion": "religion",
    "emploi (12 derniers mois)": "employment",
}
WRAPPED = {"secondaire ou", "établissement de", "établissement", "moyen ou plus gros que",
           "moyen ou plus gros que la", "mère non interviewée", "fume des", "bujumbura",
           "ne sait pas/", "normal (imc 18.5-", "en surpoids/obèse", "pas de repas"}

_WOMEN_5Y = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_WOMEN_2Y = "Women age 15-49 with a live birth in the 2 years preceding the survey (most recent birth)"
_BIRTHS_5Y = "Live births in the 5 years preceding the survey"
_CMW = "Currently married women age 15-49"
_ANTH = "Children under age 5 (de facto, measured)"
_ITNC = "Children under age 5 who stayed in the household the night before the survey"
_V = "Children age 12-23 months"
_EBF = "Youngest children age 0-5 months living with their mother"
_MMR_POP = "Live births in the 7 years preceding the survey"
_HIV = {"female": "Women age 15-49 tested for HIV", "male": "Men age 15-49 tested for HIV",
        "total": "Women and men age 15-49 tested for HIV"}
_MORT = dict(unit="per_1000_live_births")
_PY = "based on 250-499 unweighted person-years"
_CPR = {"FEMMES ACTUELLEMENT EN UNION": _CMW,
        "FEMME NON EN UNION SEXUELLEMENT ACTIVE": "Sexually active unmarried women age 15-49"}
_W = dict(sex="female", age_group="15-49")
_HDR = r"^(caract[ée]ristiques?\s+)?sociod[ée]mographiques?\b(?!.*EDS-III)"


def _hiv(tid, title, **kw):
    return [TableSpec(tid, title, 6, [Col(i, "hiv_prevalence", i + 1)], population=_HIV[sex],
                      sex=sex, age_group="15-49", **kw)
            for i, sex in ((0, "female"), (2, "male"), (4, "total"))]


SPECS = [
    # Public servants' mutual, Health insurance card, Religious mutual, Private, Other, None,
    # Any insurance, N
    TableSpec("3.9.1", "Couverture médicale : Femme", 8, [Col(6, "health_insurance_coverage", 7)],
              population="Women age 15-49", **_W),
    TableSpec("3.9.2", "Couverture médicale : Homme", 8, [Col(6, "health_insurance_coverage", 7)],
              population="Men age 15-49", sex="male", age_group="15-49"),
    # Any, Modern, F.ster, M.ster, Pill, IUD, Inj, Impl, M.condom, F.condom, EC, MJF, MAMA,
    # Trad, Rhythm, Withdrawal, Other, Not using, Total, N
    TableSpec("7.3.2", "Utilisation actuelle de la contraception selon certaines", 20,
              [Col(0, "contraceptive_prevalence_any", 19),
               Col(1, "contraceptive_prevalence_modern", 19)], sections=_CPR, **_W),
    # Unmet (x3), Met (x3), Demand (x3), N, % satisfied, % satisfied modern
    TableSpec("7.10.1", "Besoins et demande en matière de planification familiale parmi", 12,
              [Col(11, "fp_demand_satisfied_modern", 9)], population=_CMW, **_W),
    # (label carries the period, e.g. "0-4 2013-2017") NN, PNN, 1q0, 4q1, 5q0
    TableSpec("8.1", "Quotients de mortalité des enfants de moins de 5 ans", 5,
              [Col(0, "neonatal_mortality_rate", **_MORT)],
              population="Births in the 5-year period indicated", header_end=r"^l.enquête Période",
              default_breakdown=("years_preceding_survey", "Nombre d'années avant l'enquête")),
    TableSpec("8.2", "Quotients de mortalité des enfants de moins de 5 ans sur une période de 5", 5,
              [Col(0, "neonatal_mortality_rate", **_MORT)],
              population="Births in the 5-year period preceding the survey"),
    TableSpec("8.3", "Quotients de mortalité des enfants de moins de 5 ans sur une période de 10", 5,
              [Col(0, "neonatal_mortality_rate", **_MORT)],
              population="Births in the 10-year period preceding the survey", paren_flag=_PY),
    # Doctor, Midwife, Nurse, Other, No ANC, Total, % skilled, N women
    TableSpec("9.1", "Soins prénatals", 8, [Col(6, "anc_skilled_provider", 7)],
              population=_WOMEN_5Y, **_W),
    # Public, Approved/private, Home, Other, Total, % facility, N births
    TableSpec("9.5", "Lieu de l", 7, [Col(5, "facility_delivery", 6)], population=_BIRTHS_5Y),
    # Doctor, Midwife, Nurse, TBA, Relative/other, No one, Total, % skilled, N births
    TableSpec("9.6", "Assistance au cours de l", 9, [Col(7, "skilled_birth_attendance", 8)],
              population=_BIRTHS_5Y),
    # <4h, 4-23h, 1-2d, 3-6d, 7-41d, DK, No PNC, Total, % in 2 days, N women
    TableSpec("9.8", "Moment où le premier examen postnatal a été dispensé à la mère", 10,
              [Col(8, "postnatal_check_mother_2days", 9)], population=_WOMEN_2Y, **_W),
    # <1h, 1-3h, 4-23h, 1-2d, 3-6d, DK, No PNC, Total, % in 2 days, N births
    TableSpec("9.10", "Moment où le premier examen postnatal a été dispensé au nouveau", 10,
              [Col(8, "postnatal_check_newborn_2days", 9)],
              population="Most recent live births in the 2 years preceding the survey"),
    # Very small, smaller, average+, DK, Total, % weighed, N, % <2.5 kg, N weighed
    TableSpec("10.1", "Taille et poids de l", 9, [Col(7, "low_birth_weight", 8)],
              population="Live births in the 5 years preceding the survey with a reported birth weight"),
    # BCG, DTC1-3, Polio0-3, Pneumo1-3, Rota1-2, Measles1, all basic, all age-appropriate,
    # none, N 12-23 | Measles2, all age-appropriate, N 24-35
    TableSpec("10.3", "Vaccinations par caractéristique", 21,
              [Col(3, "vaccination_dtp3", 17), Col(13, "vaccination_mcv1", 17),
               Col(14, "fully_vaccinated_basic", 17), Col(15, "fully_vaccinated_national", 17)],
              population=_V, age_group="12-23 months"),
    # % ARI, N, % advice/treatment sought, % same/next day, N with ARI
    TableSpec("10.5", "Prévalence et traitement des symptômes", 5, [Col(2, "ari_care_sought", 4)],
              population="Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # ORS, RHF, ORS or RHF, Zinc, ORS+zinc, ORS or fluids, ORT, CF+ORT, Antibiotics,
    # Antimotility, IV, Home remedy, No treatment, N
    TableSpec("10.10", "Thérapie de réhydratation", 14,
              [Col(0, "diarrhoea_ors", 13), Col(3, "diarrhoea_zinc", 13),
               Col(4, "diarrhoea_ors_zinc", 13)],
              population="Children under age 5 with diarrhoea in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # HAZ: <-3, <-2, mean, N | WHZ: <-3, <-2, >+2, mean, N | WAZ: <-3, <-2, >+2, mean, N
    TableSpec("11.1", "État nutritionnel des enfants", 14,
              [Col(1, "stunting", 3), Col(5, "wasting", 8), Col(6, "overweight", 8),
               Col(10, "underweight", 13)], population=_ANTH, age_group="0-59 months"),
    TableSpec("11.3", "Type d", 11, [Col(1, "exclusive_breastfeeding", 8)], population=_EBF,
              header_end=r"^mois\b", default_breakdown=("age", "Âge en mois")),
    # Any, mild, moderate, severe, N
    TableSpec("11.8", "Prévalence de l", 5, [Col(0, "anaemia_children", 4)],
              population="Children age 6-59 months tested for anaemia", age_group="6-59 months"),
    TableSpec("11.13", "Prévalence de l", 5, [Col(0, "anaemia_women", 4)],
              population="Women age 15-49 tested for anaemia", **_W),
    # % any net, % ITN, avg nets, avg ITNs, N hh, % 1 net/2 any, ITN, N hh
    TableSpec("12.1", "Possession de moustiquaires par les ménages", 8,
              [Col(1, "itn_household_ownership", 4)], population="Households",
              header_end=r"^Caract[ée]ristique\b"),
    # % any, % ITN, N | in hh with ITN: % ITN, N
    TableSpec("12.7", "Utilisation des moustiquaires par les enfants", 5,
              [Col(1, "itn_use_children", 2)], population=_ITNC, age_group="0-59 months"),
    # Women: %, N | Men: %, N | Total: %, N
    *_hiv("14.3", "Prévalence du VIH par âge", header_end=r"^Groupe d.âges\b",
          default_breakdown=("age", "Groupe d'âges")),
    *_hiv("14.4", "Prévalence du VIH selon certaines caractéristiques socio"),
]

_DEFAULT_HDR = TableSpec("", "", 0, []).header_end
for _s in SPECS:
    if _s.header_end == _DEFAULT_HDR:
        _s.header_end = _HDR

_ALLH = {**ENGINE_HEADINGS, **HEADINGS}
_EBF_AGES = {"0-1", "2-3", "4-5"}
_NUMS = re.compile(r"^[\d.() *na<]+$")
_HIV_TABLES = ("14.3", "14.4")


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
            if re.match(r"^[A-Z]{2,5}\s?= ", t):
                t = "Note: " + t          # legend ("SRO = ...") ends a table
            if tid in _HIV_TABLES:
                t = re.sub(r"(?<=\s)\(?<0\.1\)?(?=\s|$)", "na", t)
                if t.startswith(("50-5", "55-59 ", "Ensemble 15-59 ")):
                    continue
                t = re.sub(r"^Ensemble 15-49 ", "Ensemble ", t)
            if new and new[-1] == "Ensemble" and _NUMS.match(t):
                new[-1] = f"Ensemble {t}"
                continue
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
    """Table 9.2 is transposed (rows = visit counts, columns = Urbain, Rural, Ensemble)."""
    lines = _last_page(pages, "Tableau 9.2 Nombre de visites")
    n = r"(\d+(?:\.\d+)?)"
    four = next((m for s in lines if (m := re.match(rf"^4\+ {n} {n} {n}$", s))), None)
    nw = next((m for s in lines if (m := re.match(rf"^Effectif de femmes {n} {n} {n}$", s))), None)
    if not (four and nw):
        raise ValueError("Table 9.2: '4+' or 'Effectif de femmes' row not found")
    out = []
    for i, lab in enumerate(("Urbain", "Rural", "Total")):
        bd = None if lab == "Total" else ("residence", "Résidence", lab)
        out.append(_rec("anc_4plus_visits", _WOMEN_5Y, float(four.group(i + 1)), "9.2", "T9.2:4+",
                        base=float(nw.group(i + 1)), breakdown=bd, **_W))
    return out


def _mmr(pages) -> list[dict]:
    lines = _last_page(pages, "Tableau 16.5 Rapport de mortalité maternelle")
    for s in lines:
        m = re.match(r"^Rapport de mortalité maternelle \(RMM\)\d?\s+(\d+)\s+IC\s*:\s*\((\d+)\s+(\d+)\)", s)
        if m:
            return [_rec("maternal_mortality_ratio", _MMR_POP, float(m.group(1)), "16.5",
                         "T16.5:mmr", unit="per_100000_live_births",
                         ci_low=float(m.group(2)), ci_high=float(m.group(3)), **_W)]
    raise ValueError("Table 16.5: MMR line not found")


def _fix(r: dict) -> dict | None:
    t, v = r["table_ref"], r["breakdown_value"]
    if t == "Table 3.9.2" and v.startswith("Ensemble 15"):
        if v == "Ensemble 15-49":
            r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total")
        else:
            r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total",
                     population="Men age 15-59", age_group="15-59")
    if t == "Table 3.9.2" and v == "50-59":
        r.update(breakdown="age", breakdown_label="Groupe d'âges", age_group="50-59",
                 population="Men age 15-59")
    if t == "Table 8.3" and r["breakdown"] == "size_at_birth":
        return None
    if t == "Table 14.3" and r["breakdown"] == "total":
        return None          # the same national figure is kept from Table 14.4
    if t == "Table 11.3":
        if v == "0-5":
            r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total",
                     age_group="0-5 months")
        elif v not in _EBF_AGES:
            return None
    return r


def parse_records(local_path: str) -> list[dict]:
    pages = _prep(read_pdf_lines(local_path, lang="fr"))
    recs: list[dict] = []
    for spec in SPECS:
        for r in parse_table(pages, spec, HEADINGS, WRAPPED):
            r = _fix(r)
            if r is not None:
                recs.append(r)
    return recs + _anc4(pages) + _mmr(pages)


def parse(local_path: str):
    return to_frame(parse_records(local_path), SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"burundi_dhs_2016": parse}
SOURCE_FILE = ("Burundi", "burundi_dhs_2016_final_report.pdf")
CHECKS = {
    ("health_insurance_coverage", "Women age 15-49"): 21.8,
    ("contraceptive_prevalence_modern", _CMW): 22.9,
    ("anc_skilled_provider", _WOMEN_5Y): 99.2,
    ("anc_4plus_visits", _WOMEN_5Y): 49.3,
    ("facility_delivery", _BIRTHS_5Y): 83.9,
    ("skilled_birth_attendance", _BIRTHS_5Y): 85.1,
    ("postnatal_check_mother_2days", _WOMEN_2Y): 51.1,
    ("anaemia_children", "Children age 6-59 months tested for anaemia"): 61.0,
    ("itn_use_children", _ITNC): 39.9,
    ("neonatal_mortality_rate", "Births in the 5-year period preceding the survey"): 23.0,
    ("hiv_prevalence", _HIV["female"]): 1.2,
    ("hiv_prevalence", _HIV["male"]): 0.6,
    ("hiv_prevalence", _HIV["total"]): 0.9,
    ("maternal_mortality_ratio", _MMR_POP): 334.0,
}
