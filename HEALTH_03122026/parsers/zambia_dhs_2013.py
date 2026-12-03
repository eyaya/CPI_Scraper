"""Zambia DHS 2013-14 final report (CSO, with MoH, TDRC, UNZA and ICF) -> tidy health rows.

Source: "Zambia Demographic and Health Survey 2013-14" (2013-14 ZDHS) final
report, published 2014 by the Central Statistical Office (now the Zambia
Statistics Agency); ZamStats' own file
(zamstats.gov.zm/wp-content/uploads/2023/12/2013-2014-ZDHS-REPORT.pdf;
byte-identical to the DHS Program's FR304). Fieldwork August 2013 - April 2014
-> period 2013, reference_period "2013/14". See sources/zambia_dhs_2013.yaml.

DHS-6 layout: ANC, delivery and birth weight are for births in the 5 years
preceding the survey; postnatal checks for the last birth in the 2 years. The
round tested for HIV (Chapter 14) and has a maternal mortality table (15.3).

NOT IN THIS ROUND: anaemia (no haemoglobin testing in 2013-14); health
insurance coverage (Tables 3.8.1/3.8.2 print each scheme and "None" but no
"any insurance" column, and figures are never derived); zinc and ORS+zinc
(Table 10.9 has no zinc column); ANC 8+ visits; fully vaccinated by national
schedule (Table 10.3 prints basic vaccinations only).

Departures handled here (the shared engine is unchanged):
* Many tables are printed landscape by drawing the text rotated on a portrait
  page (no /Rotate flag), so PyMuPDF's words come column-wise. `read_pages`
  detects the dominant text direction per page and groups such pages' words
  along the rotated axis, giving the same reading-order lines as the engine.
* Table 9.2 (ANC visits) is printed by residence only, transposed, inside the
  text columns: the "4+" row and "Number of women" row are read directly.
* Table 11.3 (breastfeeding status) is by age only: exclusive breastfeeding is
  kept for the 0-1, 2-3, 4-5 month rows and the "0-5" row (the Total).
* Child mortality by background (8.2 socioeconomic, 8.3 demographic) is for
  the 10-year period and printed without a Total; the national NMR is 8.1's.
* HIV Table 14.3 prints "Total 15-49" then a men-only "Men 50-59" row and
  "Total men 15-59": the first becomes "Total", the men 15-59 lines are dropped.
  14.4 repeats 14.3's national total; its Total row is not emitted.
* MMR (Table 15.3) is the "2013-14 ZDHS maternal mortality ratio (MMR) 398 323
  474" line (value and 95% CI), read with a regex.
"""
from __future__ import annotations

import collections
import re

from .dhs_report import HEADINGS as _BASE_HEADINGS
from .dhs_report import _FOOTER, Col, TableSpec, _norm_heading, _table_pages, page_lines, parse_table, to_frame

SURVEY = "Zambia DHS 2013"
REFERENCE_PERIOD = "2013/14"
PERIOD = "2013"

HEADINGS = {
    "male circumcision": "circumcision",
    "anc for last birth in the last 3 years": "anc_last_birth",
    "time away in past 12 months": "time_away",
    "times slept away from home in past 12 months": "times_away",
    "employment (last 12 months)": "employment",
    "age (in months)": "age",
    "type of diarrhoea": "diarrhoea_type",
    "province": "region",
    "religion": "religion",
    "employment (past 12 months)": "employment",
    "type of union": "union_type",
    "currently pregnant": "maternity_status",
    "birth size": "size_at_birth",
}
WRAPPED = {"no anc/no birth in last 3", "anc provided by other than", "anc provided by the public", "never had sexual"}

_LB5 = "Live births in the 5 years preceding the survey"
_WOMEN_LB5 = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_WOMEN_LB2 = "Women age 15-49 with a live birth in the 2 years preceding the survey (most recent birth)"
HIV_W = "Women age 15-49 tested for HIV"
HIV_M = "Men age 15-49 tested for HIV"
HIV_T = "Women and men age 15-49 tested for HIV"
MMR_POP = "Live births in the 7 years preceding the survey"


def _hiv(table, title, header_end=r"^characteristic\b", **extra):
    # Women: % HIV positive, N | Men: % HIV positive, N | Total: % HIV positive, N
    kw = dict(age_group="15-49", header_end=header_end, **extra)
    return [
        TableSpec(table, title, 6, [Col(0, "hiv_prevalence", 1)], population=HIV_W, sex="female", **kw),
        TableSpec(table, title, 6, [Col(2, "hiv_prevalence", 3)], population=HIV_M, sex="male", **kw),
        TableSpec(table, title, 6, [Col(4, "hiv_prevalence", 5)], population=HIV_T, **kw),
    ]


