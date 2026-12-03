"""Rwanda DHS 2010 final report (NISR, MOH, with ICF International) -> tidy health rows.

Official name: "Rwanda Demographic and Health Survey 2010" (2010 RDHS), DHS-6.
Implemented by the National Institute of Statistics of Rwanda (NISR) with the
Ministry of Health (MOH); ICF International (MEASURE DHS) gave technical
assistance. Fieldwork September 2010 - March 2011 -> period 2010,
reference_period "2010/11".

Source: NISR's own file (statistics.gov.rw/sites/default/files/documents/2025-01/
Rwanda Demographic and Health Survey 2010 - Final Report.pdf); see
sources/rwanda_dhs_2010.yaml.

Breakdowns as printed: residence, 5 provinces (Kigali City, South, West, North,
East -> region), education, wealth quintile, age, ...

DHS-6 conventions: ANC is for the most recent birth in the 5 years; delivery and
birth weight for live births in the 5 years; postnatal checks for the last birth
in the 2 years; breastfeeding for youngest children under 2 (the 0-1, 2-3, 4-5
month rows are kept, the "0-5" row is the Total). Health insurance is printed for
households (at least one member covered, Table 2.15) and for women and men 15-49
(Table 2.16, WOMEN / MEN sections). MMR (Table 16.4) is for the 5 years (0-4)
before the survey, no CI printed.

Module-level workarounds (no engine change):
* Wide tables drawn as rotated text are read in the text's own direction
  (_page_lines, as in zambia_dhs_2013).
* Counts printed with a space as thousands separator are rejoined when a row has
  more numbers than the table's columns (_join_thousands).
* Headings printed with a spaced footnote marker ("Birth order 2") lose it; a
  footnote marker printed on a line of its own starts the notes (ends a table).
* Tables 2.16 / 14.5 / 14.6 print "Total 15-49" and men-only "50-59" / "Total
  men 15-59" rows: "Total 15-49" becomes "Total", the 15-59 rows are dropped;
  14.6 repeats 14.5's national total, so its Total row is not emitted.
* Tables 2.15 and 2.16 are followed by text with no note: they are closed after
  their last Total row.
* Table 9.2 (ANC visits) is transposed, by residence: the "4+" and "Number of
  women" rows are read directly (_anc4). The MMR is read from its line (_mmr).
* Child mortality by background (8.2, 8.3) is for the 10-year period, no Total.

NOT IN THIS ROUND: zinc and ORS+zinc (no zinc column in Table 10.8); ANC 8+;
fully vaccinated by national schedule (basic vaccinations only).
"""
from __future__ import annotations

import collections
import re

from .dhs_report import HEADINGS as _BASE_HEADINGS
from .dhs_report import Col, TableSpec, _norm_heading, page_lines, parse_table, to_frame

SURVEY = "Rwanda DHS 2010"
PERIOD = "2010"
REFERENCE_PERIOD = "2010/11"

HEADINGS = {
    "province": "region",
    "religion": "religion",
    "birth size": "size_at_birth",
    "employment (past 12 months)": "employment",
    "employment (last 12 months)": "employment",
    "employment (last 12 months )": "employment",
    "mother's status": "mother_interview_status",
    "breastfeeding status": "breastfeeding_status",
    "type of diarrhea": "diarrhoea_type",
    "age in years": "age",
    "age (in months)": "age",
    "age (in years)": "age",
    "number of children ever born": "children_ever_born",
    "type of union": "union_type",
    "currently pregnant": "maternity_status",
    "pregnant": "maternity_status",
    "anc for last birth in the last 3 years": "anc_last_birth",
    "male circumcision": "circumcision",
    "times slept away from home in past 12 months": "times_away",
    "time away in past 12 months": "time_away",
}
WRAPPED = {"not interviewed, but", "not interviewed, and", "number of living", "secondary and", "secondary"}

_CMW = "Currently married women age 15-49"
_LB5 = "Live births in the 5 years preceding the survey"
_WOMEN_LB5 = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_WOMEN_LB2 = "Women age 15-49 with a live birth in the 2 years preceding the survey (most recent birth)"
_NB2 = "Most recent live births in the 2 years preceding the survey"
_LBW = "Live births in the 5 years preceding the survey with a reported birth weight"
_V = "Children age 12-23 months"
_ARI = "Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey"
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
MMR_POP = "Live births in the 5-year period preceding the survey"
_MORT = dict(unit="per_1000_live_births")
_PY = "based on 250-499 unweighted person-years"


def _hiv(table, title):
    return [TableSpec(table, title, 6, [Col(i, "hiv_prevalence", i + 1)], population=pop,
                      sex=sex, age_group="15-49")
            for i, sex, pop in ((0, "female", HIV_W), (2, "male", HIV_M), (4, "total", HIV_T))]


