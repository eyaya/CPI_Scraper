"""Malawi DHS 2000 final report (NSO, with ORC Macro) -> tidy health rows.

Official name: "Malawi Demographic and Health Survey 2000" (2000 MDHS), DHS-4.
Implemented by the National Statistical Office (NSO); ORC Macro (MEASURE DHS+)
gave technical assistance. Fieldwork July - November 2000 -> period 2000,
reference_period "2000".

Source: THE DHS PROGRAM (ICF) COPY, AS A FALLBACK (FR123). NSO served this report
on its former site only as separate chapter files (www.nso.malawi.net/
data_on_line/demography/dhs/main_report/Chapter01.pdf ...), never as one file,
and neither nsomalawi.mw (Wayback CDX) nor the current CMS
(cms.nsomalawi.mw/api/web/publications) has the full report. See
sources/malawi_dhs_2000.yaml.

Breakdowns as printed: residence, 3 regions (Northern / Central / Southern ->
region), the 11 districts printed separately plus "Other districts" (slug
`district`), education, age, ... (no wealth quintile in this round).

DHS-4 conventions (populations written as the tables state them): birth weight
(Table 9.6) is a distribution of ALL births in the 5 years including those not
weighed, so "less than 2.5 kg" is a share of all births (its own population);
Table 10.2 (breastfeeding) has no "under 6 months" summary: exclusive
breastfeeding is emitted for the printed 0-5 month bands (<2, 2-3, 4-5) and the
"<4" summary row, by age only, without a Total; ARI treatment (9.9) prints no
count of children with ARI (base left empty); the anthropometry table (10.8)
has no weight-for-height above +2 SD column. The MMR (Table 12.3) is for the 7
years (0-6) before the survey, no CI printed.

Module-level workarounds (no engine change):
* Wide tables drawn as rotated text are read in the text's own direction
  (_page_lines, as in zambia_dhs_2013).
* A footnote marker printed on a line of its own starts the notes (ends a
  table). Horizontal rules printed as runs of underscores are dropped; "Mother's age" /
  "at birth" printed on two lines are joined.
* Tables 9.2 and 9.9 sit beside a text column: on those pages only the words
  inside the box spanned by the table's own rules are read (_clip_pages).
* Tables 9.6 and 9.13 have no note line: they are closed after their Total.
* Table 9.2 (ANC visits) is transposed, by residence: the "4+" row is read
  directly (_anc4); the table prints no count of women.
* Child mortality by background (8.2, 8.3) is for the 10-year period; their
  Total rows are the 10-year national rates.

NOT IN THIS ROUND: ANC from a skilled provider and skilled birth attendance
(Tables 9.1 / 9.5 print each provider but no skilled-provider column; figures
are never derived); facility delivery (Table 9.4 prints public and private
facilities separately with no "health facility" column); postnatal checks (not
tabulated); demand satisfied by modern methods (Table 7.3 prints total demand
satisfied only); ITN (Table 13.1 prints bednets and "coloured" bednets, not
insecticide-treated nets); anaemia and HIV (no testing in 2000); overweight;
zinc; health insurance.
"""
from __future__ import annotations

import collections
import re

from .dhs_report import HEADINGS as _BASE_HEADINGS
from .dhs_report import Col, TableSpec, _group_lines, _norm_heading, page_lines, parse_table, to_frame

SURVEY = "Malawi DHS 2000"
PERIOD = "2000"
REFERENCE_PERIOD = "2000"

HEADINGS = {
    "districts": "district",
    "district": "district",
    "religion": "religion",
    "sex of child": "sex",
    "child's age": "age",
    "birth size": "size_at_birth",
    "size of child at birth": "size_at_birth",
    "previous birth interval": "birth_interval",
    "mother's status": "mother_interview_status",
    "no. of living children": "living_children",
    "child's age in months": "age",
    "size at birth": "size_at_birth",
}
WRAPPED = {"number of living", "not interviewed, but", "not interviewed, and", "secondary and", "secondary"}

_CMW = "Currently married women age 15-49"
_WOMEN_LB5 = "Women with a live birth in the 5 years preceding the survey"
_LBW = "Live births in the 5 years preceding the survey (all births, including those not weighed)"
_V = "Children age 12-23 months"
_ARI = "Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey"
_DIA = "Children under age 5 with diarrhoea in the 2 weeks preceding the survey"
_ANTH = "Children under age 5 (de facto, measured)"
_EBF = "Youngest children under age 3"
_MORT10 = "Births in the 10-year period preceding the survey"
MMR_POP = "Live births in the 7 years preceding the survey"
_MORT = dict(unit="per_1000_live_births")
_PY = "based on 250-499 unweighted person-years"

