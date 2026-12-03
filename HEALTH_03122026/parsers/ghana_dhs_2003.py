"""Ghana DHS 2003 final report (GSS, NMIMR, with ORC Macro) -> tidy health rows.

Official name: "Ghana Demographic and Health Survey 2003" (2003 GDHS, DHS-4),
implemented by the Ghana Statistical Service (GSS) with the Noguchi Memorial
Institute for Medical Research (NMIMR, HIV and haemoglobin testing) and the
Ghana Health Service; ORC Macro (MEASURE DHS+) technical assistance.
SOURCE IS THE DHS PROGRAM (ICF) COPY, FR152 - a fallback: no copy of the 2003
report on GSS's own domains (statsghana.gov.gh, www2.statsghana.gov.gh) is held
by the Internet Archive (CDX search of all archived PDFs on both hosts, Nov
2026: only the 2014 / 2022 GDHS reports, KIRs and the 2016 / 2019 MIS), and
GSS's current catalogue links no file. See sources/ghana_dhs_2003.yaml.
Fieldwork July - October 2003 -> period 2003, reference_period "2003".

Geography: the 10 regions -> breakdown `region`.

DHS-4 layout (very different from DHS-6/7/8), handled by the specs:
* Tables 9.1 (ANC provider), 9.5 (place of delivery) and 9.6 (assistance at
  delivery) print the distributions only, with NO "skilled provider" or
  "health facility" column: those topics are not emitted (never derived);
* birth weight (Table 9.7) is printed as a share of ALL births (most not
  weighed), not of births with a reported weight: not emitted;
* the mother's postnatal check (Table 9.8) is for the most recent
  NON-INSTITUTIONAL birth in the 5 years ("within 2 days of delivery");
* breastfeeding (Table 10.2) is for youngest children under three; its "<6"
  months row is the national exclusive breastfeeding figure (-> total) and
  the "<2", "2-3", "4-5" rows are kept as the age breakdown;
* anthropometry (Table 10.13) uses the NCHS/CDC/WHO reference (DHS-4), not the
  2006 WHO standard; no weight-for-height > +2 SD column (no overweight);
  the population string follows lesotho_dhs_2004 / mozambique_dhs_2003;
* mean Z-scores are printed in parentheses (negative); those columns are not
  read, so they cause no flags;
* HIV (Tables 13.3-13.5): "Total age 15-49" is the total; the men-only
  50-54 / 55-59 / "Total age 15-59" rows carry population "Men age 15-59
  tested for HIV"; 13.4 and 13.5 repeat 13.3's totals (not re-emitted).
* pages are read in the text's own orientation (`_read_pages`); Table 9.2
  (ANC visits by residence) sits inside running text: `_anc_visits` reads
  the "4+" and "Number of women" figures from the end of those lines.

NOT IN THIS ROUND: ANC from a skilled provider, skilled birth attendance,
facility delivery (see above); low birth weight (see above); maternal
mortality ratio (no maternal mortality chapter in the 2003 GDHS); demand
satisfied by modern methods (Table 7.x prints unmet need / demand without a
"satisfied by modern methods" column); overweight; zinc and ORS+zinc (Table
9.18 has no zinc column); postnatal check for newborns; health insurance (no
table); ANC 8+; fully vaccinated by national schedule (Table 9.11 prints
"All" basic only).
"""
from __future__ import annotations

import re

from .dhs_report import Col, TableSpec, parse_table, to_frame

SURVEY = "Ghana DHS 2003"
REFERENCE_PERIOD = "2003"
PERIOD = "2003"

HEADINGS = {
    "child's sex": "sex",
    "sex of child": "sex",
    "age (in years)": "age",
    "age at birth": "mother_age",
    "size at birth": "size_at_birth",
    "birth size": "size_at_birth",
    "mother's status": "mother_interview_status",
    "mother's educa- tion": "education",
    "birth interval in months": "birth_interval",
    "children ever born": "children_ever_born",
    "type of union": "union_type",
    "pregnancy status": "maternity_status",
    "currently pregnant": "maternity_status",
    "religion": "religion",
    "ethnicity": "ethnicity",
    "employment": "employment",
    "mobility": "mobility",
    "numbers of times slept away": "times_away",
    "whether away for more than 1 month in the past 12 months": "time_away",
    "type of diarrhoea": "diarrhoea_type",
}
WRAPPED = {"secondary or", "middle/jss", "not interviewed, but in", "not interviewed, and not in",
           "don't know/", "brong", "upper", "greater",
           "mother not interviewed but in", "mother not interviewed and not",
           "mother not interviewed but"}

