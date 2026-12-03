"""Cameroon DHS 2011 final report (INS, with MINSANTE and ICF) -> tidy health rows.

Official name: "Enquête Démographique et de Santé et à Indicateurs Multiples
(EDS-MICS) 2011", DHS-6 combined with MICS, French-language report.
Fieldwork 24 January - 15 August 2011 -> period 2011, reference_period "2011".

Source: the Institut National de la Statistique's own copy on ins-cameroun.cm
(wp-content/uploads/2025/06/EDSMICS2011.pdf); see sources/cameroon_dhs_2011.yaml.

Breakdowns as printed. Milieu de résidence = Yaoundé/Douala, Autres villes,
Ensemble urbain, Rural (overlapping); Région = 12 values (10 regions with
Yaoundé and Douala shown apart from Centre / Littoral).

DHS-6 layout: different table numbers from DHS-7 (maternal health is Chapter 8,
child health 9, nutrition 10, malaria 11, child mortality 12, maternal
mortality 13, HIV prevalence 15). ANC, delivery and birth weight for births in
the 5 years preceding the survey; postnatal check of the mother for the most
recent birth in the 2 years.

Module-level workarounds (the shared engine is unchanged):
* Pages whose text is typeset rotated (landscape tables on /Rotate 0 pages) are
  re-read from the rotated words (as in cameroon_dhs_2018).
* "Ensemble 15-49" (with or without a footnote digit) is the Total; the men's
  "Ensemble 15-59" row is dropped. Table 7.8: "Ensemble des femmes en union"
  is the Total; the not-in-union / all-women rows that follow are dropped.
* A footnote number printed on its own line is joined to its text, so the
  engine sees it as a footnote.
* Table 8.2 (ANC visits) is transposed, by residence only, and shares its page
  with a sidebar of running text: the "4+" and "Effectif de femmes" rows are
  read with a regex. Table 10.3 (breastfeeding) is by age only: exclusive
  breastfeeding kept for 0-1, 2-3, 4-5 months and the "0-5" row as the Total.
* 15.3 / 15.5 repeat 15.4's national total; their Total rows are not emitted.
  15.3's men-only 50-54 / 55-59 / 50-59 rows are dropped (outside the 15-49 population).
* MMR (Table 13.3) is a one-line statement (no confidence interval printed).

NOT IN THIS ROUND: health insurance coverage (Tables 3.9.1/3.9.2 print the
insurance types and "Aucune" but no "any insurance" column; nothing is
derived); postnatal check of the newborn (not tabulated in DHS-6); ORS+zinc
(no combined column in Table 9.9); "all age-appropriate" vaccination (Table 9.4
prints only "all basic" and "all + yellow fever"); ANC 8+.
"""
from __future__ import annotations

import collections
import re

from .dhs_report import Col, TableSpec, _FR_DECIMAL, _group_lines, _table_pages, parse_table, read_pdf_lines, to_frame

SURVEY = "Cameroon DHS 2011"
PERIOD = "2011"
REFERENCE_PERIOD = "2011"

HEADINGS = {
    "age de la mère à la naissance": "mother_age",
    "age de la mère à la naissance de l'enfant": "mother_age",
    "age en mois": "age",
    "effectif d'enfants nés vivants": "children_ever_born",
    "lieu d'accouchement": "place_of_delivery",
    "type de diarrhée": "diarrhoea_type",
    "intervalle intergénésique en mois": "birth_interval",
    "interview de la mère": "mother_interview_status",
    "grossesse/allaitement": "maternity_status",
    "age (en mois)": "age",
    "ethnie": "ethnicity",
    "type d'union": "union_type",
    "grosseur à la naissance": "size_at_birth",
    "utilise un diu": "using_iud",
    "religion": "religion",
    "nombre de fois que l'enquêté a dormi ailleurs au cours des 12 derniers mois": "times_away",
    "temps passé ailleurs au cours des 12 derniers mois": "time_away",
    "emploi (durant les 12 derniers mois)": "employment",
    "actuellement enceinte": "maternity_status",
    "circoncision": "circumcision",
    "soins prénatals pour la dernière naissance au cours des 3 dernières années": "anc_last_birth",
}
WRAPPED = {"centre (sans", "littoral (sans", "secondaire 1er", "secondaire 2nd", "établissement de",
           "mère non interviewée mais vivant", "mère non interviewée et ne",
           "moyen ou plus gros que", "plus petit que",
           "mère non interviewée mais", "en surpoids/ obèse",
           "soins prénatals dans un établissement de santé autre",
           "pas de soins prénatals/pas de naissance dans les 3"}

