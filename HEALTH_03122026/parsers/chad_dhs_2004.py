"""Chad DHS 2004 final report (INSEED, with ORC Macro) -> tidy health rows.

Official name: "Enquête Démographique et de Santé, Tchad 2004" (EDST-II,
DHS-4), implemented by the Institut National de la Statistique, des Études
Économiques et Démographiques (INSEED, the national statistics office;
"INSEED predecessor" structures of the Ministère de la Planification); ORC
Macro (MEASURE DHS) technical assistance. No HIV or anaemia testing.
SOURCE IS THE DHS PROGRAM (ICF) COPY, FR170 - a fallback: INSEED's own
domains (inseed.td, inseed-tchad.org) hold only the 1996-97 EDST-I report,
the EDST-II preliminary report and key-indicator sheet, and the 2014-15
EDS-MICS (Internet Archive CDX search of all archived PDFs on both hosts,
Nov 2026). See sources/chad_dhs_2004.yaml. French. Fieldwork
July 2004 - January 2005 -> period 2004, reference_period "2004/05".

Geography: the report prints 8 survey ZONES (groups of préfectures; Zone 1 =
N'Djaména) -> breakdown `zone` (not `region`: they are not admin units).
Residence is printed N'Djaména / Autres Villes / Ensemble urbain / Rural.

DHS-4 tables used:
* 5.5.1 CPR (currently married women);
* 9.1 ANC from "l'ensemble du personnel formé" (doctor, nurse, midwife,
  matrone / trained TBA, as the report defines it), most recent birth in 5
  years; 9.2 ANC 4+ (by residence only, transposed and printed beside
  running text: the page is re-read keeping the table's column);
* 9.7 facility delivery ("Établissement de santé" column); 9.8 skilled
  attendance ("Ensemble du personnel formé"); live births in 5 years;
* 9.13 vaccinations; 9.15 ARI care sought (half-width table beside running
  text, re-read); 9.20 ORS (sachets);
* 12.2 exclusive breastfeeding (youngest children under three; "<6" row =
  the national figure, "<2", "2-3", "4-5" rows kept as the age breakdown);
* 12.5 nutrition (NCHS/CDC/WHO reference; no overweight column);
* 13.1 NMR by period; 13.2 / 13.3 NMR 10-year (the 13.3 "Taille à la
  naissance" rows are 5-year rates in a 10-year table: not emitted);
* 14.4 MMR (direct sisterhood estimate, 0-6 years, "Taux de mortalité
  maternelle (TMM) 1099", no CI).

NOT IN THIS ROUND: HIV prevalence and anaemia (not tested in EDST-II); ITN
(Table 9.17 prints any mosquito net, treated or not); mother's postnatal
check within 2 days (Table 9.11 prints "au cours des 7 jours suivant la
naissance" only); low birth weight (Table 9.10 prints birth weight as a share
of ALL births); demand satisfied by modern methods (Table 7.5 prints "% de
demande satisfaite" by any method); zinc and ORS+zinc; newborn postnatal
check; overweight; health insurance; ANC 8+; fully vaccinated per national
schedule. Table 5.5.2 (men's contraceptive use) is not a house topic.
"""
from __future__ import annotations

import collections
import dataclasses
import re

from .dhs_report import HEADINGS as _BASE_HEADINGS
from .dhs_report import (_FR_DECIMAL, Col, TableSpec, _group_lines, _norm_heading, _table_pages,
                         parse_table, read_pdf_lines, to_frame)

SURVEY = "Chad DHS 2004"
REFERENCE_PERIOD = "2004/05"
PERIOD = "2004"

HEADINGS = {
    "enfants des mères non enquêtées": "mother_interview_status",
    "enfants de mère non enquêtée": "mother_interview_status",
    "état nutritionnel de la mère": "mother_nutritional_status",
    "âge de la mère": "mother_age",
    "intervalle intergénésique en mois": "birth_interval",
    "quintile de bien-être": "wealth_quintile",
    "quintile de bien- être économique": "wealth_quintile",
    "zone": "zone",
    "résidence": "residence",
    "âge de la mère à la naissance de l'enfant": "mother_age",
    "âge des enfants en mois": "age",
    "âge en mois": "age",
    "âge de l'enfant en mois": "age",
    "niveau d'instruction de la mère": "education",
    "quintile de bien-être économique": "wealth_quintile",
    "sexe de l'enfant": "sex",
    "taille à la naissance": "size_at_birth",
}
WRAPPED = {"mère vivant dans le", "mère ne vivant pas dans le", "enfants des mères"}