_W5 = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_F = dict(sex="female", age_group="15-49")
_U5 = "Children under age 5 (de facto, measured)"
_PNC = ("Women age 15-49 with a non-institutional live birth in the 5 years preceding the survey "
        "(most recent non-institutional birth)")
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
    # Any, any modern, F.steril, pill, IUD, inj, impl, M.condom, F.condom, diaphragm, foam,
    # LAM, any trad, periodic abstinence, withdrawal, folk, not using, Total, N
    TableSpec("5.4", "Current use of contraception by background", 19,
              [Col(0, "contraceptive_prevalence_any", 18),
               Col(1, "contraceptive_prevalence_modern", 18)],
              population="Currently married women age 15-49", **_F),
    # NN, PNN, 1q0, 4q1, 5q0
    TableSpec("8.1", "Early childhood mortality rates", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 5-year period indicated", header_end=r"^the survey\b",
              default_breakdown=("years_preceding_survey", "Years preceding the survey")),
    TableSpec("8.3", "Early childhood mortality rates by socio-economic", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 10-year period preceding the survey",
              paren_flag="based on 250-499 unweighted cases"),
    TableSpec("8.4", "Early childhood mortality rates by demographic", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 10-year period preceding the survey",
              paren_flag="based on 250-499 unweighted cases"),
    # Within 2 days, 3-6 days, 7-41 days, DK, no PNC, Total, N women
    TableSpec("9.8", "Postnatal care by background", 7,
              [Col(0, "postnatal_check_mother_2days", 6)], population=_PNC, **_F),
    # BCG, DPT1-3, polio0-3, measles, all, yellow fever, none, % card, N
    TableSpec("9.11", "Vaccinations by background characteristics", 14,
              [Col(3, "vaccination_dtp3", 13), Col(8, "vaccination_mcv1", 13),
               Col(9, "fully_vaccinated_basic", 13)],
              population="Children age 12-23 months", age_group="12-23 months"),
    # % ARI, N children, % taken to a health provider, N with ARI
    TableSpec("9.13", "Prevalence and treatment of symptoms of ARI", 4,
              [Col(2, "ari_care_sought", 3)],
              population="Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # % taken to provider, ORS, RHF, ORS or RHF, incr. fluids, ORS/RHF/incr., pill/syrup,
    # injection, IV, home remedy, no treatment, N
    TableSpec("9.18", "Diarrhoea treatment", 12, [Col(1, "diarrhoea_ors", 11)],
              population="Children under age 5 with diarrhoea in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # Not bf, excl., +water, +water-based, +other milk, +compl., Total, N youngest, % bottle, N
    TableSpec("10.2", "Breastfeeding status by age", 10, [Col(1, "exclusive_breastfeeding", 7)],
              population="Youngest children under age 3 living with their mother",
              header_end=r"^months\b", default_breakdown=("age", "Age in months")),
    # Any, mild, moderate, severe, N
    TableSpec("10.10", "Prevalence of anaemia in children", 5, [Col(0, "anaemia_children", 4)],
              population="Children age 6-59 months tested for anaemia", age_group="6-59 months"),
    TableSpec("10.11", "Prevalence of anaemia in women", 5, [Col(0, "anaemia_women", 4)],
              population="Women age 15-49 tested for anaemia", **_F),
    # HAZ <-3, <-2, mean | WHZ <-3, <-2, mean | WAZ <-3, <-2, mean | N   (NCHS reference)
    TableSpec("10.13", "Nutritional status of children", 10,
              [Col(1, "stunting", 9), Col(4, "wasting", 9), Col(7, "underweight", 9)],
              population=_U5, age_group="0-59 months"),
    # any net: %1+, %>1, avg | ever-treated: %1+, %>1, avg | ITN: %1+, %>1, avg | N hh
    TableSpec("11.1", "Ownership of mosquito nets", 10,
              [Col(6, "itn_household_ownership", 9)], population="Households"),
    # % any net, % ever-treated, % ITN, N
    TableSpec("11.2", "Use of mosquito nets by children", 4, [Col(2, "itn_use_children", 3)],
              population="Children under age 5 who stayed in the household the night before the survey",
              age_group="0-59 months"),
    *_hiv("13.3", "HIV prevalence by age", header_end=r"^age percentage\b|^age hiv positive\b",
          default_breakdown=("age", "Age")),
    *_hiv("13.4", "HIV prevalence by background"),
    *_hiv("13.5", "HIV prevalence by selected socio-demographic",
          header_end=r"^characteristic\b|^socio-demographic\b(?!.*percentage)"),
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
    """Numbered all-caps section headings and "Total includes ..." lines end a
    table; "<0.1" cells are suppressed."""
    out = []
    for p in pages:
        new = []
        for s in p:
            if re.match(r"^\d+\.\d+(\.\d+)? [A-Z][A-Z ,]{3,}$", s) or s.startswith("Total includes "):
                s = "Note: " + s
            new.append(" ".join("*" if t in ("<0.1", "(<0.1)") else t for t in s.split()))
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
    """Table 9.2: residence columns (Urban, Rural, Total), set inside running
    text: figures are taken from the END of the '4+' / 'Number of women' lines."""
    for lines in pages:
        hits = [i for i, l in enumerate(lines) if "Table 9.2 Number of antenatal care visits" in l]
        if hits and sum("...." in l for l in lines) < 3:
            sub = lines[hits[0]:]
            four = next(re.search(r"(?:^|\s)4\+ (\d+\.\d) (\d+\.\d) (\d+\.\d)$", l).groups()
                        for l in sub if re.search(r"(?:^|\s)4\+ \d+\.\d \d+\.\d \d+\.\d$", l))
            n = next(re.search(r"Number of women ([\d,]+) ([\d,]+) ([\d,]+)$", l).groups()
                     for l in sub if re.search(r"Number of women [\d,]+ [\d,]+ [\d,]+$", l))
            out = []
            for v, b, lab in zip(four, n, ("Urban", "Rural", "Total")):
                tot = lab == "Total"
                out.append(_rec("anc_4plus_visits", _W5, _num(v),
                                "total" if tot else "residence", "Total" if tot else "Residence",
                                lab, "9.2", "4+", sex="female", age_group="15-49", base=_num(b)))
            return out
    raise ValueError("Table 9.2 not found")


_EBF_AGES = {"<2", "2-3", "4-5"}
_REPEATS = {"Table 13.4", "Table 13.5"}
_MEN_OLD = {"50-54", "55-59", "15-59"}


def _fix(recs):
    out = []
    for r in recs:
        v = r["breakdown_value"]
        t = r["table_ref"]
        m = re.fullmatch(r"Total (?:age )?(15-\d\d)", v)
        if t in _REPEATS and (m or r["breakdown"] == "total"):
            continue                           # repeats Table 13.3's totals
        if m:
            r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total",
                     age_group=m.group(1))
        if r["topic"] == "hiv_prevalence" and r["age_group"] in _MEN_OLD:
            r["population"] = r["population"].replace("15-49", "15-59")
        if t == "Table 10.2":
            if v == "<6":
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
    recs = _fix(recs) + _anc_visits(pages)
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"ghana_dhs_2003": parse}
SOURCE_FILE = ("Ghana", "ghana_dhs_2003_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_any", "Currently married women age 15-49"): 25.2,
    ("contraceptive_prevalence_modern", "Currently married women age 15-49"): 18.7,
    ("anc_4plus_visits", _W5): 69.4,
    ("postnatal_check_mother_2days", _PNC): 25.1,
    ("vaccination_dtp3", "Children age 12-23 months"): 79.5,
    ("vaccination_mcv1", "Children age 12-23 months"): 83.2,
    ("fully_vaccinated_basic", "Children age 12-23 months"): 69.4,
    ("ari_care_sought", "Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey"): 44.0,
    ("diarrhoea_ors", "Children under age 5 with diarrhoea in the 2 weeks preceding the survey"): 38.6,
    ("exclusive_breastfeeding", "Youngest children age 0-5 months living with their mother"): 53.4,
    ("anaemia_children", "Children age 6-59 months tested for anaemia"): 76.1,
    ("anaemia_women", "Women age 15-49 tested for anaemia"): 44.7,
    ("stunting", _U5): 29.9,
    ("wasting", _U5): 7.1,
    ("underweight", _U5): 22.1,
    ("itn_household_ownership", "Households"): 3.2,
    ("itn_use_children", "Children under age 5 who stayed in the household the night before the survey"): 3.5,
    ("hiv_prevalence", HIV_T): 2.2,
}
