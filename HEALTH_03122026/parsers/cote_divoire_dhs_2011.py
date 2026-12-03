"""Côte d'Ivoire DHS 2011-12 final report (INS, with MSLS and ICF) -> tidy health rows.

Official name: "Enquête Démographique et de Santé et à Indicateurs Multiples
2011-2012" (EDS-MICS 2011-2012, EDSCI-III), DHS-6, in French. Fieldwork
December 2011 - May 2012, so period = 2011, reference_period = "2011/12".

Source: the Institut National de la Statistique's own file
(www.ins.ci/EDS & MICS/EDS-MICS2011-2012_Rapport_Final.pdf) via its Wayback
`id_` capture; see sources/cote_divoire_dhs_2011.yaml.

Geography: 11 regions printed under "Région" (Centre, Centre-Est, Centre-Nord,
Centre-Ouest, Nord, Nord-Est, Nord-Ouest, Ouest, Sud, Sud-Ouest, Ville
d'Abidjan) -> breakdown `region`, labels as printed.

DHS-6 conventions: ANC / delivery tables cover live births (most recent birth)
in the 5 years preceding the survey; PNC tables the 2 years.

Module-level workarounds (the shared engine is unchanged):
* 33 pages carry text drawn rotated 90 degrees on an unrotated page; PyMuPDF
  returns them column-wise. They are re-read here: word boxes are rotated into
  reading order and grouped with the engine's own line grouper (French number
  normalisation applied as in read_pdf_lines).
* Footnote markers printed alone on a line ("1" above the footnote text) are
  turned into note lines so they end the table; "À suivre…" lines are dropped.
* Table 9.2 (ANC visits) is printed transposed, by residence only: its "4+"
  row is read directly (_anc_by_residence).
* HIV tables 14.3-14.5 end "Ensemble 15-49", "50-59", "Ensemble 15-59": the
  first is the national row, the men-only rows are dropped. 14.3 and 14.5
  repeat 14.4's national row, so their totals are not emitted. In 14.5 the
  figures printed "<0.1" (women and men who never had sex) are not numbers
  and are not emitted.
* Table 8.3's "Taille à la naissance" rows are for the 5-year period
  (footnote 3), not the table's 10-year period: dropped.
* Table 11.3 (breastfeeding by age) has no Total row: exclusive
  breastfeeding is emitted for every printed age band (as Malawi 2015).
* MMR (Table 16.3) is read from its line "Rapport de mortalité maternelle
  (RMM)3 614 (445-783)", which the page prints beside running text.

NOT IN THIS ROUND: health insurance (Tables 3.8.1/3.8.2 print each scheme and
"Aucune", no "any insurance" column; nothing is derived); zinc and ORS+zinc
(Table 10.9 prints zinc only combined with antimotility drugs); fully
vaccinated according to the national schedule (only "Tous les vaccins" =
basic); ANC 8+ (DHS-8 only).
"""
from __future__ import annotations

import re

from .dhs_report import _FR_DECIMAL, Col, TableSpec, _group_lines, parse_table, read_pdf_lines, to_frame

SURVEY = "Côte d'Ivoire DHS 2011"
PERIOD = "2011"
REFERENCE_PERIOD = "2011/12"

HEADINGS = {
    "age de la mère à la naissance": "mother_age",
    "age de la mère à la naissance de l'enfant": "mother_age",
    "âge de la mère à la naissance de l'enfant": "mother_age",
    "age en mois": "age",
    "age (en années)": "age",
    "lieu d'accouchement": "place_of_delivery",
    "consommation de tabac/cigarettes par la mère": "smoking_status",
    "combustible pour cuisiner": "cooking_fuel",
    "type de diarrhée": "diarrhoea_type",
    "intervalle intergénésique en mois": "birth_interval",
    "intervalle avec la naissance précédente": "birth_interval",
    "grosseur à la naissance": "size_at_birth",
    "interview de la mère": "mother_interview_status",
    "effectif d'enfants nés vivants": "children_ever_born",
    "grossesse/allaitement": "maternity_status",
    "sexe de l'enfant": "sex",
    "religion": "religion",
    "ethnie": "ethnicity",
    "emploi (durant les 12 derniers mois)": "employment",
    "type d'union": "union_type",
    "nombre de fois que l'enquêté a dormi ailleurs au cours des 12 derniers mois": "times_slept_away",
    "temps passé ailleurs au cours des 12 derniers mois": "time_away",
    "actuellement enceinte": "pregnancy_status",
    "soins prénatals pour la dernière naissance au cours des 3 dernières années": "anc_last_birth",
    "circoncision": "circumcision",
}
WRAPPED = {"établissement de", "mère non interviewée", "moyen ou plus gros que",
           "en surpoids/ obèse", "autre combustible/pas de repas préparé",
           "soins prénatals dans un établissement de", "pas de soins prénatals/pas de naissance"}

