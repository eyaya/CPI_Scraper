"""DR Congo DHS 2023-24 final report (INS, with ESP Kinshasa and ICF) -> tidy health rows.

Official name: "Enquête Démographique et de Santé III (EDS-RDC III) 2023-2024",
Institut National de la Statistique (INS), École de Santé Publique de
Kinshasa (ESPK) and ICF (2025). French-language report. Fieldwork 6 October
2023 - 1 February 2024 -> period 2023, reference_period "2023/24".

SOURCE: the DHS Program (ICF) copy, FR393 - FALLBACK. No copy hosted by the
INS was found: ins-rdc.org answers 403 to scripts and its Wayback captures
(CDX, all years) hold no EDS-RDC III file; the INS's other domain ins.cd no
longer resolves and its captures stop at 2022 (EDS 2013-14 summary only);
plan.gouv.cd captures hold no EDS file. See sources/drc.yaml.

DHS-8 layout (same tables as Ghana DHS 2022): ANC, delivery and PNC are for
the 2 years preceding the survey, with NAISSANCES VIVANTES / MORT-NÉS /
NAISSANCES VIVANTES ET MORT-NÉS blocks (each kept as its own population).
Geography: the 26 provinces (heading "Province") -> breakdown `region`.

Topics: CPR any/modern (7.5), demand satisfied by modern methods (7.15.1),
neonatal mortality (8.1 with 95% CI by 5-year window; 8.2 by sex/residence,
5-yr; 8.3 by other characteristics, 10-yr), ANC skilled / 4+ / 8+ (9.1,
9.2), facility delivery (9.7), skilled birth attendance (9.9), PNC within 2
days mother/newborn (9.11, 9.14), DTP3, MCV1, fully vaccinated basic/national
(10.4), ARI care sought (10.6), ORS / zinc / ORS+zinc (10.11), stunting /
wasting / overweight / underweight (11.1), exclusive breastfeeding (11.4),
anaemia children/women (11.12, 11.17), ITN ownership (12.1), children under
ITN (12.6), HIV prevalence women/men/total 15-49 (14.3 by age, 14.4 by
socio-economic, 14.5 by demographic characteristics), MMR (18.4, 7-year
period, with CI), health insurance women/men (21.4.1, 21.4.2).

NOT IN THIS ROUND'S REPORT: low birth weight (Table 10.1 prints only the
share of births WITH a reported weight, no "< 2.5 kg" column).

Workarounds kept in this module (the shared engine is unchanged):
* Table 8.1 prints CIs as "24 (IC : 20–27)": rewritten to "24 [20, 27]".
* "<0.1" cells (HIV tables) are emitted as 0.0 flagged "printed as <0.1".
* HIV tables and men's insurance (21.4.2) print "Ensemble 15–49" then men-only "50–59" / "Ensemble 15–59":
  the first is the Total, the 15-59 lines are dropped. 14.3 and 14.5 repeat
  14.4's national totals: their Total rows are not emitted.
* The default header end also matches caption lines wrapping at
  "sociodémographiques, EDS-RDC": the comma case is excluded.
* MMR (Table 18.4) is a 4-line summary: the RMM line is read directly.
* The report prints the province both "Equateur" and "Équateur": geography is
  always "Équateur" (breakdown_value stays as printed). "Non enceinte12"
  (two footnote markers) -> "Non enceinte".

Indices are 0-based among the row's numeric columns; each comment lists the
printed header order.
"""
from __future__ import annotations

import re

from .dhs_report import HEADINGS as _BASE_HEADINGS
from .dhs_report import (Col, TableSpec, _norm_heading, _table_pages, parse_table,
                         read_pdf_lines, to_frame)

SURVEY = "DR Congo DHS 2023"
REFERENCE_PERIOD = "2023/24"
PERIOD = "2023"

