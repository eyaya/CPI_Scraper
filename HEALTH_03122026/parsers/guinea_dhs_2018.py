"""Guinea DHS 2018 final report (INS, with ICF) -> tidy health rows.

Source: "Enquête Démographique et de Santé (EDS V) 2018" (EDS Guinée 2018)
final report, Institut National de la Statistique (INS), Conakry, and The DHS
Program, ICF (2019); the INS's own file on stat-guinee.org (see
sources/guinea_dhs_2018.yaml). French-language report. Fieldwork March - July
2018 -> period 2018, reference_period "2018".

DHS-7 layout: ANC, delivery and birth weight are for births in the 5 years
preceding the survey; postnatal checks for the most recent birth in the 2
years. The round tested for HIV (Chapter 14). There is NO maternal mortality
chapter in this round (no MMR).

Departures from the engine defaults handled here (the shared engine is unchanged):
* Landscape table pages end with "À suivre…" followed by the running head
  split over several lines ("Planification" / "familiale" / "•" / "127"); the
  continuation title is printed after part of the running head
  ("Planification Tableau 7.4—Suite"). "À suivre" becomes a "Note :" line and
  the continuation title is cut back to "Tableau 7.4—Suite".
* "<0.1" cells (HIV tables) are not numbers the engine can carry: they are
  replaced by "na" (not emitted), like suppressed cells.
* Table 9.2 (ANC visits) is transposed, by residence only (Conakry, Autres
  villes, Ensemble urbain, Rural, Ensemble): the "4+" row is read directly.
* Table 11.3 (breastfeeding status) is by age only: exclusive breastfeeding is
  kept for the 0-1, 2-3, 4-5 month rows and the "0-5" row (emitted as Total).
* Table 10.3 prints "Tous les vaccins de base" (BCG, DTCoq3, Polio3, measles)
  -> fully_vaccinated_basic, and "Tous les vaccins appropriés pour le groupe
  d'âges (VPI et fièvre jaune compris)" -> fully_vaccinated_national.
* Men's insurance and the HIV tables print "Ensemble 15-49" then a men-only
  "50-59" / "Ensemble 15-59" block: the first becomes the Total, the 15-59
  block is dropped. 14.3.1 confidence-interval lines are dropped. 14.3.1 and
  14.5 repeat 14.4's national total; their Total rows are not emitted.
* Residence is printed as Conakry / Autres villes / Ensemble urbain / Rural;
  all kept as printed (breakdown residence). Region = the 7 administrative
  regions plus Conakry (8 rows); Table 8.3 (10-year mortality) excludes
  Conakry (7 rows, footnote 4).
"""
from __future__ import annotations

import re

from indicators.health.parsers.dhs_report import HEADINGS as _BASE_HEADINGS
from indicators.health.parsers.dhs_report import (Col, TableSpec, _norm_heading, _table_pages,
                                                  parse_table, read_pdf_lines, to_frame)

SURVEY = "Guinea DHS 2018"
REFERENCE_PERIOD = "2018"
PERIOD = "2018"

HEADINGS = {
    "consommation de tabac/ cigarettes": "smoking_status",
    "utilise un diu": "using_iud",
    "grossesse/allaitement": "maternity_status",
    "interview de la mère": "mother_interview_status",
    "grosseur à la naissance": "size_at_birth",
    "combustible pour la cuisine": "cooking_fuel",
    "consommation de tabac/cigarettes par la mère": "smoking_status",
    "quintiles de bien-être économique": "wealth_quintile",
    "nombre d'enfants vivants": "living_children",
    "âge de la mère à la naissance": "mother_age",
    "âge de la mère à la naissance de l'enfant": "mother_age",
    "age en mois": "age",
    "sexe": "sex",
    "visites prénatales": "anc_visits",
    "lieu de l'accouchement": "place_of_delivery",
    "carnet de vaccination": "vaccination_card",
    "intervalle intergénésique en mois": "birth_interval",
    "taille à la naissance": "size_at_birth",
    "statut d'interview de la mère": "mother_interview_status",
    "état nutritionnel de la mère": "mother_nutritional_status",
    "effectif d'enfants nés vivants": "children_ever_born",
    "état de grossesse": "maternity_status",
    "allaitement": "breastfeeding_status",
    "utilisation de tabac": "smoking_status",
    "ethnie": "ethnicity",
    "religion": "religion",
    "emploi (durant les 12 derniers mois)": "employment",
    "type d'union": "union_type",
    "nombre de fois que l'enquêté a dormi ailleurs au cours des 12 derniers mois": "times_away",
    "temps passé ailleurs au cours des 12 derniers mois": "time_away",
    "actuellement enceinte": "maternity_status",
    "soins prénatals pour la dernière naissance au cours des 3 dernières années": "anc_last_birth",
}
WRAPPED = {"soins prénatals dans un", "pas de soins prénatals/pas de", "moyen ou plus gros",
           "mère non", "normal (bmi 18.5-", "en surpoids/obèse"}