_WOMEN_5Y = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_WOMEN_2Y = "Women age 15-49 with a live birth in the 2 years preceding the survey (most recent birth)"
_BIRTHS_5Y = "Live births in the 5 years preceding the survey"
_NB_2Y = "Most recent live births in the 2 years preceding the survey"
_LBW = "Live births in the 5 years preceding the survey with a reported birth weight"
_MORT10 = "Births in the 10-year period preceding the survey"
_CMW = "Currently married women age 15-49"
_ARI = "Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey"
_DIA = "Children under age 5 with diarrhoea in the 2 weeks preceding the survey"
_ANTH = "Children under age 5 (de facto, measured)"
_ANC = "Children age 6-59 months tested for anaemia"
_ANW = "Women age 15-49 tested for anaemia"
_ITNC = "Children under age 5 who stayed in the household the night before the survey"
_C1223 = "Children age 12-23 months"
_MMR_POP = "Live births in the 7 years preceding the survey"
_HIV = {"female": "Women age 15-49 tested for HIV", "male": "Men age 15-49 tested for HIV",
        "total": "Women and men age 15-49 tested for HIV"}


def _hiv(tid: str, title: str, **extra) -> list[TableSpec]:
    # Femme: % VIH positif, Effectif | Homme: %, Effectif | Ensemble: %, Effectif
    return [TableSpec(tid, title, 6, [Col(i, "hiv_prevalence", i + 1)], population=_HIV[sex],
                      sex=sex, age_group="15-49", **extra)
            for i, sex in ((0, "female"), (2, "male"), (4, "total"))]


_W = dict(sex="female", age_group="15-49")

