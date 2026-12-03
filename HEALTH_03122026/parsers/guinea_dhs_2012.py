"""Guinea DHS 2012 final report (INS, with ICF) -> tidy health rows.

Source: "Enquête Démographique et de Santé et à Indicateurs Multiples
(EDS-MICS) 2012", Institut National de la Statistique (INS), Conakry, and
MEASURE DHS, ICF International (2013); the INS's own file on stat-guinee.org
(see sources/guinea_dhs_2012.yaml). French-language report. Fieldwork June -
October 2012 -> period 2012, reference_period "2012".

DHS-6 layout: ANC, delivery and birth weight are for births in the 5 years
preceding the survey; postnatal checks for the most recent birth in the 2
years. Child mortality by background characteristics is for the 10 years
preceding the survey only (12.2, 12.3; no 5-year table). The round tested for
HIV (Chapter 15) and has a maternal mortality table (13.3, direct estimate for
the 0-6 years before the survey, no CI printed). It did NOT ask about health
insurance.

Departures from the engine defaults handled here (the shared engine is unchanged):
* LANDSCAPE TABLES ARE DRAWN AS ROTATED TEXT ON UNROTATED PAGES (no /Rotate).
  PyMuPDF's line grouping then reads them column-wise. `read_lines_rotated`
  turns such pages' words back into reading order and drops the words written
  in the other direction (the running head), then applies the same French
  number handling as the engine. Other pages are the engine's own lines.
* Titles printed after the running head ("Paludisme Tableau 11.1 ...") are
  cut back to "Tableau ...". A footnote marker printed on its own line ("1")
  before the footnote text ends the table (becomes "Note :").
* Two regional breakdowns are printed: "Région administrative" (the 8
  administrative regions incl. Conakry -> region) and "Région naturelle"
  (Conakry + 4 natural regions -> natural_region).
* Table 8.2 (ANC visits) is transposed, by residence only (Urbain, Rural,
  Ensemble): the "4+" row is read directly.
* Table 10.3 (breastfeeding status) is by age only: exclusive breastfeeding is
  kept for the 0-1, 2-3, 4-5 month rows and the "0-5" row (emitted as Total).
* Table 9.3 prints "Tous les vaccins" (BCG, DTCoq3, Polio3, measles) ->
  fully_vaccinated_basic; there is no national-schedule column in this round.
* Table 9.8 (diarrhoea treatment) has ORS and zinc columns but no ORS+zinc.
* Table 7.4.1 covers currently married women only.
* HIV tables print "Ensemble 15-49" then a men-only "50-59" / "Ensemble 15-59"
  block: the first becomes the Total, the 15-59 block is dropped. 15.3 and
  15.5 repeat 15.4's national total; their Total rows are not emitted.
* MMR (Table 13.3) is read from its key-figure line "maternelle (RMM)3 724".
"""
from __future__ import annotations

import collections
import re

from indicators.health.parsers.dhs_report import HEADINGS as _BASE_HEADINGS
from indicators.health.parsers.dhs_report import (_FR_DECIMAL, Col, TableSpec, _group_lines,
                                                  _norm_heading, _table_pages, parse_table,
                                                  read_pdf_lines, to_frame)

SURVEY = "Guinea DHS 2012"
REFERENCE_PERIOD = "2012"
PERIOD = "2012"