_LB5 = "Live births in the 5 years preceding the survey"
_WOMEN_LB5 = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_WOMEN_LB2 = "Women age 15-49 with a live birth in the 2 years preceding the survey (most recent birth)"
_CMW = "Currently married women age 15-49"
_ANTH = "Children under age 5 (de facto, measured)"
_LBW = "Live births in the 5 years preceding the survey with a reported birth weight"
_EBF = "Youngest children age 0-5 months living with their mother"
_MORT10 = "Births in the 10-year period preceding the survey"
HIV_W = "Women age 15-49 tested for HIV"
HIV_M = "Men age 15-49 tested for HIV"
HIV_T = "Women and men age 15-49 tested for HIV"
MMR_POP = "Live births in the 7 years preceding the survey"


def _hiv(table, title, header_end, **extra):
    # Femme: % VIH positif, Effectif | Homme: idem | Ensemble: idem
    kw = dict(age_group="15-49", header_end=header_end, **extra)
    return [
        TableSpec(table, title, 6, [Col(0, "hiv_prevalence", 1)], population=HIV_W, sex="female", **kw),
        TableSpec(table, title, 6, [Col(2, "hiv_prevalence", 3)], population=HIV_M, sex="male", **kw),
        TableSpec(table, title, 6, [Col(4, "hiv_prevalence", 5)], population=HIV_T, **kw),
    ]


