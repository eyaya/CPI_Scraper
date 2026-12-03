"""Mali DHS 2001 final report (CPS/MS and DNSI, with ORC Macro) -> tidy health rows.

Official name: "Enquête Démographique et de Santé au Mali 2001" (EDSM-III,
DHS-4), implemented by the Cellule de Planification et de Statistique du
Ministère de la Santé (CPS/MS) and the Direction Nationale de la Statistique
et de l'Informatique (DNSI, the national statistics office, now INSTAT);
ORC Macro (MEASURE DHS+) technical assistance; HIV testing with the INRSP.
Source: INSTAT's own copy (instat-mali.org/laravel-filemanager/files/shares/
pub/eds3-01_pub.pdf; see sources/mali_dhs_2001.yaml). French. Fieldwork
January - May 2001 -> period 2001, reference_period "2001".

Geography: 7 region rows (Kayes, Koulikoro, Sikasso, Ségou, Mopti,
Kidal/Gao/Tombouctou grouped, Bamako district) -> breakdown `region`.
Residence is printed Bamako / Autres villes / Ensemble urbain / Rural.

DHS-4 layout (very different from DHS-6/7/8), handled by the specs:
* Tables 8.1 (ANC provider), 8.5 (place of delivery) and 8.6 (assistance at
  delivery) print the distributions only, with NO "skilled provider" or
  "health facility" column: those topics are not emitted (never derived);
* ANC 4+ visits (Table 8.2) is printed by residence only, transposed: the
  "4 ou plus" row and "Effectif de femmes" are read directly;
* the mother's postnatal check (Table 8.8) is for the most recent
  NON-INSTITUTIONAL birth in the 5 years ("dans les deux jours");
* breastfeeding (Table 9.2) is for youngest children under three; its "<6
  mois" row is the national exclusive breastfeeding figure (-> total) and the
  "<2", "2-3", "4-5" rows are kept as the age breakdown;
* anthropometry (Table 9.14) uses the NCHS/CDC/WHO reference; no
  weight-for-height > +2 SD column (no overweight);
* ARI (Table 8.13): % taken to a health facility among children with ARI
  symptoms and/or fever (the table's own denominator);
* ORS (Table 8.19): "Sachets de SRO";
* NMR: Table 10.1 (by 5-year period; the table sits inside running text and
  is read with a regex: the "0-4" row is the national 5-year NMR), 10.2 and
  10.3 (10-year period, no Total row in 10.3). In 10.3 the NN column of the
  "Âge de la mère à la naissance" rows is a misprint (it repeats the
  birth-order NN values; NN + PNN does not give 1q0), so those rows are not
  emitted; the "Taille à la naissance" rows are 5-year rates in a 10-year
  table and are not emitted either;
* MMR (Table 11.4, direct sisterhood estimate, 0-6 years before the survey):
  "Taux de mortalité maternelle (TMM) 582" per 100,000 births, read with a
  regex (no CI printed);
* HIV (Chapter 15): men were tested at 15-59, so Table 15.2's men "Ensemble"
  is men 15-59 and the overall "Ensemble" is women 15-49 + men 15-59 (the
  50-59 row prints "-" for women). Table 15.3 (by region, no Total row) and
  the "Ensemble" row of Table 15.4 (urban / rural) are read as well.

NOT IN THIS ROUND: ANC from a skilled provider, skilled birth attendance,
facility delivery (see above); low birth weight (Table 8.7 prints birth
weight as a share of all births); ITN ownership / use (Table 8.14 prints any
mosquito net, not insecticide-treated nets); demand satisfied by modern
methods (Table 7.3 prints "% de demande satisfaite" by any method); zinc and
ORS+zinc; newborn postnatal check; overweight; health insurance; ANC 8+.

Report-specific handling (shared engine unchanged), in read_pages():
* landscape tables printed as rotated text on unrotated pages are re-read
  with word boxes turned upright (engine's _group_lines and French decimals);
* the DHS-4 rule lines ("_____") are dropped, except one that follows a data
  row, which ends the table (it is the table's closing rule); footnote
  markers printed alone on a line are dropped.
"""
from __future__ import annotations

