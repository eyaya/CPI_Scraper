"""DR Congo DHS 2013-14 final report (MPSMRM, MSP, with ICF) -> tidy health rows.

Official name: "Enquête Démographique et de Santé en République Démocratique
du Congo 2013-2014" (EDS-RDC II), Ministère du Plan et Suivi de la Mise en
oeuvre de la Révolution de la Modernité (MPSMRM), Ministère de la Santé
Publique (MSP) and ICF International (2014); the Institut National de la
Statistique (INS) took part in the survey. French-language report, DHS-6.
Fieldwork November 2013 - February 2014 -> period 2013, reference_period
"2013/14".

SOURCE: the INS's own copy, ins-rdc.org/sites/default/files/eds 2013_2014.pdf
(Wayback `id_` capture, 2015-08-21; byte-identical to the DHS Program's
FR300). See sources/drc_dhs_2013.yaml.

DHS-6 windows: ANC (most recent birth), delivery and birth weight are for the
5 years preceding the survey; postnatal checks for the most recent birth in
the 2 years. Geography: the 11 provinces of the time (heading "Province") ->
breakdown `region`.

Topics: CPR any/modern (7.4), demand satisfied by modern methods (7.9.1),
neonatal mortality (8.1 by 5-year period; 8.2 socio-economic and 8.3
demographic characteristics, 10-yr), ANC skilled (9.1), ANC 4+ (9.2, by
residence only), facility delivery (9.5), skilled birth attendance (9.6), PNC
within 2 days mother/newborn (9.7, 9.9), low birth weight (10.1), DTP3,
measles, all basic vaccinations (10.3), ARI care sought (10.5), ORS / zinc
(10.8), stunting / wasting / overweight / underweight (11.1), exclusive
breastfeeding (11.3, by age only), anaemia children/women (11.7, 11.11.1), ITN
ownership (12.1), children under ITN (12.6), MMR (13.3, 7 years preceding
the survey, no CI printed), HIV prevalence women/men/total 15-49 (15.3 by
age, 15.4 socio-economic, 15.5 socio-demographic characteristics).

NOT IN THIS ROUND'S REPORT: ANC 8+ (DHS-8 only); ORS+zinc (not tabulated);
fully vaccinated per the national schedule (only "Tous les vaccins" = basic);
health insurance (Tables 3.8.1/3.8.2 print each insurance type and "Aucune"
but no "any insurance" column; 100 - "Aucune" would be derived).

Workarounds kept in this module (the shared engine is unchanged):
* Landscape tables (7.4, 10.3, 10.8, 11.1, ...) are typeset as ROTATED TEXT
  on /Rotate 0 pages: those pages are re-read from the rotated words
  (coordinates turned back into reading order), with the French number rules.
* Table 9.2 is transposed (rows = visit counts, columns = Urbain/Rural/
  Ensemble): its "4+" line and "Effectif de femmes" line are read directly.
* Table 11.3 (breastfeeding) is by age only: exclusive breastfeeding kept for
  0-1, 2-3, 4-5 months; the "0-5" row is the Total.
* "<0.1" cells (HIV tables) are emitted as 0.0 flagged "printed as <0.1".
* HIV tables print "Ensemble 15-49" then men-only "50-59" / "Ensemble 15-59":
  the first is the Total, the 15-59 lines are dropped. 15.3 and 15.5 repeat
  15.4's national totals: their Total rows are not emitted.
* MMR (Table 13.3) is a summary line ("Rapport de mortalité maternelle
  (RMM)3 846"), read directly.

Indices are 0-based among the row's numeric columns; each comment lists the
printed header order.
"""
from __future__ import annotations

import collections
import re

from .dhs_report import HEADINGS as _BASE_HEADINGS
from .dhs_report import (_FR_DECIMAL, Col, TableSpec, _group_lines, _norm_heading, _table_pages,
                         parse_table, read_pdf_lines, to_frame)

SURVEY = "DR Congo DHS 2013"
REFERENCE_PERIOD = "2013/14"
PERIOD = "2013"

