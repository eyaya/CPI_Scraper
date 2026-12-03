"""Chad DHS 2014 final report (INSEED, with MSP and ICF) -> tidy health rows.

Official name: "Enquête Démographique et de Santé et à Indicateurs Multiples
au Tchad (EDS-MICS) 2014-2015", DHS-6 combined with MICS, French-language
report (Mai 2016). Fieldwork 23 October 2014 - 9 April 2015 -> period 2014,
reference_period "2014/15".

Source: INSEED's own file on its former Joomla site (www.inseed.td, jdownloads
item 49 "Enquête démographique et de santé et à indicateurs multiples au Tchad
EDS-MICS") via its Wayback `id_` capture; see sources/chad.yaml.

Breakdowns as printed. Résidence = N'Djaména, Autres villes, Ensemble urbain,
Rural (overlapping); Région = 21 values (the 23 regions of the time, with
Borkou + Tibesti and Ennedi Est + Ennedi Ouest each reported together;
N'Djaména is one of them).

Module-level workarounds (the shared engine is unchanged):
* Pages whose text is typeset rotated (landscape tables on /Rotate 0 pages) are
  re-read from the rotated words (as in cameroon_dhs_2018).
* "Ensemble 15-49" (with or without a footnote digit) is the Total; the men's
  "Ensemble 15-59" row is dropped.
* "Ennedi Est Ennedi Ouest" (Table 7.4.1) is written "Ennedi Est, Ennedi Ouest"
  as in every other table, so the region has one spelling.
* Figures printed "(<0.1)" / "<0.1" are not numbers and are not emitted
  (read as suppressed); nothing is derived from them.
* A footnote number printed on its own line is joined to its text, so the
  engine sees it as a footnote.
* Table 8.2 (ANC visits) is transposed, by residence only (N'Djaména, Autres
  villes, Rural, Ensemble): the "4+" and "Effectif de femmes" rows are read
  directly. Table 10.3 (breastfeeding) is by age only: exclusive breastfeeding
  kept for 0-1, 2-3, 4-5 months and the "0-5" row as the Total.
* 15.3 / 15.5 repeat 15.4's national total; their Total rows are not emitted.
  15.3's men-only 50-54 / 55-59 / 50-59 rows are dropped (outside the 15-49 population).
* MMR (Table 13.3) is printed without a CI; the 95% interval (728-993) is the
  one the report states in the text just below the table.

NOT IN THIS ROUND: anaemia (the survey did not test haemoglobin); health
insurance coverage (Tables 3.8.1/3.8.2 print types and "Aucune" but no "any
insurance" column; nothing is derived); ORS+zinc (no combined column); "all
age-appropriate" vaccination (only "all basic" and "all basic + yellow fever");
ANC 8+.
"""
from __future__ import annotations

import collections
import re

from .dhs_report import Col, TableSpec, _FR_DECIMAL, _group_lines, _table_pages, parse_table, read_pdf_lines, to_frame

SURVEY = "Chad DHS 2014"
PERIOD = "2014"
REFERENCE_PERIOD = "2014/15"

HEADINGS = {
    "âge de la mère à la naissance de l'enfant": "mother_age",
    "age de la mère à la naissance": "mother_age",
    "lieu d'accouchement": "place_of_delivery",
    "combustible pour cuisiner": "cooking_fuel",
    "type de diarrhée": "diarrhoea_type",
    "intervalle intergénésique en mois": "birth_interval",
    "religion": "religion",
    "type d'union": "union_type",
    "âge (en années)": "age",
    "grosseur à la naissance": "size_at_birth",
    "quintiles de bien- être économique": "wealth_quintile",
    "quintile de bien- être économique": "wealth_quintile",
    "emploi (durant les 12 derniers mois)": "employment",
    "nombre de fois que l'enquêté a dormi ailleurs au cours des 12 derniers mois": "times_away",
    "temps passé ailleurs au cours des 12 derniers mois": "time_away",
    "actuellement enceinte": "maternity_status",
    "soins prénatals pour la dernière naissance au cours des 3 dernières années": "anc_last_birth",
    "circoncision": "circumcision",
    "interview de la mère": "mother_interview_status",
}
WRAPPED = {"ennedi est ennedi", "ennedi est, ennedi", "établissement de", "pas de présence de",
           "mère non interviewée mais", "mère non interviewée et ne", "en surpoids/ obèse",
           "moyen ou plus gros que", "plus petit que", "en surpoids/obèse",
           "soins prénatals dans un établissement", "pas de soins prénatals/pas de naissance dans les 3",
           "pas de soins prénatals /pas de naissance"}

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
    # Femme: % VIH-positif, Effectif | Homme: idem | Ensemble: idem
    kw = dict(age_group="15-49", header_end=header_end, **extra)
    return [
        TableSpec(table, title, 6, [Col(0, "hiv_prevalence", 1)], population=HIV_W, sex="female", **kw),
        TableSpec(table, title, 6, [Col(2, "hiv_prevalence", 3)], population=HIV_M, sex="male", **kw),
        TableSpec(table, title, 6, [Col(4, "hiv_prevalence", 5)], population=HIV_T, **kw),
    ]