_CMW = "Currently married women age 15-49"
_F = dict(sex="female", age_group="15-49")
_W5 = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_LB5 = "Live births in the 5 years preceding the survey"
_PNC = ("Women age 15-49 with a non-institutional live birth in the 5 years preceding the survey "
        "(most recent non-institutional birth)")
_LBW = "Live births in the 5 years preceding the survey with a reported birth weight"
_CH = "Children age 12-23 months"
_ARI = "Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey"
_DIAR = "Children under age 5 with diarrhoea in the 2 weeks preceding the survey"
_HH = "Households"
_ITN_CH = "Children under age 5 who stayed in the household the night before the survey"
_EBF = "Youngest children under age 3 living with their mother"
_ANTH = "Children under age 5 (de facto, measured)"
_AN_CH = "Children age 6-59 months tested for anaemia"
_AN_W = "Women age 15-49 tested for anaemia"
_NMR10 = "Births in the 10-year period preceding the survey"
_NMR5 = "Births in the 5-year period indicated"
MMR_POP = "Live births in the 7 years preceding the survey"
HIV_W = "Women age 15-49 tested for HIV"
HIV_M = "Men age 15-49 tested for HIV"
HIV_T = "Women and men age 15-49 tested for HIV"
_HDR = r"^sociod[ée]mographique\b"
_NMR = dict(unit="per_1000_live_births")


def _hiv(table, title, ncols, cols, **kw):
    pops = ((HIV_W, "female"), (HIV_M, "male"), (HIV_T, "total"))
    return [TableSpec(table, title, ncols, [Col(c, "hiv_prevalence", b)], population=p, sex=s,
                      age_group="15-49", **kw) for (c, b), (p, s) in zip(cols, pops)]


SPECS = [
    # Any, any modern, F.steril, pill, IUD, inj, M.condom, other modern, any trad, abstinence,
    # other trad, not using, Total, N
    TableSpec("5.5.1", "Utilisation actuelle de la contraception par", 14,
              [Col(0, "contraceptive_prevalence_any", 13),
               Col(1, "contraceptive_prevalence_modern", 13)], population=_CMW, **_F),
    # Doctor, nurse, midwife, matrone/trained TBA, % all trained, other, no one, Total, N
    TableSpec("9.1", "Soins prénatals", 9, [Col(4, "anc_skilled_provider", 8)], population=_W5,
              **_F),
    # Health facility, home, other/ND, Total, N
    TableSpec("9.7", "Lieu d", 5, [Col(0, "facility_delivery", 4)], population=_LB5),
    # Doctor, nurse, midwife, matrone, % all trained, TBA, relative/other/no one, ND, Total, N
    TableSpec("9.8", "Assistance lors de l", 10, [Col(4, "skilled_birth_attendance", 9)],
              population=_LB5),
    # BCG, DTC1-3, polio0-3, measles, all, none, YF, % card, N
    TableSpec("9.13", "Vaccinations selon les caractéristiques", 14,
              [Col(3, "vaccination_dtp3", 13), Col(8, "vaccination_mcv1", 13),
               Col(9, "fully_vaccinated_basic", 13)], population=_CH, age_group="12-23 months"),
    # % ARI, N children, % taken to a health provider, N with ARI
    TableSpec("9.15", "Prévalence et traitement des Infections", 4, [Col(2, "ari_care_sought", 3)],
              population=_ARI, age_group="0-59 months"),
    # Consulted, ORS, RHS, ORS or RHS, more fluids, ORT or more fluids, pills/syrup, injection,
    # home remedy/other, no treatment, N
    TableSpec("9.20", "Traitement de la diarrhée", 11, [Col(1, "diarrhoea_ors", 10)],
              population=_DIAR, age_group="0-59 months"),
    # Not bf, excl., +water, +other liquids, +complementary, Total, N youngest, % bottle, N
    TableSpec("12.2", "Type d", 9, [Col(1, "exclusive_breastfeeding", 6)], population=_EBF,
              age_group="0-5 months", header_end=r"^mois actuellement exclusif",
              default_breakdown=("age", "Âge en mois")),
    # HAZ <-3, <-2 | WHZ <-3, <-2 | WAZ <-3, <-2 | N
    TableSpec("12.5", "État nutritionnel des enfants", 7,
              [Col(1, "stunting", 6), Col(3, "wasting", 6), Col(5, "underweight", 6)],
              population=_ANTH, age_group="0-59 months"),
    # (label = years before the survey + calendar period) NN, PNN, 1q0, 4q1, 5q0
    TableSpec("13.1", "Taux de mortalité des enfants de moins de cinq ans", 5,
              [Col(0, "neonatal_mortality_rate", **_NMR)], population=_NMR5,
              header_end=r"^l.enquête Période",
              default_breakdown=("years_preceding_survey", "Nombre d'années précédant l'enquête")),
    TableSpec("13.2", "Taux de mortalité des enfants selon certaines caractéristiques", 5,
              [Col(0, "neonatal_mortality_rate", **_NMR)], population=_NMR10,
              header_end=r"^sociodémographique \(NN\)"),
    TableSpec("13.3", "Taux de mortalité des enfants selon certaines caractéristiques démo", 5,
              [Col(0, "neonatal_mortality_rate", **_NMR)], population=_NMR10,
              header_end=r"^démographique \(NN\)"),
]
SPECS = [s if s.header_end != TableSpec("", "", 0, []).header_end else
         dataclasses.replace(s, header_end=_HDR) for s in SPECS]

