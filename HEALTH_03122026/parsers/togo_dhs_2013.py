"""Togo DHS 2013-14 final report (INSEED, with the Ministry of Health and ICF) -> tidy health rows.

Official name: "Troisième Enquête Démographique et de Santé au Togo 2013-2014"
(EDST-III), DHS-6, in French. Fieldwork 10 November 2013 - 15 April 2014, so
period = 2013, reference_period = "2013/14".

Source: INSEED's own file on its website
(www.inseed.tg/contenu/pdf/pb/pb-rap-final-edst3-tg-2013.pdf) via its Wayback
`id_` capture; see sources/togo.yaml.

Geography: 6 regions printed under "Région" (Grande Agglomération de Lomé,
Maritime (Sans Agglomération de Lomé), Plateaux, Centrale, Kara, Savanes) ->
breakdown `region`, labels as printed (the two Lomé-related names wrap over two
or three lines and are joined). Labels and headings stay in French; population
strings are English.

DHS-6 conventions: ANC / delivery tables cover live births (most recent birth)
in the 5 years preceding the survey; PNC tables the 2 years.

Module-level workarounds (the shared engine is unchanged):
* 21 pages are landscape (/Rotate 90) with text drawn bottom-to-top; PyMuPDF
  returns them column-wise. They are re-read here: word boxes are rotated into
  reading order and grouped with the engine's own line grouper (French number
  normalisation applied as in read_pdf_lines). The running page header, drawn
  horizontally on those pages, is dropped (it merged into the title line).
* "À Suivre…" lines at the foot of a continued table are dropped.
* Table 8.2 (ANC visits) is printed transposed, by residence only: its "4+"
  row is read directly (_anc_by_residence).
* HIV tables 15.3-15.5 end "Ensemble 15-49", "50-59", "Ensemble 15-59": the
  first is the national row, the men-only 50-59 / 15-59 rows are dropped.
  15.3 and 15.5 repeat 15.4's national row, so their totals are not emitted.
* MMR (Table 13.4) is read from its one line "Rapport de mortalité maternelle
  (RMM)3 401 (IC: 290-512)".
* Table 10.3 (breastfeeding by age) has no Total row: exclusive
  breastfeeding is emitted for every printed age band (as Malawi 2015).

NOT IN THIS ROUND: health insurance (Tables 3.8.1/3.8.2 print each scheme
and "Aucune", no "any insurance" column; nothing is derived); ORS+zinc (Table
9.8 prints ORS and zinc separately only); fully vaccinated according to the
national schedule (only "Tous les vaccins" = basic, and a yellow-fever
variant which is not the national-schedule measure); ANC 8+ (DHS-8 only).
"""
from __future__ import annotations

import re

from .dhs_report import _FR_DECIMAL, Col, TableSpec, _group_lines, parse_table, read_pdf_lines, to_frame

SURVEY = "Togo DHS 2013"
PERIOD = "2013"
REFERENCE_PERIOD = "2013/14"

