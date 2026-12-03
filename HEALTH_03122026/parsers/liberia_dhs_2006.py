"""Liberia DHS 2007 final report (LISGIS, with MOHSW, NACP and Macro International) -> tidy health rows.

Official name: "Liberia Demographic and Health Survey 2007" (2007 LDHS),
DHS-5, implemented by the Liberia Institute of Statistics and Geo-Information
Services (LISGIS) with the Ministry of Health and Social Welfare (MOHSW) and
the National AIDS and STI Control Program (NACP); Macro International (MEASURE
DHS) technical assistance. Source: LISGIS's own file
(lisgis.gov.lr/admin_area/surveys/pdf/2024062518243082007 LDHS FR201.pdf, via
its Wayback `id_` capture; see sources/liberia_dhs_2006.yaml). Fieldwork
December 2006 - April 2007 -> period 2006 (first fieldwork year), reference_period
"2006/07". The survey is named for 2007, but by the house convention (first
fieldwork year, as in tanzania_dhs_2009) SURVEY = "Liberia DHS 2006" and the
module / descriptor are named liberia_dhs_2006.

Geography: this round prints no county breakdown in its tables (counties
appear only in the sampling appendix). It prints 6 "regions" (Monrovia, North
Western, South Central, South Eastern A, South Eastern B, North Central),
statistical groups of counties -> breakdown `zone`, as in the 2013 and 2019-20
modules.

DHS-5 layout: "prenatal care" in the titles; ANC, delivery and birth weight
for births in the 5 years preceding the survey. HIV testing distinguished
HIV-1 and HIV-2 (handled as in the 2013 module): Table 14.3's "HIV-1 or
HIV-2" column with population "... tested for HIV", HIV-1 figures (14.3,
14.4, 14.5; the report's headline 1.5 percent) with "... tested for HIV
(HIV-1 positive)".

Module-level handling (shared engine unchanged):
* pages are read in the text's own orientation (`_read_pages`);
* `_prep`: numbered section headings and "Total includes" lines end a table;
  a lone footnote digit is joined to its text; "nc" cells suppressed;
* Table 9.2 (prenatal visits) is a residence-only cross-tab printed beside
  running text: its "4+" row is read by `_anc_visits`;
* Table 11.3 (youngest children under THREE) is by age only: rows 0-1, 2-3,
  4-5 kept, "0-5" = national EBF;
* "Total 15-49" HIV rows become total rows; 14.4 / 14.5 repeat 14.3's
  HIV-1 totals (not re-emitted);
* MMR: the "Maternal mortality ratio" line of Table 17.3 (no CI printed).

NOT IN THIS ROUND: ITN household ownership and children under ITN (Table
12.1 prints "any mosquito net" only; there is no ITN or children's net-use
table); anaemia (no haemoglobin testing); postnatal check within 2 days
(Table 9.7 prints timing categories, "2 days" is not "within 2 days", and
there is no newborn table); demand satisfied by modern methods (Table 7.3
prints demand satisfied by any method only); health insurance (no table);
ORS+zinc combined; ANC 8+; fully vaccinated by national schedule.
"""
from __future__ import annotations

import re

from .dhs_report import Col, TableSpec, parse_table, to_frame

SURVEY = "Liberia DHS 2006"
REFERENCE_PERIOD = "2006/07"
PERIOD = "2006"