import collections
import dataclasses
import re

from .dhs_report import (_FR_DECIMAL, Col, TableSpec, _group_lines, _table_pages, parse_table,
                         read_pdf_lines, to_frame)

SURVEY = "Mali DHS 2001"
REFERENCE_PERIOD = "2001"
PERIOD = "2001"

HEADINGS = {
    "âge à la naissance": "mother_age",
    "âge de l'enfant en mois": "age",
    "âge de l'enfant (mois)": "age",
    "âge des enfants en mois": "age",
    "sexe de l'enfant": "sex",
    "intervalle intergénésique en mois": "birth_interval",
    "intervalle avec la précédente": "birth_interval",
    "taille à la naissance": "size_at_birth",
    "niveau d'instruction de la mère": "education",
    "âge de la mère": "mother_age",
    "âge de la mère à la naissance": "mother_age",
    "enfants nés vivants": "children_ever_born",
    "statut de grossesse/ allaitement au sein": "maternity_status",
    "utilise le diu": "using_iud",
    "enfants des mères non enquêtées": "mother_interview_status",
}
WRAPPED = {"enfants des mères", "mère vivant dans", "mère ne vivant pas dans",
           "mère ne vivant pas dans le"}

_CMW = "Currently married women age 15-49"
_F = dict(sex="female", age_group="15-49")
_W5 = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_PNC = ("Women age 15-49 with a non-institutional live birth in the 5 years preceding the survey "
        "(most recent non-institutional birth)")
_CH = "Children age 12-23 months"
_ARI = "Children under age 5 with symptoms of ARI and/or fever in the 2 weeks preceding the survey"
_DIAR = "Children under age 5 with diarrhoea in the 2 weeks preceding the survey"
_EBF = "Youngest children under age 3 living with their mother"
_ANTH = "Children under age 5 (de facto, measured)"
_AN_CH = "Children age 6-59 months tested for anaemia"
_AN_W = "Women age 15-49 tested for anaemia"
_NMR10 = "Births in the 10-year period preceding the survey"
_NMR5 = "Births in the 5-year period indicated"
MMR_POP = "Live births in the 7 years preceding the survey"
HIV_W = "Women age 15-49 tested for HIV"
HIV_M = "Men age 15-59 tested for HIV"
HIV_T = "Women age 15-49 and men age 15-59 tested for HIV"
_HDR = r"^Caract[ée]ristique\b"


def _hiv(table, title, ncols, cols, **kw):
    pops = ((HIV_W, "female", "15-49"), (HIV_M, "male", "15-59"), (HIV_T, "total", "Total"))
    return [TableSpec(table, title, ncols, [Col(c, "hiv_prevalence", b)], population=p, sex=s,
                      age_group=a, **kw) for (c, b), (p, s, a) in zip(cols, pops)]