HEADINGS = {
    "lieu d'accouchement": "place_of_delivery",
    "type de diarrhée": "diarrhoea_type",
    "combustible pour cuisiner": "cooking_fuel",
    "âge (en années)": "age",
    "intervalle intergénésique en mois": "birth_interval",
    "intervalle avec la naissance précédente": "birth_interval",
    "grosseur à la naissance": "size_at_birth",
    "interview de la mère": "mother_interview_status",
    "effectif d'enfants nés vivants": "children_ever_born",
    "grossesse/allaitement": "maternity_status",
    "sexe de l'enfant": "sex",
    "âge de la mère à la naissance de l'enfant": "mother_age",
    "emploi (durant les 12 derniers mois)": "employment",
    "type d'union": "union_type",
    "nombre de fois que l'enquêté a dormi ailleurs au cours des 12 derniers mois": "times_slept_away",
    "temps passé ailleurs au cours des 12 derniers mois": "time_away",
    "actuellement enceinte": "pregnancy_status",
    "soins prénatals pour la dernière naissance au cours des 3 dernières années": "anc_last_birth",
    "circoncision": "circumcision",
}
WRAPPED = {"grande agglomération", "maritime (sans", "mère non interviewée",
           "soins prénatals dans un établissement de", "pas de soins prénatals/pas de naissance",
           "moyen ou plus gros que la"}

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
    # Implants, Condom masc., Autre, Une méthode trad., Rythme, Retrait, Autre, N'utilise pas,
    # Total, Effectif de femmes
    TableSpec("7.4", "Utilisation actuelle de la contraception par", 16,
              [Col(0, "contraceptive_prevalence_any", 15),
               Col(1, "contraceptive_prevalence_modern", 15)], population=_CMW, **_W),
    # Besoins non satisfaits (espacer, limiter, total), satisfaits (x3), demande totale (x3),
    # % demande satisfaite, % satisfaite par méthodes modernes, Effectif
    TableSpec("7.8", "Besoins en matière de planification", 12,
              [Col(10, "fp_demand_satisfied_modern", 11)], population=_CMW, **_W),
    # Nombre d'années ayant précédé l'enquête | Période (in the label) | NN, PNN, 1q0, 4q1, 5q0
    TableSpec("12.1", "Quotients de mortalité des enfants de moins", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 5-year period indicated",
              header_end=r"^l.enqu[êe]te\s+P[ée]riode",
              default_breakdown=("years_preceding_survey", "Nombre d’années ayant précédé l’enquête")),
    # NN, PNN, 1q0, 4q1, 5q0 (10 years, no Total row)
    TableSpec("12.2", "Quotients de mortalité des enfants selon certaines caractéristiques socio", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population=_MORT10, header_end=r"^socio-[ée]conomique\b",
              paren_flag="based on 250-499 unweighted cases"),
    TableSpec("12.3", "Quotients de mortalité des enfants selon certaines caractéristiques démo", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population=_MORT10, header_end=r"^d[ée]mographique\b",
              paren_flag="based on 250-499 unweighted cases"),
    # Médecin, Assistant médical, Infirmière/sage-femme, Accoucheuse auxiliaire,
    # Accoucheuse trad./Matrone, Agent de santé comm., Autre/Manquant, Pas de soins, Total,
    # % prestataire formé, Effectif de femmes
    TableSpec("8.1", "Soins prénatals", 11, [Col(9, "anc_skilled_provider", 10)],
              population=_WOMEN_5Y, **_W),
    # Secteur public, Secteur privé, Maison, Autre, Manquant, Total, % établissement, Effectif
    TableSpec("8.5", "Lieu de l", 8, [Col(6, "facility_delivery", 7)], population=_BIRTHS_5Y),
    # Médecin, Assistant médical, Infirmière/Sage-femme, Accoucheuse auxiliaire, Matrone,
    # Accoucheuse trad., Agent de santé comm., Amis/Parents/Autre, Personne, NSP/Manquant,
    # Total, % prestataire formé, % césarienne, Effectif
    TableSpec("8.6", "Assistance durant l", 14, [Col(11, "skilled_birth_attendance", 13)],
              population=_BIRTHS_5Y),
    # <4h, 4-23h, 1-2j, 3-6j, 7-41j, NSP/Manquant, Pas de soins, Total, % 2 premiers jours, Effectif
    TableSpec("8.7", "Moment où les premiers soins postnatals ont été dispensés à la mère", 10,
              [Col(8, "postnatal_check_mother_2days", 9)], population=_WOMEN_2Y, **_W),
    # <1h, 1-3h, 4-23h, 1-2j, 3-6j, NSP/manquant, Pas de soins, Total, % 2 jours, Effectif
    TableSpec("8.9", "Moment où les premiers soins postnatals ont été dispensés au", 10,
              [Col(8, "postnatal_check_newborn_2days", 9)], population=_NB_2Y),
    # Très petit, Plus petit que la moyenne, Moyenne ou plus gros, NSP/manquant, Total,
    # % poids déclaré, Effectif | % < 2.5 kg, Effectif
    TableSpec("9.1", "Poids de l", 9, [Col(7, "low_birth_weight", 8)], population=_LBW),
    # BCG, DTC-HepB-Hib 1-3, Polio 0-3, Rougeole, Tous les vaccins, Aucun, Fièvre jaune,
    # Tous + fièvre jaune, % carnet présenté, Effectif
    TableSpec("9.3", "Vaccinations selon certaines", 15,
              [Col(3, "vaccination_dtp3", 14), Col(8, "vaccination_mcv1", 14),
               Col(9, "fully_vaccinated_basic", 14)], population=_C1223, age_group="12-23 months"),
    # % symptômes IRA, Effectif | % conseils/traitement, % antibiotiques, Effectif avec IRA
    TableSpec("9.5", "Prévalence et traitement des symptômes", 5,
              [Col(2, "ari_care_sought", 4)], population=_ARI, age_group="0-59 months"),
    # % conseils, SRO, SMR, SRO ou SMR, Liquides augmentés, TRO ou liquides, Antibiotique,
    # Antimotilité, Zinc, Remède maison/autre, Manquant, Aucun traitement, Effectif
    TableSpec("9.8", "Traitement de la diarrhée", 13,
              [Col(1, "diarrhoea_ors", 12), Col(8, "diarrhoea_zinc", 12)],
              population=_DIA, age_group="0-59 months"),
    # T/A: <-3, <-2, moyen | P/T: <-3, <-2, >+2, moyen | P/A: <-3, <-2, >+2, moyen | Effectif
    TableSpec("10.1", "État nutritionnel des enfants", 12,
              [Col(1, "stunting", 11), Col(4, "wasting", 11), Col(5, "overweight", 11),
               Col(8, "underweight", 11)], population=_ANTH, age_group="0-59 months"),
    # Non allaités, Exclusivement, +eau, +non lactés, +autres laits, +compléments, Total,
    # % actuellement allaités, Effectif derniers-nés <2 ans, % biberon, Effectif <2 ans
    TableSpec("10.3", "Type d", 11, [Col(1, "exclusive_breastfeeding", 8)],
              population="Youngest children under age 2 living with their mother",
              header_end=r"^mois\s+allait", default_breakdown=("age", "Âge en mois")),
    # Anémie (<11.0), légère, modérée, sévère, Effectif
    TableSpec("10.7", "Prévalence de l", 5, [Col(0, "anaemia_children", 4)],
              population=_ANC, age_group="6-59 months"),
    TableSpec("10.11.1", "Prévalence de l", 5, [Col(0, "anaemia_women", 4)],
              population=_ANW, **_W),
    # % au moins une: quelconque, MII, MIILDA | nombre moyen: x3 | Effectif ménages |
    # % 1 pour 2 personnes: x3 | Effectif
    TableSpec("11.1", "Possession de moustiquaires", 11,
              [Col(1, "itn_household_ownership", 6)], population="Households"),
    # % quelconque, % MII, % MIILDA, Effectif | ménages avec MII: % MII, Effectif
    TableSpec("11.5", "Utilisation des moustiquaires par les enfants", 6,
              [Col(1, "itn_use_children", 3)], population=_ITNC, age_group="0-59 months"),
    *_hiv("15.3", "Prévalence du VIH selon l", header_end=r"^Groupe d.âges\s+VIH",
          default_breakdown=("age", "Groupe d’âges")),
    *_hiv("15.4", "Prévalence du VIH selon certaines caractéristiques socio",
          header_end=r"^socio-[ée]conomique\b"),
    *_hiv("15.5", "Prévalence du VIH selon certaines caractéristiques démo"),
]