SPECS = [
    # Any, Any modern, Pill, IUD, Inj, Condom, F.ster, M.ster, Implant, LAM, Any trad,
    # Periodic abst., Withdrawal, Other, Not using, Total, N
    TableSpec("5.5.1", "Current use of contraception by background", 17,
              [Col(0, "contraceptive_prevalence_any", 16), Col(1, "contraceptive_prevalence_modern", 16)],
              population=_CMW, sex="female", age_group="15-49"),
    TableSpec("8.1", "Early childhood mortality rates", 5,
              [Col(0, "neonatal_mortality_rate", **_MORT)],
              population="Births in the 5-year period indicated", header_end=r"^the survey\b",
              default_breakdown=("years_preceding_survey", "Years preceding the survey")),
    TableSpec("8.2", "Early childhood mortality by socioeconomic", 5,
              [Col(0, "neonatal_mortality_rate", **_MORT)], population=_MORT10, paren_flag=_PY),
    TableSpec("8.3", "Early childhood mortality by demographic", 5,
              [Col(0, "neonatal_mortality_rate", **_MORT)], population=_MORT10, paren_flag=_PY),
    # C-section | weight: not weighed, <2.5, 2.5+, DK, Total | size: v.small, smaller,
    # average+, DK, Total | N births
    TableSpec("9.6", "Delivery characteristics", 12, [Col(2, "low_birth_weight", 11)],
              population=_LBW),
    # BCG, DPT1-3, Polio0-3, Measles, All, None, % card, N
    TableSpec("9.8", "Vaccinations by background characteristics", 13,
              [Col(3, "vaccination_dtp3", 12), Col(8, "vaccination_mcv1", 12),
               Col(9, "fully_vaccinated_basic", 12)],
              population=_V, age_group="12-23 months"),
    # % with ARI, % with ARI taken to a facility/provider, N children
    TableSpec("9.9", "Prevalence and treatment of acute respiratory", 3,
              [Col(1, "ari_care_sought")], population=_ARI, age_group="0-59 months"),
    # Taken to provider, ORS, Incr. fluid, ORS or incr., Pill/syrup, Injection, IV,
    # Home remedy, None, N with diarrhoea
    TableSpec("9.13", "Diarrhoea treatment", 10, [Col(1, "diarrhoea_ors", 9)],
              population=_DIA, age_group="0-59 months"),
    # Not bf, Excl., +water, +water-based, +other milk, +compl., DK/missing, Total,
    # % bottle, N
    TableSpec("10.2", "Breastfeeding status by child", 10, [Col(1, "exclusive_breastfeeding", 9)],
              population=_EBF, header_end=r"^in months\b",
              default_breakdown=("age", "Age in months")),
    # HAZ: <-3, <-2, mean | WHZ: <-3, <-2, mean | WAZ: <-3, <-2, mean | N
    TableSpec("10.8", "Nutritional status of children", 10,
              [Col(1, "stunting", 9), Col(4, "wasting", 9), Col(7, "underweight", 9)],
              population=_ANTH, age_group="0-59 months"),
]
_NCOLS = {s.table: s.ncols for s in SPECS}
_NUMTOK = re.compile(r"^\(?[\d.,]+\)?$|^\*$|^na$")
_CLIP = ("Table 9.2 Number of antenatal", "Table 9.9 Prevalence and treatment")
_EBF_AGES = {"<2", "2-3", "4-5", "<4"}
_END_AT_TOTAL = {"9.6", "9.13"}
_RULE = re.compile(r"^[\s_–—\-]+$")


# ---------------------------------------------------------------- reading
def _text_dir(page):
    """(dominant text direction, bboxes of lines running in any other direction)."""
    c = collections.Counter()
    lines = []
    for b in page.get_text("dict")["blocks"]:
        for ln in b.get("lines", []):
            d = tuple(round(x) for x in ln["dir"])
            c[d] += sum(len(s["text"]) for s in ln["spans"])
            lines.append((d, ln["bbox"]))
    dom = c.most_common(1)[0][0] if c else (1, 0)
    return dom, [bb for d, bb in lines if d != dom]


