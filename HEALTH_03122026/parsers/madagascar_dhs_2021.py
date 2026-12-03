"""Madagascar DHS 2021 final report (INSTAT, with ICF) -> tidy health rows.

Official name: "Enquête Démographique et de Santé à Madagascar (EDSMD-V)
2021", the fifth EDS, DHS-8 layout, report in French (published 2022).
Fieldwork March - December 2021, so period = 2021, reference_period = "2021".

Source: INSTAT's own file
(instat.mg/documents/upload/main/INSTAT_EDSMD-V_2021_07-09-2022.pdf, live on
the INSTAT site; see sources/madagascar.yaml). Not the DHS Program copy.

Geography: 22 regions printed under "Région" -> breakdown `region`. The report
also prints two sub-domains of Analamanga -- "Antananarivo" (the capital) and
"Analamanga sans Antananarivo" -- just above the Analamanga row; they overlap
Analamanga, so they are kept as breakdown `special_area` (label "Région",
geography "Total country"), and the 22 region rows stay comparable.

NOT IN THIS ROUND: HIV prevalence (no HIV testing in EDSMD-V), maternal
mortality (no maternal mortality chapter), ANC 8+ (only 4+ is tabulated, and
only by residence: Table 9.2 is transposed and its "4+" line is read directly).

Module-level workarounds (no engine change):
* French report: lines are read with read_pdf_lines(lang="fr").
* Landscape pages print the chapter name down the margin ("Santé", "de",
  "l'enfant", "Planification", "familiale", "•", the page number): these
  one-word lines are dropped before parsing, as are "À suivre…" lines; a
  margin "Santé" glued to the start of a row ("Santé Anosy") is removed.
* Section lines carrying ages ("FEMMES DE 15–49 ANS ACTUELLEMENT EN UNION")
  are not all-caps-only, so they are rewritten without the age band.
* "nd" (non disponible) cells in Table 8.3 become "na" (the engine skips them).
* Table 3.9.2 (men) ends "Ensemble 15–49", "50–59", "Ensemble 15–59": the
  first is the national row; the 15-59 rows are kept as men age 15-59.
* Table 8.3's "Taille à la naissance" rows are 5-year rates (footnote 3) in a
  10-year table: dropped.
* Table 11.3 (breastfeeding) has no background breakdown: the 0-1, 2-3, 4-5
  month rows are kept as age rows and the 0-5 row is the national figure.

Indices are 0-based among the row's numeric columns; each comment lists the
printed header order.
"""
from __future__ import annotations

import re

from .dhs_report import HEADINGS as ENGINE_HEADINGS
from .dhs_report import Col, TableSpec, _norm_heading, parse_table, read_pdf_lines, to_frame

SURVEY = "Madagascar DHS 2021"
PERIOD = "2021"
REFERENCE_PERIOD = "2021"

HEADINGS = {
    "nombre d'enfants vivants": "living_children",
    "âge de la mère à la naissance de l'enfant": "mother_age",
    "lieu d'accouchement": "place_of_delivery",
    "quintiles de bien- être économique": "wealth_quintile",
    "carnet de vaccination": "vaccination_card",
    "statut tabagique de la mère": "smoking_status",
    "statut tabagique actuel de la mère": "smoking_status",
    "combustible pour cuisiner": "cooking_fuel",
    "intervalle intergénésique en mois": "birth_interval",
    "grosseur à la naissance": "size_at_birth",
    "interview de la mère": "mother_interview_status",
    "nombre d'enfants déjà nés": "children_ever_born",
    "maternité": "maternity_status",
    "utilise un diu": "using_iud",
    "consommation de cigarettes": "smoking_status",
    "intervalle avec la naissance précédente": "birth_interval",
}
WRAPPED = {"analamanga sans", "ne sait pas/", "établissement de", "établissement",
           "moyen ou plus gros que", "moyen ou plus gros", "mère non interviewée",
           "normal (bmi 18.5–", "en surpoids/obèse"}

_WOMEN_5Y = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_WOMEN_2Y = "Women age 15-49 with a live birth in the 2 years preceding the survey (most recent birth)"
_BIRTHS_5Y = "Live births in the 5 years preceding the survey"
_CMW = "Currently married women age 15-49"
_ANTH = "Children under age 5 (de facto, measured)"
_ITNC = "Children under age 5 who stayed in the household the night before the survey"
_V = "Children age 12-23 months"
_EBF = "Youngest children age 0-5 months living with their mother"
_MORT = dict(unit="per_1000_live_births")
_PY = "based on 250-499 unweighted person-years"
_CPR = {"FEMMES ACTUELLEMENT EN UNION": _CMW,
        "FEMMES NON EN UNION SEXUELLEMENT ACTIVES": "Sexually active unmarried women age 15-49"}
_W = dict(sex="female", age_group="15-49")
# Captions wrap onto a line starting "caractéristiques sociodémographiques, EDSMD-V
# 2021", which the engine's default header end would take for the header.
_HDR = r"^(caract[ée]ristiques?\s+)?sociod[ée]mographiques?\b(?!.*EDSMD)"

