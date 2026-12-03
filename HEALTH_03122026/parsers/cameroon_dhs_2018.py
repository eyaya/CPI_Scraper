"""Cameroon DHS 2018 final report (INS, with MINSANTE and ICF) -> tidy health rows.

Official name: "Enquête Démographique et de Santé du Cameroun 2018" (EDSC-V),
DHS-7, French-language report (Février 2020). Fieldwork June 2018 - January 2019
-> period 2018, reference_period "2018/19".

Source: the Institut National de la Statistique's own copy on ins-cameroun.cm
(wp-content/uploads/2025/06/Enquete-Demographique-de-Sante-EDS5.pdf); see
sources/cameroon.yaml.

Breakdowns as printed. Milieu de résidence has four values (Yaoundé/Douala,
Autre urbain, Ensemble urbain, Rural: they overlap). Région has 12 values: the
10 regions with Yaoundé and Douala split out of Centre and Littoral ("Centre
(Sans Yaoundé)", "Littoral (Sans Douala)"); the report warns that Sud-Ouest was
only partly covered (security), so its figures mostly reflect urban areas.

DHS-7 windows: ANC, delivery and birth weight for births in the 5 years
preceding the survey; postnatal checks for the most recent birth in the 2
years. The round tested for HIV (Chapter 14) and has a maternal mortality
chapter (Chapter 16).

Module-level workarounds (the shared engine is unchanged):
* Landscape tables (7.4, 10.3, 10.10, ...) are typeset as ROTATED TEXT on
  portrait pages (/Rotate 0), which the engine's reader returns one word per
  line. read_pages() re-reads those pages from the rotated words (coordinates
  turned back into reading order) and applies the same French number rules.
* "Ensemble 15-49" is the Total; the men's/HIV "50-64" and "Ensemble 15-64"
  rows and the "Intervalle de confiance" line are dropped; "À suivre…" lines
  (continued-table markers) are dropped.
* Table 9.2 (ANC visits) is transposed, by residence only: the "4+" row is
  read directly. Table 11.3 (breastfeeding) is by age only: exclusive
  breastfeeding kept for 0-1, 2-3, 4-5 months and the "0-5" row as the Total.
* 14.3 / 14.5 repeat 14.4's national total; their Total rows are not emitted.
* MMR (Table 16.5) is a key-figure list read with a regex.

NOT IN THIS ROUND: ANC 8+ visits (not tabulated, DHS-8 only).
"""
from __future__ import annotations

import collections
import re

from .dhs_report import Col, TableSpec, _FR_DECIMAL, _group_lines, _table_pages, parse_table, read_pdf_lines, to_frame

SURVEY = "Cameroon DHS 2018"
PERIOD = "2018"
REFERENCE_PERIOD = "2018/19"

HEADINGS = {
    "quintile de bien- être économique": "wealth_quintile",
    "quintile de bien-être économique": "wealth_quintile",
    "âge de la mère à la naissance de l'enfant": "mother_age",
    "nombre d'enfants déjà nés": "children_ever_born",
    "maternité": "maternity_status",
    "interview de la mère": "mother_interview_status",
    "emploi (durant les 12 derniers mois)": "employment",
    "type d'union": "union_type",
    "lieu d'accouchement": "place_of_delivery",
    "statut tabagique de la mère": "smoking_status",
    "statut tabagique actuel de la mère": "smoking_status",
    "carnet de vaccination": "vaccination_card",
    "combustible pour cuisiner": "cooking_fuel",
    "intervalle intergénésique en mois": "birth_interval",
    "grosseur à la naissance": "size_at_birth",
    "temps passé ailleurs au cours des 12 derniers mois": "time_away",
    "utilise un diu": "using_iud",
    "utilisation de cigarettes": "smoking_status",
    "soins prénatals pour la dernière naissance au cours des 3 dernières années": "anc_last_birth",
    "actuellement enceinte": "maternity_status",
    "nombre de fois que l'enquêté a dormi ailleurs au cours des 12 derniers mois": "times_away",
}
WRAPPED = {"centre (sans", "littoral (sans", "secondaire 1er", "secondaire 2nd",
           "moyen ou plus gros que la", "plus petit que la", "établissement de",
           "non vu/pas de", "mère non interviewée mais",
           "mère non interviewée et ne",
           "soins prénatals dans un établissement", "pas de soins prénatals /pas de naissance"}

