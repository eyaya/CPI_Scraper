"""Rwanda DHS 2005 final report (Direction de la Statistique / INSR, with ORC Macro) -> tidy health rows.

Official name: "Rwanda Demographic and Health Survey 2005" (RDHS-III), DHS-5.
Carried out February - July 2005 by the Direction de la Statistique of the
Ministry of Finance and Economic Planning (renamed Institut National de la
Statistique du Rwanda, INSR, in September 2005; now NISR), with assistance from
TRAC, the Laboratoire National de Référence and the Service National de
Recensement; ORC Macro (MEASURE DHS) gave technical assistance. Period 2005,
reference_period "2005".

Source: the NSO's own file on its former website
(www.statistics.gov.rw/IMG/pdf/dhs2005.pdf) via its Wayback `id_` capture; see
sources/rwanda_dhs_2005.yaml.

Breakdowns as printed: residence, 5 provinces (Kigali city, South, West, North,
East -> region), education, wealth quintile, age, ...

DHS-5 conventions (populations written as the tables state them): delivery
tables cover live births in the 5 years; the facility-delivery figure printed as
its own column (Table 8.8) is for the most recent birth; the postnatal table
covers only births outside a health facility; birth weight (Table 8.7) is a
distribution of ALL births including those not weighed, so "less than 2.5 kg" is
a share of all births (its own population); breastfeeding is for youngest
children under three (the <2, 2-3, 4-5 month rows are kept, "<6" is the Total).
Anaemia in women covers all women 15-49 tested. The MMR (Table 12.4) is for
2000-2004 (no CI printed).

Module-level workarounds (no engine change):
* Wide tables are drawn as rotated text on portrait pages; such pages are read
  in the text's own direction (_page_lines, as in zambia_dhs_2013).
* Table 5.4 (rotated) prints one count with a space as thousands separator
  ("4 766"); it is rejoined when a row has one number too many.
* Table 8.2 (ANC visits) is transposed, by residence, beside a text column: the
  "4+" and "Number of women" rows are read with a regex (_anc4).
* Table 15.4 is followed by text with no note: the table is closed after its
  Total row.
* Table 15.6 repeats 15.4's national HIV total: its Total row is not emitted.
* Child mortality by background (11.2, 11.3) is for the 10-year period, no Total.

NOT IN THIS ROUND: ANC from a skilled provider and skilled birth attendance
(Tables 8.1 / 8.6 print "trained personnel", which includes trained
traditional birth attendants -- not the skilled-provider definition); facility
delivery for all births (Table 8.5 prints public and private sector separately
with no "health facility" column; figures are never derived); ARI care sought
(Table 8.11 prints treatment for ARI and/or fever combined); demand satisfied by
modern methods (Table 7.3 prints total demand satisfied only); overweight (no
+2 SD column); zinc / ORS+zinc; newborn postnatal check; health insurance; ANC 8+.
"""
from __future__ import annotations

import collections
import re

from .dhs_report import Col, TableSpec, page_lines, parse_table, to_frame

SURVEY = "Rwanda DHS 2005"
PERIOD = "2005"
REFERENCE_PERIOD = "2005"

HEADINGS = {
    "province": "region",
    "religion": "religion",
    "birth size": "size_at_birth",
    "employment (past 12 months)": "employment",
    "employment (last 12 months)": "employment",
    "type of union": "union_type",
    "number of children ever born": "children_ever_born",
    "mother's status": "mother_interview_status",
    "currently pregnant": "maternity_status",
    "circumcision status": "circumcision",
    "number of times slept away": "times_away",
    "birth in the past 3 years": "birth_past_3_years",
    "away for more than one month": "time_away",
}
WRAPPED = {"not interviewed, but", "not interviewed, and"}

_CMW = "Currently married women age 15-49"
_LBW = "Live births in the 5 years preceding the survey (all births, including those not weighed)"
_LAST = "Most recent live births in the 5 years preceding the survey"
_PNC = ("Women whose most recent live birth in the 5 years preceding the survey occurred "
        "outside a health facility")
_V = "Children age 12-23 months"
_DIA = "Children under age 5 with diarrhoea in the 2 weeks preceding the survey"
_ANTH = "Children under age 5 (de facto, measured)"
_EBF = "Youngest children age 0-5 months living with their mother"
_ITNC = "Children under age 5"
_ANC = "Children age 6-59 months tested for anaemia"
_ANW = "Women age 15-49 tested for anaemia"
_WOMEN_LB5 = "Women with a live birth in the 5 years preceding the survey (most recent birth)"
_MORT10 = "Births in the 10-year period preceding the survey"
HIV_W = "Women age 15-49 tested for HIV"
HIV_M = "Men age 15-49 tested for HIV"
HIV_T = "Women and men age 15-49 tested for HIV"
MMR_POP = "Live births in the period 2000-2004"
_MORT = dict(unit="per_1000_live_births")
_PY = "based on 250-499 unweighted person-years"


