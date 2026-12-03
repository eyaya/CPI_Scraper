"""Liberia DHS 2013 final report (LISGIS, with MOHSW and ICF International) -> tidy health rows.

Official name: "Liberia Demographic and Health Survey 2013" (2013 LDHS),
DHS-6, implemented by the Liberia Institute of Statistics and Geo-Information
Services (LISGIS) with the Ministry of Health and Social Welfare (MOHSW), the
National AIDS Control Program and the National Public Health Reference
Laboratory; ICF International (MEASURE DHS) technical assistance. Source:
LISGIS's own file (lisgis.gov.lr/admin_area/surveys/pdf/2024062564963772013
LDHS FR291.pdf, via its Wayback `id_` capture; see
sources/liberia_dhs_2013.yaml). Fieldwork March - July 2013 -> period 2013,
reference_period "2013".

Geography as in the 2019-20 module: the 15 counties -> breakdown `region`;
the 5 statistical "regions" (groups of counties) -> breakdown `zone`.
Residence prints "Greater Monrovia" / "Other urban" under Urban.

DHS-6 layout: "prenatal care" in the titles; ANC, delivery and birth weight
for births in the 5 years preceding the survey, postnatal checks for the last
birth in the 2 years. HIV testing distinguished HIV-1 and HIV-2: Table 14.3
prints HIV-1, HIV-2 and "HIV-1 or HIV-2" prevalence by age; Tables 14.4-14.5
(and the report's headline 1.9 percent) are HIV-1 only. So 14.3's "HIV-1 or
HIV-2" column is emitted with the house population ("... tested for HIV")
and the HIV-1 figures (14.3 col 1, 14.4, 14.5) with population "... tested
for HIV (HIV-1 positive)"; the two are different quantities.

Module-level handling (shared engine unchanged):
* pages are read in the text's own orientation (`_read_pages`);
* `_prep`: numbered section headings ("8.4 DEMOGRAPHIC ...") and "Total
  includes" lines end a table; a lone footnote digit is joined to its text;
  "nc" cells are suppressed;
* Table 9.2 (prenatal visits) is a residence-only cross-tab whose title sits
  mid-line beside running text: its "4+" row is read by `_anc_visits`;
* Table 11.3 is by age only: rows 0-1, 2-3, 4-5 kept, "0-5" = national EBF;
* 14.4 / 14.5 repeat 14.3's HIV-1 totals (not re-emitted);
* MMR: the first "Maternal mortality ratio (MMR)" line of Table 16.3 (the
  second repeats the 2007 LDHS estimate).

NOT IN THIS ROUND: anaemia (no haemoglobin testing in 2013); health
insurance "any coverage" (Tables 3.8.1/3.8.2 print scheme types and "None"
only; never derived); ORS+zinc combined; ANC 8+ visits; fully vaccinated by
national schedule (Table 10.3 prints all basic only).
"""
from __future__ import annotations

import re

from .dhs_report import Col, TableSpec, parse_table, to_frame

