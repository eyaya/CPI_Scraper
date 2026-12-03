"""Mali DHS 2012 final report (CPS/SSDSPF, INSTAT, INFO-STAT, with ICF) -> tidy health rows.

Source: "Enquête Démographique et de Santé au Mali 2012-2013" (EDSM-V) final
report, INSTAT's own file
(instat-mali.org/laravel-filemanager/files/shares/pub/eds5-12-13_pub.pdf; see
sources/mali_dhs_2012.yaml). Fieldwork November 2012 - February 2013 ->
period 2012, reference_period "2012/13". French-language DHS-6 report: lines
are read with lang="fr".

COVERAGE: the security situation kept the survey out of the three northern
regions (Tombouctou, Gao, Kidal) and part of Mopti; national figures are for
the surveyed area and the region breakdown has 6 rows (Kayes, Koulikoro,
Sikasso, Ségou, Mopti, Bamako).

DHS-6 windows: ANC, delivery and birth weight are for births in the 5 years
preceding the survey; postnatal checks for the last birth in the 2 years. The
round tested for HIV (Chapter 15) and has a maternal mortality table (13.3).
NOT IN THIS ROUND: health insurance (Tables 3.8.1/3.8.2 print each type and
"Aucune" but no "any insurance" column; nothing is derived), ORS+zinc and ANC
8+ visits (not tabulated), a 5-year neonatal mortality by background (12.2 and
12.3 are 10-year tables), fully vaccinated per national schedule.

Departures handled here (the shared engine is unchanged):
* LANDSCAPE PAGES DRAWN AS ROTATED TEXT on an unrotated page (/Rotate 0, text
  direction (0,-1)): PyMuPDF lines come out as table columns. Those pages are
  re-read here with word boxes rotated back (x' = H - y, y' = x), then grouped
  with the engine's own line grouping and French decimal rule (7.4, 11.11, ...).
  Only words on rotated lines are kept, so the horizontal page footer and
  running title ("Allaitement, état nutritionnel ...") do not interleave.
* Residence is printed Bamako / Autres villes / Ensemble urbain / Rural:
  "Ensemble urbain" is a residence row, not the Total ("Ensemble").
* Table 8.2 (ANC visits) is printed by residence only, transposed: the "4+"
  row and "Effectif de femmes" are read directly.
* Table 11.2 (breastfeeding by age): exclusive breastfeeding kept for the
  0-1, 2-3, 4-5 month rows and the "0-5" row (emitted as the Total).
* HIV tables print "Ensemble 15-49" then a men-only "50-59" / "Ensemble 15-59"
  block: the first becomes "Ensemble", the 15-59 block is dropped. 15.3 and
  15.5 repeat 15.4's national total; their Total rows are not emitted. HIV
  prevalence is the "VIH-1 ou VIH-2 positif" column in 15.3 and "VIH positif"
  (VIH-1, footnote 1) in 15.4/15.5, as printed.
* MMR (Table 13.3) is a key-figure line: "368 [259 ; 478]" read with a regex.
"""
from __future__ import annotations

import collections
import dataclasses
import re

from .dhs_report import HEADINGS as _BASE_HEADINGS
from .dhs_report import (_FR_DECIMAL, Col, TableSpec, _group_lines, _norm_heading, _table_pages,
                         parse_table, read_pdf_lines, to_frame)

SURVEY = "Mali DHS 2012"
REFERENCE_PERIOD = "2012/13"
PERIOD = "2012"