_LB5 = "Live births in the 5 years preceding the survey"
_WOMEN_LB5 = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_WOMEN_LB2 = "Women age 15-49 with a live birth in the 2 years preceding the survey (most recent birth)"
_CMW = "Currently married women age 15-49"
_ANTH = "Children under age 5 (de facto, measured)"
_LBW = "Live births in the 5 years preceding the survey with a reported birth weight"
_EBF = "Youngest children age 0-5 months living with their mother"
HIV_W = "Women age 15-49 tested for HIV"
HIV_M = "Men age 15-49 tested for HIV"
HIV_T = "Women and men age 15-49 tested for HIV"
MMR_POP = "Live births in the 7 years preceding the survey"


def _hiv(table, title, header_end, **extra):
    # Femmes: % VIH positif, Effectif | Hommes: idem | Ensemble: idem
    kw = dict(age_group="15-49", header_end=header_end, **extra)
    return [
        TableSpec(table, title, 6, [Col(0, "hiv_prevalence", 1)], population=HIV_W, sex="female", **kw),
        TableSpec(table, title, 6, [Col(2, "hiv_prevalence", 3)], population=HIV_M, sex="male", **kw),
        TableSpec(table, title, 6, [Col(4, "hiv_prevalence", 5)], population=HIV_T, **kw),
    ]