SURVEY = "Liberia DHS 2013"
REFERENCE_PERIOD = "2013"
PERIOD = "2013"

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
           "no prenatal care/no birth"}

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
    # Any, any modern, F.steril, pill, inj, impl, M.condom, other modern, any trad, rhythm,
    # withdrawal, other, not using, Total, N
    TableSpec("7.3.1", "Current use of contraception by background", 15,
              [Col(0, "contraceptive_prevalence_any", 14),
               Col(1, "contraceptive_prevalence_modern", 14)],
              population="Currently married women age 15-49", **_F),
    # Unmet (x3), Met (x3), Demand (x3), % satisfied, % satisfied modern, N
    TableSpec("7.10.1", "Need and demand for family planning among currently married", 12,
              [Col(10, "fp_demand_satisfied_modern", 11)],
              population="Currently married women age 15-49", **_F),
    # NN, PNN, 1q0, 4q1, 5q0
    TableSpec("8.1", "Early childhood mortality rates", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 5-year period indicated", header_end=r"^survey\b",
              default_breakdown=("years_preceding_survey", "Years preceding the survey")),
    TableSpec("8.2", "Early childhood mortality rates by socioeconomic", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 10-year period preceding the survey",
              paren_flag="based on 250-499 unweighted cases"),
    TableSpec("8.3", "Early childhood mortality rates by demographic", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 10-year period preceding the survey",
              header_end=r"^demographic characteristic\b",
              paren_flag="based on 250-499 unweighted cases"),
    # Doctor, nurse/midwife, physician's assistant, trad. midwife, other, no PNC, Total,
    # % skilled, N
    TableSpec("9.1", "Prenatal care", 9, [Col(7, "anc_skilled_provider", 8)],
              population=_W5, **_F),
    # Public, private, home, other, missing, Total, % facility, N births
    TableSpec("9.5", "Place of delivery", 8, [Col(6, "facility_delivery", 7)], population=_B5),
    # Doctor, nurse/midwife, PA, trad. midwife, relative, no one, DK, Total, % skilled, % CS, N
    TableSpec("9.6", "Assistance during delivery", 11,
              [Col(8, "skilled_birth_attendance", 10)], population=_B5),
    # <4h, 4-23h, 1-2d, 3-6d, 7-41d, DK, no PNC, Total, % in 2 days, N women
    TableSpec("9.7", "Timing of first postnatal checkup", 10,
              [Col(8, "postnatal_check_mother_2days", 9)], population=_W2, **_F),
    # <1h, 1-3h, 4-23h, 1-2d, 3-6d, DK, no PNC, Total, % in 2 days, N births
    TableSpec("9.9", "Timing of first postnatal checkup for the newborn", 10,
              [Col(8, "postnatal_check_newborn_2days", 9)],
              population="Most recent live births in the 2 years preceding the survey"),
    # Very small, smaller, average+, DK, Total, % reported, N | % <2.5 kg, N reported
    TableSpec("10.1", "Child", 9, [Col(7, "low_birth_weight", 8)],
              population="Live births in the 5 years preceding the survey with a reported birth weight"),
    # BCG, DPT1-3, polio0-3, measles, yellow fever, all basic, none, % card, N
    TableSpec("10.3", "Vaccinations by background characteristics", 14,
              [Col(3, "vaccination_dtp3", 13), Col(8, "vaccination_mcv1", 13),
               Col(10, "fully_vaccinated_basic", 13)],
              population="Children age 12-23 months", age_group="12-23 months"),
    # % ARI, N children, % sought, % antibiotics, N with ARI
    TableSpec("10.5", "Prevalence and treatment of symptoms of ARI", 5,
              [Col(2, "ari_care_sought", 4)],
              population="Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # % sought, ORS, RHF, ORS or RHF, incr. fluids, ORT or incr., antibiotic, antimotility,
    # zinc, IV, home remedy, missing, no treatment, N
    TableSpec("10.8", "Diarrhea treatment", 14,
              [Col(1, "diarrhoea_ors", 13), Col(8, "diarrhoea_zinc", 13)],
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
              header_end=r"^months\b", default_breakdown=("age", "Age in months")),
    # % any, ITN, LLIN; avg any, ITN, LLIN; N hh; per 2 persons any, ITN, LLIN; N hh
    TableSpec("12.1", "Household possession of mosquito nets", 11,
              [Col(1, "itn_household_ownership", 6)], population="Households"),
    # % any, ITN, LLIN, ITN or IRS, N | in hh with ITN: % ITN, N
    TableSpec("12.6", "Use of mosquito nets by children", 7, [Col(1, "itn_use_children", 4)],
              population="Children under age 5 who stayed in the household the night before the survey",
              age_group="0-59 months"),
    *_HIV_143,
    *_hiv1("14.4", "HIV prevalence by socioeconomic"),
    *_hiv1("14.5", "HIV prevalence by demographic", header_end=r"^demographic characteristic\b"),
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
    rx = re.compile(r"^Maternal mortality ratio \(MMR\)\d?\s+(\d[\d,]*)\s+CI:\s*\((\d[\d,]*)-(\d[\d,]*)\)")
    for lines in pages:
        if any(l.startswith("Table 16.3 Maternal mortality") for l in lines):
            for s in lines:
                if m := rx.match(s):        # first line = 2013 LDHS (second repeats 2007)
                    v, lo, hi = (_num(x) for x in m.groups())
                    return [_rec("maternal_mortality_ratio",
                                 "Live births in the 7 years preceding the survey", v, "total",
                                 "Total", "Total", "16.3", "MMR", unit="per_100000_live_births",
                                 lo=lo, hi=hi)]
    raise ValueError("Table 16.3 MMR not found")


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


PARSERS = {"liberia_dhs_2013": parse}
SOURCE_FILE = ("Liberia", "liberia_dhs_2013_final_report.pdf")
_U5 = "Children under age 5 (de facto, measured)"
CHECKS = {
    ("contraceptive_prevalence_any", "Currently married women age 15-49"): 20.2,
    ("contraceptive_prevalence_modern", "Currently married women age 15-49"): 19.1,
    ("fp_demand_satisfied_modern", "Currently married women age 15-49"): 37.2,
    ("anc_skilled_provider", _W5): 95.9,
    ("anc_4plus_visits", _W5): 78.1,
    ("facility_delivery", _B5): 55.8,
    ("skilled_birth_attendance", _B5): 61.1,
    ("postnatal_check_mother_2days", _W2): 70.8,
    ("postnatal_check_newborn_2days", "Most recent live births in the 2 years preceding the survey"): 34.6,
    ("vaccination_dtp3", "Children age 12-23 months"): 71.4,
    ("vaccination_mcv1", "Children age 12-23 months"): 74.2,
    ("fully_vaccinated_basic", "Children age 12-23 months"): 54.8,
    ("diarrhoea_ors", "Children under age 5 with diarrhoea in the 2 weeks preceding the survey"): 60.4,
    ("stunting", _U5): 31.6,
    ("wasting", _U5): 6.0,
    ("underweight", _U5): 15.0,
    ("itn_household_ownership", "Households"): 54.6,
    ("hiv_prevalence", HIV_T + _H1): 1.9,
    ("hiv_prevalence", HIV_T): 2.1,
    ("maternal_mortality_ratio", "Live births in the 7 years preceding the survey"): 1072.0,
}
