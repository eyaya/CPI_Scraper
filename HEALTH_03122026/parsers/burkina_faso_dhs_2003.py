"""Burkina Faso DHS 2003 final report (INSD, with ORC Macro) -> tidy health rows.

Official name: "Enquête Démographique et de Santé du Burkina Faso 2003"
(EDSBF-III, DHS-4), implemented by the Institut National de la Statistique
et de la Démographie (INSD); ORC Macro (MEASURE DHS+) technical assistance;
HIV testing with the Centre Muraz / national reference laboratory. Source:
INSD's own copy (insd.bf/sites/default/files/2021-12/EDS_2003.pdf; see
sources/burkina_faso_dhs_2003.yaml). French. Fieldwork June - December 2003
-> period 2003, reference_period "2003".

Geography: 14 region rows - the 13 regions with Centre split into
Ouagadougou and Centre (sans Ouaga.) - (Ouagadougou, Boucle du Mouhoun, Centre (sans
Ouaga.), Centre-Sud, Plateau Central, Centre-Est, Centre-Nord, Centre-Ouest,
Est, Nord, Cascades, Hauts-Bassins, Sahel, Sud-Ouest as printed) ->
breakdown `region`, in the tables that print a region breakdown (the DHS-4
maternal / child health tables print residence, education and wealth only).
Residence is printed Ouagadougou / Autres villes / Ensemble urbain / Rural.

DHS-4 layout, handled by the specs:
* Tables 8.1 (ANC provider), 8.5 (place of delivery) and 8.6 (assistance at
  delivery) print the distributions only, with NO "skilled provider" or
  "health facility" column: those topics are not emitted (never derived);
* ANC 4+ visits (Table 8.2) is printed by residence only, transposed: the
  "4+" row and "Effectif de femmes" are read directly;
* the mother's postnatal check (Table 8.8) is for the most recent
  NON-INSTITUTIONAL birth in the 5 years ("dans les deux jours");
* breastfeeding (Table 9.2) is for youngest children under three; its "<6"
  row is the national exclusive breastfeeding figure (-> total) and the "<2",
  "2-3", "4-5" rows are kept as the age breakdown (the "Ensemble" row, all
  children under three, is not emitted);
* anthropometry (Table 9.14) uses the NCHS/CDC/WHO reference; no
  weight-for-height > +2 SD column (no overweight);
* ARI (Table 8.14): % taken to a health facility among children with ARI
  symptoms or fever (the table's own denominator); ORS (8.19): "Sachets SRO";
* ITN: the "Moustiquaire Imprégnée d'Insecticide (MII)" columns of Tables
  11.1 (households) and 11.2 (children under five);
* NMR: Table 10.1 (by 5-year period), 10.2 / 10.3 (10-year period, no Total
  row printed);
* HIV (Chapter 15): Tables 15.3 (age) and 15.4 (socio-demographic); "Ensemble
  15-49 ans" is the total, the men-only 50-54 / 55-59 / "Ensemble 15-59 ans"
  rows are dropped; 15.3 repeats 15.4's totals (not re-emitted).

NOT IN THIS ROUND: ANC from a skilled provider, skilled birth attendance,
facility delivery (see above); low birth weight (Table 8.7 prints birth
weight as a share of all births); maternal mortality (no sisterhood module
in the 2003 report); demand satisfied by modern methods (Table 7.4 prints "%
de demande satisfaite" by any method); zinc and ORS+zinc; newborn postnatal
check; overweight; health insurance; ANC 8+; fully vaccinated per national
schedule ("Tous vaccins avec fièvre jaune" is printed, but the house topic
is the basic schedule and the national-schedule topic is kept for the
countries' own definition: not emitted).

Report-specific handling (shared engine unchanged), in read_pages(): rule
lines, lone footnote markers, running text or chart titles after a table,
and repeated titles on continuation pages are normalised (see the helpers).
"""
from __future__ import annotations

import collections
import dataclasses
import re

from .dhs_report import HEADINGS as _BASE_HEADINGS
from .dhs_report import (_FR_DECIMAL, Col, TableSpec, _group_lines, _norm_heading, _table_pages,
                         parse_table, read_pdf_lines, to_frame)

SURVEY = "Burkina Faso DHS 2003"
REFERENCE_PERIOD = "2003"
PERIOD = "2003"