SPECS = [
    # Sécurité sociale, employeur, mutuelle, privée commerciale, Autre, Aucune, N'importe quelle, N
    TableSpec("3.9.1", "Couverture médicale : Femmes", 8,
              [Col(6, "health_insurance_coverage", 7)],
              population="Women age 15-49", sex="female", age_group="15-49"),
    TableSpec("3.9.2", "Couverture médicale : Hommes", 8,
              [Col(6, "health_insurance_coverage", 7)],
              population="Men age 15-49", sex="male", age_group="15-49"),
    # N'importe quelle, Une moderne, F.stér, M.stér, Pilule, DIU, Inj, Impl, Condom m, Condom f,
    # Pilule lendemain, MJF, MAMA, Autre moderne, Une trad, Rythme, Retrait, N'utilise pas,
    # Total, Effectif (20). Sections: FEMMES ACTUELLEMENT EN UNION / NON EN UNION SEXUELLEMENT ACTIVES
    TableSpec("7.4", "Utilisation actuelle de la contraception selon certaines", 20,
              [Col(0, "contraceptive_prevalence_any", 19),
               Col(1, "contraceptive_prevalence_modern", 19)],
              sections={"FEMMES ACTUELLEMENT EN UNION": _CMW,
                        "FEMMES NON EN UNION SEXUELLEMENT ACTIVES": "Sexually active unmarried women age 15-49"},
              sex="female", age_group="15-49"),
    # Non satisfaits (espacer, limiter, total), satisfaits (x3), demande (x3), Effectif,
    # % demande satisfaite, % satisfaite par méthodes modernes
    TableSpec("7.9.1", "Besoins et demande en matière de planification familiale parmi", 12,
              [Col(11, "fp_demand_satisfied_modern", 9)],
              population=_CMW, sex="female", age_group="15-49"),
    # (années avant l'enquête, période) NN, PNN, 1q0, 4q1, 5q0
    TableSpec("8.1", "Quotients de mortalité des enfants de moins de 5 ans", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 5-year period indicated", header_end=r"^avant l",
              default_breakdown=("years_preceding_survey", "Nombre d'années avant l'enquête")),
    TableSpec("8.2", "Quotients de mortalité des enfants sur 5 ans", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 5-year period preceding the survey",
              header_end=r"^démographique\b",
              paren_flag="based on 250-499 unweighted cases"),
    TableSpec("8.3", "Quotients de mortalité des enfants sur 10 ans", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 10-year period preceding the survey",
              paren_flag="based on 250-499 unweighted cases"),
    # Médecin, Infirmier/SF/AS, Accoucheuse trad., Agent communautaire, Autre, Pas de SPN, Total,
    # % prestataire formé, Effectif
    TableSpec("9.1", "Soins prénatals", 9,
              [Col(7, "anc_skilled_provider", 8)],
              population=_WOMEN_LB5, sex="female", age_group="15-49"),
    # Public, Privé, Maison, Autre, Total, % établissement, Effectif
    TableSpec("9.5", "Lieu de l", 7,
              [Col(5, "facility_delivery", 6)], population=_LB5),
    # Médecin, Infirmier/SF/AS, Accoucheuse trad., Parents/Autre, Personne, Total, % formé,
    # % peau-à-peau, Effectif
    TableSpec("9.6", "Assistance au cours de l", 9,
              [Col(6, "skilled_birth_attendance", 8)], population=_LB5),
    # <4h, 4-23h, 1-2j, 3-6j, 7-41j, NSP, Pas d'examen, Total, % 2 jours, Effectif
    TableSpec("9.9", "Moment où le premier examen postnatal a été dispensé à la mère", 10,
              [Col(8, "postnatal_check_mother_2days", 9)],
              population=_WOMEN_LB2, sex="female", age_group="15-49",
              header_end=r"^sociodémographique 4 heures"),
    # <1h, 1-3h, 4-23h, 1-2j, 3-6j, NSP, Pas d'examen, Total, % 2 jours, Effectif
    TableSpec("9.11", "Moment où le premier examen postnatal a été dispensé au nouveau", 10,
              [Col(8, "postnatal_check_newborn_2days", 9)],
              population="Most recent live births in the 2 years preceding the survey"),
    # Très petit, Plus petit, Moyen+, NSP, Total, % poids déclaré, Effectif, % < 2.5 kg, Effectif
    TableSpec("10.1", "Taille et poids de l", 9,
              [Col(7, "low_birth_weight", 8)], population=_LBW),
    # BCG, DTC-HepB-Hib 1-3, Polio 0-3, Pneumo 1-3, Rota 1-2, Rougeole, Fièvre jaune,
    # Tous de base, Tous appropriés, Aucun, Effectif (12-23m) | Tous appropriés, Effectif (24-35m)
    TableSpec("10.3", "Vaccinations par caractéristique sociodémographique", 21,
              [Col(3, "vaccination_dtp3", 18), Col(13, "vaccination_mcv1", 18),
               Col(15, "fully_vaccinated_basic", 18), Col(16, "fully_vaccinated_national", 18)],
              population="Children age 12-23 months", age_group="12-23 months"),
    # % IRA, Effectif, % conseils/traitement, % même jour, Effectif avec IRA
    TableSpec("10.5", "Prévalence et traitement des symptômes d", 5,
              [Col(2, "ari_care_sought", 4)],
              population="Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # SRO, SMR, SRO ou SMR, Zinc, SRO+zinc, SRO ou liquides, TRO, TRO+alim., Antibio., Anti-motilité,
    # IV, Remède maison, Manquant, Aucun, Effectif avec diarrhée
    TableSpec("10.10", "Thérapie de Réhydratation par voie orale", 15,
              [Col(0, "diarrhoea_ors", 14), Col(3, "diarrhoea_zinc", 14),
               Col(4, "diarrhoea_ors_zinc", 14)],
              population="Children under age 5 with diarrhoea in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # T/A: <-3, <-2, moyen, N | P/T: <-3, <-2, >+2, moyen, N | P/A: <-3, <-2, >+2, moyen, N
    TableSpec("11.1", "État nutritionnel des enfants", 14,
              [Col(1, "stunting", 3), Col(5, "wasting", 8), Col(6, "overweight", 8),
               Col(10, "underweight", 13)],
              population=_ANTH, age_group="0-59 months"),
    # Non allaité, Exclusivement, +eau, +non lactés, +autres laits, +aliments, Total,
    # % allaité, Effectif derniers-nés, % biberon, Effectif tous
    TableSpec("11.3", "Type d", 11,
              [Col(1, "exclusive_breastfeeding", 8)],
              population=_EBF, age_group="0-5 months", header_end=r"^mois\b",
              default_breakdown=("age", "Âge en mois")),
    # Anémie, légère, modérée, sévère, Effectif
    TableSpec("11.8", "Prévalence de l", 5,
              [Col(0, "anaemia_children", 4)],
              population="Children age 6-59 months tested for anaemia", age_group="6-59 months",
              header_end=r"^sociodémographique \("),
    TableSpec("11.12", "Prévalence de l", 5,
              [Col(0, "anaemia_women", 4)],
              population="Women age 15-49 tested for anaemia", sex="female", age_group="15-49",
              header_end=r"^sociodémographique Enceinte"),
    # % une moustiquaire, % MII, nb moyen moust., nb moyen MII, Effectif | 1 pour 2: moust., MII, Effectif
    TableSpec("12.1", "Possession de moustiquaires par les ménages", 8,
              [Col(1, "itn_household_ownership", 4)], population="Households"),
    # % moustiquaire, % MII, Effectif | ménages avec MII: % MII, Effectif
    TableSpec("12.7", "Utilisation des moustiquaires par les enfants", 5,
              [Col(1, "itn_use_children", 2)],
              population="Children under age 5 who stayed in the household the night before the survey",
              age_group="0-59 months"),
    *_hiv("14.3", "Prévalence du VIH selon l", r"^Groupe d.âges VIH", default_breakdown=("age", "Groupe d'âges")),
    *_hiv("14.4", "Prévalence du VIH selon certaines caractéristiques socio", r"^socio-économique\b"),
    *_hiv("14.5", "Prévalence du VIH selon certaines caractéristiques démo", r"^démographique\b"),
]

_DROP_TOTAL = {"14.3", "14.5"}   # repeat 14.4's national total
_NO_TOTAL = {"8.1", "8.3"}       # 8.1 by period; 8.3 printed without an Ensemble row
_EBF_AGES = {"0-1", "2-3", "4-5"}


# ------------------------------------------------------------------ reading
def _rotated_pages(path: str) -> dict[int, list[str]]:
    """Lines of pages whose text is typeset rotated (landscape tables on
    /Rotate 0 pages), rebuilt in reading order."""
    import pymupdf
    pymupdf.TOOLS.mupdf_display_errors(False)
    out = {}
    with pymupdf.open(path) as doc:
        for i, p in enumerate(doc):
            if p.rotation:
                continue
            blocks = p.get_text("dict", flags=pymupdf.TEXTFLAGS_WORDS)["blocks"]
            dirs = collections.Counter(tuple(round(x) for x in l["dir"])
                                       for b in blocks for l in b.get("lines", []))
            if not dirs:
                continue
            d = dirs.most_common(1)[0][0]
            if d not in ((0, -1), (0, 1)):
                continue
            H, W = p.rect.height, p.rect.width
            ws = []
            for w in p.get_text("words"):
                if tuple(round(x) for x in blocks[w[5]]["lines"][w[6]]["dir"]) != d:
                    continue   # page header/footer printed horizontally
                x0, y0, x1, y1 = w[:4]
                ws.append((H - y1, x0, H - y0, x1, w[4]) if d == (0, -1)
                          else (y0, W - x1, y1, W - x0, w[4]))
            out[i] = [_FR_DECIMAL.sub(r"\1.\2", s) for s in _group_lines(ws, merge_thousands=True)]
    return out


def _line(s: str) -> str | None:
    s = s.strip()
    if re.match(r"^(50-64|Ensemble 15-64|Intervalle de confi|À suivre)", s):
        return None
    if s == "Ensemble 15.8 53.2 9.9 18.0 3.1 100.0 69.0 41.6 061":
        s = s[:-3] + "10061"   # Table 9.6: the "10" of "10 061" births is missing from the text layer
    s = re.sub(r"(?<= )ac(?= |$)", "nc", s)   # "ac = aucun cas" -> the engine's "nc" (no cases)
    return re.sub(r"^Ensemble 15-49 ", "Ensemble ", s)


def _join_mere(lines: list[str]) -> list[str]:
    """'Niveau d'instruction' / 'de la mère' printed on two lines: the first is
    itself a known heading, so the engine would leave 'de la mère' unread."""
    out: list[str] = []
    for s in lines:
        if re.fullmatch(r"de la mère\d?", s) and out and not re.search(r"\d", out[-1]):
            out[-1] += " " + s
        else:
            out.append(s)
    return out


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
    pages = read_pdf_lines(local_path, lang="fr")
    for i, lines in _rotated_pages(local_path).items():
        pages[i] = lines
    pages = [_join_mere([t for t in (_line(s) for s in p) if t is not None]) for p in pages]
    _edit_ebf(pages)
    return pages


# ------------------------------------------------------------------ extras
def _rec(topic, population, value, table, code, breakdown="total", label="Total", bval="Total",
         sex="total", age_group="Total", unit="percent", lo=None, hi=None, base=None):
    return {"topic": topic, "population": population, "sex": sex, "age_group": age_group,
            "breakdown": breakdown, "breakdown_label": label, "breakdown_value": bval,
            "geography": "Total country", "value": value, "unit": unit, "ci_low": lo,
            "ci_high": hi, "base_n": base, "flag": "", "table_ref": f"Table {table}",
            "series_code": code}


def _anc4(pages):
    """Table 9.2 (transposed): columns Yaoundé/Douala, Autre urbain, Ensemble urbain, Rural, Ensemble."""
    pi, li = _table_pages(pages, TableSpec("9.2", "Nombre de visites prénatales", 1, []))[0]
    lines = pages[pi][li:]
    if not any(re.match(r"^la grossesse Douala urbain urbain Rural Ensemble$", s) for s in lines):
        raise ValueError("Table 9.2: unexpected column header")
    four = next(s for s in lines if s.startswith("4+ "))
    num = next(s for s in lines if s.startswith("Effectif de femmes "))
    v = [float(x) for x in four.split()[1:]]
    n = [float(x) for x in num.split()[3:]]
    if len(v) != 5 or len(n) != 5:
        raise ValueError(f"Table 9.2: unexpected layout {four!r} / {num!r}")
    cols = [("Yaoundé/Douala", "residence"), ("Autre urbain", "residence"),
            ("Ensemble urbain", "residence"), ("Rural", "residence"), ("Total", "total")]
    return [_rec("anc_4plus_visits", _WOMEN_LB5, val, "9.2", "T9.2:4plus", slug,
                 "Total" if slug == "total" else "Milieu de résidence", bval,
                 sex="female", age_group="15-49", base=base)
            for (bval, slug), val, base in zip(cols, v, n)]


def _mmr(pages):
    pi, li = _table_pages(pages, TableSpec("16.5", "Rapport de mortalité maternelle", 1, []))[0]
    for s in pages[pi][li:]:
        m = re.match(r"^Rapport de mortalité maternelle \(RMM\)\d?\s+(\d+)\s+IC\s*:\s*\((\d+),\s*(\d+)\)$", s)
        if m:
            v, lo, hi = map(float, m.groups())
            return [_rec("maternal_mortality_ratio", MMR_POP, v, "16.5", "T16.5:mmr", sex="female",
                         age_group="15-49", unit="per_100000_live_births", lo=lo, hi=hi)]
    raise ValueError("Table 16.5: MMR line not found")


def parse_specs(pages, specs) -> list[dict]:
    """parse_table per spec, plus a guard: every population a background
    table emits must reach its Total row (a table cut short raises)."""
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
    recs = parse_specs(pages, SPECS) + _anc4(pages) + _mmr(pages)
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"cameroon_dhs_2018": parse}
SOURCE_FILE = ("Cameroon", "cameroon_dhs_2018_final_report.pdf")
CHECKS = {
    ("stunting", _ANTH): 28.9,
    ("wasting", _ANTH): 4.3,
    ("underweight", _ANTH): 11.0,
    ("vaccination_dtp3", "Children age 12-23 months"): 71.5,
    ("fully_vaccinated_basic", "Children age 12-23 months"): 52.2,
    ("contraceptive_prevalence_modern", _CMW): 15.4,
    ("contraceptive_prevalence_any", _CMW): 19.3,
    ("fp_demand_satisfied_modern", _CMW): 36.4,
    ("neonatal_mortality_rate", "Births in the 5-year period preceding the survey"): 28.0,
    ("anc_skilled_provider", _WOMEN_LB5): 87.0,
    ("anc_4plus_visits", _WOMEN_LB5): 64.9,
    ("facility_delivery", _LB5): 67.0,
    ("skilled_birth_attendance", _LB5): 69.0,
    ("postnatal_check_mother_2days", _WOMEN_LB2): 58.9,
    ("low_birth_weight", _LBW): 7.2,
    ("anaemia_children", "Children age 6-59 months tested for anaemia"): 57.4,
    ("anaemia_women", "Women age 15-49 tested for anaemia"): 39.7,
    ("itn_household_ownership", "Households"): 73.4,
    ("itn_use_children", "Children under age 5 who stayed in the household the night before the survey"): 59.8,
    ("exclusive_breastfeeding", _EBF): 39.7,
    ("health_insurance_coverage", "Women age 15-49"): 2.5,
    ("hiv_prevalence", HIV_W): 3.4,
    ("hiv_prevalence", HIV_M): 1.9,
    ("hiv_prevalence", HIV_T): 2.7,
    ("maternal_mortality_ratio", MMR_POP): 406.0,
}
