"""Guinea DHS 2005 final report (DNS, with ORC Macro) -> tidy health rows.

Official name: "Enquête Démographique et de Santé, Guinée 2005" (EDSG-III,
DHS-5), implemented by the Direction Nationale de la Statistique (DNS, the
national statistics office, now the Institut National de la Statistique,
INS) of the Ministère du Plan; ORC Macro (MEASURE DHS) technical assistance;
HIV testing with the national reference laboratory. Source: INS's own copy
(stat-guinee.org/images/Documents/Publications/INS/rapports_enquetes/
INS_EDS 2005.pdf, byte-identical to the DHS Program's FR162; see
sources/guinea_dhs_2005.yaml). French. Fieldwork February - June 2005 ->
period 2005, reference_period "2005".

Geography: two regional breakdowns are printed, as in guinea_dhs_2012:
"Région administrative" (8 rows: Boké, Conakry, Faranah, Kankan, Kindia,
Labé, Mamou, N'Zérékoré -> region) and "Région naturelle" (Basse, Moyenne,
Haute Guinée, Guinée Forestière, Conakry -> natural_region).

DHS-5 windows: ANC, delivery for births in the 5 years preceding the survey
(ANC for the most recent birth); the mother's postnatal check (Table 8.7)
is for the most recent birth in the 5 years that took place OUTSIDE a health
facility.

Tables: 5.5 CPR (a /Rotate page, re-read upright); 8.1 ANC skilled
("personnel formé"); 8.2 ANC 4+ (by residence only, transposed and printed
beside running text: the page is re-read keeping the table's column); 8.6
skilled attendance; 8.7 PNC mother; 9.3 vaccinations; 9.4 ARI (% for whom
treatment was sought among children with ARI symptoms and/or fever, the
table's own denominator); 9.8 ORS (sachets); 10.2 exclusive breastfeeding
(by age: the <2, 2-3, 4-5 month rows and "<6" as the national figure);
10.8 / 10.9 anaemia (10.9 sits beside running text); 10.10 nutrition (WHO
2006 standards; mean z-scores not read); 11.1 ITN (MII) ownership; 11.2
children under an MII; 12.1 NMR by period, 12.2 / 12.3 NMR 10-year; 13.4 MMR
(direct sisterhood estimate for the 0-9 years before the survey, 1996-2005,
"Taux de mortalité maternelle (TMM) 980", no CI, printed beside running
text); 16.3 / 16.4 HIV (16.3's "Ensemble 15-49 ans" repeats 16.4's totals
and is not re-emitted; the men-only 50-54 / 55-59 / 15-59 rows are dropped).

NOT IN THIS ROUND: facility delivery (Table 8.5 prints public / private /
home without a "health facility" total column; never derived); low birth
weight (Table 9.1 prints birth weight as a share of ALL births, most not
weighed); demand satisfied by modern methods (Table 7.3 prints "% de
demande satisfaite" by any method); zinc and ORS+zinc; newborn postnatal
check; overweight; health insurance; ANC 8+; fully vaccinated per national
schedule.
"""
from __future__ import annotations

import collections
import dataclasses
import re

from .dhs_report import HEADINGS as _BASE_HEADINGS
from .dhs_report import (_FR_DECIMAL, Col, TableSpec, _group_lines, _norm_heading, _table_pages,
                         parse_table, read_pdf_lines, to_frame)

SURVEY = "Guinea DHS 2005"
REFERENCE_PERIOD = "2005"
PERIOD = "2005"