def _hiv(table, title):
    return [TableSpec(table, title, 6, [Col(i, "hiv_prevalence", i + 1)], population=pop,
                      sex=sex, age_group="15-49")
            for i, sex, pop in ((0, "female", HIV_W), (2, "male", HIV_M), (4, "total", HIV_T))]


SPECS = [
    # Any, Any modern, F.ster, Pill, Inj, M.condom, LAM, SDM/beads, Other modern, Any trad,
    # Periodic abst., Withdrawal, Not using, Total, N
    TableSpec("5.4", "Current use of contraception by background", 15,
              [Col(0, "contraceptive_prevalence_any", 14), Col(1, "contraceptive_prevalence_modern", 14)],
              population=_CMW, sex="female", age_group="15-49"),
    # C-section | weight: not weighed, <2.5, 2.5+, Total | size: v.small, smaller, avg+,
    # Total | N births
    TableSpec("8.7", "Delivery characteristics", 10, [Col(2, "low_birth_weight", 9)],
              population=_LBW),
    # % delivered in facility, N births | outside facility: 0-2d, 3-6d, 7-41d, DK, none,
    # Total, N births outside a facility
    TableSpec("8.8", "Postnatal care", 9,
              [Col(0, "facility_delivery", 1)], population=_LAST),
    TableSpec("8.8", "Postnatal care", 9,
              [Col(2, "postnatal_check_mother_2days", 8)], population=_PNC, sex="female",
              age_group="15-49"),
    # BCG, DPT1-3, Polio0-3, Measles, All, None, % card seen, N
    TableSpec("8.10", "Vaccinations by background characteristics", 13,
              [Col(3, "vaccination_dtp3", 12), Col(8, "vaccination_mcv1", 12),
               Col(9, "fully_vaccinated_basic", 12)],
              population=_V, age_group="12-23 months"),
    # Taken to provider, ORS, RHF, ORS or RHF, Incr. fluids, ORT, Pill/syrup, Injection,
    # Home remedy, None, N
    TableSpec("8.14", "Diarrhea treatment", 11, [Col(1, "diarrhoea_ors", 10)],
              population=_DIA, age_group="0-59 months"),
    # Any: >=1, >1, avg | ever-treated: >=1, >1, avg | ITN: >=1, >1, avg | N households
    TableSpec("9.1", "Household possession of mosquito nets", 10,
              [Col(6, "itn_household_ownership", 9)], population="Households"),
    # Any net, ever-treated, ITN, N children
    TableSpec("9.2", "Use of mosquito nets by children", 4,
              [Col(2, "itn_use_children", 3)], population=_ITNC, age_group="0-59 months"),
    # Not bf, Excl, +water, +water-based, +other milk, +compl., Total, N, % bottle, N
    TableSpec("10.2", "Breastfeeding status by age", 10, [Col(1, "exclusive_breastfeeding", 7)],
              population=_EBF, age_group="0-5 months", header_end=r"^months\b",
              default_breakdown=("age", "Age in months")),
    # Any, mild, moderate, severe, N
    TableSpec("10.8", "Prevalence of anemia in children", 5, [Col(0, "anaemia_children", 4)],
              population=_ANC, age_group="6-59 months"),
    TableSpec("10.9", "Prevalence of anemia in women", 5, [Col(0, "anaemia_women", 4)],
              population=_ANW, sex="female", age_group="15-49"),
    # HAZ: <-3, <-2 | WHZ: <-3, <-2 | WAZ: <-3, <-2 | N
    TableSpec("10.12", "Nutritional status of children", 7,
              [Col(1, "stunting", 6), Col(3, "wasting", 6), Col(5, "underweight", 6)],
              population=_ANTH, age_group="0-59 months"),
    TableSpec("11.1", "Early childhood mortality rates", 5,
              [Col(0, "neonatal_mortality_rate", **_MORT)],
              population="Births in the 5-year period indicated", header_end=r"^the survey\b",
              default_breakdown=("years_preceding_survey", "Years preceding the survey")),
    TableSpec("11.2", "Early childhood mortality rates by background", 5,
              [Col(0, "neonatal_mortality_rate", **_MORT)], population=_MORT10, paren_flag=_PY),
    TableSpec("11.3", "Early childhood mortality rates by demographic", 5,
              [Col(0, "neonatal_mortality_rate", **_MORT)], population=_MORT10, paren_flag=_PY),
    *_hiv("15.4", "HIV prevalence by background"),
    *_hiv("15.6", "HIV prevalence by sociodemographic"),
]

_DROP_TOTAL = {"15.6"}
_END_AT_TOTAL = {"15.4"}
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


