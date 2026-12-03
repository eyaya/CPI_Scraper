"""Mali DHS 2006 final report (CPS/MS and DNSI, with Macro International) -> tidy health rows.

Official name: "Enquête Démographique et de Santé du Mali 2006" (EDSM-IV,
DHS-5), implemented by the Cellule de Planification et de Statistique du
Ministère de la Santé (CPS/MS) and the Direction Nationale de la Statistique
et de l'Informatique (DNSI, the national statistics office, now INSTAT);
Macro International (MEASURE DHS) technical assistance; HIV testing by the
INRSP. Source: INSTAT's own copy (instat-mali.org/laravel-filemanager/files/
shares/pub/eds4-06_pub.pdf; see sources/mali_dhs_2006.yaml). French.
Fieldwork April - December 2006 -> period 2006, reference_period "2006".

Geography: 9 region rows (Kayes, Koulikoro, Sikasso, Ségou, Mopti,
Tombouctou, Gao, Kidal, Bamako district) -> breakdown `region` (the
mortality tables 12.2 print no Kidal row). Residence is printed Bamako /
Autres Villes / Ensemble urbain / Rural.

DHS-5 windows: ANC, delivery and birth weight are for births in the 5 years
preceding the survey (ANC for the most recent birth); the mother's
postnatal check (Table 8.7) is for the most recent birth in the 5 years
that took place OUTSIDE a health facility. "Personnel formé" (ANC, delivery)
includes the matrone, as the report defines it.

Tables: 5.5 CPR; 8.1 ANC skilled; 8.2 ANC 4+ (by residence only, transposed:
the "4+" row and "Effectif de femmes" are read directly); 8.5 facility
delivery; 8.6 skilled attendance; 8.7 PNC mother; 9.1 low birth weight; 9.3
vaccinations; 9.4 ARI (a half-width table beside running text: the page is
re-read keeping only the table's column); 9.9 ORS (sachets); 10.1 ITN (MII)
ownership; 10.2 children under an MII; 11.2 exclusive breastfeeding (by
age: the 0-1, 2-3, 4-5 month rows and "<6 mois" as the national figure);
11.8 / 11.9 anaemia; 11.11 nutrition (WHO 2006 standards; continued on a
page that repeats the title verbatim); 12.1 NMR by period, 12.2 / 12.3 NMR
10-year (the 12.3 "Taille à la naissance" rows are 5-year rates in a 10-year
table: not emitted); 13.4 MMR (direct sisterhood estimate, 0-6 years, read
with a regex: "Taux de mortalité maternelle (TMM) EDSM-IV 2006 = 464", no CI);
15.3 / 15.4 HIV. HIV: Table 15.4 prints "HIV positive" = HIV-1 (incl. dual)
and Table 15.3's "VIH-1" columns are the same quantity, so those are read;
15.3's "Ensemble 15-49" repeats 15.4's totals and is not re-emitted; the
men-only 50-59 / "Ensemble 15-59" rows are dropped.

NOT IN THIS ROUND: demand satisfied by modern methods (Table 7.3 prints "%
de demande satisfaite" by any method); zinc and ORS+zinc (no zinc column);
newborn postnatal check; overweight (no weight-for-height > +2 SD column);
health insurance; ANC 8+; fully vaccinated per national schedule (Table 9.3
prints "Tous les vaccins" = basic only).
"""
from __future__ import annotations

import collections
import dataclasses
import re

from .dhs_report import HEADINGS as _BASE_HEADINGS
from .dhs_report import (_FR_DECIMAL, Col, TableSpec, _group_lines, _norm_heading, _table_pages,
                         parse_table, read_pdf_lines, to_frame)

SURVEY = "Mali DHS 2006"
REFERENCE_PERIOD = "2006"
PERIOD = "2006"

HEADINGS = {
    "nombre d'enfants vivants": "living_children",
    "âge de la mère à la naissance de l'enfant": "mother_age",
    "âge à la naissance de l'enfant": "mother_age",
    "lieu d'accouchement": "place_of_delivery",
    "âge en mois": "age",
    "age en mois": "age",
    "âge de l'enfant en mois": "age",
    "niveau d'instruction de la mère": "education",
    "quintile du bien-être économique": "wealth_quintile",
    "quintile du bien- être économique": "wealth_quintile",
    "groupe d'âges": "age",
    "enfants nés vivants": "children_ever_born",
    "état de la femme": "maternity_status",
    "intervalle intergénésique en mois": "birth_interval",
    "intervalle intergénésique précédent": "birth_interval",
    "taille à la naissance": "size_at_birth",
    "état nutritionnel de la mère": "mother_nutritional_status",
    "interview de la mère": "mother_interview_status",
    "situation par rapport à l'emploi": "employment",
    "âge de la mère": "mother_age",
    "sexe de l'enfant": "sex",
    "taille de l'enfant à la naissance": "size_at_birth",
    "utilise le diu": "using_iud",
    "nombre de visites prénatales": "anc_visits",
    "soins prénatals": "anc_visits",
}
WRAPPED = {"enfant de mère non enquêtée mais", "enfant de mère non enquêtée et ne",
           "en surpoids/", "moyen ou plus gros que", "établissement de", "mère non interviewée",
           "non enquêtée mais vivant dans le", "non enquêtée et ne vivant pas dans le",
           "non enquêtée et ne vivant pas"}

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
_HDR = r"^Caract[ée]ristique\b"
_NMR = dict(unit="per_1000_live_births")