HEADINGS = {
    "religion": "religion",
    "ethnie": "ethnicity",
    "situation par rapport à l'emploi": "employment",
    "enfants des mères non enquêtées": "mother_interview_status",
    "enfants de mère non enquêtée": "mother_interview_status",
    "âge de la mère": "mother_age",
    "état nutritionnel de la mère": "mother_nutritional_status",
    "intervalle intergénésique en mois": "birth_interval",
    "consommation de tabac": "smoking_status",
    "utilise le diu": "using_iud",
    "état de la femme": "maternity_status",
    "enfants nés vivants": "children_ever_born",
    "quintile de bien- être": "wealth_quintile",
    "quintile de bien-être": "wealth_quintile",
    "quintile de bien- être économique": "wealth_quintile",
    "région administrative": "region",
    "région naturelle": "natural_region",
    "nombre d'enfants vivants": "living_children",
    "âge à la naissance": "mother_age",
    "âge de la mère à la naissance de l'enfant": "mother_age",
    "âge en mois": "age",
    "âge de l'enfant en mois": "age",
    "niveau d'instruction de la mère": "education",
    "quintile de bien-être économique": "wealth_quintile",
    "groupe d'âges": "age",
    "sexe de l'enfant": "sex",
    "taille à la naissance": "size_at_birth",
}
WRAPPED = {"ne travaille pas", "mère vivant dans le", "mère ne vivant pas dans le", "enfants des mères"}

_CMW = "Currently married women age 15-49"
_F = dict(sex="female", age_group="15-49")
_W5 = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_LB5 = "Live births in the 5 years preceding the survey"
_PNC = ("Women age 15-49 with a non-institutional live birth in the 5 years preceding the survey "
        "(most recent non-institutional birth)")
_LBW = "Live births in the 5 years preceding the survey with a reported birth weight"
_CH = "Children age 12-23 months"
_ARI = "Children under age 5 with symptoms of ARI and/or fever in the 2 weeks preceding the survey"
_DIAR = "Children under age 5 with diarrhoea in the 2 weeks preceding the survey"
_HH = "Households"
_ITN_CH = "Children under age 5 who stayed in the household the night before the survey"
_EBF = "Youngest children under age 3 living with their mother"
_ANTH = "Children under age 5 (de facto, measured)"
_AN_CH = "Children age 6-59 months tested for anaemia"
_AN_W = "Women age 15-49 tested for anaemia"
_NMR10 = "Births in the 10-year period preceding the survey"
_NMR5 = "Births in the 5-year period indicated"
MMR_POP = "Live births in the 10 years preceding the survey"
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
    # Any, any modern, F.steril, pill, IUD, inj, M.condom, LAM, any trad, periodic, withdrawal,
    # other, not using, Total, N
    TableSpec("5.5", "Utilisation actuelle de la contraception par", 15,
              [Col(0, "contraceptive_prevalence_any", 14),
               Col(1, "contraceptive_prevalence_modern", 14)], population=_CMW, **_F),
    # Doctor, nurse/midwife, % trained, TBA/other, no one, Total, N
    TableSpec("8.1", "Soins prénatals", 7, [Col(2, "anc_skilled_provider", 6)], population=_W5,
              **_F),
    # Doctor, nurse/midwife, % trained, TBA, relative/other, no one, Total, % caesarean, N
    TableSpec("8.6", "Assistance lors de l", 9, [Col(2, "skilled_birth_attendance", 8)],
              population=_LB5),
    # 0-2 days, 3-6 days, 7-41 days, DK, none, Total, N
    TableSpec("8.7", "Soins postnatals", 7, [Col(0, "postnatal_check_mother_2days", 6)],
              population=_PNC, **_F),
    # BCG, DTC1-3, polio0-3, measles, all, none, YF, % card, N
    TableSpec("9.3", "Vaccinations selon les caractéristiques", 14,
              [Col(3, "vaccination_dtp3", 13), Col(8, "vaccination_mcv1", 13),
               Col(9, "fully_vaccinated_basic", 13)], population=_CH, age_group="12-23 months"),
    # % ARI, % fever, N children, % treatment sought, N with ARI and/or fever
    TableSpec("9.4", "Prévalence et traitement des Infections", 5, [Col(3, "ari_care_sought", 4)],
              population=_ARI, age_group="0-59 months"),
    # Consulted, ORS, RHS, ORS or RHS, more fluids, ORT or more fluids, pills/syrup, injection,
    # home remedy/other, no treatment, N
    TableSpec("9.8", "Traitement de la diarrhée", 11, [Col(1, "diarrhoea_ors", 10)],
              population=_DIAR, age_group="0-59 months"),
    # Not bf, excl., +water, +water-based liquids, +other milk, +complementary, Total,
    # N youngest, % bottle, N
    TableSpec("10.2", "Type d", 10, [Col(1, "exclusive_breastfeeding", 7)], population=_EBF,
              age_group="0-5 months", header_end=r"^en mois au sein",
              default_breakdown=("age", "Âge en mois")),
    # Any, mild, moderate, severe, N
    TableSpec("10.8", "Prévalence de l", 5, [Col(0, "anaemia_children", 4)], population=_AN_CH,
              age_group="6-59 months"),
    TableSpec("10.9", "Prévalence de l", 5, [Col(0, "anaemia_women", 4)], population=_AN_W, **_F),
    # HAZ <-3, <-2, mean | WHZ <-3, <-2, mean | WAZ <-3, <-2, mean | N
    TableSpec("10.10", "État nutritionnel des enfants", 10,
              [Col(1, "stunting", 9), Col(4, "wasting", 9), Col(7, "underweight", 9)],
              population=_ANTH, age_group="0-59 months"),
    # Any net: %1+, %>1 | treated: %1+, %>1 | MII: %1+, %>1 | N hh
    TableSpec("11.1", "Possession de moustiquaires", 7, [Col(4, "itn_household_ownership", 6)],
              population=_HH),
    # % any net, % treated net, % MII, N children
    TableSpec("11.2", "Utilisation des moustiquaires par les enfants", 4,
              [Col(2, "itn_use_children", 3)], population=_ITN_CH, age_group="0-59 months"),
    # NN, PNN, 1q0, 4q1, 5q0
    TableSpec("12.1", "Mortalité des enfants de moins de cinq ans", 5,
              [Col(0, "neonatal_mortality_rate", **_NMR)], population=_NMR5,
              header_end=r"^l.enquête \(NN\)",
              default_breakdown=("years_preceding_survey", "Nombre d'années ayant précédé l'enquête")),
    TableSpec("12.2", "Mortalité des enfants selon certaines caractéristiques socio", 5,
              [Col(0, "neonatal_mortality_rate", **_NMR)], population=_NMR10,
              header_end=r"^sociodémographique \(NN\)"),
    TableSpec("12.3", "Taux de mortalité des enfants selon certaines caractéristiques", 5,
              [Col(0, "neonatal_mortality_rate", **_NMR)], population=_NMR10,
              header_end=r"^démographique \(NN\)"),
    # Women: %, N | Men: %, N | Total: %, N
    *_hiv("16.3", "Prévalence du VIH selon l", 6, ((0, 1), (2, 3), (4, 5)),
          header_end=r"^Groupe d.âges positifs", default_breakdown=("age", "Groupe d'âges")),
    *_hiv("16.4", "Prévalence du VIH selon certaines caractéristiques socio", 6,
          ((0, 1), (2, 3), (4, 5))),
]
SPECS = [s if s.header_end != TableSpec("", "", 0, []).header_end else
         dataclasses.replace(s, header_end=_HDR) for s in SPECS]