def _prep(pages: list[list[str]]) -> list[list[str]]:
    out = []
    for lines in pages:
        toc = sum("...." in l for l in lines) >= 3
        new, tid = [], None
        for s in lines:
            s = re.sub(r"^Notes:", "Note:", s)
            if not toc and re.match(r"^Table \d", s):
                m = re.match(r"^Table ([\d.]*\d)", s)
                tid = m.group(1) if m else None
            if tid == "5.4":   # rotated page: "4 766" is one thousands-spaced number
                toks = s.split()
                if (len(toks) > 16 and all(re.fullmatch(r"[\d.,]+", t) for t in toks[-16:])
                        and re.fullmatch(r"\d{1,2}", toks[-2]) and re.fullmatch(r"\d{3}", toks[-1])):
                    s = " ".join(toks[:-2] + [toks[-2] + "," + toks[-1]])
            if tid == "10.2":
                age = s.split(" ", 1)[0]
                if re.fullmatch(r"<?\d+(-\d+)?", age) and len(s.split()) == 11:
                    if age == "<6":
                        s = "Total " + s.split(" ", 1)[1]
                    elif age not in _EBF_AGES:
                        continue
            new.append(s)
            if tid in _END_AT_TOTAL and re.match(r"^Total [\d.]+ ", s):
                new.append("Note: (end of table)")   # text runs on with no note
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
    """Table 8.2: transposed (rows = visit categories; Urban, Rural, Total), set
    beside a text column, so the rows are matched at the end of the line."""
    lines = _last_page(pages, "Table 8.2 Number of antenatal care visits")
    num = r"([\d,]+(?:\.\d+)?)"
    four = [m for m in (re.search(rf"(?:^|\s)4\+ {num} {num} {num}$", s) for s in lines) if m]
    nw = [m for m in (re.search(rf"(?:^|\s)Number of women {num} {num} {num}$", s) for s in lines) if m]
    if len(four) != 1 or len(nw) != 1:
        raise ValueError(f"Table 8.2: '4+' / 'Number of women' rows not found once ({len(four)}, {len(nw)})")
    out = []
    for i, lab in enumerate(("Urban", "Rural", "Total")):
        slug, bl = ("total", "Total") if lab == "Total" else ("residence", "Residence")
        out.append(_rec("anc_4plus_visits", _WOMEN_LB5, slug, bl, lab, float(four[0].group(i + 1)),
                        base=float(nw[0].group(i + 1).replace(",", "")), table="8.2",
                        code="T8.2:4+", sex="female", age_group="15-49"))
    return out


def _mmr(pages) -> list[dict]:
    lines = _last_page(pages, "Table 12.4 Maternal mortality")
    for s in lines:
        m = re.match(r"^Maternal mortality ratio \(MMR\)[a-z]? (\d+)$", s)
        if m:
            return [_rec("maternal_mortality_ratio", MMR_POP, "total", "Total", "Total",
                         float(m.group(1)), unit="per_100000_live_births", table="12.4",
                         code="T12.4:mmr", sex="female", age_group="15-49")]
    raise ValueError("Table 12.4: MMR row not found")


def parse(local_path: str):
    pages = _prep(read_pages(local_path))
    recs: list[dict] = []
    for spec in SPECS:
        got = parse_table(pages, spec, HEADINGS, WRAPPED)
        if spec.table in _DROP_TOTAL:
            got = [r for r in got if r["breakdown"] != "total"]
        recs.extend(got)
    recs.extend(_anc4(pages))
    recs.extend(_mmr(pages))
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"rwanda_dhs_2005": parse}
SOURCE_FILE = ("Rwanda", "rwanda_dhs_2005_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_any", _CMW): 17.4,
    ("contraceptive_prevalence_modern", _CMW): 10.3,
    ("anc_4plus_visits", _WOMEN_LB5): 13.3,
    ("facility_delivery", _LAST): 29.3,
    ("postnatal_check_mother_2days", _PNC): 3.7,
    ("vaccination_dtp3", _V): 87.0,
    ("vaccination_mcv1", _V): 85.6,
    ("fully_vaccinated_basic", _V): 75.2,
    ("diarrhoea_ors", _DIA): 11.6,
    ("itn_household_ownership", "Households"): 14.7,
    ("itn_use_children", _ITNC): 13.0,
    ("exclusive_breastfeeding", _EBF): 88.4,
    ("anaemia_children", _ANC): 56.3,
    ("anaemia_women", _ANW): 32.8,
    ("stunting", _ANTH): 45.3,
    ("underweight", _ANTH): 22.5,
    ("hiv_prevalence", HIV_W): 3.6,
    ("hiv_prevalence", HIV_M): 2.3,
    ("hiv_prevalence", HIV_T): 3.0,
    ("maternal_mortality_ratio", MMR_POP): 750.0,
}
