"""Mauritania DHS 2019-21 final report (ONS, now ANSADE, with the Ministry of Health and ICF) -> tidy health rows.

Official name: "Enquête Démographique et de Santé de la Mauritanie (EDSM)
2019-2021", Office National de la Statistique (ONS; merged into the Agence
Nationale de la Statistique et de l'Analyse Démographique et Économique,
ANSADE, in 2021), Ministère de la Santé and ICF (2021). French-language
report only, DHS-7. Fieldwork 27 November 2019 - mid-March 2020 (all
wilayas except Nouakchott) and March - April 2021 (Nouakchott, after the
COVID-19 stop) -> period 2019, reference_period "2019/21".

SOURCE: ANSADE's own copy, ansade.mr/wp-content/uploads/2022/05/EDSM.pdf
(Wayback `id_` capture, 2025-07-19; byte-identical to the DHS Program's
FR373). See sources/mauritania.yaml.

DHS-7 windows: ANC, delivery and birth weight for the 5 years preceding the
survey; postnatal checks for the most recent birth in the 2 years.
Residence is printed as Urbain / Nouakchott / Autres villes / Rural (they
overlap; all kept as printed). Geography: the wilayas (heading "Wilaya") ->
breakdown `region`.

Topics: CPR any/modern (7.3), demand satisfied by modern methods (7.11),
neonatal mortality (8.1 by 5-year period; 8.2 by sex/residence, 5-yr; 8.3
other characteristics, 10-yr), ANC skilled (9.1), ANC 4+ (9.2, by residence
only), facility delivery (9.6), skilled birth attendance (9.7), PNC within 2
days mother/newborn (9.11, 9.13), low birth weight (10.1), DTP3, MCV1, fully
vaccinated basic / age-appropriate ("tous les vaccins appropriés pour le
groupe d'âges" -> fully_vaccinated_national) (10.3), ARI care sought (10.5),
ORS / zinc / ORS+zinc (10.10), stunting / wasting / overweight / underweight
(11.1), exclusive breastfeeding (11.3, by age only), anaemia children/women
(11.8, 11.13), ITN ownership (12.1), children under ITN (12.8), MMR (15.4,
7-year period, with CI), health insurance women/men (3.9.1, 3.9.2).

NOT IN THIS ROUND: HIV prevalence (EDSM 2019-21 did not test for HIV; its
biomarker chapter is hepatitis B/C); ANC 8+ (DHS-8 only).

Workarounds kept in this module (the shared engine is unchanged):
* Table 9.2 is transposed (rows = visit counts, columns = Nouakchott, Autres
  villes, Ensemble urbain, Rural, Ensemble): its "4+" and "Effectif de
  femmes" lines are read directly.
* Table 11.3 (breastfeeding) is by age only: exclusive breastfeeding kept for
  0-1, 2-3, 4-5 months; the "0-5" row is the Total.
* Men's insurance (3.9.2) prints "Ensemble 15-49" then "50-59" / "Ensemble
  15-59": the first is the Total, the 15-59 lines are dropped.
* MMR (Table 15.4) is a 4-line summary: "424 (IC : 311-538)" read directly.
* Table 10.10 prints one cell as "((0.0)" (typo): read as "(0.0)".
* Table 8.3's "Taille à la naissance" rows are 5-year rates (footnote 3) in a
  10-year table: dropped.

Indices are 0-based among the row's numeric columns; each comment lists the
printed header order.
"""
from __future__ import annotations

import re

from .dhs_report import HEADINGS as _BASE_HEADINGS
from .dhs_report import (Col, TableSpec, _norm_heading, _table_pages, parse_table,
                         read_pdf_lines, to_frame)

SURVEY = "Mauritania DHS 2019"
REFERENCE_PERIOD = "2019/21"
PERIOD = "2019"

