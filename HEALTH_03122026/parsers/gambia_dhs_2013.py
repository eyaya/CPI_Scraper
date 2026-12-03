"""Gambia DHS 2013 final report (GBoS, with MoH and ICF International) -> tidy health rows.

Official name: "The Gambia Demographic and Health Survey 2013" (2013 GDHS),
DHS-6, implemented by the Gambia Bureau of Statistics (GBoS) with the Ministry
of Health and Social Welfare, technical assistance from ICF International
(MEASURE DHS). Source: GBoS's own file
(gbos.gov.gm/uploads/survey/Gambia-Demographic-and-Health-Survey-2013.pdf, via
its Wayback `id_` capture; see sources/gambia_dhs_2013.yaml). Fieldwork
February - April 2013 -> period 2013, reference_period "2013".

Geography: the 8 Local Government Areas -> breakdown `region` (as in 2019-20).

DHS-6 layout: ANC, delivery and birth weight are for births in the 5 years
preceding the survey; the mother's postnatal check is for the last birth in
the 2 years; the NEWBORN's postnatal check (Table 9.9) is tabulated only for
last NON-INSTITUTIONAL births in the 2 years (population says so). The round
tested for HIV (Chapter 14) and has a direct maternal mortality estimate
(Table 17.3).

Module-level handling (shared engine unchanged):
* pages are read in the text's own orientation (`_read_pages`, as in
  ghana_dhs_2008), since some wide tables are drawn as rotated text;
* Table 9.2 (ANC visits) is a residence-only cross-tab: its "4+" row is read
  by `_anc_visits`;
* Table 11.3 is by age only: rows 0-1, 2-3, 4-5 kept (youngest children under
  2), the "0-5" row is the national exclusive breastfeeding figure;
* HIV tables print "Total 15-49", a men-only "50-59" row and "Total 15-59":
  "Total 15-xx" rows become total rows (age_group 15-49 / 15-59, men's 15-59
  population); 14.4 and 14.5 repeat 14.3's totals, which are not re-emitted;
* MMR is the one-line statement in Table 17.3 (`_mmr`).

NOT IN THIS ROUND: health insurance "any coverage" (Tables 3.8.1/3.8.2 print
scheme types and "None" only; never derived); zinc and ORS+zinc (Table 10.8
has no zinc column); ANC 8+ visits; fully vaccinated by national schedule
(Table 10.3 prints all basic only); postnatal check for ALL newborns (only
non-institutional births are tabulated).
"""
from __future__ import annotations

import re

from .dhs_report import Col, TableSpec, parse_table, to_frame

SURVEY = "Gambia DHS 2013"
REFERENCE_PERIOD = "2013"
PERIOD = "2013"

HEADINGS = {
    "local government area": "region",
    "local government area (continued)": "region",
    "child's sex": "sex",
    "birth size": "size_at_birth",
    "employment (past 12 months)": "employment",
    "employment (past 12 months )": "employment",
    "religion": "religion",
    "ethnicity": "ethnicity",
    "type of union": "union_type",
    "times slept away from home in past 12 months": "times_away",
    "time away in past 12 months": "time_away",
    "currently pregnant": "maternity_status",
    "anc for last birth in the past 3 years": "anc_last_birth",
    "mother's age at birth": "mother_age",
    "type of diarrhoea": "diarrhoea_type",
    "age (in months)": "age",
}
WRAPPED = {"anc provided by other than the", "secondary or", "no food cooked in", "don't know/", "not interviewed, and not",
           "overweight/obese", "normal"}

_W5 = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_W2 = "Women age 15-49 with a live birth in the 2 years preceding the survey (most recent birth)"
_B5 = "Live births in the 5 years preceding the survey"
_F = dict(sex="female", age_group="15-49")
HIV_W = "Women age 15-49 tested for HIV"
HIV_M = "Men age 15-49 tested for HIV"
HIV_T = "Women and men age 15-49 tested for HIV"


def _hiv(table, title, **kw):
    # Women: % HIV+, N | Men: % HIV+, N | Total: % HIV+, N
    return [
        TableSpec(table, title, 6, [Col(0, "hiv_prevalence", 1)], population=HIV_W, **_F, **kw),
        TableSpec(table, title, 6, [Col(2, "hiv_prevalence", 3)], population=HIV_M, sex="male",
                  age_group="15-49", **kw),
        TableSpec(table, title, 6, [Col(4, "hiv_prevalence", 5)], population=HIV_T,
                  age_group="15-49", **kw),
    ]