def _page_lines(page, tol: float = 2.5) -> list[str]:
    """The engine's page_lines, plus pages whose text is drawn rotated 90 degrees."""
    d, other = _text_dir(page)
    if d == (0, -1):
        axis, pos = (lambda w: (w[0] + w[2]) / 2), (lambda w: -w[3])
    elif d == (0, 1):
        axis, pos = (lambda w: -(w[0] + w[2]) / 2), (lambda w: w[1])
    else:
        return page_lines(page, tol)

    def stray(w):
        xc, yc = (w[0] + w[2]) / 2, (w[1] + w[3]) / 2
        return any(b[0] <= xc <= b[2] and b[1] <= yc <= b[3] for b in other)

    ws = sorted((w for w in page.get_text("words") if not stray(w)), key=lambda w: (axis(w), pos(w)))
    lines: list[list] = []
    ref: list[float] = []
    for w in ws:
        if lines and abs(ref[-1] - axis(w)) <= tol:
            lines[-1].append(w)
        else:
            lines.append([w])
            ref.append(axis(w))
    return [" ".join(w[4] for w in sorted(ln, key=pos)) for ln in lines]


def read_pages(local_path: str) -> list[list[str]]:
    import pymupdf
    pymupdf.TOOLS.mupdf_display_errors(False)
    with pymupdf.open(local_path) as doc:
        return [_page_lines(p) for p in doc]


def _join_thousands(s: str, ncols: int) -> str:
    """'Urban 68.4 1 148 89.1 ...' -> 'Urban 68.4 1,148 89.1 ...' while the row has
    more trailing numbers than the table has columns."""
    toks = s.split()
    while True:
        n = 0
        while n < len(toks) and _NUMTOK.match(toks[-1 - n]):
            n += 1
        if n <= ncols or (n == len(toks) == ncols + 1):   # numeric row label ("1")
            return " ".join(toks)
        tail0 = max(len(toks) - n, 1)
        pairs = [i for i in range(tail0, len(toks) - 1)
                 if re.fullmatch(r"\(?\d{1,3}", toks[i]) and re.fullmatch(r"\d{3}\)?", toks[i + 1])]
        if not pairs:
            return " ".join(toks)
        i = pairs[-1]
        toks[i:i + 2] = [toks[i] + "," + toks[i + 1]]


def _clip_pages(local_path: str, pages: list[list[str]]) -> list[list[str]]:
    """Pages whose table sits beside a text column: keep only the words inside
    the box spanned by the table's own underscore rules (title to last rule)."""
    import pymupdf
    pymupdf.TOOLS.mupdf_display_errors(False)
    with pymupdf.open(local_path) as doc:
        for pi, p in enumerate(doc):
            text = " ".join(p.get_text().split())
            if ". . . ." in text or "...." in text:
                continue
            for title in _CLIP:
                if title not in text:
                    continue
                key = title.split()[:3]
                ws = p.get_text("words")
                hit = [w for i, w in enumerate(ws[:-2])
                       if [w[4], ws[i + 1][4], ws[i + 2][4]] == key]
                if not hit:
                    continue
                tx, ty = hit[0][0], hit[0][1]
                rules = [w for w in ws if re.fullmatch(r"_{5,}", w[4]) and w[1] > ty
                         and abs(w[0] - tx) < 20]
                if not rules:
                    raise ValueError(f"{title!r}: no table rules found on p{pi + 1}")
                x0 = min(w[0] for w in rules) - 2
                x1 = max(w[2] for w in rules) + 2
                y1 = max(w[3] for w in rules)
                pages[pi] = _group_lines([w for w in ws if w[0] >= x0 and w[2] <= x1
                                          and ty - 2 <= w[1] <= y1])
    return pages