HEADINGS = {
    "statut tabagique": "smoking_status",
    "statut tabagique actuel de la mère": "smoking_status",
    "taille à la naissance": "size_at_birth",
    "combustible pour cuisiner": "cooking_fuel",
    "consommation de tabac/cigarettes par la mère": "smoking_status",
    "wilaya": "region",
    "quintiles de bien- être économique": "wealth_quintile",
    "quintile de bien- être économique": "wealth_quintile",
    "âge de la mère à la naissance de l'enfant": "mother_age",
    "interview de la mère": "mother_interview_status",
    "lieu d'accouchement": "place_of_delivery",
    "carnet de vaccination": "vaccination_card",
    "intervalle intergénésique en mois": "birth_interval",
    "grosseur à la naissance": "size_at_birth",
    "effectif d'enfants nés vivants": "children_ever_born",
    "maternité": "maternity_status",
    "utilise un diu": "using_iud",
    "statut tabagique de la mère": "smoking_status",
}
WRAPPED = {"établissement de", "mère non interviewée", "moyen ou plus gros", "ne sait pas/",
           "coranique/mahadra", "secondaire", "tiris zemour et", "pas de carnet/pas",
           "pas de repas préparé dans le"}

_LB5 = "Live births in the 5 years preceding the survey"
_WOMEN_LB5 = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_WOMEN_LB2 = "Women age 15-49 with a live birth in the 2 years preceding the survey (most recent birth)"
_MW = "Currently married women age 15-49"
_F = dict(sex="female", age_group="15-49")
_NMR = [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")]
_EBF = "Youngest children age 0-5 months living with their mother"
_MMR_POP = "Live births in the 7 years preceding the survey"

# The default header end also matches a caption line wrapping at
# "caractéristiques sociodémographiques, EDSM 2019-2021": exclude the comma.
_HDR = r"^(caract[ée]ristiques?\s+)?sociod[ée]mographiques?\b(?!,)"

SPECS = [
    # Any, Modern, Pill, Inj, Impl, M.condom, F.condom, MJF, MAMA, Trad, Rythme, Retrait, Autre,
    # N'utilise pas, Total, N femmes
    TableSpec("7.3", "Utilisation actuelle de la contraception selon certaines", 16,
              [Col(0, "contraceptive_prevalence_any", 15),
               Col(1, "contraceptive_prevalence_modern", 15)],
              population=_MW, header_end=_HDR, **_F),
    # Unmet (spacing, limiting, total), Met (x3), Demand (x3), N, % satisfied, % satisfied modern
    TableSpec("7.11", "Besoins et demande en matière de planification familiale parmi", 12,
              [Col(11, "fp_demand_satisfied_modern", 9)], population=_MW, header_end=_HDR, **_F),
    # NN, PNN, 1q0, 4q1, 5q0 by 5-year period
    TableSpec("8.1", "Quotients de mortalité des enfants de moins", 5, _NMR,
              population="Births in the 5-year period indicated", header_end=r"^avant l",
              default_breakdown=("years_preceding_survey", "Nombre d’années avant l’enquête")),
    TableSpec("8.2", "Quotients de mortalité des enfants sur 5 ans", 5, _NMR,
              population="Births in the 5-year period preceding the survey",
              header_end=r"^démographique\b"),
    TableSpec("8.3", "Quotients de mortalité des enfants sur 10 ans", 5, _NMR,
              population="Births in the 10-year period preceding the survey", header_end=_HDR,
              paren_flag="based on 250-499 unweighted children"),
    # Gynéco/médecin, Inf-sage-femme, Acc. auxiliaire, ASC/village, Autre, Pas de soins, Total,
    # % prestataire qualifié, N femmes
    TableSpec("9.1", "Soins prénatals", 9, [Col(7, "anc_skilled_provider", 8)],
              population=_WOMEN_LB5, header_end=_HDR, **_F),
    # Public, Privé, Maison, Autre, Total, % établissement, N naissances
    TableSpec("9.6", "Lieu de l", 7, [Col(5, "facility_delivery", 6)],
              population=_LB5, header_end=_HDR),
    # Gynéco/médecin, Inf-sage-femme, Acc. auxiliaire, ASC, Parent/ami, Autre, Personne, Total,
    # % prestataire qualifié, N naissances
    TableSpec("9.7", "Assistance au cours de l", 10, [Col(8, "skilled_birth_attendance", 9)],
              population=_LB5, header_end=_HDR),
    # <4h, 4-23h, 1-2j, 3-6j, 7-41j, NSP, Pas d'examen, Total, % 2 jours, N femmes
    TableSpec("9.11", "Moment où le premier examen postnatal a été dispensé à la mère", 10,
              [Col(8, "postnatal_check_mother_2days", 9)],
              population=_WOMEN_LB2, header_end=_HDR, **_F),
    # <1h, 1-3h, 4-23h, 1-2j, 3-6j, NSP, Pas d'examen, Total, % 2 jours, N naissances
    TableSpec("9.13", "Moment où le premier examen postnatal a été dispensé au nouveau", 10,
              [Col(8, "postnatal_check_newborn_2days", 9)],
              population="Most recent live births in the 2 years preceding the survey", header_end=_HDR),
    # Très petit, Plus petit, Moyen+, NSP, Total, % poids déclaré, N | % < 2.5 kg, N
    TableSpec("10.1", "Taille et poids de l", 9, [Col(7, "low_birth_weight", 8)],
              population="Live births in the 5 years preceding the survey with a reported birth weight",
              header_end=_HDR),
    # BCG, HepB0, DPT-HepB-Hib 1-3, VPO0, VPO 1-3, VPI, Pneumo 1-3, Rota 1-2, RR, de base,
    # appropriés pour l'âge, Aucun, N 12-23 | appropriés 24-35, N 24-35
    TableSpec("10.3", "Vaccinations par caractéristique", 22,
              [Col(4, "vaccination_dtp3", 19), Col(15, "vaccination_mcv1", 19),
               Col(16, "fully_vaccinated_basic", 19), Col(17, "fully_vaccinated_national", 19)],
              population="Children age 12-23 months", age_group="12-23 months", header_end=_HDR),
    # % IRA, N enfants | % conseils/traitement, % même jour, N avec IRA
    TableSpec("10.5", "Prévalence et traitement des symptômes d", 5, [Col(2, "ari_care_sought", 4)],
              population="Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey",
              age_group="0-59 months", header_end=_HDR),
    # SRO, SMR, SRO ou SMR, Zinc, SRO+zinc, SRO ou liquides, TRO, alim.+TRO, Antibio, antimotilité,
    # IV, remède, NSP, Aucun, N avec diarrhée
    TableSpec("10.10", "Thérapie de réhydratation par voie orale", 15,
              [Col(0, "diarrhoea_ors", 14), Col(3, "diarrhoea_zinc", 14),
               Col(4, "diarrhoea_ors_zinc", 14)],
              population="Children under age 5 with diarrhoea in the 2 weeks preceding the survey",
              age_group="0-59 months", header_end=_HDR),
    # T/A: <-3, <-2, moyen, N | P/T: <-3, <-2, >+2, moyen, N | P/A: <-3, <-2, >+2, moyen, N
    TableSpec("11.1", "État nutritionnel des enfants", 14,
              [Col(1, "stunting", 3), Col(5, "wasting", 8), Col(6, "overweight", 8),
               Col(10, "underweight", 13)],
              population="Children under age 5 (de facto, measured)", age_group="0-59 months",
              header_end=_HDR),
    # Non allaité, Exclusif, +eau, +liquides non lactés, +autres laits, +compléments, Total,
    # % allaité, N derniers-nés | % biberon, N (rows: age in months)
    TableSpec("11.3", "Type d", 11, [Col(1, "exclusive_breastfeeding", 8)],
              population=_EBF, age_group="0-5 months", header_end=r"^mois allaité\b",
              default_breakdown=("age", "Âge en mois")),
    # Anémie, légère, modérée, sévère, N
    TableSpec("11.8", "Prévalence de l", 5, [Col(0, "anaemia_children", 4)],
              population="Children age 6-59 months tested for anaemia", age_group="6-59 months",
              header_end=_HDR),
    TableSpec("11.13", "Prévalence de l", 5, [Col(0, "anaemia_women", 4)],
              population="Women age 15-49 tested for anaemia", header_end=r"^sociodémographique Enceinte",
              **_F),
    # % any net, % MII, avg any, avg MII, N hh | 1 per 2 persons: any, MII, N hh
    TableSpec("12.1", "Possession de moustiquaires", 8, [Col(1, "itn_household_ownership", 4)],
              population="Households", header_end=_HDR),
    # % any net, % MII, N children | in hh with MII: % MII, N
    TableSpec("12.8", "Utilisation des moustiquaires par les enfants", 5,
              [Col(1, "itn_use_children", 2)],
              population="Children under age 5 who stayed in the household the night before the survey",
              age_group="0-59 months", header_end=_HDR),
    # CNAM, employeur, forfait obstétrical, mutuelle, privée, autre, Aucune, Une assurance, N
    TableSpec("3.9.1", "Couverture médicale : Femme", 9, [Col(7, "health_insurance_coverage", 8)],
              population="Women age 15-49", header_end=_HDR, **_F),
    # CNAM, employeur, mutuelle, privée, autre, Aucune, Une assurance, N
    TableSpec("3.9.2", "Couverture médicale : Homme", 8, [Col(6, "health_insurance_coverage", 7)],
              population="Men age 15-49", sex="male", age_group="15-49", header_end=_HDR),
]

_NO_TOTAL = {"8.1", "8.3"}       # printed without a Total row
_EBF_AGES = {"0-1", "2-3", "4-5"}
_MMR_RE = re.compile(r"^Rapport de mortalité maternelle \(RMM\)\d?\s+(\d+)\s+\(IC\s*:\s*(\d+)\s*[-–]\s*(\d+)\)$")


def _join_headings(lines: list[str]) -> list[str]:
    """A heading that is itself a known heading AND the start of a longer one
    ("Niveau d'instruction" / "de la mère"): join them."""
    hmap = {**_BASE_HEADINGS, **HEADINGS}
    out: list[str] = []
    for s in lines:
        if out and out[-1].endswith("-") and _norm_heading(out[-1] + s) in hmap:
            out[-1] = out[-1] + s          # "Quintiles de bien-" / "être économique"
        elif out and _norm_heading(out[-1]) in hmap and _norm_heading(out[-1] + " " + s) in hmap:
            out[-1] = out[-1] + " " + s
        else:
            out.append(s)
    return out


def _line(s: str) -> str:
    if re.match(r"^.{0,3}À suivre", s, re.I):
        return "Note : à suivre"            # landscape page break inside a table
    if re.match(r"^[A-Z][A-Za-z/]{1,8} [:=] [A-ZÀ-Þ]", s):
        return "Note : " + s                # abbreviation key ("MAMA = Méthode ...")
    if re.match(r"^\d{1,2} [A-ZÀ-Þ][^\W\d]* [^\W\d].*[^\d)]$", s):
        return "Note : " + s                # footnote the engine misses ("1 Y compris ...")
    return s.replace(" ((", " (")          # typo in Table 10.10 ("((0.0)", Nouakchott Ouest)


def _edit_men_insurance(pages):
    """3.9.2: 'Ensemble 15-49' is the Total; drop the 50-59 / 15-59 lines."""
    for pi, li in _table_pages(pages, TableSpec("3.9.2", "Couverture médicale : Homme", 1, [])):
        out = pages[pi][:li + 1]
        for s in pages[pi][li + 1:]:
            if re.match(r"^(50[-–]59|Ensemble 15[-–]59) ", s):
                continue
            out.append(re.sub(r"^Ensemble 15[-–]49 ", "Ensemble ", s))
        pages[pi] = out


def _edit_ebf(pages):
    """Table 11.3: keep the 0-5 month age rows; the "0-5" row is the Total."""
    pi, li = _table_pages(pages, TableSpec("11.3", "Type d", 1, []))[0]
    out, body = pages[pi][:li + 1], False
    for s in pages[pi][li + 1:]:
        age = s.split(" ", 1)[0]
        if re.match(r"^\d+-\d+$", age) and len(s.split()) > 5:
            body = True
            if age == "0-5":
                out.append("Ensemble " + s.split(" ", 1)[1])
            elif age in _EBF_AGES:
                out.append(s)
            continue
        out.append(s)
    if not body:
        raise ValueError("Table 11.3: no age rows found")
    pages[pi] = out


def read_pages(local_path: str) -> list[list[str]]:
    pages = [_join_headings([_line(s) for s in p]) for p in read_pdf_lines(local_path, lang="fr")]
    _edit_men_insurance(pages)
    _edit_ebf(pages)
    return pages


def _rec(topic, population, value, table, code, breakdown=("total", "Total", "Total"),
         sex="total", age_group="Total", unit="percent", base=None, ci=(None, None)):
    slug, label, bval = breakdown
    return {"topic": topic, "population": population, "sex": sex, "age_group": age_group,
            "breakdown": slug, "breakdown_label": label, "breakdown_value": bval,
            "geography": "Total country", "value": value, "unit": unit, "ci_low": ci[0],
            "ci_high": ci[1], "base_n": base, "flag": "", "table_ref": f"Table {table}",
            "series_code": code}


def _anc4(pages) -> list[dict]:
    """Table 9.2 (transposed, by residence): the '4+' row and 'Effectif de femmes'."""
    pi, li = _table_pages(pages, TableSpec("9.2", "Nombre de visites prénatales", 1, []))[0]
    lines = pages[pi][li:li + 45]
    if not any(s == "stade de la grossesse Nouakchott Autres villes urbain Rural Ensemble" for s in lines):
        raise ValueError("Table 9.2: column header Nouakchott ... Ensemble not found")
    four = [m for s in lines if (m := re.fullmatch(r"4\+((?: [\d.]+){5})", s))]
    num = [m for s in lines if (m := re.fullmatch(r"Effectif de femmes((?: \d+){5})", s))]
    if len(four) != 1 or len(num) != 1:
        raise ValueError("Table 9.2: '4+' / 'Effectif de femmes' lines not found exactly once")
    cols = [("residence", "Résidence", "Nouakchott"), ("residence", "Résidence", "Autres villes"),
            ("residence", "Résidence", "Ensemble urbain"), ("residence", "Résidence", "Rural"),
            ("total", "Total", "Total")]
    return [_rec("anc_4plus_visits", _WOMEN_LB5, float(v), "9.2", "T9.2:4plus", bd,
                 base=float(n), **_F)
            for bd, v, n in zip(cols, four[0].group(1).split(), num[0].group(1).split())]


def _mmr(pages) -> list[dict]:
    pi, li = _table_pages(pages, TableSpec("15.4", "Rapport de mortalité maternelle", 1, []))[0]
    for s in pages[pi][li:li + 15]:
        if m := _MMR_RE.match(s):
            v, lo, hi = (float(x) for x in m.groups())
            return [_rec("maternal_mortality_ratio", _MMR_POP, v, "15.4", "T15.4:mmr",
                         sex="female", unit="per_100000_live_births", ci=(lo, hi))]
    raise ValueError("Table 15.4: MMR line not found")


def parse_records(local_path: str) -> list[dict]:
    pages = read_pages(local_path)
    recs: list[dict] = []
    for spec in SPECS:
        got = parse_table(pages, spec, HEADINGS, WRAPPED)
        if spec.table not in _NO_TOTAL:
            pops = {r["population"] for r in got}
            done = {r["population"] for r in got if r["breakdown"] == "total"}
            if pops - done:
                raise ValueError(f"Table {spec.table}: no Total row for {sorted(pops - done)}")
        recs.extend(r for r in got   # 8.3 birth-size rows are 5-year rates (footnote 3)
                    if not (r["table_ref"] == "Table 8.3" and r["breakdown"] == "size_at_birth"))
    return recs + _anc4(pages) + _mmr(pages)


def parse(local_path: str):
    return to_frame(parse_records(local_path), SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"mauritania_dhs_2019": parse}
# Retained source + printed national totals, replayed by tests/test_offline.py.
SOURCE_FILE = ("Mauritania", "mauritania_dhs_2019_21_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_modern", _MW): 12.8,
    ("anc_4plus_visits", _WOMEN_LB5): 38.5,
    ("facility_delivery", _LB5): 70.0,
    ("skilled_birth_attendance", _LB5): 70.4,
    ("stunting", "Children under age 5 (de facto, measured)"): 25.8,
    ("wasting", "Children under age 5 (de facto, measured)"): 6.4,
    ("underweight", "Children under age 5 (de facto, measured)"): 16.8,
    ("itn_household_ownership", "Households"): 32.2,
    ("neonatal_mortality_rate", "Births in the 5-year period preceding the survey"): 22.0,
    ("maternal_mortality_ratio", _MMR_POP): 424.0,
}