HEADINGS = {
    "effectif d'enfants nés vivants": "children_ever_born",
    "grossesse/allaitement": "maternity_status",
    "consommation de tabac/cigarettes": "smoking_status",
    "enquête de la mère": "mother_interview_status",
    "type de diarrhée": "diarrhoea_type",
    "consommation de tabac/ cigarettes par la mère": "smoking_status",
    "lieu d'accouchement": "place_of_delivery",
    "province": "region",
    "quintiles de bien- être économique": "wealth_quintile",
    "age en mois": "age",
    "âge (en années)": "age",
    "âge de la mère à la naissance de l'enfant": "mother_age",
    "interview de la mère": "mother_interview_status",
    "carnet de vaccination": "vaccination_card",
    "intervalle intergénésique en mois": "birth_interval",
    "grosseur à la naissance": "size_at_birth",
    "état nutritionnel de la mère": "mother_nutritional_status",
    "nombre d'enfants déjà nés": "children_ever_born",
    "état de grossesse": "maternity_status",
    "actuellement enceinte": "maternity_status",
    "utilise un diu": "using_iud",
    "consommation de tabac": "smoking_status",
    "religion": "religion",
    "emploi (durant les 12 derniers mois)": "employment",
    "type d'union": "union_type",
    "nombre de fois que l'enquêté a dormi ailleurs au cours des 12 derniers mois": "times_away",
    "temps passé ailleurs au cours des 12 derniers mois": "time_away",
    "soins prénatals pour la dernière naissance au cours des trois dernières années": "anc_last_birth",
}
WRAPPED = {"établissement de", "mère non interviewée", "soins prénatals dans un",
           "pas de soins prénatals/pas", "moyen ou plus gros", "ne sait pas/",
           "mère non enquêtée"}