HEADINGS = {
    "emploi": "employment",
    "taille de la naissance": "size_at_birth",
    "intervalle de naissance précédent": "birth_interval",
    "indice de bien-être": "wealth_quintile",
    "statut de grossesse/ allaitement au sein": "maternity_status",
    "intervalle de naissance en mois": "birth_interval",
    "âge à la naissance": "mother_age",
    "âge de la mère à la naissance de l'enfant": "mother_age",
    "âge des mères à la naissance": "mother_age",
    "âge de la mère": "mother_age",
    "âge des enfants en mois": "age",
    "âge de l'enfant en mois": "age",
    "âge en mois": "age",
    "niveau d'instruction de la mère": "education",
    "quintile de bien-être": "wealth_quintile",
    "sexe de l'enfant": "sex",
    "intervalle intergénésique en mois": "birth_interval",
    "intervalle avec la naissance précédente": "birth_interval",
    "taille à la naissance": "size_at_birth",
    "enfants nés vivants": "children_ever_born",
    "enfants des mère enquêtées": "mother_interview_status",
    "enfants des mères non enquêtées": "mother_interview_status",
    "statut de grossesse/ allaitement": "maternity_status",
    "statut de grossesse/allaitement": "maternity_status",
    "utilise le diu": "using_iud",
}
WRAPPED = {"ne travaille pas", "centre (sans", "mère ne vivant pas dans le", "mère vivant dans le"}

_CMW = "Currently married women age 15-49"
_F = dict(sex="female", age_group="15-49")
_W5 = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_PNC = ("Women age 15-49 with a non-institutional live birth in the 5 years preceding the survey "
        "(most recent non-institutional birth)")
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
HIV_W = "Women age 15-49 tested for HIV"
HIV_M = "Men age 15-49 tested for HIV"
HIV_T = "Women and men age 15-49 tested for HIV"
_HDR = r"^socio-d[ée]mographique\b"
_NMR = dict(unit="per_1000_live_births")


def _hiv(table, title, **kw):
    # Women: %, N | Men: %, N | Total: %, N
    pops = ((HIV_W, "female"), (HIV_M, "male"), (HIV_T, "total"))
    return [TableSpec(table, title, 6, [Col(2 * k, "hiv_prevalence", 2 * k + 1)], population=p,
                      sex=s, age_group="15-49", **kw) for k, (p, s) in enumerate(pops)]


SPECS = [
    # Any, any modern, F.steril, pill, IUD, inj, impl, M.condom, foam, any trad, LAM, periodic,
    # withdrawal, abstinence, other, not using, Total, N
    TableSpec("5.5", "Utilisation actuelle de la contraception par", 18,
              [Col(0, "contraceptive_prevalence_any", 17),
               Col(1, "contraceptive_prevalence_modern", 17)], population=_CMW, **_F),
    # Within 2 days, 3-6 days, 7-41 days, DK, none, Total, N
    TableSpec("8.8", "Soins postnatals", 7, [Col(0, "postnatal_check_mother_2days", 6)],
              population=_PNC, **_F),
    # BCG, DTC1-3, polio0-3, measles, all, none, YF, all+YF, % card, N
    TableSpec("8.12", "Vaccinations selon les caractéristiques", 15,
              [Col(3, "vaccination_dtp3", 14), Col(8, "vaccination_mcv1", 14),
               Col(9, "fully_vaccinated_basic", 14)], population=_CH, age_group="12-23 months"),
    # % ARI, % fever, N children, % taken to facility, N with ARI or fever
    TableSpec("8.14", "Prévalence et traitement des infections respiratoires", 5,
              [Col(3, "ari_care_sought", 4)], population=_ARI, age_group="0-59 months"),
    # Facility, ORS, RHS, ORS or RHS, more fluids, ORT or more fluids, pills/syrup, injection,
    # IV, home remedy/other, none, N
    TableSpec("8.19", "Traitement de la diarrhée", 12, [Col(1, "diarrhoea_ors", 11)],
              population=_DIAR, age_group="0-59 months"),
    # Not bf, excl., +water, +water-based liquids/juice, +other milk, +complementary, Total,
    # N youngest, % bottle, N
    TableSpec("9.2", "Type d", 10, [Col(1, "exclusive_breastfeeding", 7)], population=_EBF,
              age_group="0-5 months", header_end=r"^mois pas au sein",
              default_breakdown=("age", "Âge en mois")),
    # Any, mild, moderate, severe, N
    TableSpec("9.10", "Prévalence de l", 5, [Col(0, "anaemia_children", 4)], population=_AN_CH,
              age_group="6-59 months"),
    TableSpec("9.11", "Prévalence de l", 5, [Col(0, "anaemia_women", 4)], population=_AN_W, **_F),
    # HAZ <-3, <-2 | WHZ <-3, <-2 | WAZ <-3, <-2 | N
    TableSpec("9.14", "État nutritionnel des enfants", 7,
              [Col(1, "stunting", 6), Col(3, "wasting", 6), Col(5, "underweight", 6)],
              population=_ANTH, age_group="0-59 months"),
    # NN, PNN, 1q0, 4q1, 5q0
    TableSpec("10.1", "Mortalité des enfants de moins de cinq ans", 5,
              [Col(0, "neonatal_mortality_rate", **_NMR)], population=_NMR5,
              header_end=r"^précédant l.enquête",
              default_breakdown=("years_preceding_survey", "Nombre d'années précédant l'enquête")),
    TableSpec("10.2", "Mortalité des enfants par caractéristiques socio-démographiques", 5,
              [Col(0, "neonatal_mortality_rate", **_NMR)], population=_NMR10),
    TableSpec("10.3", "Mortalité des enfants par caractéristiques socio-démographiques de la mère", 5,
              [Col(0, "neonatal_mortality_rate", **_NMR)], population=_NMR10),
    # Any net: %1+, %>1, avg | treated: %1+, %>1, avg | MII: %1+, %>1, avg | N hh
    TableSpec("11.1", "Possession de moustiquaires", 10, [Col(6, "itn_household_ownership", 9)],
              population=_HH),
    # % any net, % treated, % MII, N children
    TableSpec("11.2", "Utilisation des moustiquaires par les enfants", 4,
              [Col(2, "itn_use_children", 3)], population=_ITN_CH, age_group="0-59 months"),
    *_hiv("15.3", "Prévalence du VIH selon l", header_end=r"^Âge positifs",
          default_breakdown=("age", "Âge")),
    *_hiv("15.4", "Prévalence du VIH selon certaines caractéristiques socio"),
]
SPECS = [s if s.header_end != TableSpec("", "", 0, []).header_end else
         dataclasses.replace(s, header_end=_HDR) for s in SPECS]