SPECS = [
    # % households with >=1 member covered, N households | Mutual, RAMA, MMI, Private |
    # N households with insurance
    TableSpec("2.15", "Health insurance", 7, [Col(0, "health_insurance_coverage", 1)],
              population="Households", header_end=r"^characteristics\b"),
    # % covered, N respondents | Mutual, RAMA, MMI, Private, DK, Total | N covered
    TableSpec("2.16", "Health insurance", 9, [Col(0, "health_insurance_coverage", 1)],
              sections={"WOMEN": "Women age 15-49"}, skip_sections=("MEN",),
              sex="female", age_group="15-49"),
    TableSpec("2.16", "Health insurance", 9, [Col(0, "health_insurance_coverage", 1)],
              sections={"MEN": "Men age 15-49"}, skip_sections=("WOMEN",),
              sex="male", age_group="15-49"),
    # Any, Any modern, F.ster, M.ster, Pill, IUD, Inj, Impl, M.condom, Diaphragm, LAM, SDM,
    # Any trad, Rhythm, Withdrawal, Other, Not using, Total, N
    TableSpec("7.4", "Current use of contraception by background", 19,
              [Col(0, "contraceptive_prevalence_any", 18), Col(1, "contraceptive_prevalence_modern", 18)],
              population=_CMW, sex="female", age_group="15-49"),
    # Unmet (x3), Met (x3), Demand (x3), % satisfied, % satisfied by modern, N
    TableSpec("7.10.1", "Need and demand for family planning among currently married", 12,
              [Col(10, "fp_demand_satisfied_modern", 11)],
              population=_CMW, sex="female", age_group="15-49"),
    TableSpec("8.1", "Early childhood mortality rates", 5,
              [Col(0, "neonatal_mortality_rate", **_MORT)],
              population="Births in the 5-year period indicated", header_end=r"^the survey\b",
              default_breakdown=("years_preceding_survey", "Years preceding the survey")),
    TableSpec("8.2", "Early childhood mortality rates by socioeconomic", 5,
              [Col(0, "neonatal_mortality_rate", **_MORT)], population=_MORT10, paren_flag=_PY),
    TableSpec("8.3", "Early childhood mortality rates by demographic", 5,
              [Col(0, "neonatal_mortality_rate", **_MORT)], population=_MORT10, paren_flag=_PY),
    # Doctor, Nurse/midwife, Aux., CHW, TBA, No one, Missing, Total, % skilled, N women
    TableSpec("9.1", "Antenatal care", 10, [Col(8, "anc_skilled_provider", 9)],
              population=_WOMEN_LB5, sex="female", age_group="15-49"),
    # Public, Private, Home, Other, Missing, Total, % facility, N births
    TableSpec("9.5", "Place of delivery", 8, [Col(6, "facility_delivery", 7)], population=_LB5),
    # Doctor, Nurse/med. asst., Midwife, Other HW, TBA, Relative, No one, DK, Total,
    # % skilled, % C-section, N births
    TableSpec("9.6", "Assistance during delivery", 12,
              [Col(9, "skilled_birth_attendance", 11)], population=_LB5),
    # <4h, 4-23h, 1-2d, 3-6d, 7-41d, DK, No PNC, Total, % in first 2 days, N women
    TableSpec("9.7", "Timing of first postnatal checkup", 10,
              [Col(8, "postnatal_check_mother_2days", 9)],
              population=_WOMEN_LB2, sex="female", age_group="15-49"),
    # <1h, 1-3h, 4-23h, 1-2d, 3-6d, DK, No PNC, Total, % in first 2 days, N births
    TableSpec("9.9", "Timing of newborn", 10,
              [Col(8, "postnatal_check_newborn_2days", 9)], population=_NB2),
    # % with reported weight | <2.5, 2.5+, Total, N with weight | size: v.small, smaller,
    # average+, DK, Total, N births
    TableSpec("10.1", "Child's weight and size at birth", 11,
              [Col(1, "low_birth_weight", 4)], population=_LBW),
    # BCG, Penta1-3, Polio0-3, Measles, All basic, None, % card seen, N
    TableSpec("10.3", "Vaccinations by background characteristics", 13,
              [Col(3, "vaccination_dtp3", 12), Col(8, "vaccination_mcv1", 12),
               Col(9, "fully_vaccinated_basic", 12)],
              population=_V, age_group="12-23 months"),
    # % ARI, N children, % sought from facility/provider, % from CHW, N with ARI
    TableSpec("10.5", "Prevalence and treatment of symptoms of ARI", 5,
              [Col(2, "ari_care_sought", 4)], population=_ARI, age_group="0-59 months"),
    # Sought facility, Sought CHW, ORS, RHF, ORS or RHF, Incr., ORT or incr., Antibiotic,
    # Antimotility, IV, Home remedy, Missing, None, N
    TableSpec("10.8", "Diarrhea treatment", 14, [Col(2, "diarrhoea_ors", 13)],
              population=_DIA, age_group="0-59 months"),
    # HAZ: <-3, <-2, mean | WHZ: <-3, <-2, >+2, mean | WAZ: <-3, <-2, >+2, mean | N
    TableSpec("11.1", "Nutritional status of children", 12,
              [Col(1, "stunting", 11), Col(4, "wasting", 11), Col(5, "overweight", 11),
               Col(8, "underweight", 11)],
              population=_ANTH, age_group="0-59 months"),
    # Not bf, Excl, +water, +non-milk, +other milk, +compl., Total, % currently bf,
    # N youngest, % bottle, N
    TableSpec("11.3", "Breastfeeding status by age", 11, [Col(1, "exclusive_breastfeeding", 8)],
              population=_EBF, age_group="0-5 months", header_end=r"^months\b",
              default_breakdown=("age", "Age in months")),
    # Any, mild, moderate, severe, N
    TableSpec("11.7", "Prevalence of anemia in children", 5, [Col(0, "anaemia_children", 4)],
              population=_ANC, age_group="6-59 months"),
    TableSpec("11.11", "Prevalence of anemia in women", 5, [Col(0, "anaemia_women", 4)],
              population=_ANW, sex="female", age_group="15-49"),
    # Any net: >=1, >1, avg | ITN: >=1, >1, avg | LLIN: >=1, >1, avg | N households
    TableSpec("12.1", "Household possession of mosquito nets", 10,
              [Col(3, "itn_household_ownership", 9)], population="Households"),
    # Any net, ITN, LLIN, N | in households with ITN: ITN, N
    TableSpec("12.3", "Use of mosquito nets by children", 6,
              [Col(1, "itn_use_children", 3)], population=_ITNC, age_group="0-59 months"),
    *_hiv("14.5", "HIV prevalence by socioeconomic"),
    *_hiv("14.6", "HIV prevalence by demographic"),
]
_NCOLS = {s.table: s.ncols for s in SPECS}
_NUMTOK = re.compile(r"^\(?[\d.,]+\)?$|^\*$|^na$")
_TOTAL_1549 = {"2.16", "14.5", "14.6"}
_DROP_TOTAL = {"14.6"}
_END_AT_TOTAL = {"2.15"}
_EBF_AGES = {"0-1", "2-3", "4-5"}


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
                new.append(s)
                continue
            if tid in _NCOLS and re.fullmatch(r"[1-9a-c]", s):
                s = "Note: (footnote)"        # footnote marker printed on its own line
            if tid in _NCOLS:
                s = _join_thousands(s, _NCOLS[tid])
            if tid in _TOTAL_1549:
                if s.startswith("Total 15-49 "):
                    s = "Total " + s[len("Total 15-49 "):]
                elif re.match(r"^((Men )?50-59|Total (men )?15-59) ", s):
                    if tid == "2.16" and s.startswith("Total"):   # section text follows
                        new.append("Note: (end of table)")
                        tid = None
                    continue
            if tid == "11.3":
                age = s.split(" ", 1)[0]
                if re.fullmatch(r"\d+-\d+", age) and len(s.split()) == 12:
                    if age == "0-5":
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
    lines = _last_page(pages, "Table 16.4 Direct estimates of maternal mortality")
    for s in lines:
        m = re.match(r"^Maternal mortality ratio \(MMR\)\d? (\d+)$", s)
        if m:
            return [_rec("maternal_mortality_ratio", MMR_POP, "total", "Total", "Total",
                         float(m.group(1)), unit="per_100000_live_births", table="16.4",
                         code="T16.4:mmr", sex="female", age_group="15-49")]
    raise ValueError("Table 16.4: MMR row not found")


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