SPECS = [
    # Any, Any modern, F.ster, Pill, IUD, Inj, Impl, M.condom, F.condom, LAM, SDM, Other modern,
    # Any trad, Rhythm, Withdrawal, Other trad, Not using, Total, N women
    TableSpec("7.3.1", "Current use of contraception by background", 19,
              [Col(0, "contraceptive_prevalence_any", 18),
               Col(1, "contraceptive_prevalence_modern", 18)],
              population="Currently married women age 15-49", sex="female", age_group="15-49"),
    # Unmet (spacing, limiting, total), Met (x3), Demand (x3), % satisfied, % satisfied modern, N
    TableSpec("7.10", "Need and demand for family planning among currently married", 12,
              [Col(10, "fp_demand_satisfied_modern", 11)],
              population="Currently married women age 15-49", sex="female", age_group="15-49"),
    # (label carries the approximate calendar years) NN, PNN, 1q0, 4q1, 5q0
    TableSpec("8.1", "Early childhood mortality rates", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 5-year period indicated", header_end=r"^the survey\b",
              default_breakdown=("years_preceding_survey", "Years preceding the survey")),
    # NN, PNN, 1q0, 4q1, 5q0 (10-year period, no Total row)
    TableSpec("8.2", "Early childhood mortality rates by socioeconomic", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 10-year period preceding the survey",
              paren_flag="based on 250-499 unweighted cases"),
    TableSpec("8.3", "Early childhood mortality rates by demographic", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 10-year period preceding the survey",
              paren_flag="based on 250-499 unweighted cases"),
    # Doctor, Clinical officer, Nurse/midwife, TBA, CHW, Other, Missing, No ANC, Total, % skilled, N
    TableSpec("9.1", "Antenatal care", 11,
              [Col(9, "anc_skilled_provider", 10)],
              population=_WOMEN_LB5, sex="female", age_group="15-49"),
    # Public, Private, Home, Other, Missing, Total, % in facility, N births
    TableSpec("9.6", "Place of delivery", 8,
              [Col(6, "facility_delivery", 7)], population=_LB5),
    # Doctor, Clinical officer, Nurse/midwife, TBA, Relative/other, No one, DK/missing, Total,
    # % skilled, % C-section, N births
    TableSpec("9.7", "Assistance during delivery", 11,
              [Col(8, "skilled_birth_attendance", 10)], population=_LB5),
    # <4h, 4-23h, 1-2d, 3-6d, 7-41d, DK/missing, No PNC, Total, % PNC in 2 days, N women
    TableSpec("9.9", "Timing of first postnatal checkup for the mother", 10,
              [Col(8, "postnatal_check_mother_2days", 9)],
              population=_WOMEN_LB2, sex="female", age_group="15-49"),
    # <1h, 1-3h, 4-23h, 1-2d, 3-6d, DK/missing, No PNC, Total, % PNC in 2 days, N births
    TableSpec("9.11", "Timing of first postnatal checkup for the newborn", 10,
              [Col(8, "postnatal_check_newborn_2days", 9)],
              population="Most recent live births in the 2 years preceding the survey"),
    # Size: very small, smaller, average+, DK, Total; % with reported weight, N births;
    # % < 2.5 kg, N births with reported weight
    TableSpec("10.1", "Child", 9,
              [Col(7, "low_birth_weight", 8)],
              population="Live births in the 5 years preceding the survey with a reported birth weight"),
    # BCG, DPT1-3, OPV0-3, Measles, All basic, None, % with card, N
    TableSpec("10.3", "Vaccinations by background characteristics", 13,
              [Col(3, "vaccination_dtp3", 12), Col(8, "vaccination_mcv1", 12),
               Col(9, "fully_vaccinated_basic", 12)],
              population="Children age 12-23 months", age_group="12-23 months"),
    # % ARI symptoms, N children, % advice/treatment from a health facility or provider,
    # % antibiotics, N with ARI
    TableSpec("10.6", "Prevalence and treatment of symptoms of ARI", 5,
              [Col(2, "ari_care_sought", 4)],
              population="Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # % advice sought, ORS, RHF, ORS or RHF, increased fluids, ORT or increased, Antibiotic,
    # Antimotility, IV, Home remedy, Missing, No treatment, N with diarrhoea
    TableSpec("10.9", "Diarrhoea treatment", 13,
              [Col(1, "diarrhoea_ors", 12)],
              population="Children under age 5 with diarrhoea in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # HAZ: <-3, <-2, mean | WHZ: <-3, <-2, >+2, mean | WAZ: <-3, <-2, >+2, mean | N children
    TableSpec("11.1", "Nutritional status of children", 12,
              [Col(1, "stunting", 11), Col(4, "wasting", 11), Col(5, "overweight", 11),
               Col(8, "underweight", 11)],
              population="Children under age 5 (de facto, measured)", age_group="0-59 months"),
    # Not bf, Exclusively bf, +water, +non-milk liquids, +other milk, +complementary, Total,
    # % currently bf, N youngest, % bottle, N all  (age rows 0-1, 2-3, 4-5; "0-5" -> Total)
    TableSpec("11.3", "Breastfeeding status by age", 11,
              [Col(1, "exclusive_breastfeeding", 8)],
              population="Youngest children age 0-5 months living with their mother",
              age_group="0-5 months", header_end=r"^months\b",
              default_breakdown=("age", "Age in months")),
    # % any net, ITN, LLIN; avg any, ITN, LLIN; N hh; % 1 net/2 persons any, ITN, LLIN; N hh
    TableSpec("12.1", "Household possession of mosquito nets", 11,
              [Col(1, "itn_household_ownership", 6)], population="Households"),
    # % any net, ITN, LLIN, ITN or IRS dwelling, N children | in hh with ITN: % ITN, N
    TableSpec("12.6", "Use of mosquito nets by children", 7,
              [Col(1, "itn_use_children", 4)],
              population="Children under age 5 who stayed in the household the night before the survey",
              age_group="0-59 months"),
    *_hiv("14.3", "HIV prevalence by socioeconomic"),
    *_hiv("14.4", "HIV prevalence by demographic"),
]

_TOTAL_1549 = [("14.3", "HIV prevalence by socioeconomic"),
               ("14.4", "HIV prevalence by demographic")]
_DROP_TOTAL = {"14.4"}          # repeats 14.3's national total
_NO_TOTAL = {"8.1", "8.2", "8.3"}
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
    """The engine's page_lines, plus pages whose text is drawn rotated 90 degrees
    (the page's horizontal running head and folio are left out of those)."""
    d, other = _text_dir(page)
    if d == (0, -1):      # bottom-to-top: lines stack along x, words read along -y
        axis, pos = (lambda w: (w[0] + w[2]) / 2), (lambda w: -w[3])
    elif d == (0, 1):     # top-to-bottom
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


def _line(s: str) -> str:
    # "Notes:" ends a table like "Note:" (the engine stops on "Note:" only)
    s = re.sub(r"^Notes:", "Note:", s)
    # "Birth order 2": a heading whose footnote marker is printed after a space
    # would match the engine's page-footer pattern and end the table early.
    m = re.match(r"^(\D*[A-Za-z)]) (\d)$", s)
    if m and _norm_heading(m.group(1)) in {**_BASE_HEADINGS, **HEADINGS}:
        s = m.group(1) + m.group(2)
    return s


def _join_years(lines: list[str]) -> list[str]:
    """'ANC for last birth in the last 3' / 'years': a label wrapped right after
    a number looks like a page footer ('HIV Prevalence 236') to the engine and
    would end the table; rejoin it with its 'years ...' continuation."""
    out: list[str] = []
    for s in lines:
        if out and s.split(" ", 1)[0] == "years" and _FOOTER.match(out[-1]) and out[-1][-1].isdigit():
            out[-1] = out[-1] + " " + s
        else:
            out.append(s)
    return out


def _edit_table(pages, table, title):
    for pi, li in _table_pages(pages, TableSpec(table, title, 1, [])):
        out = pages[pi][:li + 1]
        for s in pages[pi][li + 1:]:
            if re.match(r"^((Men )?50[-–]59|Total (men )?15[-–]59|Confidence interval)\b", s):
                continue
            s = re.sub(r"^Total 15[-–]49 ", "Total ", s)
            out.append(s)
        pages[pi] = out


def _edit_ebf(pages):
    """Table 11.3: keep the 0-5 month age rows; the "0-5" row is the Total."""
    pi, li = _table_pages(pages, TableSpec("11.3", "Breastfeeding status by age", 1, []))[0]
    out, body = pages[pi][:li + 1], False
    for s in pages[pi][li + 1:]:
        age = s.split(" ", 1)[0]
        if re.match(r"^\d+-\d+$", age) and len(s.split()) > 5:
            body = True
            if age == "0-5":
                out.append("Total " + s.split(" ", 1)[1])
            elif age in _EBF_AGES:
                out.append(s)
            continue
        out.append(s)
    if not body:
        raise ValueError("Table 11.3: no age rows found")
    pages[pi] = out


def read_pages(local_path: str) -> list[list[str]]:
    import pymupdf
    pymupdf.TOOLS.mupdf_display_errors(False)
    with pymupdf.open(local_path) as doc:
        pages = [_join_years([_line(s) for s in _page_lines(p)]) for p in doc]
    for table, title in _TOTAL_1549:
        _edit_table(pages, table, title)
    _edit_ebf(pages)
    return pages


# ---------------------------------------------------------------- records
def _rec(topic, population, value, table, code, breakdown="total", label="Total", bval="Total",
         sex="total", age_group="Total", unit="percent", lo=None, hi=None, base=None):
    return {"topic": topic, "population": population, "sex": sex, "age_group": age_group,
            "breakdown": breakdown, "breakdown_label": label, "breakdown_value": bval,
            "geography": "Total country", "value": value, "unit": unit, "ci_low": lo,
            "ci_high": hi, "base_n": base, "flag": "", "table_ref": f"Table {table}",
            "series_code": code}


def _anc4(pages):
    """Table 9.2 (transposed, by residence, set inside the text columns)."""
    pi, li = _table_pages(pages, TableSpec("9.2", "Number of antenatal care visits", 1, []))[0]
    lines = pages[pi][li:]
    if not any(s.endswith("Urban Rural Total") for s in lines):
        raise ValueError("Table 9.2: Urban / Rural / Total header not found")
    four = [s for s in lines if re.match(r"^4\+ [\d.]+ [\d.]+ [\d.]+$", s)]
    num = [s for s in lines if re.match(r"^Number of women [\d,]+ [\d,]+ [\d,]+$", s)]
    if len(four) != 1 or len(num) != 1:
        raise ValueError(f"Table 9.2: unexpected layout {four!r} / {num!r}")
    v = [float(x) for x in four[0].split()[1:]]
    n = [float(x.replace(",", "")) for x in num[0].split()[3:]]
    keys = [("Urban", "residence", "Residence"), ("Rural", "residence", "Residence"),
            ("Total", "total", "Total")]
    return [_rec("anc_4plus_visits", _WOMEN_LB5, val, "9.2", "T9.2:4plus", slug, label, bval,
                 sex="female", age_group="15-49", base=base)
            for (bval, slug, label), val, base in zip(keys, v, n)]


def _mmr(pages):
    """Table 15.3: '2013-14 ZDHS maternal mortality ratio (MMR)4 398 323 474' (value, 95% CI)."""
    pi, li = _table_pages(pages, TableSpec("15.3", "Maternal mortality", 1, []))[0]
    for s in pages[pi][li:]:
        m = re.match(r"^2013-14 ZDHS maternal mortality ratio \(MMR\)\d?\s+(\d+)\s+(\d+)\s+(\d+)$", s)
        if m:
            v, lo, hi = map(float, m.groups())
            return [_rec("maternal_mortality_ratio", MMR_POP, v, "15.3", "T15.3:mmr", sex="female",
                         age_group="15-49", unit="per_100000_live_births", lo=lo, hi=hi)]
    raise ValueError("Table 15.3: MMR line not found")


def parse_specs(pages, specs) -> list[dict]:
    """parse_table for each spec, plus a guard: every population a background
    table emits must reach its Total row (a table cut short raises)."""
    recs = []
    for spec in specs:
        got = parse_table(pages, spec, HEADINGS, WRAPPED)
        if spec.table not in _NO_TOTAL:
            pops = {r["population"] for r in got}
            done = {r["population"] for r in got if r["breakdown"] == "total"}
            if pops - done:
                raise ValueError(f"Table {spec.table}: no Total row for {sorted(pops - done)}")
        if spec.table in _DROP_TOTAL:
            got = [r for r in got if r["breakdown"] != "total"]
        recs.extend(got)
    return recs


def parse(local_path: str):
    pages = read_pages(local_path)
    recs = parse_specs(pages, SPECS) + _anc4(pages) + _mmr(pages)
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"zambia_dhs_2013": parse}
# Retained source + printed national totals, replayed by tests/test_offline.py.
SOURCE_FILE = ("Zambia", "zambia_dhs_2013_final_report.pdf")
CHECKS = {
    ("stunting", "Children under age 5 (de facto, measured)"): 40.1,
    ("wasting", "Children under age 5 (de facto, measured)"): 6.0,
    ("underweight", "Children under age 5 (de facto, measured)"): 14.8,
    ("exclusive_breastfeeding", "Youngest children age 0-5 months living with their mother"): 72.5,
    ("vaccination_dtp3", "Children age 12-23 months"): 85.8,
    ("contraceptive_prevalence_modern", "Currently married women age 15-49"): 44.8,
    ("fp_demand_satisfied_modern", "Currently married women age 15-49"): 63.8,
    ("skilled_birth_attendance", _LB5): 64.2,
    ("facility_delivery", _LB5): 67.4,
    ("anc_4plus_visits", _WOMEN_LB5): 55.5,
    ("itn_household_ownership", "Households"): 67.7,
    ("hiv_prevalence", HIV_W): 15.1,
    ("hiv_prevalence", HIV_M): 11.3,
    ("hiv_prevalence", HIV_T): 13.3,
    ("maternal_mortality_ratio", MMR_POP): 398.0,
}