SPECS = [
    # N'importe quelle méthode, Une méthode moderne, Stér. fém., Pilule, DIU, Injectables,
    # Implants, Condom masc., MAMA, Autre, Une méthode trad., Rythme, Retrait, Autre,
    # N'utilise pas, Total, Effectif
    TableSpec("7.4.2", "Utilisation actuelle de la contraception par", 17,
              [Col(0, "contraceptive_prevalence_any", 16),
               Col(1, "contraceptive_prevalence_modern", 16)], population=_CMW, **_W),
    # Non satisfaits (espacer, limiter, total), satisfaits (x3), demande totale (x3),
    # % demande satisfaite, % satisfaite par méthodes modernes, Effectif
    TableSpec("7.9.1", "Besoins en matière de planification familiale des femmes actuellement", 12,
              [Col(10, "fp_demand_satisfied_modern", 11)], population=_CMW, **_W),
    # Nombre d'années ayant précédé l'enquête | NN, PNN, 1q0, 4q1, 5q0
    TableSpec("8.1", "Quotients de mortalité des enfants de moins", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 5-year period indicated",
              header_end=r"^précédé l.enqu[êe]te\s+\(NN\)",
              default_breakdown=("years_preceding_survey", "Nombre d'années ayant précédé l'enquête")),
    # NN, PNN, 1q0, 4q1, 5q0 (10 years, no Total row)
    TableSpec("8.2", "Quotients de mortalité des enfants selon certaines caractéristiques socio", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population=_MORT10, header_end=r"^socio-[ée]conomique\b",
              paren_flag="based on 250-499 unweighted cases"),
    TableSpec("8.3", "Quotients de mortalité des enfants selon certaines caractéristiques démo", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population=_MORT10, header_end=r"^d[ée]mographique\b",
              paren_flag="based on 250-499 unweighted cases"),
    # Médecin, Infirmière/sage-femme, Infirmière/SF auxiliaire, Accoucheuse trad., Autre,
    # Manquant, Pas de soins, Total, % prestataire formé, Effectif
    TableSpec("9.1", "Soins prénatals", 10, [Col(8, "anc_skilled_provider", 9)],
              population=_WOMEN_5Y, **_W),
    # Secteur public, Secteur privé, Maison, Autre, Manquant, Total, % établissement, Effectif
    TableSpec("9.5", "Lieu de l", 8, [Col(6, "facility_delivery", 7)], population=_BIRTHS_5Y),
    # Médecin, Infirmière/SF, Infirmière/SF auxiliaire, Accoucheuse trad., Parents/Autre,
    # Personne, NSP/Manquant, Total, % prestataire formé, % césarienne, Effectif
    TableSpec("9.6", "Assistance durant l", 11, [Col(8, "skilled_birth_attendance", 10)],
              population=_BIRTHS_5Y),
    # <4h, 4-23h, 1-2j, 3-6j, 7-41j, NSP/Manquant, Pas de soins, Total, % 2 jours, Effectif
    TableSpec("9.7", "Soins postnatals", 10, [Col(8, "postnatal_check_mother_2days", 9)],
              population=_WOMEN_2Y, **_W),
    # <1h, 1-3h, 4-23h, 1-2j, 3-6j, NSP/manquant, Pas de soins, Total, % 2 jours, Effectif
    TableSpec("9.9", "Moment où les premiers soins postnatals ont été dispensés au", 10,
              [Col(8, "postnatal_check_newborn_2days", 9)], population=_NB_2Y),
    # % poids déclaré | <2.5 kg, 2.5+, Total, Effectif | Très petit, Plus petit, Moyen+, NSP,
    # Total, Effectif
    TableSpec("10.1", "Taille et poids de l", 11, [Col(1, "low_birth_weight", 4)], population=_LBW),
    # BCG, Pentavalente 1-3, Polio 0-3, Rougeole, Tous les vaccins, Aucun, % carnet, Effectif
    TableSpec("10.3", "Vaccinations selon certaines", 13,
              [Col(3, "vaccination_dtp3", 12), Col(8, "vaccination_mcv1", 12),
               Col(9, "fully_vaccinated_basic", 12)], population=_C1223, age_group="12-23 months"),
    # % IRA, Effectif | % conseils/traitement, % antibiotiques, Effectif avec IRA
    TableSpec("10.5", "Prévalence et traitement des symptômes", 5,
              [Col(2, "ari_care_sought", 4)], population=_ARI, age_group="0-59 months"),
    # % conseils, SRO, SMR, SRO ou SMR, Liquides augmentés, TRO ou liquides, Antibiotique,
    # Antimotilité/zinc, Remède maison/autre, Manquant, Aucun traitement, Effectif
    TableSpec("10.9", "Traitement de la diarrhée", 12, [Col(1, "diarrhoea_ors", 11)],
              population=_DIA, age_group="0-59 months"),
    # T/A: <-3, <-2, moyen | P/T: <-3, <-2, >+2, moyen | P/A: <-3, <-2, >+2, moyen | Effectif
    TableSpec("11.1", "État nutritionnel des enfants", 12,
              [Col(1, "stunting", 11), Col(4, "wasting", 11), Col(5, "overweight", 11),
               Col(8, "underweight", 11)], population=_ANTH, age_group="0-59 months"),
    # Non allaités, Exclusivement, +eau, +non lactés, +autres laits, +compléments, Total,
    # % actuellement allaités, Effectif derniers-nés <2 ans, % biberon, Effectif <2 ans
    TableSpec("11.3", "Type d", 11, [Col(1, "exclusive_breastfeeding", 8)],
              population="Youngest children under age 2 living with their mother",
              header_end=r"^mois\s+allait", default_breakdown=("age", "Age en mois")),
    # Anémie, légère, modérée, sévère, Effectif
    TableSpec("11.7", "Prévalence de l", 5, [Col(0, "anaemia_children", 4)],
              population=_ANC, age_group="6-59 months"),
    TableSpec("11.11.1", "Prévalence de l", 5, [Col(0, "anaemia_women", 4)],
              population=_ANW, **_W),
    # % au moins une: quelconque, MII, MIILDA | nombre moyen: x3 | Effectif ménages |
    # % 1 pour 2 personnes: x3 | Effectif
    TableSpec("12.1", "Possession de moustiquaires", 11,
              [Col(1, "itn_household_ownership", 6)], population="Households"),
    # % quelconque, % MII, % MIILDA, % MII ou PID, Effectif | ménages avec MII: % MII, Effectif
    TableSpec("12.5", "Utilisation des moustiquaires par les enfants", 7,
              [Col(1, "itn_use_children", 4)], population=_ITNC, age_group="0-59 months"),
    *_hiv("14.3", "Prévalence du VIH selon l", header_end=r"^Groupe d.âges\s+VIH",
          default_breakdown=("age", "Groupe d'âges")),
    *_hiv("14.4", "Prévalence du VIH selon certaines caractéristiques socio",
          header_end=r"^socio-[ée]conomique\b"),
    *_hiv("14.5", "Prévalence du VIH selon certaines caractéristiques sociod"),
]