PARSERS = {"rwanda_dhs_2010": parse}
SOURCE_FILE = ("Rwanda", "rwanda_dhs_2010_final_report.pdf")
CHECKS = {
    ("health_insurance_coverage", "Households"): 77.8,
    ("health_insurance_coverage", "Women age 15-49"): 71.4,
    ("health_insurance_coverage", "Men age 15-49"): 66.3,
    ("stunting", _ANTH): 44.2,
    ("contraceptive_prevalence_any", _CMW): 51.6,
    ("contraceptive_prevalence_modern", _CMW): 45.1,
    ("fp_demand_satisfied_modern", _CMW): 62.4,
    ("anc_skilled_provider", _WOMEN_LB5): 98.0,
    ("anc_4plus_visits", _WOMEN_LB5): 35.4,
    ("facility_delivery", _LB5): 68.9,
    ("skilled_birth_attendance", _LB5): 69.0,
    ("postnatal_check_mother_2days", _WOMEN_LB2): 17.6,
    ("postnatal_check_newborn_2days", _NB2): 4.7,
    ("low_birth_weight", _LBW): 6.2,
    ("vaccination_dtp3", _V): 96.8,
    ("fully_vaccinated_basic", _V): 90.1,
    ("ari_care_sought", _ARI): 50.2,
    ("anaemia_children", _ANC): 38.1,
    ("anaemia_women", _ANW): 17.3,
    ("exclusive_breastfeeding", _EBF): 84.9,
    ("itn_household_ownership", "Households"): 82.0,
    ("itn_use_children", _ITNC): 69.6,
    ("hiv_prevalence", HIV_W): 3.7,
    ("hiv_prevalence", HIV_M): 2.2,
    ("hiv_prevalence", HIV_T): 3.0,
    ("maternal_mortality_ratio", MMR_POP): 476.0,
}
