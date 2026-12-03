"""Sierra Leone DHS 2008 final report (Stats SL, with MoHS and Macro International) -> tidy health rows.

Official name: "Sierra Leone Demographic and Health Survey 2008" (2008
SLDHS), DHS-5, implemented by Statistics Sierra Leone (SSL) with the Ministry
of Health and Sanitation (MoHS); Macro International (MEASURE DHS) technical
assistance. Source: Stats SL's own file (statistics.sl/images/StatisticsSL/
Documents/sierra_leone_demographic_and_health_survey_report_2008.pdf, via its
Wayback `id_` capture; see sources/sierra_leone_dhs_2008.yaml). Fieldwork
April - June 2008 -> period 2008, reference_period "2008".

Geography: the 4 regions (Eastern, Northern, Southern, Western) -> breakdown
`region`. This round prints no district rows in its tables.

DHS-5 layout: ANC, delivery and birth weight for births in the 5 years
preceding the survey; breastfeeding for youngest children under THREE. The
round tested for HIV (Chapter 14) and haemoglobin, and has a sisterhood
maternal mortality estimate for 2001-2008 (Table 17.4, no CI printed).

Module-level handling (shared engine unchanged):
* pages are read in the text's own orientation (`_read_pages`);
* `_prep`: numbered section headings and "Total includes" lines end a table;
  an "Age" heading is put over a men-only "50-59" row; "<0.1" cells are
  suppressed;
* Table 9.2 (ANC visits) is a residence-only cross-tab interleaved with
  running text: its "4+" and "Number of women" figures are read by
  `_anc_visits` from the end of those lines;
* Table 11.3 is by age only: rows 0-1, 2-3, 4-5 kept, "0-5" = national EBF;
* HIV "Total 15-49" / "Total 15-59" rows as in the 2013 module; 14.4 / 14.5
  repeat 14.3's totals (not re-emitted);
* MMR: the "Maternal mortality ratio (MMR)" line of Table 17.4 (`_mmr`).

NOT IN THIS ROUND: postnatal check within 2 days (Table 9.7 prints timing
categories for births in 5 years but no "within two days" column; no newborn
table); demand satisfied by MODERN methods (Table 7.3 prints demand
satisfied by any method only); health insurance (no table); ORS+zinc combined (not tabulated); anaemia in men (no topic); ANC
8+; fully vaccinated by national schedule (basic only).
"""
from __future__ import annotations

import re

from .dhs_report import Col, TableSpec, parse_table, to_frame

SURVEY = "Sierra Leone DHS 2008"
REFERENCE_PERIOD = "2008"
PERIOD = "2008"

HEADINGS = {
    "region (continued)": "region",
    "child's sex": "sex",
    "sex of child": "sex",
    "birth size": "size_at_birth",
    "type of diarrhoea": "diarrhoea_type",
    "age (in months)": "age",
    "age in years": "age",
    "employment (past 12 months)": "employment",
    "employment (last 12 months)": "employment",
    "ethnic group": "ethnicity",
    "ethnicity": "ethnicity",
    "religion": "religion",
    "type of union": "union_type",
    "times slept away from home in past 12 months": "times_away",
    "time away in past 12 months": "time_away",
    "currently pregnant": "maternity_status",
    "anc for last birth in the past 3 years": "anc_last_birth",
    "anc for last birth in the last 3 years": "anc_last_birth",
    "male circumcision": "circumcision",
    "number of children ever born": "children_ever_born",
}
WRAPPED = {"anc provided by other than the", "secondary or", "no food cooked in",
           "don't know/", "not interviewed, and not", "overweight/obese", "normal",
           "never had sexual", "ever had sexual",
           "not interviewed, but in", "not interviewed, and not in",
           "away only for less than 1", "anc provided by the public", "anc provided by other than",
           "no anc/no birth in last 3", "away for more than 1"}