# The default header end also matches a caption line that starts
# "sociodémographiques, Côte d'Ivoire": require a column header after the word.
_HDR = r"^(caract[ée]ristiques?\s+)?sociod[ée]mographiques?\s+\S"
for _s in SPECS:
    if _s.header_end == TableSpec.header_end:
        _s.header_end = _HDR

_FOOTNOTE_FR = re.compile(r"^\d{1,2}\s+[A-ZÀ-Ý]\s")
# a group heading printed over two lines whose first line is itself a heading
# ("Age de la mère à la naissance" / "de l'enfant"): joined into one heading
_HEADING_TAIL = re.compile(r"^(de l['’]enfant|l['’]enfant|(de )?la mère\d*|mère\d*)$")
_HIV_TABLES = ("14.3", "14.4", "14.5")
_DROP_TOTAL = {"14.3", "14.5"}   # repeat 14.4's national row
_NO_TOTAL = {"8.1", "8.2", "8.3", "11.3"}


def _sideways_lines(page) -> list[str] | None:
    """Lines of a page whose text is mostly drawn bottom-to-top (direction
    (0, -1)), rotated into reading order; None for a normal page."""
    d = page.get_text("dict")
    dirs = {(b["number"], li): tuple(round(x) for x in l["dir"])
            for b in d["blocks"] for li, l in enumerate(b.get("lines", []))}
    ws = page.get_text("words")
    up = [w for w in ws if dirs.get((w[5], w[6])) == (0, -1)]
    if not ws or len(up) <= len(ws) / 2:
        return None
    h = page.rect.height
    return [_FR_DECIMAL.sub(r"\1.\2", l)
            for l in _group_lines([(h - w[3], w[0], h - w[1], w[2], w[4]) for w in up],
                                  merge_thousands=True)]


def _raw_pages(local_path: str) -> list[list[str]]:
    import pymupdf
    pages = read_pdf_lines(local_path, lang="fr")
    with pymupdf.open(local_path) as doc:
        for i, p in enumerate(doc):
            if p.rotation:
                raise ValueError(f"page {i + 1}: unexpected /Rotate {p.rotation}")
            side = _sideways_lines(p)
            if side is not None:
                pages[i] = side
    return pages


def read_pages(local_path: str) -> list[list[str]]:
    return _clean(_raw_pages(local_path))


def _clean(pages: list[list[str]]) -> list[list[str]]:
    out = []
    for lines in pages:
        toc = sum("...." in l for l in lines) >= 3
        new, tid = [], None
        for s in lines:
            if not toc and s.startswith("Tableau "):
                m = re.match(r"^Tableau ([A-]*[\d.]*\d)", s)
                tid = m.group(1) if m else None
            if re.match(r"^À\s+suivre", s, re.I):
                continue
            if re.fullmatch(r"\d{1,2}", s) or (
                    _FOOTNOTE_FR.match(s) and len(re.findall(r"(?<!\S)[\d.]+(?!\S)", s)) < 3):
                s = "Note : " + s
            if tid in _HIV_TABLES:
                if s.startswith("Ensemble 15-49 "):
                    s = "Ensemble " + s[len("Ensemble 15-49 "):]
                elif s.startswith(("50-59 ", "Ensemble 15-59 ")):
                    continue
                s = re.sub(r"(?<!\S)<0\.1(?!\S)", "na", s)
            if new and _HEADING_TAIL.match(s) and re.match(r"^(Age|Âge|Niveau)\b", new[-1]):
                new[-1] = new[-1] + " " + s
                continue
            new.append(s)
        out.append(new)
    return out