SPECS = [
    # Sécurité sociale, Employeur, Mutuelle/communautaire, Privée, Autre, Aucune, Une assurance, N
    TableSpec("3.9.1", "Couverture médicale : Femme", 8, [Col(6, "health_insurance_coverage", 7)],
              population="Women age 15-49", **_W),
    TableSpec("3.9.2", "Couverture médicale : Homme", 8, [Col(6, "health_insurance_coverage", 7)],
              population="Men age 15-49", sex="male", age_group="15-49"),
    # Any, Modern, F.ster, Pill, IUD, Inj, Impl, M.condom, EC, MJF, MAMA, Trad, Rhythm, Withdrawal,
    # Other, Not using, Total, N
    TableSpec("7.4.1", "Utilisation actuelle de la contraception selon certaines", 18,
              [Col(0, "contraceptive_prevalence_any", 17),
               Col(1, "contraceptive_prevalence_modern", 17)], sections=_CPR, **_W),
    # Unmet (sp, lim, tot), Met (x3), Demand (x3), N, % satisfied, % satisfied modern
    TableSpec("7.12.1", "Besoins et demande en matière de planification familiale parmi", 12,
              [Col(11, "fp_demand_satisfied_modern", 9)], population=_CMW, **_W),
    # NN, PNN, 1q0, 4q1, 5q0
    TableSpec("8.1", "Quotients de mortalité des enfants de moins", 5,
              [Col(0, "neonatal_mortality_rate", **_MORT)],
              population="Births in the 5-year period indicated", header_end=r"^avant l",
              default_breakdown=("years_preceding_survey", "Nombre d'années avant l'enquête")),
    TableSpec("8.2", "Quotients de mortalité des enfants sur 5 ans", 5,
              [Col(0, "neonatal_mortality_rate", **_MORT)],
              population="Births in the 5-year period preceding the survey",
              header_end=r"^d[ée]mographique\b"),
    TableSpec("8.3", "Quotients de mortalité des enfants sur 10 ans", 5,
              [Col(0, "neonatal_mortality_rate", **_MORT)],
              population="Births in the 10-year period preceding the survey", paren_flag=_PY),
    # Doctor, Nurse, Midwife, TBA, Matrone, Other, No ANC, Total, % skilled, N women
    TableSpec("9.1", "Soins prénatals", 10, [Col(8, "anc_skilled_provider", 9)],
              population=_WOMEN_5Y, **_W),
    # Public, Private, Home, Other, Total, % facility, N births
    TableSpec("9.5", "Lieu de l", 7, [Col(5, "facility_delivery", 6)], population=_BIRTHS_5Y),
    # Doctor, Nurse, Midwife, TBA, Matrone, Relative, No one, Total, % skilled, % skin, N
    TableSpec("9.6", "Assistance au cours de l", 11, [Col(8, "skilled_birth_attendance", 10)],
              population=_BIRTHS_5Y),
    # <4h, 4-23h, 1-2d, 3-6d, 7-41d, DK, No PNC, Total, % in 2 days, N women
    TableSpec("9.9", "Moment où le premier examen postnatal a été dispensé à la mère", 10,
              [Col(8, "postnatal_check_mother_2days", 9)], population=_WOMEN_2Y, **_W),
    # <1h, 1-3h, 4-23h, 1-2d, 3-6d, DK, No PNC, Total, % in 2 days, N births
    TableSpec("9.11", "Moment où le premier examen postnatal a été dispensé au nouveau", 10,
              [Col(8, "postnatal_check_newborn_2days", 9)],
              population="Most recent live births in the 2 years preceding the survey"),
    # Very small, smaller, average+, DK, Total, % weighed, N births, % <2.5 kg, N weighed
    TableSpec("10.1", "Taille et poids de l", 9, [Col(7, "low_birth_weight", 8)],
              population="Live births in the 5 years preceding the survey with a reported birth weight"),
    # BCG, DTC1-3, OPV0-3, VPI, Pneumo1-3, Rota1-2, VAR, all basic, all age-appropriate, none,
    # N 12-23 | all age-appropriate 24-35, N 24-35
    TableSpec("10.3", "Vaccinations par caractéristique", 21,
              [Col(3, "vaccination_dtp3", 18), Col(14, "vaccination_mcv1", 18),
               Col(15, "fully_vaccinated_basic", 18), Col(16, "fully_vaccinated_national", 18)],
              population=_V, age_group="12-23 months"),
    # % ARI, N children, % advice/treatment sought, % same/next day, N with ARI
    TableSpec("10.5", "Prévalence et traitement des symptômes", 5, [Col(2, "ari_care_sought", 4)],
              population="Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # ORS, RHF, ORS or RHF, Zinc, ORS+zinc, ORS or fluids, ORT, CF+ORT, Antibiotics,
    # Antimotility, IV, Home remedy, Missing, No treatment, N with diarrhoea
    TableSpec("10.10", "Thérapie de réhydratation", 15,
              [Col(0, "diarrhoea_ors", 14), Col(3, "diarrhoea_zinc", 14),
               Col(4, "diarrhoea_ors_zinc", 14)],
              population="Children under age 5 with diarrhoea in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # HAZ: <-3, <-2, mean, N | WHZ: <-3, <-2, >+2, mean, N | WAZ: <-3, <-2, >+2, mean, N
    TableSpec("11.1", "État nutritionnel des enfants", 14,
              [Col(1, "stunting", 3), Col(5, "wasting", 8), Col(6, "overweight", 8),
               Col(10, "underweight", 13)], population=_ANTH, age_group="0-59 months"),
    # Not bf, Exclusive, +water, +non-milk, +other milk, +complementary, Total, % bf,
    # N youngest <2, % bottle, N all <2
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
    # % any net, % ITN, N children | in hh with ITN: % ITN, N
    TableSpec("12.6", "Utilisation des moustiquaires par les enfants", 5,
              [Col(1, "itn_use_children", 2)], population=_ITNC, age_group="0-59 months"),
]

_DEFAULT_HDR = TableSpec("", "", 0, []).header_end
for _s in SPECS:
    if _s.header_end == _DEFAULT_HDR:
        _s.header_end = _HDR

_NOISE = {"•", "santé", "de", "l'enfant", "l’enfant", "planification", "familiale",
          "santé de l’enfant", "santé maternelle", "paludisme", "à suivre…", "a suivre…"}
_SPECIAL = {"Antananarivo", "Analamanga sans Antananarivo"}
_ALLH = {**ENGINE_HEADINGS, **HEADINGS}
_EBF_AGES = {"0–1", "2–3", "4–5"}


def _prep(pages: list[list[str]]) -> list[list[str]]:
    out = []
    for lines in pages:
        new = []
        for s in lines:
            t = re.sub(r"\s*(À|A) suivre…$", "", s.strip())
            if t.lower() in _NOISE or re.fullmatch(r"\d{1,3}", t) or not t:
                continue
            t = re.sub(r"^Santé (?=[A-Z])", "", t)   # margin word glued to a row ("Santé Anosy")
            t = re.sub(r"^FEMMES DE 15[–-]49 ANS ", "FEMMES ", t)
            t = re.sub(r"(?<=\s)nd(?=\s|$)", "na", t)
            # a group heading wrapped over two lines whose first line is itself a
            # heading ("Niveau d'instruction" / "de la mère"): join them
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
    num = r"([\d]+(?:\.\d+)?)"
    four = next((m for s in lines if (m := re.match(rf"^4\+ {num} {num} {num}$", s))), None)
    nw = next((m for s in lines if (m := re.match(rf"^Effectif de femmes {num} {num} {num}$", s))), None)
    if not (four and nw):
        raise ValueError("Table 9.2: '4+' or 'Effectif de femmes' row not found")
    out = []
    for i, lab in enumerate(("Urbain", "Rural", "Total")):
        bd = None if lab == "Total" else ("residence", "Résidence", lab)
        out.append(_rec("anc_4plus_visits", _WOMEN_5Y, float(four.group(i + 1)), "9.2", "T9.2:4+",
                        base=float(nw.group(i + 1)), breakdown=bd, sex="female", age_group="15-49"))
    return out


def _fix(r: dict) -> dict | None:
    t, v = r["table_ref"], r["breakdown_value"]
    if r["breakdown"] == "region" and v in _SPECIAL:
        r.update(breakdown="special_area", geography="Total country")
    if t == "Table 3.9.2" and v.startswith(("Ensemble 15", "50")):
        if v.startswith("Ensemble 15–49") or v.startswith("Ensemble 15-49"):
            r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total")
        else:
            r["population"] = "Men age 15-59"
            if v.startswith("Ensemble"):
                r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total",
                         age_group="15-59")
            else:
                r.update(breakdown="age", breakdown_label="Groupe d'âges", age_group=v)
    if t == "Table 8.3" and r["breakdown"] == "size_at_birth":
        return None
    if t == "Table 11.3":
        if v in ("0–5", "0-5"):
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
    return recs + _anc4(pages)


def parse(local_path: str):
    return to_frame(parse_records(local_path), SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"madagascar_dhs_2021": parse}
SOURCE_FILE = ("Madagascar", "madagascar_dhs_2021_final_report.pdf")
CHECKS = {
    ("stunting", _ANTH): 39.8,
    ("wasting", _ANTH): 7.7,
    ("underweight", _ANTH): 23.4,
    ("contraceptive_prevalence_modern", _CMW): 42.7,
    ("fp_demand_satisfied_modern", _CMW): 66.4,
    ("anc_skilled_provider", _WOMEN_5Y): 88.9,
    ("anc_4plus_visits", _WOMEN_5Y): 59.9,
    ("facility_delivery", _BIRTHS_5Y): 38.5,
    ("skilled_birth_attendance", _BIRTHS_5Y): 45.8,
    ("vaccination_dtp3", _V): 67.9,
    ("fully_vaccinated_basic", _V): 48.5,
    ("anaemia_women", "Women age 15-49 tested for anaemia"): 26.4,
    ("itn_use_children", _ITNC): 55.6,
    ("neonatal_mortality_rate", "Births in the 5-year period preceding the survey"): 26.0,
}