def _hiv(table, title, ncols, cols, **kw):
    pops = ((HIV_W, "female"), (HIV_M, "male"), (HIV_T, "total"))
    return [TableSpec(table, title, ncols, [Col(c, "hiv_prevalence", b)], population=p, sex=s,
                      age_group="15-49", **kw) for (c, b), (p, s) in zip(cols, pops)]


SPECS = [
    # Any, any modern, F.steril, pill, IUD, inj, impl, M.condom, LAM, any trad, periodic,
    # folk, not using, Total, N
    TableSpec("5.5", "Utilisation actuelle de la contraception par", 15,
              [Col(0, "contraceptive_prevalence_any", 14),
               Col(1, "contraceptive_prevalence_modern", 14)], population=_CMW, **_F),
    # Doctor, nurse/midwife, matrone, TBA, other, no one, ND, Total, % trained, N
    TableSpec("8.1", "Soins prénatals", 10, [Col(8, "anc_skilled_provider", 9)], population=_W5,
              **_F),
    # Public, private, home, other, ND, Total, % facility, N
    TableSpec("8.5", "Lieu de l", 8, [Col(6, "facility_delivery", 7)], population=_LB5),
    # Doctor, nurse/midwife, matrone, TBA, relative, no one, DK, Total, % trained, % caesarean, N
    TableSpec("8.6", "Assistance lors de l", 11, [Col(8, "skilled_birth_attendance", 10)],
              population=_LB5),
    # 0-2 days, 3-6 days, 7-41 days, DK, none, Total, N
    TableSpec("8.7", "Soins postnatals", 7, [Col(0, "postnatal_check_mother_2days", 6)],
              population=_PNC, **_F),
    # % weighed, N births, <2.5 kg, 2.5+, Total, N weighed, size: very small, smaller, average+,
    # DK, Total, N
    TableSpec("9.1", "Caractéristiques des naissances", 12, [Col(2, "low_birth_weight", 5)],
              population=_LBW),
    # BCG, DTC1-3, polio0-3, measles, all, none, % card, N
    TableSpec("9.3", "Vaccinations selon les caractéristiques", 13,
              [Col(3, "vaccination_dtp3", 12), Col(8, "vaccination_mcv1", 12),
               Col(9, "fully_vaccinated_basic", 12)], population=_CH, age_group="12-23 months"),
    # % ARI, N children, % treatment sought, N with ARI
    TableSpec("9.4", "Prévalence et traitement des Infections", 4, [Col(2, "ari_care_sought", 3)],
              population=_ARI, age_group="0-59 months"),
    # Advice/treatment, ORS, RHS, ORS or RHS, more fluids, ORT or more fluids, pills/syrup,
    # injection, home remedy/other, ND, no treatment, N
    TableSpec("9.9", "Traitement de la diarrhée", 12, [Col(1, "diarrhoea_ors", 11)],
              population=_DIAR, age_group="0-59 months"),
    # Any net: %1+, %>1, avg | treated: %1+, %>1, avg | MII: %1+, %>1, avg | N hh
    TableSpec("10.1", "Possession de moustiquaires", 10, [Col(6, "itn_household_ownership", 9)],
              population=_HH),
    # % any net, % treated net, % MII, N children
    TableSpec("10.2", "Utilisation des moustiquaires par les enfants", 4,
              [Col(2, "itn_use_children", 3)], population=_ITN_CH, age_group="0-59 months"),
    # Not bf, excl., +water, +non-milk liquids, +other milk, +complementary, Total, % bf,
    # N youngest, % bottle, N
    TableSpec("11.2", "Type d", 11, [Col(1, "exclusive_breastfeeding", 8)], population=_EBF,
              age_group="0-5 months", header_end=r"^Âge en mois au sein",
              default_breakdown=("age", "Âge en mois")),
    # Mild, moderate, severe, any (<11), N
    TableSpec("11.8", "Prévalence de l", 5, [Col(3, "anaemia_children", 4)], population=_AN_CH,
              age_group="6-59 months"),
    TableSpec("11.9", "Prévalence de l", 5, [Col(3, "anaemia_women", 4)], population=_AN_W, **_F),
    # HAZ <-3, <-2 | WHZ <-3, <-2 | WAZ <-3, <-2 | N
    TableSpec("11.11", "État nutritionnel des enfants", 7,
              [Col(1, "stunting", 6), Col(3, "wasting", 6), Col(5, "underweight", 6)],
              population=_ANTH, age_group="0-59 months"),
    # NN, PNN, 1q0, 4q1, 5q0
    TableSpec("12.1", "Mortalité des enfants de moins de cinq ans", 5,
              [Col(0, "neonatal_mortality_rate", **_NMR)], population=_NMR5,
              header_end=r"^précédant l.enquête",
              default_breakdown=("years_preceding_survey", "Nombre d'années précédant l'enquête")),
    TableSpec("12.2", "Mortalité des enfants par caractéristiques socio", 5,
              [Col(0, "neonatal_mortality_rate", **_NMR)], population=_NMR10),
    TableSpec("12.3", "Mortalité des enfants par caractéristiques démographiques", 5,
              [Col(0, "neonatal_mortality_rate", **_NMR)], population=_NMR10),
    # Women: VIH-1, VIH-2, VIH-1 or 2, N | Men: same | Total: same
    *_hiv("15.3", "Prévalence du VIH selon l", 12, ((0, 3), (4, 7), (8, 11)),
          header_end=r"^Groupe d.âges VIH", default_breakdown=("age", "Groupe d'âges")),
    # Women: % HIV(-1)+, N | Men | Total
    *_hiv("15.4", "Prévalence du VIH selon certaines caractéristiques socio", 6,
          ((0, 1), (2, 3), (4, 5))),
]
SPECS = [s if s.header_end != TableSpec("", "", 0, []).header_end else
         dataclasses.replace(s, header_end=_HDR) for s in SPECS]