_NO_TOTAL = {"10.2", "12.1", "12.2", "12.3"}
_DROP = {
    "12.3": lambda r: r["breakdown"] == "size_at_birth",
    "16.3": lambda r: r["breakdown"] == "total",
}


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
    _column_pages(local_path, pages, ["Tableau 8.2 Nombre de visites", "Tableau 10.9 Prévalence",
                                      "Tableau 13.4 Estimation directe"])
    for pg in pages:
        for k, line in enumerate(pg):
            # Table 9.4: the base "1070" is printed with a broken glyph ("1 70"); the age rows
            # must add up to the printed total 5647 (5647 - 4576 = 1071, rounding): read 1070
            if line == "48-59 4.8 22.0 1 70 33.3 245":
                pg[k] = "48-59 4.8 22.0 1070 33.3 245"
    pages = [_interview_heading(_join_headings(_fix_split_rows(_clean(p)))) for p in pages]
    _suite(pages)
    # HIV tables: "Ensemble 15-49" is the Total; the men-only 15-59 block is dropped
    for table, title in (("16.3", "Prévalence du VIH selon l"),
                         ("16.4", "Prévalence du VIH selon certaines caractéristiques socio")):
        for pi, li in _table_pages(pages, TableSpec(table, title, 1, [])):
            out = pages[pi][:li + 1]
            for s in pages[pi][li + 1:]:
                if re.match(r"^(5[05][-–]5[49]|Ensemble\d? 15[-–]59)", s):
                    continue
                out.append(re.sub(r"^Ensemble\d? 15[-–]49( ans)? ", "Ensemble ", s))
            pages[pi] = out
    return pages