_LB5 = "Live births in the 5 years preceding the survey"
_WOMEN_LB5 = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_WOMEN_LB2 = "Women age 15-49 with a live birth in the 2 years preceding the survey (most recent birth)"
_MW = "Currently married women age 15-49"
_F = dict(sex="female", age_group="15-49")
_NMR = [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")]
_EBF = "Youngest children age 0-5 months living with their mother"
HIV_W = "Women age 15-49 tested for HIV"
HIV_M = "Men age 15-49 tested for HIV"
HIV_T = "Women and men age 15-49 tested for HIV"
_MMR_POP = "Live births in the 7 years preceding the survey"
_LT01 = "-0.1"          # sentinel for "<0.1" (no printed percentage is negative)

# The default header end also matches a caption line wrapping at
# "caractéristiques sociodémographiques, République ...": exclude the comma.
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
    # Any, Modern, F.ster, M.ster, Pill, DIU, Inj, Impl, M.condom, F.condom, MJF/Collier,
    # Autre/Mousse, Trad, Rythme, Retrait, Autre, N'utilise pas, Total, N femmes
    TableSpec("7.4", "Utilisation actuelle de la contraception par", 19,
              [Col(0, "contraceptive_prevalence_any", 18),
               Col(1, "contraceptive_prevalence_modern", 18)],
              population=_MW, header_end=_HDR, **_F),
    # Unmet (spacing, limiting, total), Met (x3), Demand (x3), % satisfied,
    # % satisfied by modern methods, N women
    TableSpec("7.9.1", "Besoins en matière de planification familiale des femmes actuellement", 12,
              [Col(10, "fp_demand_satisfied_modern", 11)], population=_MW, header_end=_HDR, **_F),
    # NN, PNN, 1q0, 4q1, 5q0 by 5-year period
    TableSpec("8.1", "Quotients de mortalité des enfants de moins", 5, _NMR,
              population="Births in the 5-year period indicated", header_end=r"^l.enquête\b",
              default_breakdown=("years_preceding_survey", "Nombre d’années ayant précédé l’enquête")),
    # 10-year rates, no Total row
    TableSpec("8.2", "Quotients de mortalité des enfants selon certaines caractéristiques socio", 5, _NMR,
              population="Births in the 10-year period preceding the survey",
              header_end=r"^socio-économique\b", paren_flag="based on 250-499 unweighted children"),
    TableSpec("8.3", "Quotients de mortalité des enfants selon certaines caractéristiques démo", 5, _NMR,
              population="Births in the 10-year period preceding the survey",
              header_end=r"^démographique\b", paren_flag="based on 250-499 unweighted children"),
    # Médecin, Infirmier, Accoucheuse, Sage-femme, Matrone, Guérisseur, Maman du quartier,
    # Manquant, Pas de soins, Total, % prestataire formé, N femmes
    TableSpec("9.1", "Soins prénatals", 12, [Col(10, "anc_skilled_provider", 11)],
              population=_WOMEN_LB5, header_end=_HDR, **_F),
    # Public, Privé, Maison, Autre, Manquant, Total, % établissement, N naissances
    TableSpec("9.5", "Lieu de l", 8, [Col(6, "facility_delivery", 7)],
              population=_LB5, header_end=_HDR),
    # Médecin, Infirmier, Accoucheuse, Sage-femme, Matrone, Guérisseur, Maman du quartier,
    # Autre, Personne, Manquant, Total, % prestataire formé, % césarienne, N naissances
    TableSpec("9.6", "Assistance durant l", 14, [Col(11, "skilled_birth_attendance", 13)],
              population=_LB5, header_end=_HDR),
    # <4h, 4-23h, 1-2j, 3-6j, 7-41j, NSP, Pas de soins, Total, % 2 jours, N femmes
    TableSpec("9.7", "Moment où les premiers soins postnatals ont été dispensés à la mère", 10,
              [Col(8, "postnatal_check_mother_2days", 9)],
              population=_WOMEN_LB2, header_end=_HDR, **_F),
    # <1h, 1-3h, 4-23h, 1-2j, 3-6j, NSP, Pas de soins, Total, % 2 jours, N naissances
    TableSpec("9.9", "Moment où les premiers soins postnatals ont été dispensés au nouveau", 10,
              [Col(8, "postnatal_check_newborn_2days", 9)],
              population="Most recent live births in the 2 years preceding the survey", header_end=_HDR),
    # Très petit, Plus petit, Moyen+, NSP, Total, % poids déclaré, N | % < 2.5 kg, N
    TableSpec("10.1", "Poids et taille de l", 9, [Col(7, "low_birth_weight", 8)],
              population="Live births in the 5 years preceding the survey with a reported birth weight",
              header_end=_HDR),
    # BCG, DTC 1-3, Polio 0-3, Rougeole, Tous les vaccins, Aucun, Fièvre jaune, % carnet, N
    TableSpec("10.3", "Vaccinations selon certaines", 14,
              [Col(3, "vaccination_dtp3", 13), Col(8, "vaccination_mcv1", 13),
               Col(9, "fully_vaccinated_basic", 13)],
              population="Children age 12-23 months", age_group="12-23 months", header_end=_HDR),
    # % IRA, N enfants | % conseils/traitement, % antibiotiques, N avec IRA
    TableSpec("10.5", "Prévalence et traitement des symptômes d", 5, [Col(2, "ari_care_sought", 4)],
              population="Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey",
              age_group="0-59 months", header_end=_HDR),
    # % conseils/traitement, SRO, SMR, SRO ou SMR, liquides augmentés, TRO ou liquides,
    # antibiotique, antimotilité, zinc, IV, autre, manquant, aucun, N avec diarrhée
    TableSpec("10.8", "Traitement de la diarrhée", 14,
              [Col(1, "diarrhoea_ors", 13), Col(8, "diarrhoea_zinc", 13)],
              population="Children under age 5 with diarrhoea in the 2 weeks preceding the survey",
              age_group="0-59 months", header_end=_HDR),
    # T/A: <-3, <-2, moyen | P/T: <-3, <-2, >+2, moyen | P/A: <-3, <-2, >+2, moyen | N enfants
    TableSpec("11.1", "État nutritionnel des enfants", 12,
              [Col(1, "stunting", 11), Col(4, "wasting", 11), Col(5, "overweight", 11),
               Col(8, "underweight", 11)],
              population="Children under age 5 (de facto, measured)", age_group="0-59 months",
              header_end=_HDR),
    # Non allaités, Exclusif, +eau, +liquides non lactés, +autres laits, +compléments, Total,
    # % allaités, N derniers-nés | % biberon, N (rows: age in months)
    TableSpec("11.3", "Type d", 11, [Col(1, "exclusive_breastfeeding", 8)],
              population=_EBF, age_group="0-5 months", header_end=r"^Âge en mois\b",
              default_breakdown=("age", "Âge en mois")),
    # Anémie, légère, modérée, sévère, N
    TableSpec("11.7", "Prévalence de l", 5, [Col(0, "anaemia_children", 4)],
              population="Children age 6-59 months tested for anaemia", age_group="6-59 months",
              header_end=_HDR),
    TableSpec("11.11.1", "Prévalence de l", 5, [Col(0, "anaemia_women", 4)],
              population="Women age 15-49 tested for anaemia", header_end=_HDR, **_F),
    # Any net, MII, MIILDA (%) | avg any, MII, MIILDA | N hh | 1 per 2 persons: any, MII,
    # MIILDA | N hh with a person
    TableSpec("12.1", "Possession de moustiquaires", 11, [Col(1, "itn_household_ownership", 6)],
              population="Households", header_end=_HDR),
    # % any net, % MII, % MIILDA, N children | in hh with MII: % MII, N
    TableSpec("12.6", "Utilisation des moustiquaires par les enfants", 6,
              [Col(1, "itn_use_children", 3)],
              population="Children under age 5 who stayed in the household the night before the survey",
              age_group="0-59 months", header_end=_HDR),
    *_hiv("15.3", "Prévalence du VIH selon l", r"^Groupe d.âges\b",
          default_breakdown=("age", "Groupe d’âges")),
    *_hiv("15.4", "Prévalence du VIH selon certaines caractéristiques socio-économiques",
          r"^socio-économique VIH\b"),
    *_hiv("15.5", "Prévalence du VIH selon certaines caractéristiques sociodémo",
          r"^sociodémographique VIH\b"),
]