HEADINGS = {
    "utilise un diu": "using_iud",
    "grossesse/allaitement": "maternity_status",
    "interview de la mère": "mother_interview_status",
    "grosseur à la naissance": "size_at_birth",
    "intervalle intergénésique en 3 mois": "birth_interval",
    "type de diarrhée": "diarrhoea_type",
    "combustible pour cuisiner": "cooking_fuel",
    "âge de la mère a la naissance de l'enfant": "mother_age",
    "région administrative": "region",
    "région naturelle": "natural_region",
    "quintile de bien-être économique": "wealth_quintile",
    "quintiles de bien-être économique": "wealth_quintile",
    "âge de la mère à la naissance": "mother_age",
    "âge de la mère à la naissance de l'enfant": "mother_age",
    "age de la mère à la naissance de l'enfant": "mother_age",
    "age de la mère à la naissance": "mother_age",
    "âge de l'enfant en mois": "age",
    "âge en mois": "age",
    "âge (en mois)": "age",
    "age en mois": "age",
    "consultations prénatales": "anc_visits",
    "visites prénatales": "anc_visits",
    "lieu d'accouchement": "place_of_delivery",
    "intervalle intergénésique précédent": "birth_interval",
    "intervalle intergénésique en mois": "birth_interval",
    "taille à la naissance": "size_at_birth",
    "nombre d'enfants": "children_ever_born",
    "nombre d'enfants vivants": "living_children",
    "ethnie": "ethnicity",
    "religion": "religion",
    "emploi (durant les 12 derniers mois)": "employment",
    "type d'union": "union_type",
    "nombre de fois que l'enquêté a dormi ailleurs au cours des 12 derniers mois": "times_away",
    "temps passé ailleurs au cours des 12 derniers mois": "time_away",
    "actuellement enceinte": "maternity_status",
    "soins prénatals pour la dernière naissance au cours des 3 dernières années": "anc_last_birth",
}
WRAPPED = {"soins prénatals dans un établissement de santé", "pas de présence de",
           "moyen ou plus gros que la", "mère non", "en surpoids/ obèse",
           "pas de soins prénatals/pas de naissance dans les"}

_LB5 = "Live births in the 5 years preceding the survey"
_WOMEN_LB5 = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_WOMEN_LB2 = "Women age 15-49 with a live birth in the 2 years preceding the survey (most recent birth)"
_LBW = "Live births in the 5 years preceding the survey with a reported birth weight"
_EBF = "Youngest children age 0-5 months living with their mother"
_MW = "Currently married women age 15-49"
_NMR10 = "Births in the 10-year period preceding the survey"
HIV_W = "Women age 15-49 tested for HIV"
HIV_M = "Men age 15-49 tested for HIV"
HIV_T = "Women and men age 15-49 tested for HIV"
MMR_POP = "Live births in the 7 years preceding the survey"


def _hiv(table, title, header_end=r"^(socio-économique|sociodémographique) VIH\b", **extra):
    # Femme: % VIH positif, Effectif | Homme: %, Effectif | Ensemble: %, Effectif
    kw = dict(age_group="15-49", header_end=header_end, **extra)
    return [
        TableSpec(table, title, 6, [Col(0, "hiv_prevalence", 1)], population=HIV_W, sex="female", **kw),
        TableSpec(table, title, 6, [Col(2, "hiv_prevalence", 3)], population=HIV_M, sex="male", **kw),
        TableSpec(table, title, 6, [Col(4, "hiv_prevalence", 5)], population=HIV_T, **kw),
    ]