SPECS = [
    # N'importe quelle, Une moderne, F.stér, Pilule, Inj, Impl, Condom m, MAMA, Autre moderne,
    # Une trad, Rythme, Autre trad, N'utilise pas, Total, Effectif
    TableSpec("7.4.1", "Utilisation actuelle de la contraception par", 15,
              [Col(0, "contraceptive_prevalence_any", 14),
               Col(1, "contraceptive_prevalence_modern", 14)],
              population=_CMW, sex="female", age_group="15-49"),
    # Non satisfaits (espacer, limiter, total), satisfaits (x3), demande (x3),
    # % demande satisfaite, % satisfaite par méthodes modernes, Effectif
    TableSpec("7.8.1", "Besoins en matière de planification familiale des femmes", 12,
              [Col(10, "fp_demand_satisfied_modern", 11)],
              population=_CMW, sex="female", age_group="15-49",
              header_end=r"^sociodémographique espacer"),
    # Médecin, Infirmière/SF, Matrone/agent, Accoucheuse trad., Manquant, Pas de SPN, Total,
    # % prestataire formé, Effectif
    TableSpec("8.1", "Soins prénatals", 9,
              [Col(7, "anc_skilled_provider", 8)],
              population=_WOMEN_LB5, sex="female", age_group="15-49"),
    # Public, Privé, Maison, Autre, Manquant, Total, % établissement, Effectif
    TableSpec("8.5", "Lieu de l", 8,
              [Col(6, "facility_delivery", 7)], population=_LB5,
              header_end=r"^sociodémographique public"),
    # Médecin, Infirmière/SF, Matrone/agent, AT formée, AT non formée, Agent communautaire/Autre,
    # Personne, NSP/Manquant, Total, % formé, % césarienne, Effectif
    TableSpec("8.6", "Assistance durant l", 12,
              [Col(9, "skilled_birth_attendance", 11)], population=_LB5,
              header_end=r"^sociodémographique Médecin"),
    # <4h, 4-23h, 1-2j, 3-6j, 7-41j, NSP/Manquant, Pas de soins, Total, % 2 jours, Effectif
    TableSpec("8.7", "Moment où les premiers soins postnatals ont été dispensés à la mère", 10,
              [Col(8, "postnatal_check_mother_2days", 9)],
              population=_WOMEN_LB2, sex="female", age_group="15-49",
              header_end=r"^sociodémographiques 4 heures"),
    # <1h, 1-3h, 4-23h, 1-2j, 3-6j, NSP, Pas de soins, Total, % 2 jours, Effectif
    TableSpec("8.9", "Moment où les premiers soins postnatals ont été dispensés au nouveau", 10,
              [Col(8, "postnatal_check_newborn_2days", 9)],
              population="Most recent live births in the 2 years preceding the survey",
              header_end=r"^sociodémographique heure"),
    # Très petit, Plus petit, Moyen+, NSP, Total, % poids déclaré, Effectif, % < 2.5 kg, Effectif
    TableSpec("9.1", "Poids et taille de l", 9,
              [Col(7, "low_birth_weight", 8)], population=_LBW),
    # BCG, DTCoq-HepB-Hib 1-3, Polio 0-3, Rougeole, Tous de base, Aucun, Fièvre jaune,
    # Tous de base + fièvre jaune, % carnet, Effectif
    TableSpec("9.3", "Vaccinations selon certaines caractéristiques", 15,
              [Col(3, "vaccination_dtp3", 14), Col(8, "vaccination_mcv1", 14),
               Col(9, "fully_vaccinated_basic", 14)],
              population="Children age 12-23 months", age_group="12-23 months"),
    # % IRA, Effectif, % conseils/traitement, % antibiotiques, Effectif avec IRA
    TableSpec("9.5", "Prévalence et traitement des symptômes d", 5,
              [Col(2, "ari_care_sought", 4)],
              population="Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey",
              age_group="0-59 months", header_end=r"^sociodémographique d.IRA"),
    # % conseils, SRO, SMR, SRO ou SMR, liquides augmentés, TRO ou liquides, antibiotique,
    # antimotilité, zinc, remède maison/autre, manquant, aucun, Effectif avec diarrhée
    TableSpec("9.8", "Traitement de la diarrhée", 13,
              [Col(1, "diarrhoea_ors", 12), Col(8, "diarrhoea_zinc", 12)],
              population="Children under age 5 with diarrhoea in the 2 weeks preceding the survey",
              age_group="0-59 months", header_end=r"^sociodémographique santé"),
    # T/A: <-3, <-2, moyen | P/T: <-3, <-2, >+2, moyen | P/A: <-3, <-2, >+2, moyen | Effectif
    TableSpec("10.1", "État nutritionnel des enfants", 12,
              [Col(1, "stunting", 11), Col(4, "wasting", 11), Col(5, "overweight", 11),
               Col(8, "underweight", 11)],
              population=_ANTH, age_group="0-59 months"),
    # Non allaités, Exclusivement, +eau, +non lactés, +autres laits, +aliments, Total,
    # % allaités, Effectif derniers-nés, % biberon, Effectif tous
    TableSpec("10.3", "Type d", 11,
              [Col(1, "exclusive_breastfeeding", 8)],
              population=_EBF, age_group="0-5 months", header_end=r"^Âge en mois Non",
              default_breakdown=("age", "Âge en mois")),
    # % au moins une: toute, MII, MIILDA | nombre moyen: toute, MII, MIILDA | Effectif |
    # % 1 pour 2: toute, MII, MIILDA | Effectif
    TableSpec("11.1", "Possession de moustiquaires par les ménages", 11,
              [Col(1, "itn_household_ownership", 6)], population="Households"),
    # % moustiquaire, % MII, % MIILDA, % MII ou PID, Effectif | ménages avec MII: % MII, Effectif
    TableSpec("11.6", "Utilisation des moustiquaires par les enfants", 7,
              [Col(1, "itn_use_children", 4)],
              population="Children under age 5 who stayed in the household the night before the survey",
              age_group="0-59 months", header_end=r"^sociodémographique la nuit"),
    # NN, PNN, 1q0, 4q1, 5q0
    TableSpec("12.1", "Quotients de mortalité des enfants de moins de cinq ans", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 5-year period indicated", header_end=r"^l.enquête \(NN\)",
              default_breakdown=("years_preceding_survey", "Nombre d'années ayant précédé l'enquête")),
    TableSpec("12.2", "Quotients de mortalité des enfants de moins de cinq ans selon certaines", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population=_MORT10, header_end=r"^socio-économique \(NN\)"),
    TableSpec("12.3", "Quotients de mortalité des enfants de moins de cinq ans selon certaines", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population=_MORT10, header_end=r"^démographique \(NN\)"),
    *_hiv("15.3", "Prévalence du VIH selon l", r"^Groupe d.âges VIH", default_breakdown=("age", "Groupe d'âges")),
    *_hiv("15.4", "Prévalence du VIH selon certaines caractéristiques socio", r"^socio-économique VIH"),
    *_hiv("15.5", "Prévalence du VIH selon certaines caractéristiques sociodémo", r"^sociodémographique VIH"),
]