# The default header end also matches a caption line that starts
# "sociodémographiques, Togo 2013-2014" (Table 8.7): require a column header after it.
_HDR = r"^(caract[ée]ristiques?\s+)?sociod[ée]mographiques?\s+(?!Togo\b)\S"
for _s in SPECS:
    if _s.header_end == TableSpec.header_end:
        _s.header_end = _HDR

_FOOTNOTE_FR = re.compile(r"^\d{1,2}\s+[A-ZÀ-Ý]\s")
_HIV_TABLES = ("15.3", "15.4", "15.5")
_DROP_TOTAL = {"15.3", "15.5"}   # repeat 15.4's national row
_NO_TOTAL = {"12.2", "12.3", "10.3", "12.1"}


def _rotated_page_lines(page) -> list[str]:
    """Lines of a /Rotate 90 page whose text runs bottom-to-top: rotate each
    word box into reading order, keep only words drawn in that direction."""
    h = page.mediabox.height
    d = page.get_text("dict")
    dirs = {(b["number"], li): l["dir"] for b in d["blocks"] for li, l in enumerate(b.get("lines", []))}
    ws = [(h - w[3], w[0], h - w[1], w[2], w[4]) for w in page.get_text("words")
          if dirs.get((w[5], w[6])) == (0.0, -1.0)]
    return [_FR_DECIMAL.sub(r"\1.\2", l) for l in _group_lines(ws, merge_thousands=True)]


