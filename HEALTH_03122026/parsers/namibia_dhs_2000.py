"""Namibia DHS 2000 final report (MoHSS with CBS, ORC Macro) -> tidy health rows.

Official name: "Namibia Demographic and Health Survey 2000" (2000 NDHS; DHS-4; DHS
Program FR141), October 2003. "Undertaken by the Ministry of Health and Social Services
in collaboration with the Central Bureau of Statistics of the National Planning
Commission" (the NSO at the time, now the Namibia Statistics Agency), which provided the
sample, maps and the location of sampling points; MEASURE DHS/ORC Macro technical
assistance. Fieldwork September-December 2000 -> period 2000, reference_period "2000".

Source: THE DHS PROGRAM'S COPY (FALLBACK). No copy hosted by the Central Bureau of
Statistics / Namibia Statistics Agency could be found (cbs.gov.na and npc.gov.na hold
no NDHS file in the Wayback Machine; nsa.org.na as for the 2013 round). See
sources/namibia_dhs_2000.yaml.

GEOGRAPHY: the 13 regions (heading "Region") -> breakdown `region`; the four MoHSS health
directorates (Northwest, Northeast, Central, South; heading "Directorate") -> breakdown
`directorate`. Some tables (NMR) print directorates only.

Populations written as the tables state them:
* CPR by background characteristics (Table 4.5) is for SEXUALLY ACTIVE women; CPR for
  currently married women is printed by age only (Table 4.4, "CURRENTLY MARRIED WOMEN"
  panel, whose Total row is the national figure);
* low birth weight (Table 9.6) is the share of ALL live births in the 5 years weighing
  < 2.5 kg (17 percent were not weighed);
* exclusive breastfeeding: Table 10.2 prints the age rows <2, 2-3, 4-5 months but no
  under-6-month row (its Total is all youngest children under 3), so only the age rows
  are kept and there is no national EBF figure;
* anthropometry uses the NCHS/CDC/WHO reference (DHS-4).

NOT IN THIS ROUND'S REPORT (or not published as a figure):
* ANC from a skilled provider, skilled birth attendance: Tables 9.1 and 9.5 print only
  the distributions by provider, with no "skilled" total column;
* PNC within 2 days: Table 9.7 is by provider only (no timing);
* demand satisfied by modern methods: Table 6.4 prints demand satisfied (any method),
  for all women;
* ITN measures: Table 9.14 is children sleeping under ANY bednet (no ITN, no household
  ownership);
* HIV prevalence and anaemia (no testing in 2000), overweight (no > +2 SD column), zinc,
  newborn PNC, ANC 8+, health insurance, national-schedule vaccination.

Module-level workarounds (the shared engine is unchanged):
* rotated pages are read in reading order (as mozambique_dhs_2011); rule lines of
  underscores are dropped;
* Table 9.12 (ARI) is set beside two-column body text: on its page only the words right
  of the table's left edge are kept;
* ANC 4+ is national only, read directly from Table 9.2 (a one-column table inside body
  text: "4+ 69.1", "Number of live births 3,002");
* MMR is the one-line "Maternal Mortality Ratio (MMR)2 271" in Table 8.3 (ten years
  before the survey; no confidence interval printed).
"""
from __future__ import annotations

import collections
import re

from .dhs_report import Col, TableSpec, _group_lines, parse_table, to_frame

SURVEY = "Namibia DHS 2000"
PERIOD = "2000"
REFERENCE_PERIOD = "2000"

HEADINGS = {
    "directorate": "directorate",
    "child's age": "age",
    "child's age in months": "age",
    "child's sex": "sex",
    "mother's age": "mother_age",
    "previous birth interval": "birth_interval",
    "birth interval": "birth_interval",
    "size at birth": "size_at_birth",
    "birth size": "size_at_birth",
    "mother's interview status": "mother_interview_status",
    "number of living children": "living_children",
    "employment status": "employment",
    "number of children": "living_children",
    "sex of child": "sex",
    "birth interval in months": "birth_interval",
    "mother smokes": "smoking_status",
}
WRAPPED = {"incompl.", "compl.", "smokes cigarettes/", "not interviewed", "mother not",
           "children of", "children of non-", "mother not living in"}