SPECS = [
    # Any, Modern, Stér.fém, Pilule, DIU, Inj, Implants, Condom masc, MAMA, Autre mod., Trad.,
    # Rythme, Retrait, Autre, N'utilise pas, Total, Effectif (married women only)
    TableSpec("7.4.1", "Utilisation actuelle de la contraception par", 17,
              [Col(0, "contraceptive_prevalence_any", 16),
               Col(1, "contraceptive_prevalence_modern", 16)],
              population=_MW, sex="female", age_group="15-49"),
    # Non satisfaits (x3), satisfaits (x3), demande (x3), % satisfaite, % satisfaite moderne, N
    TableSpec("7.9.1", "Besoins et demande en matière de planification familiale des femmes actuellement", 12,
              [Col(10, "fp_demand_satisfied_modern", 11)],
              population=_MW, sex="female", age_group="15-49"),
    # (label carries the calendar period) NN, PNN, 1q0, 4q1, 5q0
    TableSpec("12.1", "Quotients de mortalité des enfants de moins", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 5-year period indicated", header_end=r"^précédé l",
              default_breakdown=("years_preceding_survey", "Nombre d'années ayant précédé l'enquête")),
    TableSpec("12.2", "Quotients de mortalité des enfants selon certaines caractéristiques socio", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population=_NMR10, header_end=r"^socio-économique\b"),
    TableSpec("12.3", "Quotients de mortalité des enfants selon certaines caractéristiques démo", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population=_NMR10, header_end=r"^démographique\b"),
    # Médecin, SF, Aide de santé, Infirmière, ATS, [Inf/SF/aide/ATS], Accoucheuse, ASC, Autre,
    # [Autre], Manquant, Pas de soins, Total, % formé, N femmes
    TableSpec("8.1", "Soins prénatals", 15,
              [Col(13, "anc_skilled_provider", 14)],
              population=_WOMEN_LB5, sex="female", age_group="15-49"),
    # Public, Privé, Maison, Autre, Manquant, Total, % établissement, N naissances
    TableSpec("8.5", "Lieu d", 8, [Col(6, "facility_delivery", 7)], population=_LB5),
    # Médecin, SF, Aide, Inf, ATS, [..], Matrone, Accoucheuse, Parents, Autre, [..], Personne,
    # Manquant, Total, % formé, % césarienne, N
    TableSpec("8.6", "Assistance durant l", 17,
              [Col(14, "skilled_birth_attendance", 16)], population=_LB5),
    # <4h, 4-23h, 1-2j, 3-6j, 7-41j, NSP, Pas de soins, Total, % 2 jours, N femmes
    TableSpec("8.7", "Moment où les premiers soins postnatals ont été dispensés à la mère", 10,
              [Col(8, "postnatal_check_mother_2days", 9)],
              population=_WOMEN_LB2, sex="female", age_group="15-49"),
    # <1h, 1-3h, 4-23h, 1-2j, 3-6j, NSP, Pas de soins, Total, % 2 jours, N naissances
    TableSpec("8.9", "Moment où les premiers soins postnatals ont été dispensés au nouveau", 10,
              [Col(8, "postnatal_check_newborn_2days", 9)],
              population="Most recent live births in the 2 years preceding the survey"),
    # Très petit, Plus petit, Moyen+, NSP, Total, % poids déclaré, N | % <2.5 kg, N
    TableSpec("9.1", "Taille et poids de l", 9, [Col(7, "low_birth_weight", 8)], population=_LBW),
    # BCG, DTC1-3, Polio0-3, Rougeole, Tous les vaccins, Fièvre jaune, Aucun, % carnet, N
    TableSpec("9.3", "Vaccinations selon certaines", 14,
              [Col(3, "vaccination_dtp3", 13), Col(8, "vaccination_mcv1", 13),
               Col(9, "fully_vaccinated_basic", 13)],
              population="Children age 12-23 months", age_group="12-23 months"),
    # % IRA, N enfants, % conseils/traitement, % antibiotiques, N avec IRA
    TableSpec("9.5", "Prévalence et traitement des symptômes d", 5,
              [Col(2, "ari_care_sought", 4)],
              population="Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # Conseils, SRO, SMR, SRO ou SMR, liquides augmentés, TRO ou liquides, Antibiotique,
    # Antimotilité, Zinc, IV, Remède, Manquant, Aucun, N avec diarrhée
    TableSpec("9.8", "Traitement de la diarrhée", 14,
              [Col(1, "diarrhoea_ors", 13), Col(8, "diarrhoea_zinc", 13)],
              population="Children under age 5 with diarrhoea in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # T/A: <-3, <-2, moyen | P/T: <-3, <-2, >+2, moyen | P/A: <-3, <-2, >+2, moyen | N
    TableSpec("10.1", "État nutritionnel des enfants", 12,
              [Col(1, "stunting", 11), Col(4, "wasting", 11), Col(5, "overweight", 11),
               Col(8, "underweight", 11)],
              population="Children under age 5 (de facto, measured)", age_group="0-59 months"),
    # Non allaités, Exclusif, +eau, +liquides, +autres laits, +compléments, Total, % allaités,
    # N derniers-nés, % biberon, N (rows 0-1, 2-3, 4-5; "0-5" -> Total)
    TableSpec("10.3", "Type d", 11,
              [Col(1, "exclusive_breastfeeding", 8)],
              population=_EBF, age_group="0-5 months", header_end=r"^Âge en mois\b",
              default_breakdown=("age", "Âge en mois")),
    # Anémie, légère, modérée, sévère, N
    TableSpec("10.7", "Prévalence de l", 5,
              [Col(0, "anaemia_children", 4)],
              population="Children age 6-59 months tested for anaemia", age_group="6-59 months"),
    TableSpec("10.11.1", "Prévalence de l", 5,
              [Col(0, "anaemia_women", 4)],
              population="Women age 15-49 tested for anaemia", sex="female", age_group="15-49"),
    # % any, % MII, % MIILDA, moy. x3, N ménages, % 1/2 pers. x3, N
    TableSpec("11.1", "Possession de moustiquaires", 11,
              [Col(1, "itn_household_ownership", 6)], population="Households"),
    # % any, % MII, % MIILDA, % MII ou PID, N enfants | ménages avec MII: % MII, N
    TableSpec("11.8", "Utilisation des moustiquaires par les enfants", 7,
              [Col(1, "itn_use_children", 4)],
              population="Children under age 5 who stayed in the household the night before the survey",
              age_group="0-59 months"),
    *_hiv("15.3", "Prévalence du VIH selon l", default_breakdown=("age", "Groupe d’âges")),
    *_hiv("15.4", "Prévalence du VIH selon certaines caractéristiques socio"),
    *_hiv("15.5", "Prévalence du VIH selon certaines caractéristiques sociodémo"),
]

# The engine's default header end also matches a CAPTION line that wraps at
# "caractéristiques sociodémographiques, Guinée 2012"; exclude the comma.
_HDR = r"^(background\s+)?characteristic\b|^(caract[ée]ristiques?\s+)?sociod[ée]mographiques?\b(?!,)"
_DEFAULT_HDR = TableSpec("", "", 0, []).header_end
for _s in SPECS:
    if _s.header_end == _DEFAULT_HDR:
        _s.header_end = _HDR

# Tables printing "Ensemble 15-49" then a men-only "50-59" / "Ensemble 15-59" block.
_TOTAL_1549 = [("15.3", "Prévalence du VIH selon l"),
               ("15.4", "Prévalence du VIH selon certaines caractéristiques socio"),
               ("15.5", "Prévalence du VIH selon certaines caractéristiques sociodémo")]
_DROP_TOTAL = {"15.3", "15.5"}
_NO_TOTAL = {"12.1", "12.2", "12.3"}   # printed without a Total row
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


def read_lines_rotated(path: str) -> list[list[str]]:
    """Engine lines, except pages whose text is drawn ROTATED on an unrotated
    page (landscape tables without /Rotate): those pages' words are turned
    back into reading order, words written in another direction (the
    horizontal running head) are dropped, and French numbers are handled as
    the engine does (thousands joined, decimal commas)."""
    import pymupdf
    pymupdf.TOOLS.mupdf_display_errors(False)
    pages = read_pdf_lines(path, lang="fr")
    with pymupdf.open(path) as doc:
        for i, p in enumerate(doc):
            if p.rotation:
                continue
            tp = p.get_textpage()
            ldir, dirs = {}, collections.Counter()
            for b in p.get_text("dict", textpage=tp)["blocks"]:
                for li, l in enumerate(b.get("lines", [])):
                    d = tuple(round(v) for v in l["dir"])
                    ldir[(b["number"], li)] = d
                    dirs[d] += sum(len(s["text"]) for s in l["spans"])
            tot = sum(dirs.values())
            main = max(dirs, key=dirs.get) if tot else None
            if main not in ((0, -1), (0, 1)) or dirs[main] <= tot / 2:
                continue
            H, W = p.rect.height, p.rect.width
            ws = [w for w in p.get_text("words", textpage=tp) if ldir.get((w[5], w[6])) == main]
            if main == (0, -1):      # text reads bottom-to-top
                ws = [(H - w[3], w[0], H - w[1], w[2], w[4]) for w in ws]
            else:                    # text reads top-to-bottom
                ws = [(w[1], W - w[2], w[3], W - w[0], w[4]) for w in ws]
            pages[i] = [_FR_DECIMAL.sub(r"\1.\2", l) for l in _group_lines(ws, merge_thousands=True)]
    return pages


_TITLE_AFTER_HEAD = re.compile(r"^[A-ZÀ-Þ][^\d]{0,60}? (Tableau \d+(?:\.\d+)+ [A-ZÀ-Þ].*)$")


def _footnote_markers(lines: list[str]) -> list[str]:
    """A footnote marker on its own line ("1") followed by the footnote text."""
    out = []
    for i, s in enumerate(lines):
        nxt = lines[i + 1] if i + 1 < len(lines) else ""
        if re.fullmatch(r"\d", s) and re.match(r"^[A-ZÀ-Þ]", nxt):
            s = "Note : " + s
        out.append(s)
    return out


def _line2012(s: str) -> str:
    m = _TITLE_AFTER_HEAD.match(s)
    if m:
        s = m.group(1)
    return _line(s)


def read_pages(local_path: str) -> list[list[str]]:
    pages = [_join_headings(_footnote_markers([_line2012(s) for s in p]))
             for p in read_lines_rotated(local_path)]
    for table, title in _TOTAL_1549:
        _edit_table(pages, table, title)
    _edit_ebf(pages, "10.3")
    return pages


def _anc4(pages):
    """Table 8.2 (transposed, by residence): the '4+' visits row and 'Effectif de femmes'."""
    pi, li = _table_pages(pages, TableSpec("8.2", "Nombre de visites prénatales", 1, []))[0]
    lines = pages[pi][li:]
    hdr = next(s for s in lines if s.startswith("et stade de la grossesse Urbain Rural Ensemble"))
    four = next(s for s in lines if s.startswith("4+ "))
    num = next(s for s in lines if s.startswith("Effectif de femmes "))
    v = [float(x) for x in four.split()[1:]]
    n = [float(x) for x in num.split()[3:]]
    if not (hdr and len(v) == 3 and len(n) == 3):
        raise ValueError(f"Table 8.2: unexpected layout {four!r} / {num!r}")
    cols = [("Urbain", "residence", "Milieu de résidence"),
            ("Rural", "residence", "Milieu de résidence"), ("Total", "total", "Total")]
    return [_rec("anc_4plus_visits", _WOMEN_LB5, val, "8.2", "T8.2:4plus", slug, label, bval,
                 sex="female", age_group="15-49", base=base)
            for (bval, slug, label), val, base in zip(cols, v, n)]


def _mmr(pages):
    """Table 13.3 key figure: 'maternelle (RMM)3 724' (per 100 000 live births).
    The title shares its line with the body text of the narrow text column
    ("... directes de mortalité Tableau 13.3 Mortalité maternelle"), so it is
    found by search rather than by _table_pages."""
    for pg in pages:
        if sum("...." in l for l in pg) >= 3:
            continue                      # table of contents
        idx = [i for i, l in enumerate(pg) if "Tableau 13.3 Mortalité maternelle" in l]
        if not idx:
            continue
        for s in pg[idx[0]:]:
            m = re.search(r"maternelle \(RMM\)\d?\s+(\d+)$", s)
            if m:
                return [_rec("maternal_mortality_ratio", MMR_POP, float(m.group(1)), "13.3",
                             "T13.3:mmr", sex="female", age_group="15-49",
                             unit="per_100000_live_births")]
    raise ValueError("Table 13.3: MMR line not found")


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
    recs = parse_specs(pages, SPECS) + _anc4(pages) + _mmr(pages)
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"guinea_dhs_2012": parse}
# Retained source + printed national totals, replayed by tests/test_offline.py.
SOURCE_FILE = ("Guinea", "guinea_dhs_2012_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_any", _MW): 5.6,
    ("contraceptive_prevalence_modern", _MW): 4.6,
    ("fp_demand_satisfied_modern", _MW): 15.8,
    ("anc_4plus_visits", _WOMEN_LB5): 56.6,
    ("vaccination_dtp3", "Children age 12-23 months"): 49.8,
    ("vaccination_mcv1", "Children age 12-23 months"): 61.8,
    ("fully_vaccinated_basic", "Children age 12-23 months"): 36.5,
    ("diarrhoea_ors", "Children under age 5 with diarrhoea in the 2 weeks preceding the survey"): 34.3,
    ("stunting", "Children under age 5 (de facto, measured)"): 31.2,
    ("exclusive_breastfeeding", _EBF): 20.5,
    ("itn_household_ownership", "Households"): 47.4,
    ("hiv_prevalence", HIV_W): 2.1,
    ("hiv_prevalence", HIV_M): 1.2,
    ("hiv_prevalence", HIV_T): 1.7,
    ("maternal_mortality_ratio", MMR_POP): 724.0,
}