_DROP_TOTAL = {"15.3", "15.5"}         # repeat 15.4's national total
_NO_TOTAL = {"12.1", "12.2", "12.3"}   # 12.1 by period; 12.2, 12.3 printed without an Ensemble row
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
    if re.match(r"^(Ensemble 15-59|À suivre)", s):
        return None
    s = re.sub(r"(?<!\S)\(?<0\.1\)?(?!\S)", "*", s)   # "(<0.1)": not a number, not emitted
    # Table 7.4.1 prints "Ennedi Est Ennedi Ouest" where every other table has the comma
    s = re.sub(r"^Ennedi Est Ennedi$", "Ennedi Est, Ennedi", s)
    return re.sub(r"^Ensemble 15-49\d? ", "Ensemble ", s)


def _join(lines: list[str]) -> list[str]:
    """A footnote number alone on its line is joined to the text that follows;
    a heading's "de la mère" continuation is joined to it."""
    out: list[str] = []
    for s in lines:
        if out and re.fullmatch(r"\d", out[-1]) and re.match(r"[A-ZÀ-Ý]", s):
            if re.search(r"\d\)?$", s):
                out[-1] = s        # superscript marker printed above a data row
            else:
                out[-1] += " " + s
        elif re.fullmatch(r"de la mère\d?", s) and out and not re.search(r"\d", out[-1]):
            out[-1] += " " + s     # "Niveau d'instruction" / "de la mère": the first is itself a heading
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
    """Table 8.2 (transposed): columns N'Djaména, Autres villes, Rural, Ensemble."""
    pi, li = _table_pages(pages, TableSpec("8.2", "Nombre de visites prénatales", 1, []))[0]
    lines = pages[pi][li:]
    if not any(re.fullmatch(r"Visites prénatales N.Djaména Autres villes Rural Ensemble", s) for s in lines):
        raise ValueError("Table 8.2: unexpected column header")
    num = r"(\d+(?:\.\d+)?)"
    four = [m for s in lines if (m := re.fullmatch(rf"4\+ {num} {num} {num} {num}", s))]
    eff = [m for s in lines if (m := re.fullmatch(rf"Effectif de femmes {num} {num} {num} {num}", s))]
    if len(four) != 1 or len(eff) != 1:
        raise ValueError("Table 8.2: '4+' / 'Effectif de femmes' rows not found once")
    cols = [("N'Djaména", "residence"), ("Autres villes", "residence"),
            ("Rural", "residence"), ("Total", "total")]
    return [_rec("anc_4plus_visits", _WOMEN_LB5, float(four[0].group(k + 1)), "8.2", "T8.2:4plus", slug,
                 "Total" if slug == "total" else "Résidence", bval,
                 sex="female", age_group="15-49", base=float(eff[0].group(k + 1)))
            for k, (bval, slug) in enumerate(cols)]