_NO_TOTAL = {"12.2", "13.1", "13.2", "13.3"}
_DROP = {"13.3": lambda r: r["breakdown"] == "size_at_birth"}


# ------------------------------------------------------------ page reading
def _n_rows(lines: list[str]) -> int:
    """Lines that look like table rows (a label and at least four numbers)."""
    return sum(bool(re.search(r"\D (?:\(?-?\d[\d.]*\)? ){3}\(?-?\d[\d.]*\)?$", s)) for s in lines)


def _rotated_pages(path: str, pages: list[list[str]]) -> None:
    """Re-read landscape pages: /Rotate pages (word boxes turned by the page's
    rotation matrix; MuPDF's own order reads them column by column here), and
    pages whose text runs bottom-to-top / top-to-bottom on an unrotated page
    (only words on the dominant rotated lines are kept, so horizontal running
    titles and page footers do not interleave with the rows)."""
    import pymupdf
    with pymupdf.open(path) as doc:
        for i, p in enumerate(doc):
            if p.rotation:
                # /Rotate pages: word boxes turned into the page's display orientation
                m = p.rotation_matrix
                ws = []
                for w in p.get_text("words"):
                    r = pymupdf.Rect(w[:4]) * m
                    ws.append((r.x0, r.y0, r.x1, r.y1, w[4]))
                turned = [_FR_DECIMAL.sub(r"\1.\2", s) for s in _group_lines(ws, merge_thousands=True)]
                # MuPDF's own order is right for some reports and column by column for
                # others: keep the reading in which a table title is a line of its own,
                # else the one with more table rows
                titled = [any(re.match(r"^Tableau \d+\.\d", s) for s in pg)
                          for pg in (pages[i], turned)]
                if titled == [False, True] or (titled[0] == titled[1]
                                               and _n_rows(turned) > _n_rows(pages[i])):
                    pages[i] = turned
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


def _column_pages(path: str, pages: list[list[str]], titles) -> None:
    """Half-width tables printed beside a column of running text: re-read the
    page keeping only the words right of the table title's left edge."""
    import pymupdf
    with pymupdf.open(path) as doc:
        for title in titles:
            hit = None
            for i, pg in enumerate(pages):
                if sum(". . . ." in s or "...." in s for s in pg) < 3 and any(title in s for s in pg):
                    hit = i
            if hit is None:
                raise ValueError(f"{title!r} not found")
            p = doc[hit]
            words = p.get_text("words")
            toks = title.split()
            x0 = next(w[0] for k, w in enumerate(words)
                      if w[4] == toks[0] and k + 1 < len(words) and words[k + 1][4] == toks[1])
            ws = [w[:5] for w in words if w[0] >= x0 - 2]
            pages[hit] = [_FR_DECIMAL.sub(r"\1.\2", s) for s in _group_lines(ws, merge_thousands=True)]


_RULE = re.compile(r"^[_\s—–-]{5,}$")
_TOK = r"(?:\(?-?\d[\d.,]*\)?|NA|na|\*|-)"
_ENDS_NUM = re.compile(rf"(?:^|\s){_TOK} {_TOK}$")   # a data row ends in two numbers