HEADINGS = {
    "circoncision": "circumcision",
    "soins prénatals pour la dernière naissance au cours des 3 dernières années": "anc_last_birth",
    "actuellement enceinte": "maternity_status",
    "temps passé ailleurs au cours des 12 derniers mois": "time_away",
    "nombre de fois que l'enquêté a dormi ailleurs au cours des 12 derniers mois": "times_away",
    "emploi (durant les 12 derniers mois)": "employment",
    "consommation de tabac/cigarettes": "smoking_status",
    "fume des cigarettes/du tabac": "smoking_status",
    "utilise un diu": "using_iud",
    "type de diarrhée": "diarrhoea_type",
    "combustible pour cuisiner": "cooking_fuel",
    "a reçu des soins prénatals par du personnel formé": "anc_skilled",
    "a reçu des soins prénatal par du personnel formé": "anc_skilled",
    "lieu d'accouchement": "place_of_delivery",
    "nombre d'enfants vivants": "living_children",
    "effectif d'enfants nés vivants": "children_ever_born",
    "quintiles de bien- être économique": "wealth_quintile",
    "quintile de bien- être économique": "wealth_quintile",
    "âge de la mère à la naissance de l'enfant": "mother_age",
    "age de la mère à la naissance": "mother_age",
    "intervalle intergénésique en mois": "birth_interval",
    "interview de la mère": "mother_interview_status",
    "grosseur à la naissance": "size_at_birth",
    "état nutritionnel de la mère": "mother_nutritional_status",
    "grossesse/ allaitement": "maternity_status",
    "âge (en années)": "age",
    "ethnie": "ethnicity",
    "religion": "religion",
    "type d'union": "union_type",
    "niveau d'instruction de la mère": "education",
}
WRAPPED = {"soins prénatals dans un", "pas de soins prénatals/pas de", "fume", "pas de repas préparé dans le", "excréments d'animaux/", "charbon de bois/", "ensemble", "ne sait", "secondaire ou", "mère non interviewée", "moyen ou plus gros que",
           "en surpoids/", "n'a jamais eu de rapports", "établissement de", "établissement"}

LB5 = "Live births in the 5 years preceding the survey"
W_LB5 = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
W_LB2 = "Women age 15-49 with a live birth in the 2 years preceding the survey (most recent birth)"
LBW_POP = "Live births in the 5 years preceding the survey with a reported birth weight"
MARRIED = "Currently married women age 15-49"
U5 = "Children under age 5 (de facto, measured)"
EBF = "Youngest children age 0-5 months living with their mother"
MMR_POP = "Live births in the 7 years preceding the survey"
HIV_W = "Women age 15-49 tested for HIV"
HIV_M = "Men age 15-49 tested for HIV"
HIV_T = "Women and men age 15-49 tested for HIV"
NMR10 = "Births in the 10-year period preceding the survey"


def _hiv(table, title, ncols, cols, base_cols, **extra):
    # Women: [% VIH-1,] % positive, N | Men: ... | Total: ...
    kw = dict(age_group="15-49", **extra)
    return [TableSpec(table, title, ncols, [Col(c, "hiv_prevalence", b)], population=pop, sex=sex, **kw)
            for c, b, pop, sex in zip(cols, base_cols, (HIV_W, HIV_M, HIV_T), ("female", "male", "total"))]