_NO_TOTAL = {"11.2", "12.1", "12.2", "12.3"}
_DROP = {
    "12.3": lambda r: r["breakdown"] == "size_at_birth",
    "15.3": lambda r: r["breakdown"] == "total",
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
    _column_pages(local_path, pages, ["Tableau 9.4 Prévalence et traitement des Infections"])
    pages = [_join_headings(_fix_split_rows(_clean(p))) for p in pages]
    _suite(pages)
    # HIV tables: "Ensemble 15-49" is the Total; the men-only 15-59 block is dropped
    for table, title in (("15.3", "Prévalence du VIH selon l"),
                         ("15.4", "Prévalence du VIH selon certaines caractéristiques socio")):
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
    if not (len(v) == 5 and len(n) == 5):
        raise ValueError(f"Table 8.2: unexpected layout {four!r} / {num!r}")
    cols = [("Bamako", "residence", "Milieu de résidence"),
            ("Autres Villes", "residence", "Milieu de résidence"),
            ("Ensemble urbain", "residence", "Milieu de résidence"),
            ("Rural", "residence", "Milieu de résidence"), ("Total", "total", "Total")]
    return [_rec("anc_4plus_visits", _W5, val, "8.2", "T8.2:4plus", slug, label, bval,
                 base=base, **_F) for (bval, slug, label), val, base in zip(cols, v, n)]


def _mmr(pages):
    """Table 13.4: 'Taux de mortalité maternelle (TMM)2' / 'EDSM-IV 2006 = 464'."""
    pi, li = _table_pages(pages, TableSpec("13.4", "Estimation directe de la mortalité maternelle", 1, []))[0]
    lines = pages[pi][li:]
    for k, s in enumerate(lines[:-1]):
        if re.match(r"^Taux de mortalité maternelle \(TMM\)\d?$", s):
            m = re.match(r"^EDSM-IV 2006 = (\d+)$", lines[k + 1])
            if m:
                return [_rec("maternal_mortality_ratio", MMR_POP, float(m.group(1)), "13.4",
                             "T13.4:mmr", unit="per_100000_live_births", **_F)]
    raise ValueError("Table 13.4: MMR line not found")


def parse(local_path: str):
    pages = read_pages(local_path)
    recs = _parse_specs(pages, SPECS, _NO_TOTAL, _DROP)
    recs = _ebf_rows(recs, "11.2", "<6 mois", {"0-1", "2-3", "4-5"})
    recs += _anc4(pages) + _mmr(pages)
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"mali_dhs_2006": parse}
SOURCE_FILE = ("Mali", "mali_dhs_2006_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_any", _CMW): 8.2,
    ("contraceptive_prevalence_modern", _CMW): 6.9,
    ("anc_skilled_provider", _W5): 70.4,
    ("anc_4plus_visits", _W5): 35.4,
    ("facility_delivery", _LB5): 45.1,
    ("skilled_birth_attendance", _LB5): 49.0,
    ("low_birth_weight", _LBW): 14.4,
    ("postnatal_check_mother_2days", _PNC): 21.5,
    ("vaccination_dtp3", _CH): 67.6,
    ("vaccination_mcv1", _CH): 68.4,
    ("fully_vaccinated_basic", _CH): 48.2,
    ("ari_care_sought", _ARI): 38.1,
    ("exclusive_breastfeeding", _EBF): 37.8,
    ("anaemia_children", _AN_CH): 81.2,
    ("anaemia_women", _AN_W): 67.6,
    ("diarrhoea_ors", _DIAR): 14.0,
    ("itn_household_ownership", _HH): 50.0,
    ("itn_use_children", _ITN_CH): 27.1,
    ("stunting", _ANTH): 37.7,
    ("wasting", _ANTH): 15.2,
    ("underweight", _ANTH): 26.7,
    ("hiv_prevalence", HIV_W): 1.4,
    ("hiv_prevalence", HIV_M): 0.9,
    ("hiv_prevalence", HIV_T): 1.2,
    ("maternal_mortality_ratio", MMR_POP): 464.0,
}