SPECS = [
    # N'importe quelle, Une moderne, F.stér, Pilule, DIU, Inj, Impl, Condom m, Condom f,
    # Mousse/gelée, MAMA, Une trad, Rythme, Retrait, Autre, N'utilise pas, Total, Effectif
    TableSpec("7.4", "Utilisation actuelle de la contraception par", 18,
              [Col(0, "contraceptive_prevalence_any", 17),
               Col(1, "contraceptive_prevalence_modern", 17)],
              population=_CMW, sex="female", age_group="15-49"),
    # Non satisfaits (espacer, limiter, total), satisfaits (x3), demande (x3),
    # % demande satisfaite, % satisfaite par méthodes modernes, Effectif
    TableSpec("7.8", "Besoins en matière de planification familiale", 12,
              [Col(10, "fp_demand_satisfied_modern", 11)],
              population=_CMW, sex="female", age_group="15-49",
              header_end=r"^sociodémographique espacer"),
    # Médecin, Infirmière/SF/AS, Accoucheuse trad., Agent communautaire/Autre, Personne,
    # Non déterminé, Total, % prestataire formé, Effectif
    TableSpec("8.1", "Soins prénatals", 9,
              [Col(7, "anc_skilled_provider", 8)],
              population=_WOMEN_LB5, sex="female", age_group="15-49"),
    # Public, Privé, Maison, Autre, Non déterminé, Total, % établissement, Effectif
    TableSpec("8.5", "Lieu de l", 8,
              [Col(6, "facility_delivery", 7)], population=_LB5,
              header_end=r"^sociodémographique public"),
    # Médecin, Infirmière/SF/AS, Accoucheuse trad., Parents/Autre, Personne, NSP, Total,
    # % formé, % césarienne, Effectif
    TableSpec("8.6", "Assistance lors de l", 10,
              [Col(7, "skilled_birth_attendance", 9)], population=_LB5,
              header_end=r"^sociodémographique Médecin"),
    # <4h, 4-23h, 1-2j, 3-6j, 7-41j, NSP, Pas de soins, Total, % 2 jours, Effectif
    TableSpec("8.7", "Soins postnatals", 10,
              [Col(8, "postnatal_check_mother_2days", 9)],
              population=_WOMEN_LB2, sex="female", age_group="15-49",
              header_end=r"^sociodémographiques 4 heures"),
    # % poids déclaré, < 2.5 kg, 2.5 kg+, Total, Effectif (poids déclaré) | Très petit,
    # Plus petit, Moyen+, NSP, Total, Effectif (toutes)
    TableSpec("9.1", "Taille et poids de l", 11,
              [Col(1, "low_birth_weight", 4)], population=_LBW),
    # BCG, DTCoq 1-3, Polio 0-3, Rougeole, Tous les vaccins, Aucun, Fièvre jaune,
    # Tous + fièvre jaune, Hépatite B 1-3, 3 doses hépatite?, % carnet, Effectif
    TableSpec("9.4", "Vaccinations selon certaines caractéristiques", 19,
              [Col(3, "vaccination_dtp3", 18), Col(8, "vaccination_mcv1", 18),
               Col(9, "fully_vaccinated_basic", 18)],
              population="Children age 12-23 months", age_group="12-23 months"),
    # % IRA, Effectif, % conseils/traitement, % antibiotiques, Effectif avec IRA
    TableSpec("9.6", "Prévalence et traitement des symptômes d", 5,
              [Col(2, "ari_care_sought", 4)],
              population="Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey",
              age_group="0-59 months", header_end=r"^sociodémographique d.IRA"),
    # % conseils, SRO, SMR, SRO ou SMR, liquides augmentés, TRO ou liquides, antibiotique,
    # antimotilité, zinc, IV, remède maison/autre, manquant, aucun, Effectif avec diarrhée
    TableSpec("9.9", "Traitement de la diarrhée", 14,
              [Col(1, "diarrhoea_ors", 13), Col(8, "diarrhoea_zinc", 13)],
              population="Children under age 5 with diarrhoea in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # T/A: <-3, <-2, moyen | P/T: <-3, <-2, >+2, moyen | P/A: <-3, <-2, >+2, moyen | Effectif
    TableSpec("10.1", "État nutritionnel des enfants", 12,
              [Col(1, "stunting", 11), Col(4, "wasting", 11), Col(5, "overweight", 11),
               Col(8, "underweight", 11)],
              population=_ANTH, age_group="0-59 months"),
    # Non allaités, Exclusivement, +eau, +non lactés, +autres laits, +aliments, Total,
    # % allaités, Effectif derniers-nés, % biberon, Effectif tous
    TableSpec("10.3", "Type d", 11,
              [Col(1, "exclusive_breastfeeding", 8)],
              population=_EBF, age_group="0-5 months", header_end=r"^Age en mois allait",
              default_breakdown=("age", "Age en mois")),
    # Anémie, légère, modérée, sévère, Effectif
    TableSpec("10.6", "Prévalence de l", 5,
              [Col(0, "anaemia_children", 4)],
              population="Children age 6-59 months tested for anaemia", age_group="6-59 months",
              header_end=r"^sociodémographique \("),
    TableSpec("10.10", "Prévalence de l", 5,
              [Col(0, "anaemia_women", 4)],
              population="Women age 15-49 tested for anaemia", sex="female", age_group="15-49",
              header_end=r"^sociodémographique Enceinte"),
    # Toute moustiquaire: >=1, >1, moyenne | MII: >=1, >1, moyenne | MIILDA: >=1, >1, moyenne | Effectif
    TableSpec("11.1", "Possession de moustiquaires par les ménages", 10,
              [Col(3, "itn_household_ownership", 9)], population="Households"),
    # % moustiquaire, % MII, % MIILDA, % MII ou PID, Effectif | ménages avec MII: % MII, Effectif
    TableSpec("11.4", "Utilisation des moustiquaires par les enfants", 7,
              [Col(1, "itn_use_children", 4)],
              population="Children under age 5 who stayed in the household the night before the survey",
              age_group="0-59 months"),
    # (années avant l'enquête + période in the label) NN, PNN, 1q0, 4q1, 5q0
    TableSpec("12.1", "Quotients de mortalité des enfants de moins de 5 ans", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 5-year period indicated", header_end=r"^précédé l.enquête Période",
              default_breakdown=("years_preceding_survey", "Nombre d'années ayant précédé l'enquête")),
    TableSpec("12.2", "Quotients de mortalité des enfants selon certaines caractéristiques socio", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population=_MORT10, header_end=r"^socioéconomique \(NN\)",
              paren_flag="based on 250-499 unweighted person-months of exposure"),
    TableSpec("12.3", "Quotients de mortalité des enfants selon certaines caractéristiques démo", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population=_MORT10, header_end=r"^démographique \(NN\)",
              paren_flag="based on 250-499 unweighted person-months of exposure"),
    *_hiv("15.3", "Prévalence du VIH selon l", r"^Groupe d.âges VIH", default_breakdown=("age", "Groupe d'âges")),
    *_hiv("15.4", "Prévalence du VIH selon certaines caractéristiques socio", r"^socioéconomique VIH"),
    *_hiv("15.5", "Prévalence du VIH selon certaines caractéristiques démo", r"^démographique VIH"),
]

_DROP_TOTAL = {"15.3", "15.5"}   # repeat 15.4's national total
_NO_TOTAL = {"12.1", "12.2", "12.3"}   # 12.1 by period; 12.2, 12.3 printed without an Ensemble row
_EST_FLAG = "Est: mortality considered underestimated by the report (footnote a)"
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
    if re.match(r"^(Ensemble 15-59|Ensemble des femmes qui ne|sont pas actuellement en union|"
                r"Ensemble des femmes \d|À suivre)", s):
        return None
    s = re.sub(r"^Ensemble des femmes en union ", "Ensemble ", s)
    m = re.fullmatch(r"Esta((?: \d+a)+)", s)   # Table 12.2: Est with footnote "a" on each figure
    if m:
        s = "Est" + m.group(1).replace("a", "")
    return re.sub(r"^Ensemble 15-49\d? ", "Ensemble ", s)


def _join(lines: list[str]) -> list[str]:
    """A footnote number alone on its line is joined to the text that follows."""
    out: list[str] = []
    for s in lines:
        if out and re.fullmatch(r"\d", out[-1]) and re.match(r"[A-ZÀ-Ý]", s):
            if re.search(r"\d\)?$", s):
                out[-1] = s        # superscript marker printed above a data row ("8" / "Ensemble ...")
            else:
                out[-1] += " " + s
        elif s == "être" and out and out[-1].endswith("Quintile de bien-économique"):
            out[-1] = out[-1][:-len("bien-économique")] + "bien-être économique"   # Table 9.4
        else:
            out.append(s)
    # a footnote whose text starts with a one-letter word ("1 Y compris ...") is
    # not seen as a footnote by the engine (it wants "1 Xx"): mark it as a note
    return ["Note : " + s if re.match(r"^\d{1,2} [A-ZÀ-Ý]", s) and not re.search(r"\d\)?$", s) else s
            for s in out]


def _edit_ebf(pages):
    """Table 10.3: keep the 0-5 month age rows; the "0-5" row is the Total."""
    pi, li = _table_pages(pages, TableSpec("10.3", "Type d", 1, []))[0]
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
        raise ValueError("Table 10.3: no age rows found")
    pages[pi] = out


def read_pages(local_path: str) -> list[list[str]]:
    pages = read_pdf_lines(local_path, lang="fr")
    for i, lines in _rotated_pages(local_path).items():
        pages[i] = lines
    pages = [_join([t for t in (_line(s) for s in p) if t is not None]) for p in pages]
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
    """Table 8.2 (transposed): columns Yaoundé/Douala, Autres villes, Ensemble urbain, Rural, Ensemble."""
    pi, li = _table_pages(pages, TableSpec("8.2", "Nombre de visites prénatales", 1, []))[0]
    lines = pages[pi][li:]
    if not any(re.search(r"Visites prénatales Douala villes urbain Rural Ensemble$", s) for s in lines):
        raise ValueError("Table 8.2: unexpected column header")
    num = r"(\d+(?:\.\d+)?)"
    four = [m for s in lines if (m := re.fullmatch(rf"4\+ {num} {num} {num} {num} {num}", s))]
    eff = [m for s in lines if (m := re.search(rf"Effectif de femmes {num} {num} {num} {num} {num}$", s))]
    if len(four) != 1 or len(eff) != 1:
        raise ValueError("Table 8.2: '4+' / 'Effectif de femmes' rows not found once")
    cols = [("Yaoundé/Douala", "residence"), ("Autres villes", "residence"),
            ("Ensemble urbain", "residence"), ("Rural", "residence"), ("Total", "total")]
    return [_rec("anc_4plus_visits", _WOMEN_LB5, float(four[0].group(k + 1)), "8.2", "T8.2:4plus", slug,
                 "Total" if slug == "total" else "Milieu de résidence", bval,
                 sex="female", age_group="15-49", base=float(eff[0].group(k + 1)))
            for k, (bval, slug) in enumerate(cols)]


def _mmr(pages):
    pi, li = _table_pages(pages, TableSpec("13.3", "Mortalité maternelle", 1, []))[0]
    for s in pages[pi][li:]:
        m = re.match(r"^Rapport de mortalité maternelle \(RMM\)\d?\s+(\d+)$", s)
        if m:
            return [_rec("maternal_mortality_ratio", MMR_POP, float(m.group(1)), "13.3", "T13.3:mmr",
                         sex="female", age_group="15-49", unit="per_100000_live_births")]
    raise ValueError("Table 13.3: MMR line not found")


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
        if spec.table == "12.2":
            for r in got:
                if r["breakdown"] == "region" and r["breakdown_value"] == "Est":
                    r["flag"] = _EST_FLAG
        if spec.table == "15.3":   # men's 50-54 / 55-59 rows: outside the 15-49 population
            got = [r for r in got if r["breakdown_value"] not in ("50-54", "55-59", "50-59")]
        if spec.table in _DROP_TOTAL:
            got = [r for r in got if r["breakdown"] != "total"]
        recs.extend(got)
    return recs


def parse(local_path: str):
    pages = read_pages(local_path)
    recs = parse_specs(pages, SPECS) + _anc4(pages) + _mmr(pages)
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"cameroon_dhs_2011": parse}
SOURCE_FILE = ("Cameroon", "cameroon_dhs_2011_final_report.pdf")
CHECKS = {
    ("stunting", _ANTH): 32.5,
    ("wasting", _ANTH): 5.6,
    ("underweight", _ANTH): 14.6,
    ("exclusive_breastfeeding", _EBF): 20.4,
    ("contraceptive_prevalence_any", _CMW): 23.4,
    ("contraceptive_prevalence_modern", _CMW): 14.4,
    ("fp_demand_satisfied_modern", _CMW): 30.7,
    ("anc_skilled_provider", _WOMEN_LB5): 84.7,
    ("anc_4plus_visits", _WOMEN_LB5): 62.2,
    ("facility_delivery", _LB5): 61.2,
    ("skilled_birth_attendance", _LB5): 63.6,
    ("postnatal_check_mother_2days", _WOMEN_LB2): 37.0,
    ("low_birth_weight", _LBW): 7.6,
    ("vaccination_dtp3", "Children age 12-23 months"): 68.4,
    ("vaccination_mcv1", "Children age 12-23 months"): 70.6,
    ("fully_vaccinated_basic", "Children age 12-23 months"): 53.2,
    ("anaemia_children", "Children age 6-59 months tested for anaemia"): 60.3,
    ("anaemia_women", "Women age 15-49 tested for anaemia"): 39.5,
    ("itn_household_ownership", "Households"): 36.4,
    ("hiv_prevalence", HIV_W): 5.6,
    ("hiv_prevalence", HIV_M): 2.9,
    ("hiv_prevalence", HIV_T): 4.3,
    ("maternal_mortality_ratio", MMR_POP): 782.0,
}