def _last_page(pages, rx):
    hits = [pi for pi, p in enumerate(pages)
            if sum("...." in l for l in p) < 3 and any(re.match(rx, l) for l in p)]
    if not hits:
        raise ValueError(f"{rx!r} not found")
    return pages[hits[-1]]


def _rec(topic, population, slug, blabel, bval, value, unit="percent", lo=None, hi=None,
         base=None, table="", code="", sex="total", age_group="Total"):
    return {"topic": topic, "population": population, "sex": sex, "age_group": age_group,
            "breakdown": slug, "breakdown_label": blabel, "breakdown_value": bval,
            "geography": "Total country", "value": value, "unit": unit, "ci_low": lo,
            "ci_high": hi, "base_n": base, "flag": "", "table_ref": f"Table {table}",
            "series_code": code}


def _anc_by_residence(pages) -> list[dict]:
    """Table 9.2 is transposed (rows = visit counts, columns = Urbain, Rural, Ensemble)."""
    lines = _last_page(pages, r"^Tableau 9\.2 Nombre de visites")
    num = r"(\d+(?:\.\d+)?)"
    four = [m for s in lines if (m := re.match(rf"^4\+ {num} {num} {num}$", s))]
    nw = [m for s in lines if (m := re.match(rf"^Effectif de femmes {num} {num} {num}$", s))]
    if len(four) != 1 or len(nw) != 1:
        raise ValueError("Table 9.2: '4+' or 'Effectif de femmes' row not found once")
    out = []
    for i, lab in enumerate(("Urbain", "Rural", "Ensemble")):
        slug, bl, bv = ("total", "Total", "Total") if lab == "Ensemble" else ("residence", "Milieu de résidence", lab)
        out.append(_rec("anc_4plus_visits", _WOMEN_5Y, slug, bl, bv, float(four[0].group(i + 1)),
                        base=float(nw[0].group(i + 1)), table="9.2", code="T9.2:4+",
                        sex="female", age_group="15-49"))
    return out


def _mmr(pages) -> list[dict]:
    lines = _last_page(pages, r"^Tableau 16\.3 Mortalité maternelle")
    for s in lines:
        m = re.search(r"Rapport de mortalité maternelle \(RMM\)\d? (\d+) \((\d+)-(\d+)\)", s)
        if m:
            return [_rec("maternal_mortality_ratio", _MMR_POP, "total", "Total", "Total",
                         float(m.group(1)), unit="per_100000_live_births",
                         lo=float(m.group(2)), hi=float(m.group(3)), table="16.3",
                         code="T16.3:mmr", sex="female", age_group="15-49")]
    raise ValueError("Table 16.3: RMM line not found")


def parse_specs(pages, specs) -> list[dict]:
    """parse_table per spec, with a guard: every background table must reach
    its Ensemble (Total) row, so a table cut short raises."""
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
        if spec.table == "8.3":
            got = [r for r in got if r["breakdown"] != "size_at_birth"]
        recs.extend(got)
    return recs


def parse(local_path: str):
    pages = read_pages(local_path)
    recs = parse_specs(pages, SPECS) + _anc_by_residence(pages) + _mmr(pages)
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"cote_divoire_dhs_2011": parse}
SOURCE_FILE = ("Cote_dIvoire", "cote_divoire_dhs_2011_final_report.pdf")
CHECKS = {
    ("stunting", _ANTH): 29.8,
    ("wasting", _ANTH): 7.5,
    ("underweight", _ANTH): 14.9,
    ("contraceptive_prevalence_modern", _CMW): 12.5,
    ("contraceptive_prevalence_any", _CMW): 18.2,
    ("fp_demand_satisfied_modern", _CMW): 27.5,
    ("anc_4plus_visits", _WOMEN_5Y): 44.2,
    ("vaccination_dtp3", _C1223): 63.8,
    ("vaccination_mcv1", _C1223): 64.5,
    ("fully_vaccinated_basic", _C1223): 50.5,
    ("diarrhoea_ors", _DIA): 17.2,
    ("anaemia_children", _ANC): 74.8,
    ("anaemia_women", _ANW): 53.7,
    ("itn_household_ownership", "Households"): 67.3,
    ("hiv_prevalence", _HIV["female"]): 4.6,
    ("hiv_prevalence", _HIV["male"]): 2.7,
    ("hiv_prevalence", _HIV["total"]): 3.7,
    ("maternal_mortality_ratio", _MMR_POP): 614.0,
}