_LB5 = "Live births in the 5 years preceding the survey"
_WOMEN_LB5 = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_WOMEN_LB2 = "Women age 15-49 with a live birth in the 2 years preceding the survey (most recent birth)"
_LBW = "Live births in the 5 years preceding the survey with a reported birth weight"
_EBF = "Youngest children age 0-5 months living with their mother"
_MW = "Currently married women age 15-49"
HIV_W = "Women age 15-49 tested for HIV"
HIV_M = "Men age 15-49 tested for HIV"
HIV_T = "Women and men age 15-49 tested for HIV"


def _hiv(table, title, header_end=r"^socio-économique\b", **extra):
    # Femme: % VIH positif, Effectif | Homme: %, Effectif | Ensemble: %, Effectif
    kw = dict(age_group="15-49", header_end=header_end, **extra)
    return [
        TableSpec(table, title, 6, [Col(0, "hiv_prevalence", 1)], population=HIV_W, sex="female", **kw),
        TableSpec(table, title, 6, [Col(2, "hiv_prevalence", 3)], population=HIV_M, sex="male", **kw),
        TableSpec(table, title, 6, [Col(4, "hiv_prevalence", 5)], population=HIV_T, **kw),
    ]


SPECS = [
    # N'importe quelle, Moderne, Stér.fém, Stér.masc, Pilule, DIU, Inj, Impl, Condom masc,
    # Pilule lendemain, MJF, MAMA, Autre mod., Trad., Rythme, Retrait, Autre, N'utilise pas,
    # Total, Effectif. Sections FEMMES ACTUELLEMENT EN UNION / FEMMES NON EN UNION SEXUELLEMENT ACTIVES.
    TableSpec("7.4", "Utilisation actuelle de la contraception", 20,
              [Col(0, "contraceptive_prevalence_any", 19),
               Col(1, "contraceptive_prevalence_modern", 19)],
              sections={"FEMMES ACTUELLEMENT EN UNION": _MW,
                        "FEMMES NON EN UNION SEXUELLEMENT ACTIVES": "Sexually active unmarried women age 15-49"},
              sex="female", age_group="15-49"),
    # Non satisfaits (espacer, limiter, ens.), satisfaits (x3), demande (x3), N,
    # % demande satisfaite, % satisfaite par méthodes modernes
    TableSpec("7.12.1", "Besoins et demande en matière de planification familiale parmi", 12,
              [Col(11, "fp_demand_satisfied_modern", 9)],
              population=_MW, sex="female", age_group="15-49"),
    # NN, PNN, 1q0, 4q1, 5q0 by 5-year period
    TableSpec("8.1", "Quotients de mortalité des enfants de moins", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 5-year period indicated", header_end=r"^précédé l",
              default_breakdown=("years_preceding_survey", "Nombre d’années ayant précédé l’enquête")),
    TableSpec("8.2", "Quotients de mortalité des enfants sur 5 ans", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 5-year period preceding the survey",
              header_end=r"^démographique\b"),
    TableSpec("8.3", "Quotients de mortalité des enfants sur 10 ans", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 10-year period preceding the survey",
              paren_flag="based on 125-250 unweighted cases"),
    # Médecin, Inf/SF, ATS, Accoucheuse trad., ASC, Autre, Personne, Total, % qualifié, N femmes
    TableSpec("9.1", "Soins prénatals", 10,
              [Col(8, "anc_skilled_provider", 9)],
              population=_WOMEN_LB5, sex="female", age_group="15-49"),
    # Public, Privé, Maison, Autre, Total, % établissement, N naissances
    TableSpec("9.5", "Lieu de l", 7, [Col(5, "facility_delivery", 6)], population=_LB5),
    # Médecin, Inf/SF, ATS, Accoucheuse, ASC, Parents, Personne, Total, % formé, % peau à peau, N
    TableSpec("9.6", "Assistance au cours de l", 11,
              [Col(8, "skilled_birth_attendance", 10)], population=_LB5),
    # <4h, 4-23h, 1-2j, 3-6j, 7-41j, NSP, Pas d'examen, Total, % 2 jours, N femmes
    TableSpec("9.9", "Moment où le premier examen postnatal a été dispensé à la mère", 10,
              [Col(8, "postnatal_check_mother_2days", 9)],
              population=_WOMEN_LB2, sex="female", age_group="15-49",
              header_end=r"^sociod[ée]mographique\b"),   # caption line "sociodémographiques, EDS"
    # <1h, 1-3h, 4-23h, 1-2j, 3-6j, NSP, Pas d'examen, Total, % 2 jours, N naissances
    TableSpec("9.11", "Moment où le premier examen postnatal a été dispensé au nouveau", 10,
              [Col(8, "postnatal_check_newborn_2days", 9)],
              population="Most recent live births in the 2 years preceding the survey"),
    # Très petit, Plus petit, Moyen+, NSP, Total, % poids déclaré, N | % <2.5 kg, N
    TableSpec("10.1", "Taille et poids de l", 9,
              [Col(7, "low_birth_weight", 8)], population=_LBW),
    # BCG, DTC1-3, Polio0-3, VPI, Rougeole, Fièvre jaune, Tous de base, Tous appropriés, Aucun,
    # N 12-23 | Tous appropriés 24-35, N 24-35
    TableSpec("10.3", "Vaccinations par caractéristique", 17,
              [Col(3, "vaccination_dtp3", 14), Col(9, "vaccination_mcv1", 14),
               Col(11, "fully_vaccinated_basic", 14), Col(12, "fully_vaccinated_national", 14)],
              population="Children age 12-23 months", age_group="12-23 months"),
    # % IRA, N enfants, % conseils/traitement, % même jour, N avec IRA
    TableSpec("10.5", "Prévalence et traitement des symptômes d", 5,
              [Col(2, "ari_care_sought", 4)],
              population="Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # SRO, SMR, SRO ou SMR, Zinc, SRO+zinc, SRO ou liquides, TRO, alim.+TRO, Antibio, antimotilité,
    # IV, remède, Aucun, N avec diarrhée
    TableSpec("10.10", "Thérapie de Réhydratation par voie orale", 14,
              [Col(0, "diarrhoea_ors", 13), Col(3, "diarrhoea_zinc", 13),
               Col(4, "diarrhoea_ors_zinc", 13)],
              population="Children under age 5 with diarrhoea in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # T/A: <-3, <-2, moyen, N | P/T: <-3, <-2, >+2, moyen, N | P/A: <-3, <-2, >+2, moyen, N
    TableSpec("11.1", "État nutritionnel des enfants", 14,
              [Col(1, "stunting", 3), Col(5, "wasting", 8), Col(6, "overweight", 8),
               Col(10, "underweight", 13)],
              population="Children under age 5 (de facto, measured)", age_group="0-59 months"),
    # Non allaité, Exclusif, +eau, +liquides, +autres laits, +compléments, Total, % allaité,
    # N derniers-nés, % biberon, N (rows 0-1, 2-3, 4-5; "0-5" -> Total)
    TableSpec("11.3", "Type d", 11,
              [Col(1, "exclusive_breastfeeding", 8)],
              population=_EBF, age_group="0-5 months", header_end=r"^Âge en mois\b",
              default_breakdown=("age", "Âge en mois")),
    # Anémie, légère, modérée, sévère, N
    TableSpec("11.8", "Prévalence de l", 5,
              [Col(0, "anaemia_children", 4)],
              population="Children age 6-59 months tested for anaemia", age_group="6-59 months"),
    TableSpec("11.13", "Prévalence de l", 5,
              [Col(0, "anaemia_women", 4)],
              population="Women age 15-49 tested for anaemia", sex="female", age_group="15-49"),
    # % toute moustiquaire, % MII, moy. moustiquaires, moy. MII, N ménages, % 1/2 pers. any, MII, N
    TableSpec("12.1", "Possession de moustiquaires", 8,
              [Col(1, "itn_household_ownership", 4)], population="Households"),
    # % moustiquaire, % MII, N enfants | ménages avec MII: % MII, N
    TableSpec("12.7", "Utilisation des moustiquaires par les enfants", 5,
              [Col(1, "itn_use_children", 2)],
              population="Children under age 5 who stayed in the household the night before the survey",
              age_group="0-59 months"),
    # Sécurité sociale, employeur, mutuelle, privée, Aucune, Toute assurance, N
    TableSpec("3.9.1", "Assurance médicale : Femme", 7,
              [Col(5, "health_insurance_coverage", 6)],
              population="Women age 15-49", sex="female", age_group="15-49"),
    TableSpec("3.9.2", "Assurance médicale : Homme", 7,
              [Col(5, "health_insurance_coverage", 6)],
              population="Men age 15-49", sex="male", age_group="15-49"),
    *_hiv("14.3.1", "Prévalence du VIH selon l", r"^Groupe d.âges VIH\b", default_breakdown=("age", "Groupe d’âges")),
    *_hiv("14.4", "Prévalence du VIH selon certaines caractéristiques socio"),
    *_hiv("14.5", "Prévalence du VIH selon certaines caractéristiques démo",
          r"^Caractéristique démographique VIH\b"),
]

# The engine's default header end also matches a CAPTION line that wraps at
# "caractéristiques sociodémographiques, EDS Guinée 2018"; exclude the comma.
_HDR = r"^(background\s+)?characteristic\b|^(caract[ée]ristiques?\s+)?sociod[ée]mographiques?\b(?!,)"
_DEFAULT_HDR = TableSpec("", "", 0, []).header_end
for _s in SPECS:
    if _s.header_end == _DEFAULT_HDR:
        _s.header_end = _HDR

# Tables printing "Ensemble 15-49" then a men-only "50-59" / "Ensemble 15-59" block.
_TOTAL_1549 = [("3.9.2", "Assurance médicale : Homme"),
               ("14.3.1", "Prévalence du VIH selon l"),
               ("14.4", "Prévalence du VIH selon certaines caractéristiques socio"),
               ("14.5", "Prévalence du VIH selon certaines caractéristiques démo")]
_DROP_TOTAL = {"14.3.1", "14.5"}
_NO_TOTAL = {"8.1", "8.3"}   # printed without a Total row
_EBF_AGES = {"0-1", "2-3", "4-5"}


def _edit_table(pages, table, title):
    for pi, li in _table_pages(pages, TableSpec(table, title, 1, [])):
        out = pages[pi][:li + 1]
        for s in pages[pi][li + 1:]:
            if re.match(r"^(50[-–]59|Ensemble 15[-–]59|Intervalle de$|confiance \[IC\])", s):
                continue
            s = re.sub(r"^Ensemble 15[-–]49 ", "Ensemble ", s)
            out.append(s)
        pages[pi] = out


def _edit_ebf(pages, table="11.3", title="Type d"):
    """Breastfeeding-by-age table: keep the 0-5 month age rows; the "0-5" row is the Total."""
    pi, li = _table_pages(pages, TableSpec(table, title, 1, []))[0]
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
        raise ValueError(f"Table {table}: no age rows found")
    pages[pi] = out


def _rec(topic, population, value, table, code, breakdown="total", label="Total", bval="Total",
         sex="total", age_group="Total", unit="percent", lo=None, hi=None, base=None):
    return {"topic": topic, "population": population, "sex": sex, "age_group": age_group,
            "breakdown": breakdown, "breakdown_label": label, "breakdown_value": bval,
            "geography": "Total country", "value": value, "unit": unit, "ci_low": lo,
            "ci_high": hi, "base_n": base, "flag": "", "table_ref": f"Table {table}",
            "series_code": code}


def _anc4(pages):
    """Table 9.2 (transposed, by residence): the '4+' visits row and 'Effectif de femmes'."""
    pi, li = _table_pages(pages, TableSpec("9.2", "Nombre de visites prénatales", 1, []))[0]
    lines = pages[pi][li:]
    hdr = next(s for s in lines if s.startswith("la grossesse Conakry villes urbain Rural Ensemble"))
    four = next(s for s in lines if s.startswith("4+ "))
    num = next(s for s in lines if s.startswith("Effectif de femmes "))
    v = [float(x) for x in four.split()[1:]]
    n = [float(x) for x in num.split()[3:]]
    if not (hdr and len(v) == 5 and len(n) == 5):
        raise ValueError(f"Table 9.2: unexpected layout {four!r} / {num!r}")
    cols = [("Conakry", "residence", "Résidence"), ("Autres villes", "residence", "Résidence"),
            ("Ensemble urbain", "residence", "Résidence"), ("Rural", "residence", "Résidence"),
            ("Total", "total", "Total")]
    return [_rec("anc_4plus_visits", _WOMEN_LB5, val, "9.2", "T9.2:4plus", slug, label, bval,
                 sex="female", age_group="15-49", base=base)
            for (bval, slug, label), val, base in zip(cols, v, n)]


_CONT = re.compile(r"^.*?(Tableau \d+(?:\.\d+)+\s*[—–-]\s*Suite)")


def _line(s: str) -> str:
    if re.match(r"^.{0,40}[ÀÁ] suivre", s):
        return "Note : à suivre"
    # footnote the engine's pattern misses ("1 Y compris ...", "2 À l'exclusion ...")
    if re.match(r"^\d{1,2} [A-ZÀ-Þ][^\W\d]* [^\W\d].*[^\d)]$", s):
        return "Note : " + s
    # abbreviation key below a table ("SRO = Sels de réhydratation ...")
    if re.match(r"^[A-Z][A-Za-z/]+ = \S", s):
        return "Note : " + s
    m = _CONT.match(s)
    if m:
        return m.group(1)
    s = re.sub(r"\(<0\.1\)|<0\.1", "na", s)
    # heading with a footnote marker printed after a space ("Région 4")
    m = re.match(r"^(\D*[^\W\d_)]) (\d)$", s)
    if m and _norm_heading(m.group(1)) in {**_BASE_HEADINGS, **HEADINGS}:
        s = m.group(1) + m.group(2)
    return s


def _join_headings(lines: list[str]) -> list[str]:
    """A heading that is itself a known heading AND the start of a longer one
    ("Niveau d'instruction" / "de la mère"): the engine would take the first
    line as the heading and fail on the second, so join them."""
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


# Landscape pages print the running head (chapter title + "•" + page number)
# down the margin, one word per line, interleaved with the table's last lines.
_RUNNING = {"•", "Santé", "de", "l’enfant", "l'enfant", "Planification", "familiale", "Nutrition",
            "des", "enfants", "et", "adultes", "maternelle", "Paludisme"}


def _drop_running_head(lines: list[str]) -> list[str]:
    if "•" not in lines:
        return lines
    out = []
    for s in lines:
        if s in _RUNNING or re.fullmatch(r"\d{1,3}", s):
            continue
        # a running-head word on the same baseline as a label ("des Ensemble urbain")
        head, _, rest = s.partition(" ")
        if head in _RUNNING and rest[:1].isupper():
            s = rest
        out.append(s)
    return out


def read_pages(local_path: str) -> list[list[str]]:
    pages = [_join_headings(_drop_running_head([_line(s) for s in p]))
             for p in read_pdf_lines(local_path, lang="fr")]
    for table, title in _TOTAL_1549:
        _edit_table(pages, table, title)
    _edit_ebf(pages)
    return pages


def parse_specs(pages, specs) -> list[dict]:
    """parse_table per spec, plus a guard: every population a background table
    emits must reach its Total row (a table cut short raises)."""
    recs = []
    for spec in specs:
        got = parse_table(pages, spec, HEADINGS, WRAPPED)
        if spec.table not in _NO_TOTAL:
            pops = {r["population"] for r in got}
            done = {r["population"] for r in got if r["breakdown"] == "total"}
            if pops - done:
                raise ValueError(f"Table {spec.table}: no Total row for {sorted(pops - done)}")
        if spec.table in _DROP_TOTAL:
            got = [r for r in got if r["breakdown"] != "total"]
        recs.extend(got)
    return recs


def parse(local_path: str):
    pages = read_pages(local_path)
    recs = parse_specs(pages, SPECS) + _anc4(pages)
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"guinea_dhs_2018": parse}
# Retained source + printed national totals, replayed by tests/test_offline.py.
SOURCE_FILE = ("Guinea", "guinea_dhs_2018_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_any", _MW): 10.9,
    ("contraceptive_prevalence_modern", _MW): 10.6,
    ("fp_demand_satisfied_modern", _MW): 32.1,
    ("neonatal_mortality_rate", "Births in the 5-year period preceding the survey"): 32.0,
    ("anc_skilled_provider", _WOMEN_LB5): 80.9,
    ("anc_4plus_visits", _WOMEN_LB5): 35.3,
    ("vaccination_dtp3", "Children age 12-23 months"): 40.2,
    ("vaccination_mcv1", "Children age 12-23 months"): 39.5,
    ("diarrhoea_ors", "Children under age 5 with diarrhoea in the 2 weeks preceding the survey"): 54.9,
    ("exclusive_breastfeeding", _EBF): 33.4,
    ("itn_use_children", "Children under age 5 who stayed in the household the night before the survey"): 26.6,
    ("health_insurance_coverage", "Men age 15-49"): 2.0,
    ("hiv_prevalence", HIV_W): 1.6,
    ("hiv_prevalence", HIV_M): 1.3,
    ("hiv_prevalence", HIV_T): 1.5,
}