_NO_TOTAL = {"10.1", "10.2", "10.3"}
_DROP = {"10.3": lambda r: r["breakdown"] == "size_at_birth",
         "15.3": lambda r: r["breakdown"] == "total"}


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
    pages = [_interview_heading(_join_headings(_fix_split_rows(_clean(p)))) for p in pages]
    _suite(pages)
    for table, title in (("15.3", "Prévalence du VIH selon l"),
                         ("15.4", "Prévalence du VIH selon certaines caractéristiques socio")):
        for pi, li in _table_pages(pages, TableSpec(table, title, 1, [])):
            out = pages[pi][:li + 1]
            for s in pages[pi][li + 1:]:
                if re.match(r"^(5[05][-–]5[49]|Ensemble\d? 15[-–]59)", s):
                    continue
                if table == "15.4" and s.startswith("Travaille actuellement "):
                    out.append("Emploi")    # the employment rows are printed without a heading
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
    cols = [("Ouagadougou", "residence", "Milieu de résidence"),
            ("Autres villes", "residence", "Milieu de résidence"),
            ("Ensemble urbain", "residence", "Milieu de résidence"),
            ("Rural", "residence", "Milieu de résidence"), ("Total", "total", "Total")]
    return [_rec("anc_4plus_visits", _W5, val, "8.2", "T8.2:4plus", slug, label, bval,
                 base=base, **_F) for (bval, slug, label), val, base in zip(cols, v, n)]


def parse(local_path: str):
    pages = read_pages(local_path)
    recs = _parse_specs(pages, SPECS, _NO_TOTAL, _DROP)
    recs = _ebf_rows(recs, "9.2", "<6", {"<2", "2-3", "4-5"})
    recs += _anc4(pages)
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"burkina_faso_dhs_2003": parse}
SOURCE_FILE = ("Burkina_Faso", "burkina_faso_dhs_2003_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_any", _CMW): 13.8,
    ("contraceptive_prevalence_modern", _CMW): 8.6,
    ("anc_4plus_visits", _W5): 17.6,
    ("postnatal_check_mother_2days", _PNC): 12.0,
    ("vaccination_dtp3", _CH): 57.0,
    ("vaccination_mcv1", _CH): 55.8,
    ("fully_vaccinated_basic", _CH): 43.9,
    ("ari_care_sought", _ARI): 32.6,
    ("diarrhoea_ors", _DIAR): 18.9,
    ("exclusive_breastfeeding", _EBF): 18.8,
    ("anaemia_children", _AN_CH): 91.5,
    ("anaemia_women", _AN_W): 53.7,
    ("stunting", _ANTH): 38.7,
    ("wasting", _ANTH): 18.6,
    ("underweight", _ANTH): 37.7,
    ("itn_household_ownership", _HH): 4.6,
    ("itn_use_children", _ITN_CH): 1.6,
    ("hiv_prevalence", HIV_W): 1.8,
    ("hiv_prevalence", HIV_M): 1.9,
    ("hiv_prevalence", HIV_T): 1.8,
}