_HIV_TABLES = [("15.3", "Prévalence du VIH selon l"),
               ("15.4", "Prévalence du VIH selon certaines caractéristiques socio-économiques"),
               ("15.5", "Prévalence du VIH selon certaines caractéristiques sociodémo")]
_DROP_TOTAL = {"Table 15.3", "Table 15.5"}
_NO_TOTAL = {"8.1", "8.2", "8.3"}      # printed without a Total row
_EBF_AGES = {"0-1", "2-3", "4-5"}
_MMR_RE = re.compile(r"^Rapport de mortalité maternelle \(RMM\)\d?\s+(\d+)$")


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
        return "Note : " + s                # abbreviation key ("NE : Non enceinte ...")
    if re.match(r"^\d{1,2} [A-ZÀ-Þ][^\W\d]* [^\W\d].*[^\d)]$", s):
        return "Note : " + s                # footnote the engine misses ("1 Y compris ...")
    return re.sub(r"(?<!\S)\(?<0\.1\)?(?!\S)", _LT01, s)


def _edit_hiv(pages):
    """'Ensemble 15-49' is the Total; drop the men-only 50-59 / 15-59 lines."""
    for table, title in _HIV_TABLES:
        for pi, li in _table_pages(pages, TableSpec(table, title, 1, [])):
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
    pages = read_pdf_lines(local_path, lang="fr")
    for i, lines in _rotated_pages(local_path).items():
        pages[i] = lines
    pages = [_join_headings([_line(s) for s in p]) for p in pages]
    _edit_hiv(pages)
    _edit_ebf(pages)
    return pages


def _rec(topic, population, value, table, code, breakdown=("total", "Total", "Total"),
         sex="total", age_group="Total", unit="percent", base=None):
    slug, label, bval = breakdown
    return {"topic": topic, "population": population, "sex": sex, "age_group": age_group,
            "breakdown": slug, "breakdown_label": label, "breakdown_value": bval,
            "geography": "Total country", "value": value, "unit": unit, "ci_low": None,
            "ci_high": None, "base_n": base, "flag": "", "table_ref": f"Table {table}",
            "series_code": code}


def _anc4(pages) -> list[dict]:
    """Table 9.2 (transposed, by residence): the '4+' row and 'Effectif de femmes'."""
    pi, li = _table_pages(pages, TableSpec("9.2", "Nombre de visites prénatales", 1, []))[0]
    lines = pages[pi][li:li + 40]
    if not any(s == "Visites prénatales Urbain Rural Ensemble" for s in lines):
        raise ValueError("Table 9.2: column header Urbain / Rural / Ensemble not found")
    four = next(s for s in lines if s.startswith("4+ "))
    num = next(s for s in lines if s.startswith("Effectif de femmes "))
    v = [float(x) for x in four.split()[1:]]
    n = [float(x) for x in num.split()[3:]]
    if len(v) != 3 or len(n) != 3:
        raise ValueError(f"Table 9.2: unexpected layout {four!r} / {num!r}")
    cols = [("residence", "Résidence", "Urbain"), ("residence", "Résidence", "Rural"),
            ("total", "Total", "Total")]
    return [_rec("anc_4plus_visits", _WOMEN_LB5, val, "9.2", "T9.2:4plus", bd, base=base, **_F)
            for bd, val, base in zip(cols, v, n)]


def _mmr(pages) -> list[dict]:
    pi, li = _table_pages(pages, TableSpec("13.3", "Mortalité maternelle", 1, []))[0]
    for s in pages[pi][li:li + 25]:
        if m := _MMR_RE.match(s):
            return [_rec("maternal_mortality_ratio", _MMR_POP, float(m.group(1)), "13.3",
                         "T13.3:mmr", sex="female", unit="per_100000_live_births")]
    raise ValueError("Table 13.3: MMR line not found")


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
            recs.append(r)
    return recs + _anc4(pages) + _mmr(pages)


def parse(local_path: str):
    return to_frame(parse_records(local_path), SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"drc_dhs_2013": parse}
# Retained source + printed national totals, replayed by tests/test_offline.py.
SOURCE_FILE = ("DR_Congo", "drc_dhs_2013_14_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_modern", _MW): 7.8,
    ("anc_skilled_provider", _WOMEN_LB5): 88.4,
    ("anc_4plus_visits", _WOMEN_LB5): 48.0,
    ("stunting", "Children under age 5 (de facto, measured)"): 42.7,
    ("wasting", "Children under age 5 (de facto, measured)"): 7.9,
    ("anaemia_women", "Women age 15-49 tested for anaemia"): 38.4,
    ("hiv_prevalence", HIV_W): 1.6,
    ("hiv_prevalence", HIV_M): 0.6,
    ("hiv_prevalence", HIV_T): 1.2,
    ("maternal_mortality_ratio", _MMR_POP): 846.0,
}