def _prep(pages: list[list[str]]) -> list[list[str]]:
    out = []
    for lines in pages:
        toc = sum("...." in l or ". . . ." in l for l in lines) >= 3
        new, tid, seen = [], None, set()
        for s in lines:
            if _RULE.match(s):
                continue
            m = re.match(r"^(\D*[A-Za-z)]) (\d)$", s)
            if m and _norm_heading(m.group(1)) in {**_BASE_HEADINGS, **HEADINGS}:
                s = m.group(1)            # heading with a spaced footnote marker
            if s == "at birth" and new and new[-1] == "Mother's age":
                new[-1] = "Mother's age at birth"
                continue
            if not toc and re.match(r"^Table \d", s):
                m = re.match(r"^Table ([\d.]*\d)", s)
                tid = m.group(1) if m else None
                new.append(s)
                continue
            if tid in _NCOLS and re.fullmatch(r"[1-9a-c]", s):
                s = "Note: (footnote)"        # footnote marker printed on its own line
            if tid in _NCOLS:
                s = _join_thousands(s, _NCOLS[tid])
            if tid == "10.2":
                age = s.split(" ", 1)[0]
                if re.fullmatch(r"<?\d+(-\d+)?", age) and len(s.split()) == 11:
                    if age not in _EBF_AGES or age in seen:
                        continue
                    seen.add(age)
            new.append(s)
            if tid in _END_AT_TOTAL and re.match(r"^Total [\d.]+ ", s):
                new.append("Note: (end of table)")   # text runs on with no note
                tid = None
        out.append(new)
    return out


def _last_page(pages, title):
    hits = [pi for pi, p in enumerate(pages)
            if sum("...." in l or ". . . ." in l for l in p) < 3 and any(l.startswith(title) for l in p)]
    if not hits:
        raise ValueError(f"{title!r} not found")
    return pages[hits[-1]]


def _rec(topic, population, slug, blabel, bval, value, unit="percent", base=None,
         table="", code="", sex="total", age_group="Total"):
    return {"topic": topic, "population": population, "sex": sex, "age_group": age_group,
            "breakdown": slug, "breakdown_label": blabel, "breakdown_value": bval,
            "geography": "Total country", "value": value, "unit": unit, "ci_low": None,
            "ci_high": None, "base_n": base, "flag": "", "table_ref": f"Table {table}",
            "series_code": code}


def _anc4(pages) -> list[dict]:
    """Table 9.2: transposed (rows = visit categories; Urban, Rural, Total)."""
    lines = _last_page(pages, "Table 9.2 Number of antenatal care visits")
    four = [m for m in (re.match(r"^4\+ ([\d.]+) ([\d.]+) ([\d.]+)$", s) for s in lines) if m]
    if len(four) != 1:
        raise ValueError(f"Table 9.2: '4+' row not found once ({len(four)})")
    out = []
    for i, lab in enumerate(("Urban", "Rural", "Total")):
        slug, bl = ("total", "Total") if lab == "Total" else ("residence", "Residence")
        out.append(_rec("anc_4plus_visits", _WOMEN_LB5, slug, bl, lab, float(four[0].group(i + 1)),
                        table="9.2", code="T9.2:4+", sex="female", age_group="15-49"))
    return out


def _mmr(pages) -> list[dict]:
    lines = _last_page(pages, "Table 12.3 Direct estimates of maternal mortality")
    for s in lines:
        m = re.match(r"^Maternal mortality ratio \(MMR\)\d? ([\d,]+) [\d,]+$", s)
        if m:
            return [_rec("maternal_mortality_ratio", MMR_POP, "total", "Total", "Total",
                         float(m.group(1).replace(",", "")), unit="per_100000_live_births",
                         table="12.3", code="T12.3:mmr", sex="female", age_group="15-49")]
    raise ValueError("Table 12.3: MMR row not found")


def parse(local_path: str):
    pages = _prep(_clip_pages(local_path, read_pages(local_path)))
    recs: list[dict] = []
    for spec in SPECS:
        recs.extend(parse_table(pages, spec, HEADINGS, WRAPPED))
    recs.extend(_anc4(pages))
    recs.extend(_mmr(pages))
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"malawi_dhs_2000": parse}
SOURCE_FILE = ("Malawi", "malawi_dhs_2000_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_any", _CMW): 30.6,
    ("contraceptive_prevalence_modern", _CMW): 26.1,
    ("neonatal_mortality_rate", _MORT10): 45.7,
    ("anc_4plus_visits", _WOMEN_LB5): 56.0,
    ("low_birth_weight", _LBW): 4.9,
    ("vaccination_dtp3", _V): 84.2,
    ("vaccination_mcv1", _V): 83.2,
    ("fully_vaccinated_basic", _V): 70.1,
    ("ari_care_sought", _ARI): 26.7,
    ("diarrhoea_ors", _DIA): 47.9,
    ("stunting", _ANTH): 49.0,
    ("wasting", _ANTH): 5.5,
    ("underweight", _ANTH): 25.4,
    ("maternal_mortality_ratio", MMR_POP): 1120.0,
}