def read_pages(local_path: str) -> list[list[str]]:
    import pymupdf
    pages = read_pdf_lines(local_path, lang="fr")
    with pymupdf.open(local_path) as doc:
        for i, p in enumerate(doc):
            if p.rotation == 90:
                pages[i] = _rotated_page_lines(p)
    out = []
    for lines in pages:
        toc = sum("...." in l for l in lines) >= 3
        new, tid = [], None
        for s in lines:
            if not toc and s.startswith("Tableau "):
                m = re.match(r"^Tableau ([A-]*[\d.]*\d)", s)
                tid = m.group(1) if m else None
            if re.match(r"^À\s+[Ss]uivre", s):
                continue
            # footnotes such as "1 Y compris les femmes ..." escape the engine's
            # footnote pattern (one-letter first word): mark them as a note
            if _FOOTNOTE_FR.match(s) and len(re.findall(r"(?<!\S)[\d.]+(?!\S)", s)) < 3:
                s = "Note : " + s
            if tid in _HIV_TABLES:
                if s.startswith("Ensemble 15-49 "):
                    s = "Ensemble " + s[len("Ensemble 15-49 "):]
                elif s.startswith(("50-59 ", "Ensemble 15-59 ")):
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
    """Table 8.2 is transposed (rows = visit counts, columns = Urbain, Rural, Ensemble)."""
    lines = _last_page(pages, r"^Tableau 8\.2 Nombre de visites")
    num = r"(\d+(?:\.\d+)?)"
    four = [m for s in lines if (m := re.search(rf"(?:^|\s)4\+ {num} {num} {num}$", s))]
    nw = [m for s in lines if (m := re.search(rf"(?:^|\s)Effectif de femmes {num} {num} {num}$", s))]
    if len(four) != 1 or len(nw) != 1:
        raise ValueError("Table 8.2: '4+' or 'Effectif de femmes' row not found once")
    out = []
    for i, lab in enumerate(("Urbain", "Rural", "Ensemble")):
        slug, bl, bv = ("total", "Total", "Total") if lab == "Ensemble" else ("residence", "Résidence", lab)
        out.append(_rec("anc_4plus_visits", _WOMEN_5Y, slug, bl, bv, float(four[0].group(i + 1)),
                        base=float(nw[0].group(i + 1)), table="8.2", code="T8.2:4+",
                        sex="female", age_group="15-49"))
    return out


def _mmr(pages) -> list[dict]:
    lines = _last_page(pages, r"^Tableau 13\.4 Mortalité maternelle")
    for s in lines:
        m = re.match(r"^Rapport de mortalité maternelle \(RMM\)\d? (\d+) \(IC: (\d+)-(\d+)\)$", s)
        if m:
            return [_rec("maternal_mortality_ratio", _MMR_POP, "total", "Total", "Total",
                         float(m.group(1)), unit="per_100000_live_births",
                         lo=float(m.group(2)), hi=float(m.group(3)), table="13.4",
                         code="T13.4:mmr", sex="female", age_group="15-49")]
    raise ValueError("Table 13.4: RMM line not found")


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
        recs.extend(got)
    return recs


def parse(local_path: str):
    pages = read_pages(local_path)
    recs = parse_specs(pages, SPECS) + _anc_by_residence(pages) + _mmr(pages)
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"togo_dhs_2013": parse}
SOURCE_FILE = ("Togo", "togo_dhs_2013_final_report.pdf")
CHECKS = {
    ("stunting", _ANTH): 27.5,
    ("wasting", _ANTH): 6.5,
    ("underweight", _ANTH): 16.0,
    ("contraceptive_prevalence_modern", _CMW): 17.3,
    ("contraceptive_prevalence_any", _CMW): 19.9,
    ("fp_demand_satisfied_modern", _CMW): 32.3,
    ("anc_skilled_provider", _WOMEN_5Y): 72.7,
    ("anc_4plus_visits", _WOMEN_5Y): 57.2,
    ("facility_delivery", _BIRTHS_5Y): 72.5,
    ("skilled_birth_attendance", _BIRTHS_5Y): 59.3,
    ("low_birth_weight", _LBW): 9.5,
    ("vaccination_dtp3", _C1223): 82.8,
    ("vaccination_mcv1", _C1223): 74.3,
    ("fully_vaccinated_basic", _C1223): 61.5,
    ("itn_household_ownership", "Households"): 65.4,
    ("itn_use_children", _ITNC): 42.8,
    ("hiv_prevalence", _HIV["female"]): 3.1,
    ("hiv_prevalence", _HIV["male"]): 1.7,
    ("hiv_prevalence", _HIV["total"]): 2.5,
    ("maternal_mortality_ratio", _MMR_POP): 401.0,
}
