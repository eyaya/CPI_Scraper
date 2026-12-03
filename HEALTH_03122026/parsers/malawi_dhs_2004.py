"""Malawi DHS 2004 final report (NSO, with ORC Macro) -> tidy health rows.

Official name: "Malawi Demographic and Health Survey 2004" (2004 MDHS), DHS-4.
Implemented by the National Statistical Office (NSO); ORC Macro (MEASURE DHS+)
gave technical assistance. Fieldwork October 2004 - January 2005 -> period 2004,
reference_period "2004/05".

Source: THE DHS PROGRAM (ICF) COPY, AS A FALLBACK (FR175). NSO's former sites
(www.nso.malawi.net, www.nsomalawi.mw/images/stories/data_on_line/demography/
dhs2004/) held only the stats flash and the preliminary report for this round
(Wayback CDX checked), and the current CMS (cms.nsomalawi.mw/api/web/
publications) has no 2004 MDHS item. See sources/malawi_dhs_2004.yaml.

Breakdowns as printed: residence, 3 regions (Northern / Central / Southern ->
region), the districts printed in each table (slug `district`), education,
wealth quintile, age, ...

DHS-4 conventions (populations written as the tables state them): ANC and
postnatal care are for women with a live birth in the 5 years (most recent
birth); birth weight (Table 9.9) is a distribution of ALL births in the 5 years
(those not weighed are in "don't know/missing"), so "less than 2.5 kg" is a share
of all births (its own population); breastfeeding (10.2) is for youngest children
under three (the <2, 2-3, 4-5 month rows are kept, "<6" is the Total); anaemia in
women covers all women 15-49 tested; MMR (13.3) is for the 7 years (0-6) before
the survey, no CI printed.

Module-level workarounds (no engine change):
* Wide tables drawn as rotated text are read in the text's own direction
  (_page_lines, as in zambia_dhs_2013).
* Tables 10.9 and 14.3 sit inside the right-hand text column: on those pages
  only the words at or right of the table title, down to the first full-width
  text line, are read (_clip_pages).
* Headings printed with a spaced footnote marker lose it; a footnote marker
  printed on a line of its own starts the notes (ends a table).
* Continuation pages repeat the full title with "(continued)"; they are renamed
  "Table X—Continued" so the engine joins them to the first page.
* Labels hyphenated over two lines ("Mother's educa-" / "tion4", "Mother inter-" /
  "viewed") are rejoined.
* Several tables run straight into text with no note: every table is closed
  after its Total row (the last row of each table here).
* Table 9.2 (ANC visits) is transposed, by residence: the "4+" and "Number of
  women" rows are read directly (_anc4). The MMR is read from its line (_mmr).
* Tables 12.4 / 12.6 print "a" for Lilongwe (observed estimate not shown, see the
  report's Appendix G): treated as suppressed, not emitted.
* Table 12.6 repeats 12.4's national HIV total: its Total row is not emitted.
* Child mortality by background (8.2, 8.3) is for the 10-year period, no Total.

NOT IN THIS ROUND: ANC from a skilled provider and skilled birth attendance
(Tables 9.1 / 9.8 print each provider but no skilled-provider column; figures are
never derived); facility delivery (Table 9.7 prints public and private sectors
separately with no "health facility" column); ARI care sought (Table 9.16 prints
treatment for ARI and/or fever combined); demand satisfied by modern methods
(Table 7.3 prints total demand satisfied only); overweight (no +2 SD column);
zinc; newborn postnatal check; health insurance; ANC 8+.
"""
from __future__ import annotations

import collections
import re

from .dhs_report import HEADINGS as _BASE_HEADINGS
from .dhs_report import Col, TableSpec, _group_lines, _norm_heading, page_lines, parse_table, to_frame

SURVEY = "Malawi DHS 2004"
PERIOD = "2004"
REFERENCE_PERIOD = "2004/05"