HEADINGS = {
    "county": "region",
    "county (continued)": "region",
    "region": "zone",
    "region (continued)": "zone",
    "prenatal care visits": "anc_visits",
    "child's sex": "sex",
    "birth size": "size_at_birth",
    "type of diarrhea": "diarrhoea_type",
    "age (in months)": "age",
    "age (in years)": "age",
    "employment (past 12 months)": "employment",
    "employment (past 12 months )": "employment",
    "employment (last 12 months)": "employment",
    "religion": "religion",
    "ethnicity": "ethnicity",
    "language": "language",
    "anc for last birth in past 3 years": "anc_last_birth",
    "type of union": "union_type",
    "times slept away from home in past 12 months": "times_away",
    "time away in past 12 months": "time_away",
    "currently pregnant": "maternity_status",
    "prenatal care for last birth in the past 3 years": "anc_last_birth",
    "anc for last birth in the past 3 years": "anc_last_birth",
    "prenatal care for last birth in the last 3 years": "anc_last_birth",
    "male circumcision": "circumcision",
    "mother's age at birth": "mother_age",
}
WRAPPED = {"secondary or", "no food cooked in", "don't know/", "not interviewed, and not",
           "overweight/ obese", "overweight/obese", "normal", "normal -bmi 18.5-",
           "ever had sexual", "never had sexual", "south eastern",
           "grand cape", "grand", "river", "south", "secondary and",
           "in union, polygyny status", "prenatal care provided by",
           "no prenatal care/no birth",
           "anc provided by other than the"}

_W5 = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_W2 = "Women age 15-49 with a live birth in the 2 years preceding the survey (most recent birth)"
_B5 = "Live births in the 5 years preceding the survey"
_F = dict(sex="female", age_group="15-49")
HIV_W = "Women age 15-49 tested for HIV"
HIV_M = "Men age 15-49 tested for HIV"
HIV_T = "Women and men age 15-49 tested for HIV"
_H1 = " (HIV-1 positive)"


def _hiv1(table, title, **kw):
    # Women: % HIV-1+, N | Men: % HIV-1+, N | Total: % HIV-1+, N
    return [
        TableSpec(table, title, 6, [Col(0, "hiv_prevalence", 1)], population=HIV_W + _H1, **_F, **kw),
        TableSpec(table, title, 6, [Col(2, "hiv_prevalence", 3)], population=HIV_M + _H1,
                  sex="male", age_group="15-49", **kw),
        TableSpec(table, title, 6, [Col(4, "hiv_prevalence", 5)], population=HIV_T + _H1,
                  age_group="15-49", **kw),
    ]


# Table 14.3: per sex block: % HIV-1, % HIV-2, % HIV-1 or HIV-2, N
_HIV_AGE = dict(header_end=r"^age positive\b", default_breakdown=("age", "Age"))
_HIV_143 = [
    TableSpec("14.3", "HIV prevalence by age", 12,
              [Col(2, "hiv_prevalence", 3)], population=HIV_W, **_F, **_HIV_AGE),
    TableSpec("14.3", "HIV prevalence by age", 12,
              [Col(6, "hiv_prevalence", 7)], population=HIV_M, sex="male", age_group="15-49", **_HIV_AGE),
    TableSpec("14.3", "HIV prevalence by age", 12,
              [Col(10, "hiv_prevalence", 11)], population=HIV_T, age_group="15-49", **_HIV_AGE),
    TableSpec("14.3", "HIV prevalence by age", 12,
              [Col(0, "hiv_prevalence", 3)], population=HIV_W + _H1, **_F, **_HIV_AGE),
    TableSpec("14.3", "HIV prevalence by age", 12,
              [Col(4, "hiv_prevalence", 7)], population=HIV_M + _H1, sex="male", age_group="15-49",
              **_HIV_AGE),
    TableSpec("14.3", "HIV prevalence by age", 12,
              [Col(8, "hiv_prevalence", 11)], population=HIV_T + _H1, age_group="15-49", **_HIV_AGE),
]