SPECS = [
    # Any, Any modern, F.ster, M.ster, Pill, IUD, Inj, Impl, M.condom, F.condom, Diaphragm, LAM,
    # Other modern, Any trad, Rhythm, Withdrawal, Necklace, Other, Not using, Total, N women
    TableSpec("7.4", "Utilisation actuelle de la contraception par", 21,
              [Col(0, "contraceptive_prevalence_any", 20),
               Col(1, "contraceptive_prevalence_modern", 20)],
              population=MARRIED, sex="female", age_group="15-49"),
    # Unmet (spacing, limiting, total), Met (x3), Demand (x3), % satisfied, % satisfied modern, N
    TableSpec("7.11", "Besoins en matière de planification familiale des femmes actuellement", 12,
              [Col(10, "fp_demand_satisfied_modern", 11)],
              sections={"FEMMES EN UNION": MARRIED,
                        "FEMMES NON EN UNION SEXUELLEMENT ACTIVES": "Sexually active unmarried women age 15-49"},
              sex="female", age_group="15-49"),
    # (label = years before the survey) NN, PNN, 1q0, 4q1, 5q0
    TableSpec("12.1", "Quotients de mortalité des enfants de moins de cinq ans", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 5-year period indicated", header_end=r"^ayant précédé l",
              default_breakdown=("years_preceding_survey", "Nombre d'années ayant précédé l'enquête")),
    # NN, PNN, 1q0, 4q1, 5q0 (10-year period, no Total row)
    TableSpec("12.2", "Quotients de mortalité des enfants selon certaines caractéristiques socio", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population=NMR10, header_end=r"^socio-économique \(NN\)",
              paren_flag="based on 125-250 unweighted person-years of exposure"),
    TableSpec("12.3", "Quotients de mortalité des enfants selon certaines caractéristiques démo", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population=NMR10, header_end=r"^démographique \(NN\)",
              paren_flag="based on 125-250 unweighted person-years of exposure"),
    # Doctor, Nurse/midwife, Other trained, Matrone, TBA, Other, No ANC, Total, % trained, N women
    TableSpec("8.1", "Soins prénatals", 10,
              [Col(8, "anc_skilled_provider", 9)], population=W_LB5, sex="female", age_group="15-49"),
    # Public, Private, Home, Other, Total, % in facility, N births
    TableSpec("8.5", "Lieu de l", 7, [Col(5, "facility_delivery", 6)], population=LB5),
    # Doctor, Nurse/midwife, Other trained, Matrone, TBA, Relatives/other, No one, Total,
    # % trained, % caesarean, N births
    TableSpec("8.6", "Assistance durant l", 11,
              [Col(8, "skilled_birth_attendance", 10)], population=LB5),
    # <4h, 4-23h, 1-2d, 3-6d, 7-41d, DK, No PNC, Total, % PNC in 2 days, N women
    TableSpec("8.7", "Moment où les premiers soins postnatals ont été dispensés à la mère", 10,
              [Col(8, "postnatal_check_mother_2days", 9)], population=W_LB2, sex="female",
              age_group="15-49"),
    # <1h, 1-3h, 4-23h, 1-2d, 3-6d, DK, No PNC, Total, % PNC in 2 days, N births
    TableSpec("8.9", "Moment où les premiers soins postnatals ont été dispensés au nouveau", 10,
              [Col(8, "postnatal_check_newborn_2days", 9)],
              population="Most recent live births in the 2 years preceding the survey"),
    # Size: very small, smaller, average+, DK, Total; % with reported weight, N births;
    # % < 2.5 kg, N births with reported weight
    TableSpec("9.1", "Poids et taille de l", 9, [Col(7, "low_birth_weight", 8)], population=LBW_POP),
    # BCG, DTC/Penta1-3, Polio0-3, Measles, All basic, None, (Hep/Hib/Penta1-3), Vit A, YF,
    # % card seen, N
    TableSpec("9.3", "Vaccinations selon certaines", 18,
              [Col(3, "vaccination_dtp3", 17), Col(8, "vaccination_mcv1", 17),
               Col(9, "fully_vaccinated_basic", 17)],
              population="Children age 12-23 months", age_group="12-23 months"),
    # % ARI symptoms, N children, % care sought, % antibiotics, N with ARI
    TableSpec("9.5", "Prévalence et traitement des symptômes d", 5,
              [Col(2, "ari_care_sought", 4)],
              population="Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # Care sought, ORS, RHF, ORS or RHF, More fluids, ORT or more fluids, Antibiotic,
    # Antimotility, Zinc, IV, Home remedy/other, No treatment, N with diarrhoea
    TableSpec("9.8", "Traitement de la diarrhée", 13,
              [Col(1, "diarrhoea_ors", 12), Col(8, "diarrhoea_zinc", 12)],
              population="Children under age 5 with diarrhoea in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # HAZ: <-3, <-2, mean | WHZ: <-3, <-2, >+2, mean | WAZ: <-3, <-2, >+2, mean | N
    TableSpec("11.11", "État nutritionnel des enfants", 12,
              [Col(1, "stunting", 11), Col(4, "wasting", 11), Col(5, "overweight", 11),
               Col(8, "underweight", 11)],
              population=U5, age_group="0-59 months"),   # "(1.5)" = negative mean z-score, not read
    # Not bf, Exclusive, +water, +non-milk liquids, +other milk, +complementary, Total,
    # % currently bf, N youngest, % bottle, N all  (age rows 0-1, 2-3, 4-5; "0-5" -> Total)
    TableSpec("11.2", "Type d", 11,
              [Col(1, "exclusive_breastfeeding", 8)], population=EBF, age_group="0-5 months",
              header_end=r"^Âge en mois Non allaités", default_breakdown=("age", "Âge en mois")),
    # Any, mild, moderate, severe, N
    TableSpec("11.6", "Prévalence de l", 5,
              [Col(0, "anaemia_children", 4)],
              population="Children age 6-59 months tested for anaemia", age_group="6-59 months"),
    TableSpec("11.7", "Prévalence de l", 5,
              [Col(0, "anaemia_women", 4)],
              population="Women age 15-49 tested for anaemia", sex="female", age_group="15-49"),
    # % any net, % ITN, % LLIN, avg any, avg ITN, avg LLIN, N hh, per 2 persons: any, ITN, LLIN, N hh
    TableSpec("10.1", "Possession de moustiquaires par les ménages", 11,
              [Col(1, "itn_household_ownership", 6)], population="Households"),
    # % any net, % ITN, % LLIN, % ITN or IRS, N children | in hh with ITN: % ITN, N
    TableSpec("10.5", "Utilisation des moustiquaires par les enfants", 7,
              [Col(1, "itn_use_children", 4)],
              population="Children under age 5 who stayed in the household the night before the survey",
              age_group="0-59 months"),
    *_hiv("15.3", "Prévalence du VIH selon l", 9, (1, 4, 7), (2, 5, 8),
          header_end=r"^Groupe d.âges VIH", default_breakdown=("age", "Groupe d'âges")),
    *_hiv("15.4", "Prévalence du VIH selon certaines caractéristiques socio-économiques", 6,
          (0, 2, 4), (1, 3, 5), header_end=r"^économique VIH"),
    *_hiv("15.5", "Prévalence du VIH selon certaines caractéristiques sociodémographiques", 6,
          (0, 2, 4), (1, 3, 5), header_end=r"^sociodémographique VIH"),
]

# A caption line wrapping as "sociodémographiques, EDSM V ..." must not end the
# header (the default header_end would match it): require no comma after the word.
_HDR = r"^(caract[ée]ristiques?\s+)?sociod[ée]mographiques?(?![\w,])"
_DEFAULT_HDR = TableSpec("", "", 0, []).header_end
SPECS = [dataclasses.replace(s, header_end=_HDR) if s.header_end == _DEFAULT_HDR else s
         for s in SPECS]

_NO_TOTAL = {"12.1", "12.2", "12.3"}
_DROP_TOTAL = {"15.3", "15.5"}
_TOTAL_1549 = [("15.3", "Prévalence du VIH selon l"),
               ("15.4", "Prévalence du VIH selon certaines caractéristiques socio-économiques"),
               ("15.5", "Prévalence du VIH selon certaines caractéristiques sociodémographiques")]
_EBF_AGES = {"0-1", "2-3", "4-5"}


def _rotated_pages(path: str, pages: list[list[str]]) -> None:
    """Re-read pages whose text runs bottom-to-top on an unrotated page. Only
    words on (0,-1) lines are kept: the page footer and the chapter's running
    title are horizontal and would otherwise interleave with the rows."""
    import pymupdf
    with pymupdf.open(path) as doc:
        for i, p in enumerate(doc):
            if p.rotation:
                continue
            tp = p.get_textpage()
            dirs = {}
            for b in p.get_text("dict", textpage=tp)["blocks"]:
                for li, ln in enumerate(b.get("lines", [])):
                    dirs[(b["number"], li)] = tuple(round(v) for v in ln["dir"])
            words = p.get_text("words", textpage=tp)
            n = collections.Counter(dirs.get((w[5], w[6])) for w in words)
            if not n or n.most_common(1)[0][0] != (0, -1):
                continue
            h = p.rect.height
            ws = [(h - w[3], w[0], h - w[1], w[2], w[4]) for w in words
                  if dirs.get((w[5], w[6])) == (0, -1)]
            pages[i] = [_FR_DECIMAL.sub(r"\1.\2", s) for s in _group_lines(ws, merge_thousands=True)]


def _line(s: str) -> str:
    if re.match(r"^(IC\s*:|na\s*=|[A-Z]{2,5}\d?\s*[=:]\s)", s):     # legends below a table
        return "Note : " + s
    if re.match(r"^\d{1,2} (Y|À|A) ", s):                            # footnote "1 Y compris ..."
        return "Note : " + s
    return s


def _join_headings(lines: list[str]) -> list[str]:
    """A heading wrapped over lines whose leading part is itself a known heading
    ("Niveau d’instruction" / "de la mère") would be taken as the short heading,
    leaving the rest as an unread line: join the parts (no numbers in any) when
    the joined text is a known heading and a shorter leading part also is."""
    hmap = {**_BASE_HEADINGS, **HEADINGS}
    out: list[str] = []
    i = 0
    while i < len(lines):
        for n in (3, 2):
            part = lines[i:i + n]
            if (len(part) == n
                    and any(_norm_heading(" ".join(part[:k])) in hmap for k in range(1, n))
                    and not any(re.search(r"\s\d", p) for p in part)
                    and _norm_heading(" ".join(part)) in hmap):
                out.append(" ".join(part))
                i += n
                break
        else:
            out.append(lines[i])
            i += 1
    return out


def _edit_total_1549(pages):
    for table, title in _TOTAL_1549:
        for pi, li in _table_pages(pages, TableSpec(table, title, 1, [])):
            out = pages[pi][:li + 1]
            for s in pages[pi][li + 1:]:
                if re.match(r"^(50[-–]59|Ensemble 15[-–]59)", s):
                    continue
                out.append(re.sub(r"^Ensemble 15[-–]49\d? ", "Ensemble ", s))
            pages[pi] = out


def _edit_ebf(pages):
    """Table 11.2: keep the 0-5 month age rows; the "0-5" row is the Total."""
    pi, li = _table_pages(pages, TableSpec("11.2", "Type d", 1, []))[0]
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
        raise ValueError("Table 11.2: no age rows found")
    pages[pi] = out


def read_pages(local_path: str) -> list[list[str]]:
    pages = read_pdf_lines(local_path, lang="fr")
    _rotated_pages(local_path, pages)
    pages = [_join_headings([_line(s) for s in p if not s.startswith("À suivre")]) for p in pages]
    _edit_total_1549(pages)
    _edit_ebf(pages)
    return pages


def _rec(topic, population, value, table, code, breakdown="total", label="Total", bval="Total",
         sex="total", age_group="Total", unit="percent", lo=None, hi=None, base=None):
    return {"topic": topic, "population": population, "sex": sex, "age_group": age_group,
            "breakdown": breakdown, "breakdown_label": label, "breakdown_value": bval,
            "geography": "Total country", "value": value, "unit": unit, "ci_low": lo,
            "ci_high": hi, "base_n": base, "flag": "", "table_ref": f"Table {table}",
            "series_code": code}


def _anc4(pages):
    """Table 8.2 (transposed, by residence): the '4+' visits row and 'Effectif de femmes'."""
    pi, li = _table_pages(pages, TableSpec("8.2", "Nombre de visites prénatales", 1, []))[0]
    lines = pages[pi][li:]
    hdr = [s for s in lines if s == "Visites prénatales Bamako Autres villes urbain Rural Ensemble"]
    four = next(s for s in lines if s.startswith("4+ "))
    num = next(s for s in lines if s.startswith("Effectif de femmes "))
    v = [float(x) for x in four.split()[1:]]
    n = [float(x) for x in num.split()[3:]]
    if not (hdr and len(v) == 5 and len(n) == 5):
        raise ValueError(f"Table 8.2: unexpected layout {four!r} / {num!r}")
    cols = [("Bamako", "residence", "Résidence"), ("Autres villes", "residence", "Résidence"),
            ("Ensemble urbain", "residence", "Résidence"), ("Rural", "residence", "Résidence"),
            ("Total", "total", "Total")]
    return [_rec("anc_4plus_visits", W_LB5, val, "8.2", "T8.2:4plus", slug, label, bval,
                 sex="female", age_group="15-49", base=base)
            for (bval, slug, label), val, base in zip(cols, v, n)]


def _mmr(pages):
    """Table 13.3 key figures: 'Rapport de mortalité maternelle (RMM)3 368 [259 ; 478]'."""
    pi, li = _table_pages(pages, TableSpec("13.3", "Mortalité maternelle", 1, []))[0]
    for s in pages[pi][li:]:
        m = re.match(r"^Rapport de mortalité maternelle \(RMM\)\d?\s+(\d+)\s+\[(\d+)\s*;\s*(\d+)\]$", s)
        if m:
            v, lo, hi = map(float, m.groups())
            return [_rec("maternal_mortality_ratio", MMR_POP, v, "13.3", "T13.3:mmr", sex="female",
                         age_group="15-49", unit="per_100000_live_births", lo=lo, hi=hi)]
    raise ValueError("Table 13.3: MMR line not found")


def parse_specs(pages, specs) -> list[dict]:
    """parse_table per spec, plus a guard: every population a table emits must
    reach its Total row (a table cut short raises)."""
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


PARSERS = {"mali_dhs_2012": parse}
# Retained source + printed national totals, replayed by tests/test_offline.py.
SOURCE_FILE = ("Mali", "mali_dhs_2012_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_modern", MARRIED): 9.9,
    ("contraceptive_prevalence_any", MARRIED): 10.3,
    ("fp_demand_satisfied_modern", MARRIED): 27.2,
    ("anc_skilled_provider", W_LB5): 74.2,
    ("anc_4plus_visits", W_LB5): 41.2,
    ("facility_delivery", LB5): 55.0,
    ("skilled_birth_attendance", LB5): 58.6,
    ("postnatal_check_mother_2days", W_LB2): 39.9,
    ("postnatal_check_newborn_2days", "Most recent live births in the 2 years preceding the survey"): 15.6,
    ("low_birth_weight", LBW_POP): 15.5,
    ("vaccination_dtp3", "Children age 12-23 months"): 63.1,
    ("vaccination_mcv1", "Children age 12-23 months"): 71.7,
    ("fully_vaccinated_basic", "Children age 12-23 months"): 38.9,
    ("diarrhoea_ors", "Children under age 5 with diarrhoea in the 2 weeks preceding the survey"): 36.8,
    ("anaemia_children", "Children age 6-59 months tested for anaemia"): 81.7,
    ("anaemia_women", "Women age 15-49 tested for anaemia"): 51.4,
    ("stunting", U5): 38.3,
    ("wasting", U5): 12.7,
    ("exclusive_breastfeeding", EBF): 32.9,
    ("itn_household_ownership", "Households"): 84.4,
    ("itn_use_children", "Children under age 5 who stayed in the household the night before the survey"): 69.0,
    ("hiv_prevalence", HIV_W): 1.3,
    ("hiv_prevalence", HIV_M): 0.8,
    ("hiv_prevalence", HIV_T): 1.1,
    ("maternal_mortality_ratio", MMR_POP): 368.0,
}