HEADINGS = {
    "district": "district",
    "districts": "district",
    "religion": "religion",
    "ethnicity": "ethnicity",
    "sex of child": "sex",
    "child's sex": "sex",
    "birth size": "size_at_birth",
    "size at birth": "size_at_birth",
    "mother's status": "mother_interview_status",
    "employment (past 12 months)": "employment",
    "children ever born": "children_ever_born",
    "type of union": "union_type",
    "currently pregnant": "maternity_status",
    "male circumcision": "circumcision",
    "age in years": "age",
    "preganacy/ breastfeeding status": "maternity_status",
    "pregnancy/ breastfeeding status": "maternity_status",
    "births in the past 3 years": "births_past_3_years",
    "circumcision status": "circumcision",
    "number of times slept away from home in past 12 months": "times_away",
    "time away in past 12 months": "time_away",
    "marital status": "marital_status",
    "number of times slept away": "times_away",
    "away for more than one month": "time_away",
}
WRAPPED = {"number of living", "not interviewed, but", "not interviewed, and", "secondary and",
           "secondary",
           "mother not interviewed, but in", "mother not interviewed, and", "mother not",
           "mother not interviewed, but", "mother not interviewed, and not"}

_CMW = "Currently married women age 15-49"
_WOMEN_LB5 = "Women with a live birth in the 5 years preceding the survey (most recent birth)"
_LBW = "Live births in the 5 years preceding the survey (all births, including those not weighed)"
_V = "Children age 12-23 months"
_DIA = "Children under age 5 with diarrhoea in the 2 weeks preceding the survey"
_ANTH = "Children under age 5 (de facto, measured)"
_EBF = "Youngest children age 0-5 months living with their mother"
_ITNC = "Children under age 5 who stayed in the household the night before the survey"
_ANC = "Children age 6-59 months tested for anaemia"
_ANW = "Women age 15-49 tested for anaemia"
_MORT10 = "Births in the 10-year period preceding the survey"
HIV_W = "Women age 15-49 tested for HIV"
HIV_M = "Men age 15-49 tested for HIV"
HIV_T = "Women and men age 15-49 tested for HIV"
MMR_POP = "Live births in the 7 years preceding the survey"
_MORT = dict(unit="per_1000_live_births")
_PY = "based on 250-499 unweighted person-years"


def _hiv(table, title):
    return [TableSpec(table, title, 6, [Col(i, "hiv_prevalence", i + 1)], population=pop,
                      sex=sex, age_group="15-49")
            for i, sex, pop in ((0, "female", HIV_W), (2, "male", HIV_M), (4, "total", HIV_T))]