SPECS = [
    # Any, any modern, pill, IUD, inj, diaphragm, foam, F.condom, M.condom, F.steril, implants,
    # any trad, LAM, periodic abst., withdrawal, folk, not using, Total, N
    TableSpec("5.5", "Utilisation actuelle de la contraception par", 19,
              [Col(0, "contraceptive_prevalence_any", 18),
               Col(1, "contraceptive_prevalence_modern", 18)], population=_CMW, **_F),
    # NN, PNN, 1q0, 4q1, 5q0 (10-year period)
    TableSpec("10.2", "Mortalité des enfants par caractéristiques socio-économiques", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")], population=_NMR10),
    TableSpec("10.3", "Mortalité des enfants par caractéristiques socio-démographiques", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")], population=_NMR10),
    # Within 2 days, 3-6 days, 7-41 days, DK, no PNC, Total, N women
    TableSpec("8.8", "Soins postnatals", 7, [Col(0, "postnatal_check_mother_2days", 6)],
              population=_PNC, **_F),
    # BCG, DTC1-3, polio0-3, measles, all, none, % card, N
    TableSpec("8.11", "Vaccinations selon les caractéristiques", 13,
              [Col(3, "vaccination_dtp3", 12), Col(8, "vaccination_mcv1", 12),
               Col(9, "fully_vaccinated_basic", 12)], population=_CH, age_group="12-23 months"),
    # % ARI, % fever, N children, % taken to facility, N with ARI and/or fever
    TableSpec("8.13", "Prévalence et traitement des infections respiratoires", 5,
              [Col(3, "ari_care_sought", 4)], population=_ARI, age_group="0-59 months"),
    # Facility, ORS, RHS, ORS or RHS, more fluids, ORT or more fluids, pills/syrup, injection,
    # IV, home remedy/other, none, N
    TableSpec("8.19", "Traitement de la diarrhée", 12, [Col(1, "diarrhoea_ors", 11)],
              population=_DIAR, age_group="0-59 months"),
    # Not bf, excl., +water, +water-based liquids/juice, +other milk, +complementary, Total,
    # N youngest, % bottle, N children
    TableSpec("9.2", "Type d", 10, [Col(1, "exclusive_breastfeeding", 7)], population=_EBF,
              age_group="0-5 months", header_end=r"^en mois au sein",
              default_breakdown=("age", "Âge en mois")),
    # Any, mild, moderate, severe, N
    TableSpec("9.10", "Prévalence de l", 5, [Col(0, "anaemia_children", 4)], population=_AN_CH,
              age_group="6-59 months"),
    TableSpec("9.11", "Prévalence de l", 5, [Col(0, "anaemia_women", 4)], population=_AN_W, **_F),
    # HAZ <-3, <-2 | WHZ <-3, <-2 | WAZ <-3, <-2 | N
    TableSpec("9.14", "État nutritionnel des enfants", 7,
              [Col(1, "stunting", 6), Col(3, "wasting", 6), Col(5, "underweight", 6)],
              population=_ANTH, age_group="0-59 months"),
    # Women: N, % | Men: N, % | Total: N, %
    *_hiv("15.2", "Taux de séroprévalence par âge", 6, ((1, 0), (3, 2), (5, 4)),
          header_end=r"^d.âges Effectif", default_breakdown=("age", "Groupe d'âges")),
    *_hiv("15.3", "Taux de séroprévalence par région", 6, ((1, 0), (3, 2), (5, 4)),
          header_end=r"^Région Effectif", default_breakdown=("region", "Région")),
]
SPECS = [s if s.header_end != TableSpec("", "", 0, []).header_end else
         dataclasses.replace(s, header_end=_HDR) for s in SPECS]

_NO_TOTAL = {"10.3", "15.3"}
_EBF_AGES = {"<2", "2-3", "4-5"}


# ------------------------------------------------------------ page reading
def _rotated_pages(path: str, pages: list[list[str]]) -> None:
    """Re-read pages whose text runs bottom-to-top / top-to-bottom on an
    unrotated page; only words on the dominant rotated lines are kept."""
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
            d = n.most_common(1)[0][0] if n else None
            if d not in ((0, -1), (0, 1)):
                continue
            h, wd = p.rect.height, p.rect.width
            if d == (0, -1):
                ws = [(h - w[3], w[0], h - w[1], w[2], w[4]) for w in words
                      if dirs.get((w[5], w[6])) == d]
            else:
                ws = [(w[1], wd - w[2], w[3], wd - w[0], w[4]) for w in words
                      if dirs.get((w[5], w[6])) == d]
            pages[i] = [_FR_DECIMAL.sub(r"\1.\2", s) for s in _group_lines(ws, merge_thousands=True)]


_RULE = re.compile(r"^[_\s—–-]{5,}$")
_TOK = r"(?:\(?-?\d[\d.,]*\)?|NA|na|\*|-)"
_ENDS_NUM = re.compile(rf"(?:^|\s){_TOK} {_TOK}$")   # a data row ends in two numbers


def _clean(lines: list[str]) -> list[str]:
    """Drop rule lines and lone footnote markers; a rule right after a data
    row is the table's closing rule and becomes a Note line (ends the table)."""
    out: list[str] = []
    for s in lines:
        if _RULE.match(s):
            if out and _ENDS_NUM.search(out[-1]):
                out.append("Note : (fin du tableau)")
            continue
        if re.fullmatch(r"\d{1,2}|[a-z]", s.strip()):
            continue
        if out and _ENDS_NUM.search(out[-1]) and len(s) > 75 and not _ENDS_NUM.search(s):
            out.append("Note : (fin du tableau)")   # running text right after a table
        out.append(s)
    return out


def read_pages(local_path: str) -> list[list[str]]:
    pages = read_pdf_lines(local_path, lang="fr")
    _rotated_pages(local_path, pages)
    pages = [_clean(p) for p in pages]
    for p in pages:     # "Enfants des mères (/) enquêtées" is a row printed without its heading
        for i in range(len(p) - 1, 0, -1):
            if p[i - 1] == "Enfants des mères" and p[i].startswith("enquêtées "):
                p.insert(i - 1, "Statut d'interview de la mère")
            elif p[i].startswith("Enfants des mères enquêtées "):
                p.insert(i, "Statut d'interview de la mère")
            elif p[i - 1] == "Gao/Kidal/" and p[i].startswith("Tombouctou "):
                p[i - 1:i + 1] = ["Gao/Kidal/" + p[i]]     # region name wrapped at its slash
    # Table 15.2: the 50-59 row prints "-" for women
    for p in pages:
        for i, s in enumerate(p):
            if re.match(r"^50-59 - \d", s):
                p[i] = s.replace(" - ", " na na ", 1)   # women: no N, no %
    return pages


# ------------------------------------------------------------ custom tables
def _rec(topic, population, value, table, code, breakdown="total", label="Total", bval="Total",
         sex="total", age_group="Total", unit="percent", base=None, flag=""):
    return {"topic": topic, "population": population, "sex": sex, "age_group": age_group,
            "breakdown": breakdown, "breakdown_label": label, "breakdown_value": bval,
            "geography": "Total country", "value": value, "unit": unit, "ci_low": None,
            "ci_high": None, "base_n": base, "flag": flag, "table_ref": f"Table {table}",
            "series_code": code}


def _anc4(pages):
    """Table 8.2 (transposed, by residence): the '4 ou plus' row and 'Effectif de femmes'."""
    pi, li = _table_pages(pages, TableSpec("8.2", "Nombre de visites prénatales", 1, []))[0]
    lines = pages[pi][li:]
    four = next(s for s in lines if s.startswith("4 ou plus "))
    num = next(s for s in lines if s.startswith("Effectif de femmes "))
    v = [float(x) for x in four.split()[3:]]
    n = [float(x) for x in num.split()[3:]]
    if not (len(v) == 5 and len(n) == 5):
        raise ValueError(f"Table 8.2: unexpected layout {four!r} / {num!r}")
    cols = [("Bamako", "residence", "Milieu de résidence"),
            ("Autres villes", "residence", "Milieu de résidence"),
            ("Ensemble urbain", "residence", "Milieu de résidence"),
            ("Rural", "residence", "Milieu de résidence"), ("Total", "total", "Total")]
    return [_rec("anc_4plus_visits", _W5, val, "8.2", "T8.2:4plus", slug, label, bval,
                 base=base, **_F) for (bval, slug, label), val, base in zip(cols, v, n)]


def _nmr_periods(pages):
    """Table 10.1 sits inside running text: rows '0-4 57.1 56.4 113.4 130.5 229.1'."""
    for p in pages:
        if not any("Tableau 10.1 Mortalité des enfants de moins de cinq ans" in s for s in p) \
                or sum(". . . ." in s for s in p) >= 3:
            continue
        out = []
        for s in p:
            m = re.search(r"(?:^|\s)(0-4|5-9|10-14) (\d+\.\d) \d+\.\d \d+\.\d \d+\.\d \d+\.\d$", s)
            if m:
                out.append(_rec("neonatal_mortality_rate", _NMR5, float(m.group(2)), "10.1",
                                "T10.1:c0", "years_preceding_survey",
                                "Nombre d'années précédant l'enquête", m.group(1),
                                unit="per_1000_live_births"))
        if [r["breakdown_value"] for r in out] == ["0-4", "5-9", "10-14"]:
            return out
    raise ValueError("Table 10.1: period rows not found")


def _mmr(pages):
    """Table 11.4: 'Taux de mortalité maternelle (TMM)1 582' (per 100,000 births, 0-6 years)."""
    pi, li = _table_pages(pages, TableSpec("11.4", "Estimation directe de la mortalité maternelle", 1, []))[0]
    for s in pages[pi][li:]:
        m = re.match(r"^Taux de mortalité maternelle \(TMM\)\d?\s+(\d+)$", s)
        if m:
            return [_rec("maternal_mortality_ratio", MMR_POP, float(m.group(1)), "11.4",
                         "T11.4:mmr", unit="per_100000_live_births", **_F)]
    raise ValueError("Table 11.4: MMR line not found")


def _hiv_residence(pages):
    """Table 15.4 'Ensemble' row: urban women, men, total, N | rural women, men, total, N."""
    pi, li = _table_pages(pages, TableSpec("15.4", "Taux de séroprévalence par milieu", 1, []))[0]
    for s in pages[pi][li:]:
        m = re.match(r"^Ensemble((?: [\d.]+){8})$", s)
        if m:
            v = [float(x) for x in m.group(1).split()]
            out = []
            for off, lab in ((0, "Milieu urbain"), (4, "Milieu rural")):
                for k, (pop, sex, age) in enumerate(((HIV_W, "female", "15-49"),
                                                     (HIV_M, "male", "15-59"),
                                                     (HIV_T, "total", "Total"))):
                    out.append(_rec("hiv_prevalence", pop, v[off + k], "15.4", f"T15.4:c{off + k}",
                                    "residence", "Milieu de résidence", lab, sex=sex,
                                    age_group=age, base=v[off + 3] if k == 2 else None))
            return out
    raise ValueError("Table 15.4: Ensemble row not found")


def parse_specs(pages, specs) -> list[dict]:
    recs = []
    for spec in specs:
        got = parse_table(pages, spec, HEADINGS, WRAPPED)
        if spec.table not in _NO_TOTAL:
            pops = {r["population"] for r in got}
            done = {r["population"] for r in got if r["breakdown"] == "total"}
            if pops - done:
                raise ValueError(f"Table {spec.table}: no Total row for {sorted(pops - done)}")
        if spec.table == "10.3":
            got = [r for r in got if r["breakdown"] not in ("mother_age", "size_at_birth")]
        if spec.table == "9.2":
            keep = []
            for r in got:
                if r["breakdown_value"] == "<6 mois":
                    r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total",
                             age_group="0-5 months")
                    keep.append(r)
                elif r["breakdown_value"] in _EBF_AGES:
                    keep.append(r)
            got = keep
        recs.extend(got)
    return recs


def parse(local_path: str):
    pages = read_pages(local_path)
    recs = (parse_specs(pages, SPECS) + _anc4(pages) + _nmr_periods(pages) + _mmr(pages)
            + _hiv_residence(pages))
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"mali_dhs_2001": parse}
SOURCE_FILE = ("Mali", "mali_dhs_2001_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_any", _CMW): 8.1,
    ("contraceptive_prevalence_modern", _CMW): 5.7,
    ("anc_4plus_visits", _W5): 29.9,
    ("postnatal_check_mother_2days", _PNC): 9.8,
    ("vaccination_dtp3", _CH): 39.6,
    ("vaccination_mcv1", _CH): 48.7,
    ("fully_vaccinated_basic", _CH): 28.7,
    ("ari_care_sought", _ARI): 42.8,
    ("diarrhoea_ors", _DIAR): 12.0,
    ("exclusive_breastfeeding", _EBF): 25.1,
    ("anaemia_children", _AN_CH): 82.8,
    ("anaemia_women", _AN_W): 62.7,
    ("stunting", _ANTH): 38.2,
    ("wasting", _ANTH): 10.6,
    ("underweight", _ANTH): 33.2,
    ("neonatal_mortality_rate", _NMR10): 68.1,
    ("hiv_prevalence", HIV_W): 2.0,
    ("hiv_prevalence", HIV_M): 1.3,
    ("hiv_prevalence", HIV_T): 1.7,
    ("maternal_mortality_ratio", MMR_POP): 582.0,
}