_SA = "Sexually active women age 15-49"
_CMW = "Currently married women age 15-49"
_W5 = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_LB5 = "Live births in the 5 years preceding the survey"
_CH = "Children age 12-23 months"
_ARI = "Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey"
_DIAR = "Children under age 5 with diarrhoea in the 2 weeks preceding the survey"
_ANTH = "Children under age 5 (de facto, measured)"
_EBF = "Youngest children age 0-5 months living with their mother"
_NMR10 = "Births in the 10-year period preceding the survey"
MMR_POP = "Live births in the 10 years preceding the survey"
_F = dict(sex="female", age_group="15-49")
_NMR = [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")]
_CPR = [Col(0, "contraceptive_prevalence_any", 15), Col(1, "contraceptive_prevalence_modern", 15)]

SPECS = [
    # Any, Any modern, Pill, IUD, Injectables, M.condom, F.condom, F.ster., M.ster.,
    # Any trad., Periodic abst., Withdrawal, Other, Not using, Total, N women (16)
    TableSpec("4.4", "Current use of contraception", 16, _CPR,
              sections={"CURRENTLY MARRIED WOMEN": _CMW},
              skip_sections=("ALL WOMEN", "SEXUALLY ACTIVE WOMEN"),
              header_end=r"^Age method\b", default_breakdown=("age", "Age"), **_F),
    TableSpec("4.5", "Current use of contraception by background", 16, _CPR,
              population=_SA, **_F),
    # NN, PNN, 1q0, 4q1, 5q0 (5-year periods; label carries the calendar years)
    TableSpec("7.1", "Early childhood mortality rates", 5, _NMR,
              population="Births in the 5-year period indicated", header_end=r"^the survey years\b",
              default_breakdown=("years_preceding_survey", "Years preceding the survey")),
    # 10-year rates: 7.2 prints a Total row, 7.3 does not
    TableSpec("7.2", "Early childhood mortality by background", 5, _NMR, population=_NMR10),
    TableSpec("7.3", "Early childhood mortality by demographic", 5, _NMR, population=_NMR10),
    # Health facility, At home, Other, Missing, Total, N births (6)
    TableSpec("9.4", "Place of delivery", 6, [Col(0, "facility_delivery", 5)], population=_LB5),
    # weight: not weighed, <2.5, 2.5+, DK | size: very small, smaller, average+, DK |
    # Total, N births (10)
    TableSpec("9.6", "Delivery characteristics", 10, [Col(1, "low_birth_weight", 9)],
              population=_LB5),
    # BCG, DPT1-3, Polio0-3, Measles, All, None, % card, N (13)
    TableSpec("9.11", "Vaccinations by background", 13,
              [Col(3, "vaccination_dtp3", 12), Col(8, "vaccination_mcv1", 12),
               Col(9, "fully_vaccinated_basic", 12)], population=_CH, age_group="12-23 months"),
    # % with ARI, N children | % taken to facility/provider, N with ARI (4)
    TableSpec("9.12", "Prevalence and treatment of acute respiratory", 4,
              [Col(2, "ari_care_sought", 3)], population=_ARI, age_group="0-59 months"),
    # facility, ORS, increased, ORS or increased, cereal, milk, pill, injection, IV, home,
    # missing, none, N (13)
    TableSpec("9.18", "Diarrhoea treatment", 13, [Col(1, "diarrhoea_ors", 12)],
              population=_DIAR, age_group="0-59 months"),
    # Not bf, Exclusive, +water, +liquids, +milk, +foods, Total, % bottle, N (9)
    TableSpec("10.2", "Breastfeeding status by child", 9, [Col(1, "exclusive_breastfeeding", 8)],
              population=_EBF, header_end=r"^in months\b",
              default_breakdown=("age", "Child's age in months")),
    # HAZ: <-3, <-2, mean | WHZ: <-3, <-2, mean | WAZ: <-3, <-2, mean | N (10)
    TableSpec("10.6", "Nutritional status of children", 10,
              [Col(1, "stunting", 9), Col(4, "wasting", 9), Col(7, "underweight", 9)],
              population=_ANTH, age_group="0-59 months"),
]


# ------------------------------------------------------------------ reading
def _page_words(p):
    """Words of a PyMuPDF page in reading order; rotated-text pages turned back. On the
    page of Table 9.12 only the table column (right of its title) is kept."""
    import pymupdf
    blocks = p.get_text("dict", flags=pymupdf.TEXTFLAGS_WORDS)["blocks"]
    dirs = collections.Counter(tuple(round(x) for x in l["dir"])
                               for b in blocks for l in b.get("lines", []))
    words = p.get_text("words")
    for i in range(len(words) - 2):
        if [w[4] for w in words[i:i + 3]] == ["Table", "9.12", "Prevalence"]:
            xcut = words[i][0] - 3
            return [w[:5] for w in words if w[0] >= xcut]
    if not dirs or dirs.most_common(1)[0][0] not in ((0, -1), (0, 1)):
        return [w[:5] for w in words]
    d = dirs.most_common(1)[0][0]
    H, W = p.rect.height, p.rect.width
    out = []
    for w in words:
        if tuple(round(x) for x in blocks[w[5]]["lines"][w[6]]["dir"]) != d:
            continue
        x0, y0, x1, y1 = w[:4]
        out.append((H - y1, x0, H - y0, x1, w[4]) if d == (0, -1)
                   else (y0, W - x1, y1, W - x0, w[4]))
    return out


def _clean(lines: list[str]) -> list[str]:
    keep = []
    for line in lines:
        s = line.strip()
        if not s or re.fullmatch(r"[–—_\-\s]+", s):
            continue
        if re.match(r"^\d+\.\d+(?:\.\d+)?\s+[A-Z]{3,}", s):     # next section starts the text
            s = "Note: " + s
        if s == "at birth" and keep and keep[-1] == "Mother's age":
            keep[-1] = "Mother's age at birth"                 # heading wrapped over two lines
            continue
        if s == "Children of":                                 # rows printed without a heading
            keep.append("Mother's interview status")
        keep.append(s)
    return keep


def read_pages(path: str) -> list[list[str]]:
    import pymupdf
    pymupdf.TOOLS.mupdf_display_errors(False)
    with pymupdf.open(path) as doc:
        return [_clean(_group_lines(_page_words(p))) for p in doc]


# ------------------------------------------------------------------ custom tables
def _rec(topic, population, value, table, code, unit="percent", base=None):
    return {"topic": topic, "population": population, "sex": "female", "age_group": "15-49",
            "breakdown": "total", "breakdown_label": "Total", "breakdown_value": "Total",
            "geography": "Total country", "value": value, "unit": unit, "ci_low": None,
            "ci_high": None, "base_n": base, "flag": "", "table_ref": f"Table {table}",
            "series_code": code}


def _anc4(pages):
    """Table 9.2 (one column, national, inside body text): '4+ 69.1'."""
    hits = [l for l in pages if sum("...." in x for x in l) < 3
            and any(x.startswith("Table 9.2 Number of antenatal care") for x in l)]
    if len(hits) != 1:
        raise ValueError("Table 9.2: page not found once")
    lines = hits[0]
    v = [m.group(1) for m in (re.match(r"^4\+ ([\d.]+)$", s) for s in lines) if m]
    n = [m.group(1) for m in (re.search(r"Number of live births ([\d,]+)$", s) for s in lines) if m]
    if len(v) != 1 or len(n) != 1:
        raise ValueError("Table 9.2: unexpected layout")
    return [_rec("anc_4plus_visits", _W5, float(v[0]), "9.2", "T9.2:4plus",
                 base=float(n[0].replace(",", "")))]


def _mmr(pages):
    """Table 8.3: 'Maternal Mortality Ratio (MMR)2 271'."""
    for lines in pages:
        for l in lines:
            m = re.match(r"^Maternal Mortality Ratio \(MMR\)\d?\s+(\d+)$", l)
            if m and any("Table 8.3 Direct estimates of maternal" in x for x in lines):
                return [_rec("maternal_mortality_ratio", MMR_POP, float(m.group(1)), "8.3",
                             "T8.3:MMR", unit="per_100000_live_births")]
    raise ValueError("Table 8.3: MMR line not found")


_NO_TOTAL = {"7.1", "7.3", "10.2"}


def parse_records(local_path: str) -> list[dict]:
    pages = read_pages(local_path)
    recs: list[dict] = []
    for spec in SPECS:
        rows = parse_table(pages, spec, HEADINGS, WRAPPED)
        if spec.table == "7.1":                 # "0-4 1996-2000" -> "0-4"
            for r in rows:
                r["breakdown_value"] = r["breakdown_value"].split()[0]
        if spec.table == "7.3":                 # birth size: 5-year rates, another population
            rows = [r for r in rows if r["breakdown"] != "size_at_birth"]
        if spec.table == "10.2":                # EBF is an under-6-month figure; no <6 row printed
            rows = [r for r in rows if r["breakdown_value"] in ("<2", "2-3", "4-5")
                    and r["breakdown"] == "age"]
            seen, keep = set(), []
            for r in rows:                      # "4-5" is printed twice (age list and summary)
                if r["breakdown_value"] not in seen:
                    seen.add(r["breakdown_value"])
                    r["age_group"] = r["breakdown_value"]
                    keep.append(r)
            rows = keep
        if spec.table not in _NO_TOTAL and not any(r["breakdown"] == "total" for r in rows):
            raise ValueError(f"Table {spec.table}: no Total row")
        recs.extend(rows)
    return recs + _anc4(pages) + _mmr(pages)


def parse(local_path: str):
    return to_frame(parse_records(local_path), SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"namibia_dhs_2000": parse}
# Retained source + printed national totals, replayed by tests/test_offline.py.
SOURCE_FILE = ("Namibia", "namibia_dhs_2000_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_any", _CMW): 43.7,
    ("contraceptive_prevalence_modern", _CMW): 42.6,
    ("contraceptive_prevalence_any", _SA): 52.2,
    ("neonatal_mortality_rate", _NMR10): 22.3,
    ("anc_4plus_visits", _W5): 69.1,
    ("facility_delivery", _LB5): 74.7,
    ("low_birth_weight", _LB5): 8.0,
    ("vaccination_dtp3", _CH): 79.3,
    ("vaccination_mcv1", _CH): 80.4,
    ("fully_vaccinated_basic", _CH): 64.8,
    ("diarrhoea_ors", _DIAR): 61.1,
    ("ari_care_sought", _ARI): 53.1,
    ("stunting", _ANTH): 23.6,
    ("wasting", _ANTH): 9.1,
    ("underweight", _ANTH): 24.0,
    ("maternal_mortality_ratio", MMR_POP): 271.0,
}