SPECS = [
    # Any, Any modern, F.ster, M.ster, Pill, IUD, Inj, Impl, Condom, Any trad, Rhythm,
    # Withdrawal, Folk, Not using, Total, N
    TableSpec("5.5", "Current use of contraception by background", 16,
              [Col(0, "contraceptive_prevalence_any", 15), Col(1, "contraceptive_prevalence_modern", 15)],
              population=_CMW, sex="female", age_group="15-49"),
    # NN, PNN, 1q0, 4q1, 5q0 (row label carries the approximate calendar years)
    TableSpec("8.1", "Early childhood mortality rates", 5,
              [Col(0, "neonatal_mortality_rate", **_MORT)],
              population="Births in the 5-year period indicated", header_end=r"^the survey\b",
              default_breakdown=("years_preceding_survey", "Years preceding the survey")),
    TableSpec("8.2", "Early childhood mortality rates by background", 5,
              [Col(0, "neonatal_mortality_rate", **_MORT)], population=_MORT10, paren_flag=_PY),
    TableSpec("8.3", "Early childhood mortality rates by demographic", 5,
              [Col(0, "neonatal_mortality_rate", **_MORT)], population=_MORT10, paren_flag=_PY),
    # C-section | weight: <2.5, 2.5+, DK/missing, Total | size: v.small, smaller, avg+, DK,
    # Total | N births
    TableSpec("9.9", "Delivery characteristics", 11, [Col(1, "low_birth_weight", 10)],
              population=_LBW),
    # Within 2 days, 3-6 days, 7-41 days, DK, No PNC, Total, N women
    TableSpec("9.10", "Postnatal care", 7, [Col(0, "postnatal_check_mother_2days", 6)],
              population=_WOMEN_LB5, sex="female", age_group="15-49"),
    # BCG, DPT1-3, Polio0-3, Measles, All, None, % card, N
    TableSpec("9.15", "Vaccinations by background characteristics", 13,
              [Col(3, "vaccination_dtp3", 12), Col(8, "vaccination_mcv1", 12),
               Col(9, "fully_vaccinated_basic", 12)],
              population=_V, age_group="12-23 months"),
    # Taken to facility, ORS, Incr. fluids, ORS or incr., Pill/syrup, Injection, IV,
    # Home remedy, Missing, None, N
    TableSpec("9.19", "Diarrhoea treatment", 11, [Col(1, "diarrhoea_ors", 10)],
              population=_DIA, age_group="0-59 months"),
    # Not bf, Excl., +water, +water-based, +other milk, +compl., Total, N, % bottle, N
    TableSpec("10.2", "Breastfeeding status by age", 10, [Col(1, "exclusive_breastfeeding", 7)],
              population=_EBF, age_group="0-5 months", header_end=r"^(age in )?months\b",
              default_breakdown=("age", "Age in months")),
    # Any, mild, moderate, severe, N
    TableSpec("10.8", "Prevalence of anaemia in children", 5, [Col(0, "anaemia_children", 4)],
              population=_ANC, age_group="6-59 months"),
    TableSpec("10.9", "Prevalence of anaemia in women", 5, [Col(0, "anaemia_women", 4)],
              population=_ANW, sex="female", age_group="15-49"),
    # HAZ: <-3, <-2, mean | WHZ: <-3, <-2, mean | WAZ: <-3, <-2, mean | N
    TableSpec("10.11", "Nutritional status of children", 10,
              [Col(1, "stunting", 9), Col(4, "wasting", 9), Col(7, "underweight", 9)],
              population=_ANTH, age_group="0-59 months"),
    *_hiv("12.4", "HIV prevalence by socioeconomic"),
    *_hiv("12.6", "HIV prevalence by sociodemographic"),
    # Any: >=1, >1, avg | ever-treated: >=1, >1, avg | ITN: >=1, >1, avg | N households
    TableSpec("14.1", "Ownership of mosquito nets", 10,
              [Col(6, "itn_household_ownership", 9)], population="Households"),
    # Any net, ever-treated, ITN, N children
    TableSpec("14.3", "Use of mosquito nets by children", 4,
              [Col(2, "itn_use_children", 3)], population=_ITNC, age_group="0-59 months",
              header_end=r"^(background\s+)?characteristic\b|.*\bCharacteristic night\b"),
]
_NCOLS = {s.table: s.ncols for s in SPECS}
_NUMTOK = re.compile(r"^\(?[\d.,]+\)?$|^\*$|^na$")
_CLIP = ("Table 10.9 Prevalence of anaemia", "Table 14.3 Use of mosquito")
_DROP_TOTAL = {"12.6"}
_EBF_AGES = {"<2", "2-3", "4-5"}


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
    """Re-read the pages whose table sits in the right-hand text column: keep
    only the words at or right of the table title, above the first full-width
    text line below it."""
    import pymupdf
    pymupdf.TOOLS.mupdf_display_errors(False)
    with pymupdf.open(local_path) as doc:
        for pi, p in enumerate(doc):
            text = " ".join(p.get_text().split())
            if "...." in text:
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
                tx, ty = hit[-1][0], hit[-1][1]
                bridge = [w[1] for w in ws if w[1] > ty and w[0] < tx - 1 and w[2] > tx - 6]
                bottom = min(bridge, default=p.rect.height)
                pages[pi] = _group_lines([w for w in ws if w[0] >= tx - 8 and ty - 2 <= w[1] < bottom])
    return pages


def _prep(pages: list[list[str]]) -> list[list[str]]:
    out = []
    for lines in pages:
        toc = sum("...." in l for l in lines) >= 3
        new, tid = [], None
        for s in lines:
            s = re.sub(r"^Notes:", "Note:", s)
            s = re.sub(r"^(Table [\d.]*\d) .*\((?:c|C)ontinued\)$", r"\1—Continued", s)
            m = re.match(r"^(\D*[A-Za-z)]) (\d)$", s)
            if m and _norm_heading(m.group(1)) in {**_BASE_HEADINGS, **HEADINGS}:
                s = m.group(1)            # heading with a spaced footnote marker
            if new and re.search(r"(educa|inter)-$", new[-1]):   # hyphenated label wrap
                new[-1] = new[-1][:-1] + s
                continue
            if not toc and re.match(r"^Table \d", s):
                m = re.match(r"^Table ([\d.]*\d)", s)
                tid = m.group(1) if m else None
                new.append(s)
                continue
            if tid in _NCOLS and (re.fullmatch(r"[1-9a-c]", s) or re.match(r"^[1-9][A-Z][a-z]", s)):
                s = "Note: (footnote)"        # footnote marker printed on its own line
            if tid in ("12.4", "12.6"):           # "a" = observed Lilongwe estimate not shown
                s = re.sub(r"(?<= )a(?= )", "*", s)
            if tid in _NCOLS:
                s = _join_thousands(s, _NCOLS[tid])
            if tid == "10.2":
                age = s.split(" ", 1)[0]
                if re.fullmatch(r"<?\d+(-\d+)?", age) and len(s.split()) == 11:
                    if age == "<6":
                        s = "Total " + s.split(" ", 1)[1]
                    elif age not in _EBF_AGES:
                        continue
            new.append(s)
            if tid in _NCOLS and re.match(r"^Total [\d.(]", s):
                new.append("Note: (end of table)")   # the national row is the last row
                tid = None
        out.append(new)
    return out