def _mmr(pages):
    """Table 13.3 prints the MMR without a CI; the text below states the 95% interval."""
    pi, li = _table_pages(pages, TableSpec("13.3", "Mortalité maternelle", 1, []))[0]
    v = lo = hi = None
    for s in pages[pi][li:]:
        m = re.match(r"^Rapport de mortalité maternelle \(RMM\)\d?\s+(\d+)$", s)
        if m:
            v = float(m.group(1))
        m = re.search(r"valeur réelle du RMM se situe entre (\d+) et (\d+)", s)
        if m:
            hi, lo = sorted(map(float, m.groups()), reverse=True)
    if v is None or lo is None:
        raise ValueError("Table 13.3: MMR line or its interval not found")
    return [_rec("maternal_mortality_ratio", MMR_POP, v, "13.3", "T13.3:mmr", sex="female",
                 age_group="15-49", unit="per_100000_live_births", lo=lo, hi=hi)]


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
        if spec.table == "15.3":   # men's 50-54 / 55-59 rows: outside the 15-49 population
            got = [r for r in got if r["breakdown_value"] not in ("50-54", "55-59", "50-59")]
        if spec.table in _DROP_TOTAL:
            got = [r for r in got if r["breakdown"] != "total"]
        recs.extend(got)
    return recs


def parse(local_path: str):
    pages = read_pages(local_path)
    recs = parse_specs(pages, SPECS) + _anc4(pages) + _mmr(pages)
    # The men's HIV table ends with the 50-59 age row, printed after the
    # wealth block with no heading of its own; it is outside the 15-49
    # population these rows carry, so it is dropped (found 2026-11-27).
    recs = [r for r in recs if not (r.get("breakdown") == "wealth_quintile"
                                    and r.get("breakdown_value") == "50-59")]
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"chad_dhs_2014": parse}
SOURCE_FILE = ("Chad", "chad_dhs_2014_final_report.pdf")
CHECKS = {
    ("stunting", _ANTH): 39.9,
    ("wasting", _ANTH): 13.0,
    ("underweight", _ANTH): 28.8,
    ("skilled_birth_attendance", _LB5): 24.3,
    ("exclusive_breastfeeding", _EBF): 0.3,
    ("contraceptive_prevalence_any", _CMW): 5.7,
    ("contraceptive_prevalence_modern", _CMW): 5.0,
    ("fp_demand_satisfied_modern", _CMW): 17.6,
    ("anc_skilled_provider", _WOMEN_LB5): 63.7,
    ("anc_4plus_visits", _WOMEN_LB5): 31.0,
    ("facility_delivery", _LB5): 21.7,
    ("postnatal_check_mother_2days", _WOMEN_LB2): 16.0,
    ("postnatal_check_newborn_2days", "Most recent live births in the 2 years preceding the survey"): 4.5,
    ("low_birth_weight", _LBW): 7.2,
    ("vaccination_dtp3", "Children age 12-23 months"): 33.2,
    ("vaccination_mcv1", "Children age 12-23 months"): 56.9,
    ("fully_vaccinated_basic", "Children age 12-23 months"): 25.3,
    ("diarrhoea_ors", "Children under age 5 with diarrhoea in the 2 weeks preceding the survey"): 20.4,
    ("itn_household_ownership", "Households"): 77.3,
    ("itn_use_children", "Children under age 5 who stayed in the household the night before the survey"): 36.4,
    ("hiv_prevalence", HIV_W): 1.8,
    ("hiv_prevalence", HIV_M): 1.3,
    ("hiv_prevalence", HIV_T): 1.6,
    ("maternal_mortality_ratio", MMR_POP): 860.0,
}