def _clean(lines: list[str]) -> list[str]:
    """Drop rule lines ("_____") and lone footnote markers; a rule right after
    a data row is the table's closing rule, and running text right after a
    data row ends the table: both become a Note line."""
    out: list[str] = []
    for s in lines:
        if _RULE.match(s):
            if out and _ENDS_NUM.search(out[-1]):
                out.append("Note : (fin du tableau)")
            continue
        if re.fullmatch(r"\d{1,2}|[a-z]", s.strip()):
            continue
        m = re.fullmatch(r"(\D+?)((?: (?:[\d.]+|-))+)", s)
        if m and " -" in m.group(2) and re.search(r"\d", m.group(2)):
            # "-" = not applicable / not computed, among a row's figures
            s = m.group(1) + re.sub(r" -(?= |$)", " na", m.group(2))
        if (s.startswith("Graphique ") or re.match(r"^[A-Za-z]{2,6} ?= [A-Z]", s)
                or re.match(r"^(\( ?\)|\*) ?=? ?[A-Z]", s)):   # "( ) Basé sur ..." legends
            out.append("Note : (fin du tableau)")   # a chart title or an abbreviation legend
        if out and _ENDS_NUM.search(out[-1]) and len(s) > 75 and not _ENDS_NUM.search(s):
            out.append("Note : (fin du tableau)")
        out.append(s)
    return out


def _suite(pages: list[list[str]]) -> None:
    """A continuation page that repeats the table title verbatim (no "suite")
    would be taken for the table itself: mark it as a continuation."""
    for i in range(1, len(pages)):
        prev = {s for s in pages[i - 1] if re.match(r"^Tableau \d+\.\d+(\.\d+)? \S", s)}
        for k, s in enumerate(pages[i]):
            if s in prev:
                tid = s.split()[1]
                pages[i][k] = f"Tableau {tid} (suite)"


def _rec(topic, population, value, table, code, breakdown="total", label="Total", bval="Total",
         sex="total", age_group="Total", unit="percent", base=None, flag="", lo=None, hi=None):
    return {"topic": topic, "population": population, "sex": sex, "age_group": age_group,
            "breakdown": breakdown, "breakdown_label": label, "breakdown_value": bval,
            "geography": bval if breakdown == "region" else "Total country", "value": value,
            "unit": unit, "ci_low": lo, "ci_high": hi, "base_n": base, "flag": flag,
            "table_ref": f"Table {table}", "series_code": code}


def _parse_specs(pages, specs, no_total=(), drop=None) -> list[dict]:
    """parse_table per spec, with a guard (every population a table emits must
    reach its Total row, unless the table prints none) and per-table row
    filters `drop` = {table: predicate(record) -> True to drop}."""
    recs = []
    for spec in specs:
        got = parse_table(pages, spec, HEADINGS, WRAPPED)
        if spec.table not in no_total:
            pops = {r["population"] for r in got}
            done = {r["population"] for r in got if r["breakdown"] == "total"}
            if pops - done:
                raise ValueError(f"Table {spec.table}: no Total row for {sorted(pops - done)}")
        if drop and spec.table in drop:
            got = [r for r in got if not drop[spec.table](r)]
        recs.extend(got)
    return recs


def _ebf_rows(recs, table, total_label, ages):
    """Breastfeeding-by-age table: keep the 0-5 month age rows; the "<6 mois"
    (or equivalent) row is the national figure."""
    out = []
    for r in recs:
        if r["table_ref"] != f"Table {table}":
            out.append(r)
        elif r["breakdown_value"] == total_label:
            r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total",
                     geography="Total country", age_group="0-5 months")
            out.append(r)
        elif r["breakdown_value"] in ages:
            out.append(r)
    return out


def _join_headings(lines: list[str]) -> list[str]:
    """A heading wrapped over lines whose leading part is itself a known
    heading ("Âge de la mère à la naissance" / "de l'enfant") would be taken
    as the short heading, leaving the rest as an unread line: join the parts
    (no numbers in any) when the joined text is a known heading too."""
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


def _fix_split_rows(lines: list[str]) -> list[str]:
    """A Total row whose label and last column(s) sit a little off its other
    figures comes out as two lines ("Ensemble 3689" / "21.4 49.8 10.0 81.2"):
    join them back in column order."""
    out: list[str] = []
    i = 0
    while i < len(lines):
        s = lines[i]
        m = re.fullmatch(r"(Ensemble) ((?:[\d.]+ )*\d+)", s)
        if m and i + 1 < len(lines) and re.fullmatch(r"[\d.]+(?: [\d.]+)+", lines[i + 1]):
            out.append(f"{m.group(1)} {lines[i + 1]} {m.group(2)}")
            i += 2
            continue
        out.append(s)
        i += 1
    return out