# ------------------------------------------------------------ custom tables
def _anc4(pages):
    """Table 8.2 (transposed, by residence): the '4+' row and 'Effectif de femmes'."""
    pi, li = _table_pages(pages, TableSpec("8.2", "Nombre de visites prénatales", 1, []))[0]
    lines = pages[pi][li:]
    four = next(s for s in lines if s.startswith("4+ "))
    num = next(s for s in lines if s.startswith("Effectif de femmes "))
    v = [float(x) for x in four.split()[1:]]
    n = [float(x) for x in num.split()[3:]]
    if not (len(v) == 3 and len(n) == 3):
        raise ValueError(f"Table 8.2: unexpected layout {four!r} / {num!r}")
    cols = [("Urbain", "residence", "Milieu de résidence"),
            ("Rural", "residence", "Milieu de résidence"), ("Total", "total", "Total")]
    return [_rec("anc_4plus_visits", _W5, val, "8.2", "T8.2:4plus", slug, label, bval,
                 base=base, **_F) for (bval, slug, label), val, base in zip(cols, v, n)]


def _mmr(pages):
    """Table 13.4: 'Taux de mortalité' / 'maternelle (TMM)b' / '980' (per 100,000 births, 0-9 years)."""
    pi, li = _table_pages(pages, TableSpec("13.4", "Estimation directe de la mortalité maternelle", 1, []))[0]
    lines = pages[pi][li:]
    for k, s in enumerate(lines[:-1]):
        if re.match(r"^maternelle \(TMM\)[a-z]?$", s) and lines[k - 1] == "Taux de mortalité":
            m = re.fullmatch(r"(\d+)", lines[k + 1])
            if m:
                return [_rec("maternal_mortality_ratio", MMR_POP, float(m.group(1)), "13.4",
                             "T13.4:mmr", unit="per_100000_live_births", **_F)]
    raise ValueError("Table 13.4: MMR line not found")


def parse(local_path: str):
    pages = read_pages(local_path)
    recs = _parse_specs(pages, SPECS, _NO_TOTAL, _DROP)
    recs = _ebf_rows(recs, "10.2", "<6", {"<2", "2-3", "4-5"})
    recs += _anc4(pages) + _mmr(pages)
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"guinea_dhs_2005": parse}
SOURCE_FILE = ("Guinea", "guinea_dhs_2005_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_any", _CMW): 9.1,
    ("contraceptive_prevalence_modern", _CMW): 5.7,
    ("anc_skilled_provider", _W5): 82.1,
    ("anc_4plus_visits", _W5): 48.8,
    ("skilled_birth_attendance", _LB5): 38.0,
    ("postnatal_check_mother_2days", _PNC): 12.7,
    ("vaccination_dtp3", _CH): 51.1,
    ("vaccination_mcv1", _CH): 50.2,
    ("fully_vaccinated_basic", _CH): 37.2,
    ("ari_care_sought", _ARI): 34.5,
    ("diarrhoea_ors", _DIAR): 33.1,
    ("exclusive_breastfeeding", _EBF): 27.0,
    ("anaemia_children", _AN_CH): 75.9,
    ("anaemia_women", _AN_W): 53.3,
    ("stunting", _ANTH): 34.8,
    ("wasting", _ANTH): 9.4,
    ("underweight", _ANTH): 25.8,
    ("itn_household_ownership", _HH): 0.5,
    ("itn_use_children", _ITN_CH): 0.3,
    ("hiv_prevalence", HIV_W): 1.9,
    ("hiv_prevalence", HIV_M): 0.9,
    ("hiv_prevalence", HIV_T): 1.5,
    ("maternal_mortality_ratio", MMR_POP): 980.0,
}