_W5 = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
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
    # Any, any modern, F.steril, pill, IUD, inj, M.condom, LAM, any trad, rhythm, withdrawal,
    # folk, not using, Total, N
    TableSpec("5.5", "Current use of contraception by background", 15,
              [Col(0, "contraceptive_prevalence_any", 14),
               Col(1, "contraceptive_prevalence_modern", 14)],
              population="Currently married women age 15-49", **_F),
    # NN, PNN, 1q0, 4q1, 5q0
    TableSpec("8.1", "Early childhood mortality rates", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 5-year period indicated", header_end=r"^the survey\b",
              default_breakdown=("years_preceding_survey", "Years preceding the survey")),
    TableSpec("8.2", "Early childhood mortality rates by background", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 10-year period preceding the survey",
              paren_flag="based on 250-499 unweighted cases"),
    TableSpec("8.3", "Early childhood mortality rates by demographic", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 10-year period preceding the survey",
              paren_flag="based on 250-499 unweighted cases"),
    # Doctor, nurse/midwife, MCH aide, CHW, TBA, other, no one, missing, Total, % skilled, N
    TableSpec("9.1", "Antenatal care", 11, [Col(9, "anc_skilled_provider", 10)],
              population=_W5, **_F),
    # Public, private, home, other, missing, Total, % facility, N births
    TableSpec("9.5", "Place of delivery", 8, [Col(6, "facility_delivery", 7)], population=_B5),
    # Doctor, nurse/midwife, MCH aide, TBA, relative, no one, DK, Total, % skilled, % CS, N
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
    TableSpec("10.5", "Prevalence and treatment of symptoms of ARI", 5,
              [Col(2, "ari_care_sought", 4)],
              population="Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # % sought, ORS, RHF, ORS or RHF, incr. fluids, ORT or incr., antibiotic, antimotility,
    # zinc, IV, home remedy, missing, no treatment, N
    TableSpec("10.8", "Diarrhoea treatment", 14,
              [Col(1, "diarrhoea_ors", 13), Col(8, "diarrhoea_zinc", 13)],
              population="Children under age 5 with diarrhoea in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # HAZ <-3, <-2, mean | WHZ <-3, <-2, >+2, mean | WAZ <-3, <-2, >+2, mean | N
    TableSpec("11.1", "Nutritional status of children", 12,
              [Col(1, "stunting", 11), Col(4, "wasting", 11), Col(5, "overweight", 11),
               Col(8, "underweight", 11)],
              population="Children under age 5 (de facto, measured)", age_group="0-59 months"),
    # Not bf, excl., +water, +non-milk, +other milk, +compl., Total, % bf, N youngest under 3,
    # % bottle, N all under 3
    TableSpec("11.3", "Breastfeeding status by age", 11, [Col(1, "exclusive_breastfeeding", 8)],
              population="Youngest children under age 3 living with their mother",
              header_end=r"^age in months\b", default_breakdown=("age", "Age in months")),
    # Mild, moderate, severe, any, N
    TableSpec("11.7", "Prevalence of anaemia in children", 5, [Col(3, "anaemia_children", 4)],
              population="Children age 6-59 months tested for anaemia", age_group="6-59 months"),
    TableSpec("11.13.1", "Prevalence of anaemia in women", 5, [Col(3, "anaemia_women", 4)],
              population="Women age 15-49 tested for anaemia", **_F),
    # Any net: %1+, %>1, avg | ever-treated: %1+, %>1, avg | ITN: %1+, %>1, avg | N hh
    TableSpec("12.1", "Ownership of mosquito nets", 10,
              [Col(6, "itn_household_ownership", 9)], population="Households"),
    # any net, ever-treated, ITN, N | in hh with ITN: ITN, N
    TableSpec("12.2", "Use of mosquito nets by children", 6, [Col(2, "itn_use_children", 3)],
              population="Children under age 5 who stayed in the household the night before the survey",
              age_group="0-59 months"),
    *_hiv("14.3", "HIV prevalence by age", header_end=r"^age hiv positive\b",
          default_breakdown=("age", "Age")),
    *_hiv("14.4", "HIV prevalence by socio-economic"),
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


def _prep(pages):
    """'<0.1' cells -> suppressed; numbered all-caps section headings and
    "Total includes ..." lines end a table; an "Age" heading is put over the
    men-only "50-59" row that follows "Total 15-49"."""
    out = []
    for p in pages:
        new = []
        for s in p:
            if re.match(r"^\d+\.\d+(\.\d+)? [A-Z][A-Z ,]{3,}$", s) or s.startswith("Total includes "):
                s = "Note: " + s
            if re.match(r"^50-59 ", s) and new and new[-1].startswith("Total 15-49"):
                new.append("Age")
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
    """Table 9.2: residence columns (Urban, Rural, Total). The table shares its
    lines with running text, so the figures are taken from the END of the
    '4+' and 'Number of women' lines."""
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


def _mmr(pages):
    rx = re.compile(r"^Maternal mortality ratio \(MMR\)[a-z\d]?\s+(\d[\d,]*)$")
    for lines in pages:
        if any(l.startswith("Table 17.4 Maternal mortality") for l in lines):
            for s in lines:
                if m := rx.match(s):
                    return [_rec("maternal_mortality_ratio",
                                 "Live births in the 7 years preceding the survey",
                                 _num(m.group(1)), "total", "Total", "Total", "17.4", "MMR",
                                 unit="per_100000_live_births")]
    raise ValueError("Table 17.4 MMR not found")


_EBF_AGES = {"0-1", "2-3", "4-5"}
_REPEATS = {"Table 14.4", "Table 14.5"}


def _fix(recs):
    out = []
    for r in recs:
        v = r["breakdown_value"]
        t = r["table_ref"]
        m = re.fullmatch(r"Total (15-\d\d)", v)
        if t in _REPEATS and (m or v == "50-59"):
            continue                           # repeats Table 14.3's rows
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


PARSERS = {"sierra_leone_dhs_2008": parse}
SOURCE_FILE = ("Sierra_Leone", "sierra_leone_dhs_2008_final_report.pdf")
_U5 = "Children under age 5 (de facto, measured)"
CHECKS = {
    ("contraceptive_prevalence_any", "Currently married women age 15-49"): 8.2,
    ("contraceptive_prevalence_modern", "Currently married women age 15-49"): 6.7,
    ("anc_skilled_provider", _W5): 86.9,
    ("anc_4plus_visits", _W5): 56.1,
    ("facility_delivery", _B5): 24.6,
    ("skilled_birth_attendance", _B5): 42.4,
    ("low_birth_weight", "Live births in the 5 years preceding the survey with a reported birth weight"): 11.0,
    ("vaccination_dtp3", "Children age 12-23 months"): 60.3,
    ("vaccination_mcv1", "Children age 12-23 months"): 59.7,
    ("fully_vaccinated_basic", "Children age 12-23 months"): 39.8,
    ("ari_care_sought", "Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey"): 45.8,
    ("diarrhoea_ors", "Children under age 5 with diarrhoea in the 2 weeks preceding the survey"): 68.0,
    ("stunting", _U5): 36.4,
    ("wasting", _U5): 10.2,
    ("anaemia_children", "Children age 6-59 months tested for anaemia"): 75.9,
    ("anaemia_women", "Women age 15-49 tested for anaemia"): 45.2,
    ("itn_household_ownership", "Households"): 36.6,
    ("itn_use_children", "Children under age 5 who stayed in the household the night before the survey"): 25.8,
    ("hiv_prevalence", HIV_T): 1.5,
    ("maternal_mortality_ratio", "Live births in the 7 years preceding the survey"): 857.0,
}