def _interview_heading(lines: list[str]) -> list[str]:
    """"Enfants des mères enquêtées <figures>" is a row printed without a
    heading of its own (it would fall under the previous group, e.g. the
    mother's age): give it the mother's-interview-status heading."""
    out: list[str] = []
    for k, s in enumerate(lines):
        nxt = lines[k + 1] if k + 1 < len(lines) else ""
        if (re.match(r"^Enfants? d(?:es|e) mères? enquêtées? [\d(]", s)
                or (re.fullmatch(r"Enfants? d(?:es|e) mères?", s) and re.match(r"^enquêtées? [\d(]", nxt))):
            out.append("Statut d'interview de la mère")
        out.append(s)
    return out


def read_pages(local_path: str) -> list[list[str]]:
    pages = read_pdf_lines(local_path, lang="fr")
    _rotated_pages(local_path, pages)
    _column_pages(local_path, pages, ["Tableau 9.2 Nombre de visites",
                                      "Tableau 9.15 Prévalence et traitement"])
    # this report prints thousands with a point ("1.607" children): no table read here has
    # figures with three decimals, so a point followed by exactly 3 digits is a thousands mark
    pages = [[re.sub(r"(?<![\d.])(\d{1,3})\.(\d{3})(?![\d.])", r"\1\2", s) for s in p] for p in pages]
    pages = [_interview_heading(_join_headings(_fix_split_rows(_clean(p)))) for p in pages]
    _suite(pages)
    return pages


# ------------------------------------------------------------ custom tables
def _anc4(pages):
    """Table 9.2 (transposed, by residence): the '4+' row and 'Effectif de femmes'."""
    pi, li = _table_pages(pages, TableSpec("9.2", "Nombre de visites prénatales", 1, []))[0]
    lines = pages[pi][li:]
    four = next(s for s in lines if s.startswith("4+ "))
    num = next(s for s in lines if s.startswith("Effectif "))
    v = [float(x) for x in four.split()[1:]]
    n = [float(x) for x in num.split()[1:]]
    if not (len(v) == 3 and len(n) == 3):
        raise ValueError(f"Table 9.2: unexpected layout {four!r} / {num!r}")
    cols = [("Urbain", "residence", "Résidence"),
            ("Rural", "residence", "Résidence"), ("Total", "total", "Total")]
    return [_rec("anc_4plus_visits", _W5, val, "9.2", "T9.2:4plus", slug, label, bval,
                 base=base, **_F) for (bval, slug, label), val, base in zip(cols, v, n)]


def _mmr(pages):
    """Table 14.4: 'Taux de mortalité' / 'maternelle (TMM)1 1099' (per 100,000 births, 0-6 years)."""
    pi, li = _table_pages(pages, TableSpec("14.4", "Estimation directe de la mortalité maternelle", 1, []))[0]
    lines = pages[pi][li:]
    for k, s in enumerate(lines):
        m = re.match(r"^maternelle \(TMM\)\d? (\d+)$", s)
        if m and lines[k - 1] == "Taux de mortalité":
            return [_rec("maternal_mortality_ratio", MMR_POP, float(m.group(1)), "14.4",
                         "T14.4:mmr", unit="per_100000_live_births", **_F)]
    raise ValueError("Table 14.4: MMR line not found")


def parse(local_path: str):
    pages = read_pages(local_path)
    recs = _parse_specs(pages, SPECS, _NO_TOTAL, _DROP)
    for r in recs:      # Table 13.1 prints the calendar period next to the years: "0-4 1999-2004"
        if r["table_ref"] == "Table 13.1":
            r["breakdown_value"] = r["breakdown_value"].split()[0]
    recs = _ebf_rows(recs, "12.2", "<6", {"<2", "2-3", "4-5"})
    recs += _anc4(pages) + _mmr(pages)
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"chad_dhs_2004": parse}
SOURCE_FILE = ("Chad", "chad_dhs_2004_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_any", _CMW): 2.8,
    ("contraceptive_prevalence_modern", _CMW): 1.6,
    ("anc_skilled_provider", _W5): 42.6,
    ("anc_4plus_visits", _W5): 17.8,
    ("facility_delivery", _LB5): 13.2,
    ("skilled_birth_attendance", _LB5): 20.7,
    ("vaccination_dtp3", _CH): 20.1,
    ("vaccination_mcv1", _CH): 22.8,
    ("fully_vaccinated_basic", _CH): 11.3,
    ("ari_care_sought", _ARI): 11.8,
    ("diarrhoea_ors", _DIAR): 15.1,
    ("exclusive_breastfeeding", _EBF): 2.1,
    ("stunting", _ANTH): 40.9,
    ("wasting", _ANTH): 13.5,
    ("underweight", _ANTH): 36.7,
    ("neonatal_mortality_rate", _NMR10): 48.0,
    ("maternal_mortality_ratio", MMR_POP): 1099.0,
}