SPECS = [
    # Any, any modern, F.steril, pill, IUD, inj, impl, M.condom, any trad, rhythm,
    # withdrawal, other, not using, Total, N
    TableSpec("7.4", "Current use of contraception by background", 15,
              [Col(0, "contraceptive_prevalence_any", 14),
               Col(1, "contraceptive_prevalence_modern", 14)],
              population="Currently married women age 15-49", **_F),
    # Unmet (x3), Met (x3), Demand (x3), % satisfied, % satisfied modern, N
    TableSpec("7.10", "Need and demand for family planning among currently married", 12,
              [Col(10, "fp_demand_satisfied_modern", 11)],
              population="Currently married women age 15-49", **_F),
    # NN, PNN, 1q0, 4q1, 5q0
    TableSpec("8.1", "Early childhood mortality rates", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 5-year period indicated", header_end=r"^the survey\b",
              default_breakdown=("years_preceding_survey", "Years preceding the survey")),
    TableSpec("8.2", "Early childhood mortality rates by socioeconomic", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 10-year period preceding the survey",
              paren_flag="based on 250-499 unweighted cases"),
    TableSpec("8.3", "Early childhood mortality rates by demographic", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 10-year period preceding the survey",
              paren_flag="based on 250-499 unweighted cases"),
    # Doctor, nurse/midwife, aux. nurse, CHW, TBA, missing, no ANC, Total, % skilled, N
    TableSpec("9.1", "Antenatal care", 10, [Col(8, "anc_skilled_provider", 9)],
              population=_W5, **_F),
    # Public, private, NGO, home, other, missing, Total, % facility, N births
    TableSpec("9.5", "Place of delivery", 9, [Col(7, "facility_delivery", 8)], population=_B5),
    # Doctor, nurse/midwife, aux. nurse, TBA, relative, no one, DK, Total, % skilled, % CS, N
    TableSpec("9.6", "Assistance during delivery", 11,
              [Col(8, "skilled_birth_attendance", 10)], population=_B5),
    # <4h, 4-23h, 1-2d, 3-6d, 7-41d, DK, no PNC, Total, % in 2 days, N women
    TableSpec("9.7", "Timing of first postnatal checkup", 10,
              [Col(8, "postnatal_check_mother_2days", 9)], population=_W2, **_F),
    # <1h, 1-3h, 4-23h, 1-2d, 3-6d, DK, no PNC, Total, % in 2 days, N non-institutional births
    TableSpec("9.9", "Timing of first postnatal checkup for the newborn", 10,
              [Col(8, "postnatal_check_newborn_2days", 9)],
              population="Last non-institutional live births in the 2 years preceding the survey"),
    # Very small, smaller, average+, DK, Total, % reported, N | % <2.5 kg, N reported
    TableSpec("10.1", "Child", 9, [Col(7, "low_birth_weight", 8)],
              population="Live births in the 5 years preceding the survey with a reported birth weight"),
    # BCG, DPT1-3, polio0-3, measles, all basic, none, % card, N
    TableSpec("10.3", "Vaccinations by background characteristics", 13,
              [Col(3, "vaccination_dtp3", 12), Col(8, "vaccination_mcv1", 12),
               Col(9, "fully_vaccinated_basic", 12)],
              population="Children age 12-23 months", age_group="12-23 months"),
    # % ARI, N children, % sought, % antibiotics, N with ARI
    TableSpec("10.5", "Prevalence and treatment of symptoms of ARI", 5,
              [Col(2, "ari_care_sought", 4)],
              population="Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # % sought, ORS, RHF, ORS or RHF, incr. fluids, ORT or incr., antibiotic, antimotility,
    # home remedy, no treatment, N
    TableSpec("10.8", "Diarrhoea treatment", 11, [Col(1, "diarrhoea_ors", 10)],
              population="Children under age 5 with diarrhoea in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # HAZ <-3, <-2, mean | WHZ <-3, <-2, >+2, mean | WAZ <-3, <-2, >+2, mean | N
    TableSpec("11.1", "Nutritional status of children", 12,
              [Col(1, "stunting", 11), Col(4, "wasting", 11), Col(5, "overweight", 11),
               Col(8, "underweight", 11)],
              population="Children under age 5 (de facto, measured)", age_group="0-59 months"),
    # Not bf, excl., +water, +non-milk, +other milk, +compl., Total, % bf, N youngest, % bottle, N all
    TableSpec("11.3", "Breastfeeding status by age", 11, [Col(1, "exclusive_breastfeeding", 8)],
              population="Youngest children under age 2 living with their mother",
              header_end=r"^age in months\b", default_breakdown=("age", "Age in months")),
    # Any, mild, moderate, severe, N
    TableSpec("11.7", "Prevalence of anaemia in children", 5, [Col(0, "anaemia_children", 4)],
              population="Children age 6-59 months tested for anaemia", age_group="6-59 months"),
    TableSpec("11.11", "Prevalence of anaemia in women", 5, [Col(0, "anaemia_women", 4)],
              population="Women age 15-49 tested for anaemia", **_F),
    # % any, ITN, LLIN; avg any, ITN, LLIN; N hh; per 2 persons any, ITN, LLIN; N hh
    TableSpec("12.1", "Household possession of mosquito nets", 11,
              [Col(1, "itn_household_ownership", 6)], population="Households"),
    # % any, ITN, LLIN, ITN or IRS, N | in hh with ITN: % ITN, N
    TableSpec("12.6", "Use of mosquito nets by children", 7, [Col(1, "itn_use_children", 4)],
              population="Children under age 5 who stayed in the household the night before the survey",
              age_group="0-59 months"),
    *_hiv("14.3", "HIV prevalence by age", header_end=r"^age positive\b",
          default_breakdown=("age", "Age")),
    *_hiv("14.4", "HIV prevalence by socioeconomic"),
    *_hiv("14.5", "HIV prevalence by demographic"),
]


# ------------------------------------------------------------ page reading
def _xform(d, b):
    x0, y0, x1, y1 = b
    if d == (1, 0):
        return x0, y0, x1, y1
    if d == (0, -1):
        return -y1, x0, -y0, x1
    if d == (0, 1):
        return y0, -x1, y1, -x0
    return None


def _page_lines(page, tol: float = 2.5) -> list[str]:
    """Lines in the page's dominant text direction (rotated tables read upright)."""
    lines = [(tuple(round(v) for v in l["dir"]), l)
             for b in page.get_text("rawdict")["blocks"] for l in b.get("lines", [])]
    if not lines:
        return []
    counts: dict = {}
    for d, _ in lines:
        counts[d] = counts.get(d, 0) + 1
    dom = max(counts, key=counts.get)
    words = []
    for d, l in lines:
        if d != dom or _xform(d, (0, 0, 0, 0)) is None:
            continue
        cur: list = []

        def flush():
            if cur:
                bs = [_xform(d, c["bbox"]) for c in cur]
                words.append((min(b[0] for b in bs), min(b[1] for b in bs),
                              max(b[2] for b in bs), max(b[3] for b in bs),
                              "".join(c["c"] for c in cur)))
                cur.clear()
        for s in l["spans"]:
            for c in s["chars"]:
                if c["c"].isspace():
                    flush()
                else:
                    cur.append(c)
        flush()
    words.sort(key=lambda w: ((w[1] + w[3]) / 2, w[0]))
    out: list[list] = []
    ys: list[float] = []
    for w in words:
        yc = (w[1] + w[3]) / 2
        if out and abs(ys[-1] - yc) <= tol:
            out[-1].append(w)
        else:
            out.append([w])
            ys.append(yc)
    return [" ".join(w[4] for w in sorted(l, key=lambda w: w[0])) for l in out]


def _read_pages(path: str) -> list[list[str]]:
    import pymupdf
    pymupdf.TOOLS.mupdf_display_errors(False)
    with pymupdf.open(path) as doc:
        return [_page_lines(p) for p in doc]


# ------------------------------------------------------------ special tables
def _rec(topic, population, value, breakdown, label, bval, table, col, sex="total",
         age_group="Total", unit="percent", lo=None, hi=None, base=None):
    return {"topic": topic, "population": population, "sex": sex, "age_group": age_group,
            "breakdown": breakdown, "breakdown_label": label, "breakdown_value": bval,
            "geography": "Total country", "value": value, "unit": unit, "ci_low": lo,
            "ci_high": hi, "base_n": base, "flag": "", "table_ref": f"Table {table}",
            "series_code": f"T{table}:{col}"}


def _num(t):
    return float(t.replace(",", ""))


def _anc_visits(pages):
    """Table 9.2: residence columns (Urban, Rural, Total), '4+' row."""
    for lines in pages:
        if any(re.match(r"^Table 9\.2 Number of antenatal care visits", l) for l in lines) \
                and sum("...." in l for l in lines) < 3:
            i = next(i for i, l in enumerate(lines) if l.startswith("Table 9.2 Number"))
            four = next(l.split()[1:] for l in lines[i:] if l.startswith("4+ "))
            n = next(l.split()[-3:] for l in lines[i:] if l.startswith("Number of women "))
            out = []
            for v, b, lab in zip(four, n, ("Urban", "Rural", "Total")):
                tot = lab == "Total"
                out.append(_rec("anc_4plus_visits", _W5, _num(v),
                                "total" if tot else "residence", "Total" if tot else "Residence",
                                lab, "9.2", "4+", sex="female", age_group="15-49", base=_num(b)))
            return out
    raise ValueError("Table 9.2 not found")


def _mmr(pages):
    rx = re.compile(r"^Maternal mortality ratio \(MMR\)\d?\s+(\d[\d,]*)\s+CI:\s*\((\d[\d,]*),\s*(\d[\d,]*)\)")
    for lines in pages:
        if any(l.startswith("Table 17.3 Maternal mortality") for l in lines):
            for s in lines:
                if m := rx.match(s):
                    v, lo, hi = (_num(x) for x in m.groups())
                    return [_rec("maternal_mortality_ratio",
                                 "Live births in the 7 years preceding the survey", v, "total",
                                 "Total", "Total", "17.3", "MMR", unit="per_100000_live_births",
                                 lo=lo, hi=hi)]
    raise ValueError("Table 17.3 MMR not found")


_EBF_AGES = {"0-1", "2-3", "4-5"}


def _fix(recs):
    out = []
    for r in recs:
        v = r["breakdown_value"]
        t = r["table_ref"]
        m = re.fullmatch(r"Total (15-\d\d)", v)
        if m:
            if t in ("Table 14.4", "Table 14.5"):
                continue                       # repeats Table 14.3's totals
            r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total",
                     age_group=m.group(1))
        if r["topic"] == "hiv_prevalence" and r["age_group"] in ("15-59", "50-59"):
            r["population"] = r["population"].replace("15-49", "15-59")
        if t == "Table 11.3":
            if v == "0-5":
                r.update(population="Youngest children age 0-5 months living with their mother",
                         breakdown="total", breakdown_label="Total", breakdown_value="Total",
                         age_group="0-5 months")
            elif v not in _EBF_AGES:
                continue
        out.append(r)
    return out


def parse(local_path: str):
    pages = _read_pages(local_path)
    recs = []
    for spec in SPECS:
        recs.extend(parse_table(pages, spec, HEADINGS, WRAPPED))
    recs = _fix(recs) + _anc_visits(pages) + _mmr(pages)
    # The men's HIV table ends with the 50-59 age row, printed after the
    # wealth block with no heading of its own; it is outside the 15-49
    # population these rows carry, so it is dropped (found 2026-11-27).
    recs = [r for r in recs if not (r.get("breakdown") == "wealth_quintile"
                                    and r.get("breakdown_value") == "50-59")]
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"gambia_dhs_2013": parse}
SOURCE_FILE = ("Gambia", "gambia_dhs_2013_final_report.pdf")
_U5 = "Children under age 5 (de facto, measured)"
CHECKS = {
    ("contraceptive_prevalence_modern", "Currently married women age 15-49"): 8.1,
    ("fp_demand_satisfied_modern", "Currently married women age 15-49"): 23.8,
    ("anc_skilled_provider", _W5): 86.2,
    ("anc_4plus_visits", _W5): 77.6,
    ("facility_delivery", _B5): 62.6,
    ("skilled_birth_attendance", _B5): 57.2,
    ("postnatal_check_mother_2days", _W2): 75.6,
    ("vaccination_dtp3", "Children age 12-23 months"): 87.7,
    ("fully_vaccinated_basic", "Children age 12-23 months"): 76.0,
    ("stunting", _U5): 24.5,
    ("wasting", _U5): 11.5,
    ("underweight", _U5): 16.2,
    ("anaemia_children", "Children age 6-59 months tested for anaemia"): 72.8,
    ("anaemia_women", "Women age 15-49 tested for anaemia"): 60.3,
    ("itn_household_ownership", "Households"): 68.9,
    ("hiv_prevalence", HIV_T): 1.9,
    ("maternal_mortality_ratio", "Live births in the 7 years preceding the survey"): 433.0,
}
