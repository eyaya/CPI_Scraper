"""Rwanda Interim DHS 2007-08 final report (MOH, NISR, with Macro International) -> tidy health rows.

Official name: "Rwanda Interim Demographic and Health Survey 2007-08" (2007-08
RIDHS), an interim DHS (no anthropometry, HIV testing or maternal mortality
module). Implemented by the Ministry of Health (MOH) and the National Institute of
Statistics of Rwanda (NISR) -- both named as authors -- with technical assistance
from Macro International (MEASURE DHS). Fieldwork December 2007 - April 2008 ->
period 2007, reference_period "2007/08".

Source: NISR's own file (statistics.gov.rw/sites/default/files/documents/2025-01/
Rwanda Interim Demographic and Health Survey Report (2007-08).pdf); see
sources/rwanda_dhs_2007.yaml.

Breakdowns as printed: residence, 5 provinces (Kigali city, South, West, North,
East -> region), education, wealth quintile, age, ...

Populations: ANC is for the most recent live birth in the 5 years preceding the
survey; delivery tables for live births in the 5 years; health insurance is the
percentage of HOUSEHOLDS in which at least one member is covered (Table 2.6).

Module-level workarounds (no engine change):
* Wide tables drawn as rotated text are read in the text's own direction
  (_page_lines, as in zambia_dhs_2013).
* Many counts are printed with a SPACE as thousands separator ("1 084"): when a
  data row has more numbers than the table's columns, an adjacent pair
  "1-3 digits" + "3 digits" is rejoined (_join_thousands).
* Headings printed with a spaced footnote marker ("Previous birth interval 2")
  lose the marker.
* Table 7.2 (ANC visits) is transposed, by residence, beside a text column: the
  "4+" and "Number of women" rows are read with a regex (_anc4).
* Child mortality by background (9.2, 9.3) is for the 10-year period, no Total.

NOT IN THIS ROUND: ITN household ownership and children under an ITN (Tables
8.1 / 8.3 print any net, ever-treated net and LLIN, but no ITN column);
anthropometry, HIV prevalence, maternal mortality (modules not included in the
interim survey); exclusive breastfeeding (no breastfeeding-status table);
postnatal checks and birth weight (not tabulated); demand satisfied by modern
methods (no need-and-demand table); ANC 8+.
"""
from __future__ import annotations

import collections
import re

from .dhs_report import HEADINGS as _BASE_HEADINGS
from .dhs_report import Col, TableSpec, _norm_heading, page_lines, parse_table, to_frame

SURVEY = "Rwanda DHS 2007"
PERIOD = "2007"
REFERENCE_PERIOD = "2007/08"

HEADINGS = {
    "province": "region",
    "religion": "religion",
    "birth size": "size_at_birth",
    "employment (past 12 months)": "employment",
    "employment (last 12 months)": "employment",
    "mother's status": "mother_interview_status",
    "breastfeeding status": "breastfeeding_status",
    "type of diarrhea": "diarrhoea_type",
    "age in years": "age",
    "number of children ever born": "children_ever_born",
}
WRAPPED = {"not interviewed, but", "not interviewed, and", "number of living"}

_CMW = "Currently married women age 15-49"
_LB5 = "Live births in the 5 years preceding the survey"
_WOMEN_LB5 = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_V = "Children age 12-23 months"
_ARI = "Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey"
_DIA = "Children under age 5 with diarrhoea in the 2 weeks preceding the survey"
_ANC = "Children age 6-59 months tested for anaemia"
_ANW = "Women age 15-49 tested for anaemia"
_MORT10 = "Births in the 10-year period preceding the survey"
_MORT = dict(unit="per_1000_live_births")
_PY = "based on 250-499 unweighted person-years"