HEADINGS = {
    "intervalle intergénésique en mois": "birth_interval",
    "grosseur à la naissance": "size_at_birth",
    "interview de la mère": "mother_interview_status",
    "age de la mère": "mother_age",
    "nombre d'enfants déjà nés": "children_ever_born",
    "utilise un diu": "using_iud",
    "soins prénatals pour la dernière naissance des 2 dernières années": "anc_last_birth",
    "province": "region",
    "quintile de bien- être économique": "wealth_quintile",   # hyphen at a line break
    "carnet de vaccination": "vaccination_card",
    "statut tabagique de la mère": "smoking_status",
    "religion": "religion",
    "emploi (12 derniers mois)": "employment",
    "type d'union": "union_type",
    "maternité": "maternity_status",
}
WRAPPED = {"établissement de", "secteur médical", "non vu ou n'a plus de",
           "moyen ou plus gros", "mère non interviewée", "soins prénatals dans un",
           "pas de soins prénatals/pas", "eglise non", "animisme/religion",
           "a déjà eu des rapports", "n'a jamais eu de rapports"}

_BIRTHS_2Y = {
    "NAISSANCES VIVANTES": "Live births in the 2 years preceding the survey",
    "MORT-NÉS": "Stillbirths in the 2 years preceding the survey",
    "NAISSANCES VIVANTES ET MORT-NÉS": "Live births and stillbirths in the 2 years preceding the survey",
}
_WOMEN_RECENT = {
    "NAISSANCES VIVANTES": "Women age 15-49 with a live birth in the 2 years preceding the survey (most recent birth)",
    "MORT-NÉS": "Women age 15-49 with a stillbirth in the 2 years preceding the survey (most recent birth)",
    "NAISSANCES VIVANTES ET MORT-NÉS": "Women age 15-49 with a live birth and/or stillbirth in the 2 years preceding the survey (most recent birth)",
}
_MW = "Currently married women age 15-49"
_F = dict(sex="female", age_group="15-49")
_NMR = [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")]
HIV_W = "Women age 15-49 tested for HIV"
HIV_M = "Men age 15-49 tested for HIV"
HIV_T = "Women and men age 15-49 tested for HIV"
_MMR_POP = "Live births in the 7 years preceding the survey"
_LT01 = "-0.1"          # sentinel for "<0.1" (no printed percentage is negative)

# The default header end also matches a caption line wrapping at
# "caractéristiques sociodémographiques, EDS-RDC 2023-2024": exclude the comma.
_HDR = r"^(caract[ée]ristiques?\s+)?sociod[ée]mographiques?\b(?!,)"


def _hiv(table, title, header_end, **extra):
    # Femme: % VIH positif, Effectif | Homme: %, Effectif | Ensemble: %, Effectif
    kw = dict(age_group="15-49", header_end=header_end, **extra)
    return [
        TableSpec(table, title, 6, [Col(0, "hiv_prevalence", 1)], population=HIV_W, sex="female", **kw),
        TableSpec(table, title, 6, [Col(2, "hiv_prevalence", 3)], population=HIV_M, sex="male", **kw),
        TableSpec(table, title, 6, [Col(4, "hiv_prevalence", 5)], population=HIV_T, **kw),
    ]


SPECS = [
    # Any, Modern, F.ster, DIU, Inj, Impl, Pill, M.condom, F.condom, EC, Other modern (MJF,
    # MAMA, other), Trad, Rhythm, Withdrawal, Other trad, Not using, Total, N women
    TableSpec("7.5", "Utilisation actuelle de la contraception selon certaines", 18,
              [Col(0, "contraceptive_prevalence_any", 17),
               Col(1, "contraceptive_prevalence_modern", 17)],
              sections={"FEMMES ACTUELLEMENT EN UNION": _MW,
                        "FEMME NON EN UNION SEXUELLEMENT ACTIVE": "Sexually active unmarried women age 15-49"},
              header_end=_HDR, **_F),
    # Unmet (spacing, limiting, total), Met (x3), Demand (x3), N, % satisfied, % satisfied modern
    TableSpec("7.15.1", "Besoins et demande en matière de planification familiale parmi", 12,
              [Col(11, "fp_demand_satisfied_modern", 9)], population=_MW, header_end=_HDR, **_F),
    # NN [CI], PNN [CI], 1q0 [CI], 4q1 [CI], 5q0 [CI] by 5-year period (label incl. calendar years)
    TableSpec("8.1", "Quotient de mortalité des enfants de moins", 5, _NMR,
              population="Births in the 5-year period indicated", header_end=r"^précédant l",
              ci=True, default_breakdown=("years_preceding_survey", "Nombre d’années précédant l’enquête")),
    # NN, PNN, 1q0, 4q1, 5q0
    TableSpec("8.2", "Quotients de mortalité des enfants sur 5 ans", 5, _NMR,
              population="Births in the 5-year period preceding the survey",
              header_end=r"^démographique\b"),
    TableSpec("8.3", "Quotients de mortalité des enfants sur 10 ans", 5, _NMR,
              population="Births in the 10-year period preceding the survey", header_end=_HDR,
              paren_flag="based on 250-499 unweighted children"),
    # Médecin, Inf/SF, Acc. trad., ASC, Autre, Pas de soins, Total, % qualifié, N femmes
    TableSpec("9.1", "Soins prénatals", 9, [Col(7, "anc_skilled_provider", 8)],
              sections=_WOMEN_RECENT, header_end=_HDR, **_F),
    # Visits: Aucune, 1, 2-3, 4-7, 8+, NSP, Ensemble, 4+ ; month of 1st: none, <4, 4-6, 7+, NSP,
    # Ensemble; N women, median months, N with ANC
    TableSpec("9.2", "Nombre de visites prénatales", 17,
              [Col(7, "anc_4plus_visits", 14), Col(4, "anc_8plus_visits", 14)],
              sections=_WOMEN_RECENT, header_end=_HDR, **_F),
    # Public, Privé non-ONG, ONG, Maison, Autre, Total, % établissement, N naissances
    TableSpec("9.7", "Lieu de l", 8, [Col(6, "facility_delivery", 7)],
              sections=_BIRTHS_2Y, header_end=_HDR),
    # Médecin, Inf/SF, Acc. trad., ASC, Parents, Compagnon/autre, Personne, Total, % qualifié,
    # N naissances | % peau-à-peau, N naissances vivantes
    TableSpec("9.9", "Assistance au cours de l", 12, [Col(8, "skilled_birth_attendance", 9)],
              sections=_BIRTHS_2Y, header_end=_HDR),
    # <4h, 4-23h, 1-2j, 3-6j, 7-41j, NSP, Pas d'examen, Total, % 2 jours, N femmes
    TableSpec("9.11", "Moment où le premier examen postnatal a été dispensé à la mère", 10,
              [Col(8, "postnatal_check_mother_2days", 9)],
              sections=_WOMEN_RECENT, header_end=_HDR, **_F),
    # <1h, 1-3h, 4-23h, 1-2j, 3-6j, NSP, Pas d'examen, Total, % 2 jours, N naissances
    TableSpec("9.14", "Moment où le premier examen postnatal a été dispensé au nouveau", 10,
              [Col(8, "postnatal_check_newborn_2days", 9)],
              population="Most recent live births in the 2 years preceding the survey", header_end=_HDR),
    # BCG, DTC-HepB-Hib 1-3, Polio 0-3, VPI, Pneumo 1-3, Rota 1-3, VAR, VAA, de base,
    # calendrier national, Aucun, N enfants 12-23 mois
    TableSpec("10.4", "Vaccinations selon certaines", 21,
              [Col(3, "vaccination_dtp3", 20), Col(15, "vaccination_mcv1", 20),
               Col(17, "fully_vaccinated_basic", 20), Col(18, "fully_vaccinated_national", 20)],
              population="Children age 12-23 months", age_group="12-23 months", header_end=_HDR),
    # % IRA, N enfants, % conseils/traitement, % même jour, N avec IRA
    TableSpec("10.6", "Enfants avec des symptômes d", 5, [Col(2, "ari_care_sought", 4)],
              population="Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey",
              age_group="0-59 months", header_end=_HDR),
    # SRO, Zinc, SRO+zinc, SRO+alim., SRO+zinc+alim., SRO ou liquides, SMR, TRO, alim.+TRO,
    # Antibiotiques, Antimotilité, IV, Remède, NSP, Aucun, N avec diarrhée
    TableSpec("10.11", "Thérapie de réhydratation par voie orale", 16,
              [Col(0, "diarrhoea_ors", 15), Col(1, "diarrhoea_zinc", 15),
               Col(2, "diarrhoea_ors_zinc", 15)],
              population="Children under age 5 with diarrhoea in the 2 weeks preceding the survey",
              age_group="0-59 months", header_end=_HDR),
    # T/A: <-3, <-2, moyen, N | P/T: <-3, <-2, >+2, moyen, N | P/A: <-3, <-2, moyen, N
    TableSpec("11.1", "État nutritionnel des enfants", 13,
              [Col(1, "stunting", 3), Col(5, "wasting", 8), Col(6, "overweight", 8),
               Col(10, "underweight", 12)],
              population="Children under age 5 (de facto, measured)", age_group="0-59 months",
              header_end=_HDR),
    # 0-5m: % exclusif, % mixte lacté, N | 12-23m: % allaité, N | 0-23m: % biberon, N
    TableSpec("11.4", "Allaitement selon l", 7, [Col(0, "exclusive_breastfeeding", 2)],
              population="Youngest children age 0-5 months living with their mother",
              age_group="0-5 months", header_end=_HDR),
    # Anémie, légère, modérée, sévère, Hb moyen, N
    TableSpec("11.12", "Prévalence de l", 6, [Col(0, "anaemia_children", 5)],
              population="Children age 6-59 months tested for anaemia", age_group="6-59 months",
              header_end=_HDR),
    TableSpec("11.17", "Prévalence de l", 6, [Col(0, "anaemia_women", 5)],
              population="Women age 15-49 tested for anaemia", header_end=_HDR, **_F),
    # % any net, % MII, avg nets, avg MII, N hh, % 1 net/2 persons any, MII, N hh
    TableSpec("12.1", "Possession de moustiquaires", 8, [Col(1, "itn_household_ownership", 4)],
              population="Households", header_end=_HDR),
    # % any net, % MII, N children | in hh with MII: % MII, N
    TableSpec("12.6", "Utilisation des moustiquaires par les enfants", 5,
              [Col(1, "itn_use_children", 2)],
              population="Children under age 5 who stayed in the household the night before the survey",
              age_group="0-59 months", header_end=_HDR),
    *_hiv("14.3", "Prévalence du VIH par", r"^Groupe d.âges VIH\b",
          default_breakdown=("age", "Groupe d'âges")),
    *_hiv("14.4", "Prévalence du VIH selon certaines caractéristiques socio", r"^économique VIH\b"),
    *_hiv("14.5", "Prévalence du VIH selon certaines caractéristiques démo", r"^démographique VIH\b"),
    # Sécurité sociale, employeur, mutuelle/communautaire, privée, Autre, Aucune, Une assurance, N
    TableSpec("21.4.1", "Couverture médicale : Femme", 8, [Col(6, "health_insurance_coverage", 7)],
              population="Women age 15-49", header_end=_HDR, **_F),
    TableSpec("21.4.2", "Couverture médicale : Homme", 8, [Col(6, "health_insurance_coverage", 7)],
              population="Men age 15-49", sex="male", age_group="15-49", header_end=_HDR),
]

_HIV_TABLES = [("14.3", "Prévalence du VIH par"),
               ("14.4", "Prévalence du VIH selon certaines caractéristiques socio"),
               ("14.5", "Prévalence du VIH selon certaines caractéristiques démo"),
               ("21.4.2", "Couverture médicale : Homme")]
_DROP_TOTAL = {"Table 14.3", "Table 14.5"}
_NO_TOTAL = {"8.1", "8.3"}       # printed without a Total row
_IC = re.compile(r"\(IC\s*:\s*([\d.]+)\s*[–-]\s*([\d.]+)\)")
_MMR_RE = re.compile(r"^Rapport de mortalité maternelle \(RMM\)\d?\s+(\d+)\s+(\d+)\s+(\d+)$")


def _rec(topic, population, value, table, code, unit="percent", sex="total",
         age_group="Total", ci=(None, None)):
    return {"topic": topic, "population": population, "sex": sex, "age_group": age_group,
            "breakdown": "total", "breakdown_label": "Total", "breakdown_value": "Total",
            "geography": "Total country", "value": value, "unit": unit, "ci_low": ci[0],
            "ci_high": ci[1], "base_n": None, "flag": "", "table_ref": f"Table {table}",
            "series_code": code}


def _edit_hiv(pages):
    """'Ensemble 15–49' is the Total; drop the men-only 50–59 / 15–59 lines."""
    for table, title in _HIV_TABLES:
        for pi, li in _table_pages(pages, TableSpec(table, title, 1, [])):
            out = pages[pi][:li + 1]
            for s in pages[pi][li + 1:]:
                if re.match(r"^(50[-–]59|Ensemble 15[-–]59) ", s):
                    continue
                out.append(re.sub(r"^Ensemble 15[-–]49 ", "Ensemble ", s))
            pages[pi] = out


def _join_headings(lines: list[str]) -> list[str]:
    """A heading that is itself a known heading AND the start of a longer one
    ("Niveau d'instruction" / "de la mère"): the engine would take the first
    line as the heading and fail on the second, so join them."""
    hmap = {**_BASE_HEADINGS, **HEADINGS}
    out: list[str] = []
    for s in lines:
        if out and out[-1].endswith("-") and _norm_heading(out[-1] + s) in hmap:
            out[-1] = out[-1] + s          # "Quintile de bien-" / "être économique"
        elif out and _norm_heading(out[-1]) in hmap and _norm_heading(out[-1] + " " + s) in hmap:
            out[-1] = out[-1] + " " + s
        else:
            out.append(s)
    return out


def read_pages(local_path: str):
    pages = []
    for p in read_pdf_lines(local_path, lang="fr"):
        new = []
        for s in p:
            if re.match(r"^.{0,3}(À|�) suivre", s):
                s = "Note : à suivre"           # landscape page break inside a table
            if re.match(r"^[A-Z][A-Za-z/]{1,8} [:=] [A-ZÀ-Þ]", s):
                s = "Note : " + s               # abbreviation key ("IC : Intervalle ...")
            if re.match(r"^\d{1,2} [A-ZÀ-Þ][^\W\d]* [^\W\d].*[^\d)]$", s):
                s = "Note : " + s               # footnote the engine misses ("1 Y compris ...")
            s = _IC.sub(r"[\1, \2]", s)
            s = re.sub(r"(?<!\S)\(?<0\.1\)?(?!\S)", _LT01, s)
            new.append(s)
        pages.append(_join_headings(new))
    _edit_hiv(pages)
    return pages


def _mmr(pages) -> list[dict]:
    pi, li = _table_pages(pages, TableSpec("18.4", "Rapport de mortalité maternelle", 1, []))[0]
    for s in pages[pi][li:li + 20]:
        if m := _MMR_RE.match(s):
            v, lo, hi = (float(x) for x in m.groups())
            return [_rec("maternal_mortality_ratio", _MMR_POP, v, "18.4", "T18.4:mmr",
                         unit="per_100000_live_births", sex="female", ci=(lo, hi))]
    raise ValueError("Table 18.4: MMR line not found")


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
        for r in got:
            if r["breakdown"] == "total" and r["table_ref"] in _DROP_TOTAL:
                continue
            if r["value"] == float(_LT01):
                r["value"], r["flag"] = 0.0, "printed as <0.1"
            if r["breakdown_value"] == "Non enceinte12":      # two footnote markers (1, 2)
                r["breakdown_value"] = "Non enceinte"
            if r["geography"] == "Equateur":                  # printed both with and without accent
                r["geography"] = "Équateur"
            recs.append(r)
    return recs + _mmr(pages)


def parse(local_path: str):
    return to_frame(parse_records(local_path), SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"drc_dhs_2023": parse}
# Retained source + printed national totals, replayed by tests/test_offline.py.
SOURCE_FILE = ("DR_Congo", "drc_dhs_2023_24_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_modern", _MW): 10.7,
    ("contraceptive_prevalence_any", _MW): 19.0,
    ("neonatal_mortality_rate", "Births in the 5-year period preceding the survey"): 24.0,
    ("hiv_prevalence", HIV_W): 1.2,
    ("hiv_prevalence", HIV_M): 0.7,
    ("hiv_prevalence", HIV_T): 1.0,
    ("maternal_mortality_ratio", _MMR_POP): 746.0,
    ("stunting", "Children under age 5 (de facto, measured)"): 44.7,
    ("underweight", "Children under age 5 (de facto, measured)"): 25.0,
    ("vaccination_dtp3", "Children age 12-23 months"): 46.0,
    ("skilled_birth_attendance", "Live births in the 2 years preceding the survey"): 85.0,
    ("itn_household_ownership", "Households"): 69.4,
    ("exclusive_breastfeeding", "Youngest children age 0-5 months living with their mother"): 52.3,
}