SPECS = [
    # Any, any modern, F.steril, pill, IUD, inj, M.condom, any trad, rhythm, withdrawal,
    # not using, Total, N
    TableSpec("5.5", "Current use of contraception by background", 13,
              [Col(0, "contraceptive_prevalence_any", 12),
               Col(1, "contraceptive_prevalence_modern", 12)],
              population="Currently married women age 15-49", **_F),
    # (label carries the approximate calendar years) NN, PNN, 1q0, 4q1, 5q0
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
    # Doctor, nurse/midwife, PA, trad. midwife, other, no one, missing, Total, % skilled, N
    TableSpec("9.1", "Prenatal care", 10, [Col(8, "anc_skilled_provider", 9)],
              population=_W5, **_F),
    # Public, private, home, other, missing, Total, % facility, N births
    TableSpec("9.5", "Place of delivery", 8, [Col(6, "facility_delivery", 7)], population=_B5),
    # Doctor, nurse/midwife, PA, trad. midwife, relative, no one, DK, Total, % skilled, % CS, N
    TableSpec("9.6", "Assistance during delivery", 11,
              [Col(8, "skilled_birth_attendance", 10)], population=_B5),
    # <2.5 kg, 2.5+, Total, N with weight | % with reported weight | very small, smaller,
    # average+, DK, Total, N births
    TableSpec("10.1", "Child", 11, [Col(0, "low_birth_weight", 3)],
              population="Live births in the 5 years preceding the survey with a reported birth weight"),
    # BCG, DPT1-3, polio0-3, measles, all basic, none, % card, N
    TableSpec("10.3", "Vaccinations by background characteristics", 13,
              [Col(3, "vaccination_dtp3", 12), Col(8, "vaccination_mcv1", 12),
               Col(9, "fully_vaccinated_basic", 12)],
              population="Children age 12-23 months", age_group="12-23 months"),
    # % ARI, N children, % sought, % antibiotics, N with ARI
    TableSpec("10.4", "Prevalence and treatment of symptoms of ARI", 5,
              [Col(2, "ari_care_sought", 4)],
              population="Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # % sought, ORS, RHF, ORS or RHF, incr. fluids, ORT or incr., antibiotic, Flagyl, zinc,
    # home remedy, missing, no treatment, N
    TableSpec("10.7", "Diarrhea treatment", 13,
              [Col(1, "diarrhoea_ors", 12), Col(8, "diarrhoea_zinc", 12)],
              population="Children under age 5 with diarrhoea in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # HAZ <-3, <-2, mean | WHZ <-3, <-2, >+2, mean | WAZ <-3, <-2, >+2, mean | N
    TableSpec("11.1", "Nutritional status of children", 12,
              [Col(1, "stunting", 11), Col(4, "wasting", 11), Col(5, "overweight", 11),
               Col(8, "underweight", 11)],
              population="Children under age 5 (de facto, measured)", age_group="0-59 months"),
    # Not bf, excl., +water, +non-milk, +other milk, +compl., Total, % bf, N youngest under 3,
    # % bottle, N all
    TableSpec("11.3", "Breastfeeding status by age", 11, [Col(1, "exclusive_breastfeeding", 8)],
              population="Youngest children under age 3 living with their mother",
              header_end=r"^age in months\b", default_breakdown=("age", "Age in months")),
    *_HIV_143,
    *_hiv1("14.4", "HIV prevalence by socioeconomic"),
    *_hiv1("14.5", "HIV prevalence by demographic"),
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


def _prep(pages):
    """Numbered section headings ("8.4 DEMOGRAPHIC ..."), "Total includes"
    lines and the running text that follows Table 14.3 end a table; a lone footnote digit line is joined to the next line;
    "nc" (no cases) cells are suppressed."""
    out = []
    for p in pages:
        new = []
        i = 0
        while i < len(p):
            s = p[i]
            if re.fullmatch(r"\d", s) and i + 1 < len(p):
                s = s + " " + p[i + 1]
                i += 1
            if re.match(r"^\d+\.\d+(\.\d+)? [A-Z][A-Z ,]{3,}$", s) or s.startswith("Total includes ")                     or s.startswith("Only a tiny fraction of women and men"):   # text after Table 14.3
                s = "Note: " + s
            new.append(" ".join("*" if t in ("nc", "<0.1", "(<0.1)") else t for t in s.split()))
            i += 1
        out.append(new)
    return out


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
        if any(re.search(r"Table 9\.2 Number of prenatal care visits", l) for l in lines) \
                and sum("...." in l for l in lines) < 3:
            i = next(i for i, l in enumerate(lines) if "Table 9.2 Number" in l)
            four = next(l.split()[1:] for l in lines[i:] if l.startswith("4+ "))
            n = next(re.findall(r"Number of women ([\d,]+) ([\d,]+) ([\d,]+)$", l)[0]
                     for l in lines[i:] if re.search(r"Number of women [\d,]+ [\d,]+ [\d,]+$", l))
            out = []
            for v, b, lab in zip(four, n, ("Urban", "Rural", "Total")):
                tot = lab == "Total"
                out.append(_rec("anc_4plus_visits", _W5, _num(v),
                                "total" if tot else "residence", "Total" if tot else "Residence",
                                lab, "9.2", "4+", sex="female", age_group="15-49", base=_num(b)))
            return out
    raise ValueError("Table 9.2 not found")


def _mmr(pages):
    """Table 17.3: 'Maternal mortality ratio1 - - 994 -' (no CI printed)."""
    rx = re.compile(r"^Maternal mortality ratio\d?\s+-\s+-\s+(\d[\d,]*)\s+-$")
    for lines in pages:
        if any(l.startswith("Table 17.3 Maternal mortality") for l in lines):
            for s in lines:
                if m := rx.match(s):
                    return [_rec("maternal_mortality_ratio",
                                 "Live births in the 7 years preceding the survey",
                                 _num(m.group(1)), "total", "Total", "Total", "17.3", "MMR",
                                 unit="per_100000_live_births")]
    raise ValueError("Table 17.3 MMR not found")


_EBF_AGES = {"0-1", "2-3", "4-5"}
_REPEATS = {"Table 14.4", "Table 14.5"}


def _fix(recs):
    out = []
    for r in recs:
        v = r["breakdown_value"]
        t = r["table_ref"]
        m = re.fullmatch(r"Total (15-\d\d)", v)
        if t in _REPEATS and (m or r["breakdown"] == "total"):
            continue                           # repeats Table 14.3's HIV-1 totals
        if m:
            r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total",
                     age_group=m.group(1))
        if r["age_group"] in ("15-59", "50-59"):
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
    pages = _prep(_read_pages(local_path))
    recs = []
    for spec in SPECS:
        recs.extend(parse_table(pages, spec, HEADINGS, WRAPPED))
    recs = _fix(recs) + _anc_visits(pages) + _mmr(pages)
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"liberia_dhs_2006": parse}
SOURCE_FILE = ("Liberia", "liberia_dhs_2007_final_report.pdf")
_U5 = "Children under age 5 (de facto, measured)"
CHECKS = {
    ("contraceptive_prevalence_any", "Currently married women age 15-49"): 11.4,
    ("contraceptive_prevalence_modern", "Currently married women age 15-49"): 10.3,
    ("anc_skilled_provider", _W5): 79.3,
    ("anc_4plus_visits", _W5): 66.0,
    ("facility_delivery", _B5): 36.9,
    ("skilled_birth_attendance", _B5): 46.3,
    ("low_birth_weight", "Live births in the 5 years preceding the survey with a reported birth weight"): 11.6,
    ("vaccination_dtp3", "Children age 12-23 months"): 50.3,
    ("vaccination_mcv1", "Children age 12-23 months"): 63.0,
    ("fully_vaccinated_basic", "Children age 12-23 months"): 39.0,
    ("ari_care_sought", "Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey"): 62.2,
    ("stunting", _U5): 39.4,
    ("wasting", _U5): 7.5,
    ("underweight", _U5): 19.2,
    ("hiv_prevalence", HIV_T + _H1): 1.5,
    ("hiv_prevalence", HIV_T): 1.6,
    ("maternal_mortality_ratio", "Live births in the 7 years preceding the survey"): 994.0,
}