SPECS = [
    # % households with >=1 member covered, N households | type: Mutual, RAMA, MMA, Private,
    # Other | N households with insurance
    TableSpec("2.6", "Health insurance", 8, [Col(0, "health_insurance_coverage", 1)],
              population="Households", header_end=r"^province\b"),
    # Any, Any modern, F.ster, M.ster, Pill, IUD, Inj, Impl, M.condom, F.condom, LAM, SDM,
    # Any trad, Periodic abst., Withdrawal, Folk, Not using, Total, N
    TableSpec("5.5", "Current use of contraception by background", 19,
              [Col(0, "contraceptive_prevalence_any", 18), Col(1, "contraceptive_prevalence_modern", 18)],
              population=_CMW, sex="female", age_group="15-49"),
    # Doctor, Nurse/midwife, TBA, Other, No one, Missing, Total, % skilled, N women
    TableSpec("7.1", "Antenatal care", 9, [Col(7, "anc_skilled_provider", 8)],
              population=_WOMEN_LB5, sex="female", age_group="15-49"),
    # Public, Private, Home, Other, Missing, Total, % facility, N births
    TableSpec("7.6", "Place of delivery", 8, [Col(6, "facility_delivery", 7)], population=_LB5),
    # Doctor, Nurse/midwife, Aux. nurse/midwife, TBA, Relative/other, No one, DK, Total,
    # % skilled, N births
    TableSpec("7.7", "Assistance during delivery", 10,
              [Col(8, "skilled_birth_attendance", 9)], population=_LB5),
    # BCG, DPT/Penta 1-3, Polio 0-3, Measles, All basic, None, % card seen, N
    TableSpec("7.9", "Vaccinations by background characteristics", 13,
              [Col(3, "vaccination_dtp3", 12), Col(8, "vaccination_mcv1", 12),
               Col(9, "fully_vaccinated_basic", 12)],
              population=_V, age_group="12-23 months"),
    # % ARI, N children, % advice/treatment from facility/provider, % antibiotics, N with ARI
    TableSpec("7.11", "Prevalence and treatment of symptoms of ARI", 5,
              [Col(2, "ari_care_sought", 4)], population=_ARI, age_group="0-59 months"),
    # Taken to provider, ORS, RHF, ORS or RHF, Incr. fluids, ORT or incr., Antibiotic,
    # Antimotility, Zinc, IV, Home remedy, Missing, None, N
    TableSpec("7.14", "Diarrhea treatment", 14,
              [Col(1, "diarrhoea_ors", 13), Col(8, "diarrhoea_zinc", 13)],
              population=_DIA, age_group="0-59 months"),
    # Any, mild, moderate, severe, N
    TableSpec("8.8", "Prevalence of anemia in children", 5, [Col(0, "anaemia_children", 4)],
              population=_ANC, age_group="6-59 months"),
    TableSpec("8.9", "Prevalence of anemia in women", 5, [Col(0, "anaemia_women", 4)],
              population=_ANW, sex="female", age_group="15-49"),
    TableSpec("9.1", "Early childhood mortality rates", 5,
              [Col(0, "neonatal_mortality_rate", **_MORT)],
              population="Births in the 5-year period indicated", header_end=r"^the survey\b",
              default_breakdown=("years_preceding_survey", "Years preceding the survey")),
    TableSpec("9.2", "Early childhood mortality rates by socioeconomic", 5,
              [Col(0, "neonatal_mortality_rate", **_MORT)], population=_MORT10, paren_flag=_PY),
    TableSpec("9.3", "Early childhood mortality rates by demographic", 5,
              [Col(0, "neonatal_mortality_rate", **_MORT)], population=_MORT10, paren_flag=_PY),
]
_NCOLS = {s.table: s.ncols for s in SPECS}
_NUMTOK = re.compile(r"^\(?[\d.,]+\)?$|^\*$|^na$")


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


def _prep(pages: list[list[str]]) -> list[list[str]]:
    out = []
    for lines in pages:
        toc = sum("...." in l for l in lines) >= 3
        new, tid = [], None
        for s in lines:
            s = re.sub(r"^Notes:", "Note:", s)
            m = re.match(r"^(\D*[A-Za-z)]) (\d)$", s)
            if m and _norm_heading(m.group(1)) in {**_BASE_HEADINGS, **HEADINGS}:
                s = m.group(1)            # heading with a spaced footnote marker
            if not toc and re.match(r"^Table \d", s):
                m = re.match(r"^Table ([\d.]*\d)", s)
                tid = m.group(1) if m else None
            elif tid in _NCOLS:
                s = _join_thousands(s, _NCOLS[tid])
            new.append(s)
        out.append(new)
    return out


def _last_page(pages, title):
    hits = [pi for pi, p in enumerate(pages)
            if sum("...." in l for l in p) < 3 and any(title in l for l in p)]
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
    """Table 7.2: transposed (rows = visit categories; Urban, Rural, Total), set
    beside a text column, so the rows are matched at the end of the line."""
    lines = _last_page(pages, "Table 7.2 Number of antenatal care visits")
    num = r"([\d,]+(?:\.\d+)?)"
    four = [m for m in (re.search(rf"(?:^|\s)4\+ {num} {num} {num}$", s) for s in lines) if m]
    nw = [m for m in (re.search(rf"(?:^|\s)Number of women {num} {num} {num}$",
                                _join_thousands(s, 3)) for s in lines) if m]
    if len(four) != 1 or len(nw) != 1:
        raise ValueError(f"Table 7.2: '4+' / 'Number of women' rows not found once ({len(four)}, {len(nw)})")
    out = []
    for i, lab in enumerate(("Urban", "Rural", "Total")):
        slug, bl = ("total", "Total") if lab == "Total" else ("residence", "Residence")
        out.append(_rec("anc_4plus_visits", _WOMEN_LB5, slug, bl, lab, float(four[0].group(i + 1)),
                        base=float(nw[0].group(i + 1).replace(",", "")), table="7.2",
                        code="T7.2:4+", sex="female", age_group="15-49"))
    return out


def parse(local_path: str):
    pages = _prep(read_pages(local_path))
    recs: list[dict] = []
    for spec in SPECS:
        recs.extend(parse_table(pages, spec, HEADINGS, WRAPPED))
    recs.extend(_anc4(pages))
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"rwanda_dhs_2007": parse}
SOURCE_FILE = ("Rwanda", "rwanda_dhs_2007_final_report.pdf")
CHECKS = {
    ("health_insurance_coverage", "Households"): 68.1,
    ("contraceptive_prevalence_any", _CMW): 36.4,
    ("contraceptive_prevalence_modern", _CMW): 27.4,
    ("anc_skilled_provider", _WOMEN_LB5): 95.8,
    ("anc_4plus_visits", _WOMEN_LB5): 23.9,
    ("facility_delivery", _LB5): 45.2,
    ("skilled_birth_attendance", _LB5): 52.1,
    ("vaccination_dtp3", _V): 89.8,
    ("vaccination_mcv1", _V): 90.4,
    ("fully_vaccinated_basic", _V): 80.4,
    ("ari_care_sought", _ARI): 28.0,
    ("diarrhoea_ors", _DIA): 21.3,
    ("anaemia_children", _ANC): 47.5,
    ("anaemia_women", _ANW): 27.1,
}