def _last_page(pages, title):
    hits = [pi for pi, p in enumerate(pages)
            if sum("...." in l for l in p) < 3 and any(l.startswith(title) for l in p)]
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
    num = r"([\d,]+(?:\.\d+)?)"
    four = [m for m in (re.match(rf"^4\+ {num} {num} {num}$", s) for s in lines) if m]
    nw = [m for m in (re.match(rf"^Number of women {num} {num} {num}$", s) for s in lines) if m]
    if len(four) != 1 or len(nw) != 1:
        raise ValueError(f"Table 9.2: '4+' / 'Number of women' rows not found once ({len(four)}, {len(nw)})")
    out = []
    for i, lab in enumerate(("Urban", "Rural", "Total")):
        slug, bl = ("total", "Total") if lab == "Total" else ("residence", "Residence")
        out.append(_rec("anc_4plus_visits", _WOMEN_LB5, slug, bl, lab, float(four[0].group(i + 1)),
                        base=float(nw[0].group(i + 1).replace(",", "")), table="9.2",
                        code="T9.2:4+", sex="female", age_group="15-49"))
    return out


def _mmr(pages) -> list[dict]:
    lines = _last_page(pages, "Table 13.3 Direct estimates of maternal mortality")
    for s in lines:
        m = re.match(r"^Maternal mortality ratio \(MMR\)\d? ([\d,]+) [\d,]+ [\d,]+$", s)
        if m:
            return [_rec("maternal_mortality_ratio", MMR_POP, "total", "Total", "Total",
                         float(m.group(1).replace(",", "")), unit="per_100000_live_births",
                         table="13.3", code="T13.3:mmr", sex="female", age_group="15-49")]
    raise ValueError("Table 13.3: MMR row not found")


def parse(local_path: str):
    pages = _prep(_clip_pages(local_path, read_pages(local_path)))
    recs: list[dict] = []
    for spec in SPECS:
        got = parse_table(pages, spec, HEADINGS, WRAPPED)
        if spec.table in _DROP_TOTAL:
            got = [r for r in got if r["breakdown"] != "total"]
        recs.extend(got)
    recs.extend(_anc4(pages))
    recs.extend(_mmr(pages))
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"malawi_dhs_2004": parse}
SOURCE_FILE = ("Malawi", "malawi_dhs_2004_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_any", _CMW): 32.5,
    ("contraceptive_prevalence_modern", _CMW): 28.1,
    ("anc_4plus_visits", _WOMEN_LB5): 57.1,
    ("postnatal_check_mother_2days", _WOMEN_LB5): 20.6,
    ("low_birth_weight", _LBW): 5.3,
    ("vaccination_dtp3", _V): 81.5,
    ("vaccination_mcv1", _V): 78.7,
    ("fully_vaccinated_basic", _V): 64.4,
    ("diarrhoea_ors", _DIA): 61.1,
    ("anaemia_children", _ANC): 73.2,
    ("anaemia_women", _ANW): 44.3,
    ("exclusive_breastfeeding", _EBF): 53.3,
    ("itn_use_children", _ITNC): 14.8,
    ("stunting", _ANTH): 47.8,
    ("underweight", _ANTH): 22.0,
    ("itn_household_ownership", "Households"): 27.4,
    ("hiv_prevalence", HIV_W): 13.3,
    ("hiv_prevalence", HIV_M): 10.2,
    ("hiv_prevalence", HIV_T): 11.8,
    ("maternal_mortality_ratio", MMR_POP): 984.0,
}
