"""Zambia DHS 2024 final report (ZamStats, with MoH, UTH-VL and ICF) -> tidy health rows.

Source: "Zambia Demographic and Health Survey 2024" (2024 ZDHS) final report,
November 2025, the Zambia Statistics Agency's own file
(zamstats.gov.zm/wp-content/uploads/2025/12/ZDHS-2024.pdf; see
sources/zambia.yaml). Fieldwork in 2024 -> period 2024, reference_period 2024.

The round tested for HIV (Chapter 14) and has a maternal mortality chapter
(Chapter 19), so hiv_prevalence and maternal_mortality_ratio are included.
NOT IN THIS ROUND: low_birth_weight (Table 10.1 prints size at birth and the
share with a reported weight, but no "% < 2.5 kg" column).

Layout quirks handled in this module (the shared engine is unchanged):
* CIs are printed "17 (CI: 14, 21)"; rewritten to the engine's "17 [14, 21]".
* The men's health-insurance table and the HIV tables print "Total 15-49" and
  then a men-only "50-59" / "Total 15-59" block: the first becomes "Total",
  the 15-59 block is dropped (the populations are age 15-49). Tables 14.3 and
  14.6 repeat Table 14.4.1's national total, so their Total lines are dropped
  (one national figure per population, no duplicate keys).
* MMR (Table 19.4) is a key-figure list, not a background table: its one line
  "Maternal mortality ratio (MMR) 187 (CI: 119, 255)" is read with a regex.

Column positions are 0-based among each row's numeric columns; the comment
above each spec lists the printed header order.
"""
from __future__ import annotations

import re

from .dhs_report import HEADINGS as _BASE_HEADINGS
from .dhs_report import Col, TableSpec, _norm_heading, _table_pages, parse_table, read_pdf_lines, to_frame

SURVEY = "Zambia DHS 2024"
REFERENCE_PERIOD = "2024"
PERIOD = "2024"

HEADINGS = {
    "province": "region",
    "using iucd": "using_iud",
    "religion": "religion",
    "employment (last 12 months)": "employment",
    "type of union": "union_type",
    "anc for last birth in the last 2 years": "anc_last_birth",
}
WRAPPED = {"anc provided by other than the public", "not seen or no", "clean fuel and",
           "no food cooked in"}

_BIRTHS_2Y = {
    "LIVE BIRTHS": "Live births in the 2 years preceding the survey",
    "STILLBIRTHS": "Stillbirths in the 2 years preceding the survey",
    "LIVE BIRTHS AND STILLBIRTHS": "Live births and stillbirths in the 2 years preceding the survey",
}
_WOMEN_RECENT = {
    "LIVE BIRTHS": "Women age 15-49 with a live birth in the 2 years preceding the survey (most recent birth)",
    "STILLBIRTHS": "Women age 15-49 with a stillbirth in the 2 years preceding the survey (most recent birth)",
    "LIVE BIRTHS AND STILLBIRTHS": "Women age 15-49 with a live birth and/or stillbirth in the 2 years preceding the survey (most recent birth)",
}
_CPR = {
    "CURRENTLY MARRIED WOMEN": "Currently married women age 15-49",
    "SEXUALLY ACTIVE UNMARRIED WOMEN": "Sexually active unmarried women age 15-49",
}
HIV_W = "Women age 15-49 tested for HIV"
HIV_M = "Men age 15-49 tested for HIV"
HIV_T = "Women and men age 15-49 tested for HIV"


def _hiv(table, title, header_end, **extra):
    # Women: % HIV positive, N | Men: % HIV positive, N | Total: % HIV positive, N
    kw = dict(age_group="15-49", header_end=header_end, **extra)
    return [
        TableSpec(table, title, 6, [Col(0, "hiv_prevalence", 1)], population=HIV_W, sex="female", **kw),
        TableSpec(table, title, 6, [Col(2, "hiv_prevalence", 3)], population=HIV_M, sex="male", **kw),
        TableSpec(table, title, 6, [Col(4, "hiv_prevalence", 5)], population=HIV_T, **kw),
    ]


SPECS = [
    # Any, Any modern, F.ster, IUCD, Inj, Impl, Pill, M.condom, EC, LAM, Other modern,
    # Any trad, Rhythm, Withdrawal, Other trad, Not using, Total, N women
    TableSpec("7.3.2", "Current use of contraception according to background", 18,
              [Col(0, "contraceptive_prevalence_any", 17),
               Col(1, "contraceptive_prevalence_modern", 17)],
              sections=_CPR, sex="female", age_group="15-49"),
    # Unmet (spacing, limiting, total), Met (x3), Demand (x3), N, % satisfied, % satisfied modern
    TableSpec("7.14.1", "Need and demand for family planning among currently married", 12,
              [Col(11, "fp_demand_satisfied_modern", 9)],
              population="Currently married women age 15-49", sex="female", age_group="15-49"),
    # (label carries the approximate calendar years) NN (CI), PNN (CI), 1q0 (CI), 4q1 (CI), 5q0 (CI)
    TableSpec("8.1", "Early childhood mortality rates", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 5-year period indicated",
              header_end=r"^the survey\b", ci=True,
              default_breakdown=("years_preceding_survey", "Years preceding the survey")),
    # NN, PNN, 1q0, 4q1, 5q0
    TableSpec("8.2", "Five-year early childhood mortality rates", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 5-year period preceding the survey"),
    TableSpec("8.3", "Ten-year early childhood mortality rates", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 10-year period preceding the survey",
              header_end=r"^characteristic\b", paren_flag="based on 250-499 unweighted cases"),
    # Doctor, Nurse/midwife, Clinical officer, CHA, CHW, TBA, Other, No ANC, Total, % skilled, N
    TableSpec("9.1", "Antenatal care", 11,
              [Col(9, "anc_skilled_provider", 10)],
              sections=_WOMEN_RECENT, sex="female", age_group="15-49"),
    # Visits: None, 1, 2, 3, 4-7, 8+, DK, Total, 4+ ; months at 1st: No ANC, <4, 4-6, 7+, DK, Total;
    # N women, median months, N with ANC
    TableSpec("9.2", "Number of antenatal care visits", 18,
              [Col(8, "anc_4plus_visits", 15), Col(5, "anc_8plus_visits", 15)],
              sections=_WOMEN_RECENT, sex="female", age_group="15-49"),
    # Public, Private medical (non-NGO), Home, Other, Total, % in facility, N births
    TableSpec("9.8", "Place of delivery", 7,
              [Col(5, "facility_delivery", 6)], sections=_BIRTHS_2Y),
    # Doctor, Nurse/midwife, Clinical officer, CHA, CHW, TBA, Relative/other, No one, Total,
    # % skilled, N births, % skin-to-skin, N
    TableSpec("9.10", "Assistance during delivery", 13,
              [Col(9, "skilled_birth_attendance", 10)], sections=_BIRTHS_2Y),
    # <4h, 4-23h, 1-2d, 3-6d, 7-41d, DK/missing, No PNC, Total, % PNC in 2 days, N women
    TableSpec("9.12", "Timing of first postnatal check for the mother", 10,
              [Col(8, "postnatal_check_mother_2days", 9)],
              sections=_WOMEN_RECENT, sex="female", age_group="15-49"),
    # <1h, 1-3h, 4-23h, 1-2d, 3-6d, DK, No PNC, Total, % PNC in 2 days, N births
    TableSpec("9.15", "Timing of first postnatal check for the newborn", 10,
              [Col(8, "postnatal_check_newborn_2days", 9)],
              population="Most recent live births in the 2 years preceding the survey"),
    # BCG, DPT1-3, OPV0-4, IPV, PCV1-3, Rota1-2, MR1, fully basic, fully national, none,
    # N(12-23m) | MR2, fully national (24-35m), N(24-35m)
    TableSpec("10.4", "Vaccinations by background characteristics", 23,
              [Col(3, "vaccination_dtp3", 19), Col(15, "vaccination_mcv1", 19),
               Col(16, "fully_vaccinated_basic", 19), Col(17, "fully_vaccinated_national", 19)],
              population="Children age 12-23 months", age_group="12-23 months"),
    # % ARI symptoms, N children, % care sought, % same/next day, N with ARI
    TableSpec("10.7", "Children with symptoms of ARI", 5,
              [Col(2, "ari_care_sought", 4)],
              population="Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # ORS, Zinc, ORS+zinc, ORS+CF, ORS+zinc+CF, ORS or fluids, RHF, ORT, ORT+CF, Antibiotic,
    # Antimotility, IV, Home remedy, No treatment, N with diarrhoea
    TableSpec("10.12", "Oral rehydration salts, zinc", 15,
              [Col(0, "diarrhoea_ors", 14), Col(1, "diarrhoea_zinc", 14),
               Col(2, "diarrhoea_ors_zinc", 14)],
              population="Children under age 5 with diarrhoea in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # HAZ: <-3, <-2, mean, N | WHZ: <-3, <-2, >+2, mean, N | WAZ: <-3, <-2, mean, N
    TableSpec("11.1", "Nutritional status of children", 13,
              [Col(1, "stunting", 3), Col(5, "wasting", 8), Col(6, "overweight", 8),
               Col(10, "underweight", 12)],
              population="Children under age 5 (de facto, measured)", age_group="0-59 months"),
    # 0-5m: % exclusive, % mixed milk, N | 12-23m: % currently bf, N | 0-23m: % bottle, N
    TableSpec("11.4", "Breastfeeding status according to age", 7,
              [Col(0, "exclusive_breastfeeding", 2)],
              population="Youngest children age 0-5 months living with their mother",
              age_group="0-5 months"),
    # Any, mild, moderate, severe, mean Hb, N
    TableSpec("11.12", "Prevalence of anaemia in children", 6,
              [Col(0, "anaemia_children", 5)],
              population="Children age 6-59 months tested for anaemia", age_group="6-59 months"),
    TableSpec("11.18", "Prevalence of anaemia in women", 6,
              [Col(0, "anaemia_women", 5)],
              population="Women age 15-49 tested for anaemia", sex="female", age_group="15-49"),
    # % any net, % ITN, avg nets, avg ITNs, N hh, % 1 net/2 persons any, ITN, N hh
    TableSpec("12.1", "Household possession of mosquito nets", 8,
              [Col(1, "itn_household_ownership", 4)], population="Households"),
    # % any net, % ITN, N children | in hh with ITN: % ITN, N
    TableSpec("12.6", "Use of mosquito nets by children", 5,
              [Col(1, "itn_use_children", 2)],
              population="Children under age 5 who stayed in the household the night before the survey",
              age_group="0-59 months"),
    # Mutual/community, employer, NHIS, private commercial, None, Any, N
    TableSpec("3.9.1", "Health insurance coverage: Women", 7,
              [Col(5, "health_insurance_coverage", 6)],
              population="Women age 15-49", sex="female", age_group="15-49"),
    # Mutual/community, employer, NHIS, private commercial, Other, None, Any, N
    TableSpec("3.9.2", "Health insurance coverage: Men", 8,
              [Col(6, "health_insurance_coverage", 7)],
              population="Men age 15-49", sex="male", age_group="15-49"),
    *_hiv("14.3", "HIV prevalence by age", r"^age positive\b", default_breakdown=("age", "Age")),
    *_hiv("14.4.1", "HIV prevalence among adults by socioeconomic", r"^characteristic\b"),
    *_hiv("14.6", "HIV prevalence by demographic", r"^characteristic\b"),
]

# Tables printing "Total 15-49" then a men-only "50-59" / "Total 15-59" block.
_TOTAL_1549 = [("3.9.2", "Health insurance coverage: Men"),
               ("14.3", "HIV prevalence by age"),
               ("14.4.1", "HIV prevalence among adults by socioeconomic"),
               ("14.6", "HIV prevalence by demographic")]
# Tables repeating another table's national total (14.4.1 carries it): their
# Total rows are read (the truncation guard needs them) but not emitted.
_DROP_TOTAL = {"14.3", "14.6"}
_CI = re.compile(r"\(CI:\s*([\d.]+),\s*([\d.]+)\)")
_NC = re.compile(r"(?<=\s)nc(?=\s|$)")   # "nc = no cases": not a figure, read like "na"


def _edit_table(pages, table, title):
    for pi, li in _table_pages(pages, TableSpec(table, title, 1, [])):
        out = pages[pi][:li + 1]
        for s in pages[pi][li + 1:]:
            if re.match(r"^(50–59|Total 15–59|Confidence interval)\b", s):
                continue
            if s.startswith("Total 15–49 "):
                s = "Total " + s[len("Total 15–49 "):]
            out.append(s)
        pages[pi] = out


def _mmr(pages):
    """Table 19.4 key figures: 'Maternal mortality ratio (MMR)2 187 [119, 255]'."""
    pi, li = _table_pages(pages, TableSpec("19.4", "Maternal mortality ratio", 1, []))[0]
    for s in pages[pi][li:]:
        m = re.match(r"^Maternal mortality ratio \(MMR\)\d?\s+(\d+)\s+\[(\d+),\s*(\d+)\]$", s)
        if m:
            v, lo, hi = map(float, m.groups())
            return [{
                "topic": "maternal_mortality_ratio",
                "population": "Live births in the 7 years preceding the survey",
                "sex": "female", "age_group": "15-49", "breakdown": "total",
                "breakdown_label": "Total", "breakdown_value": "Total",
                "geography": "Total country", "value": v, "unit": "per_100000_live_births",
                "ci_low": lo, "ci_high": hi, "base_n": None, "flag": "",
                "table_ref": "Table 19.4", "series_code": "T19.4:mmr",
            }]
    raise ValueError("Table 19.4: MMR line not found")


def _line(s: str) -> str:
    s = _NC.sub("na", _CI.sub(r"[\1, \2]", s))
    # "Birth order 2": a heading whose footnote marker is printed after a space
    # would match the engine's page-footer pattern ("Child Health 198") and end
    # the table early; attach the marker as the engine expects ("Birth order2").
    m = re.match(r"^(\D*[A-Za-z)]) (\d)$", s)
    if m and _norm_heading(m.group(1)) in {**_BASE_HEADINGS, **HEADINGS}:
        s = m.group(1) + m.group(2)
    return s


def read_pages(local_path: str) -> list[list[str]]:
    # CI legend lines ("CI = confidence interval") sit between the rows and the footnotes
    pages = [[_line(s) for s in p if not re.match(r"^CI\s*[=:]\s*confidence interval$", s)]
             for p in read_pdf_lines(local_path)]
    for table, title in _TOTAL_1549:
        _edit_table(pages, table, title)
    return pages


_NO_TOTAL = {"8.3"}   # printed without a Total row


def parse_specs(pages, specs) -> list[dict]:
    """parse_table for each spec, plus a guard: every population a background
    table emits must reach its Total row (a table cut short raises)."""
    recs = []
    for spec in specs:
        got = parse_table(pages, spec, HEADINGS, WRAPPED)
        if spec.default_breakdown is None and spec.table not in _NO_TOTAL:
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
    recs = parse_specs(pages, SPECS) + _mmr(pages)
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"zambia_dhs_2024": parse}
# Retained source + printed national totals, replayed by tests/test_offline.py.
SOURCE_FILE = ("Zambia", "zambia_dhs_2024_final_report.pdf")
CHECKS = {
    ("stunting", "Children under age 5 (de facto, measured)"): 32.1,
    ("wasting", "Children under age 5 (de facto, measured)"): 2.5,
    ("underweight", "Children under age 5 (de facto, measured)"): 12.1,
    ("exclusive_breastfeeding", "Youngest children age 0-5 months living with their mother"): 64.4,
    ("vaccination_dtp3", "Children age 12-23 months"): 88.0,
    ("vaccination_mcv1", "Children age 12-23 months"): 88.2,
    ("contraceptive_prevalence_modern", "Currently married women age 15-49"): 52.5,
    ("fp_demand_satisfied_modern", "Currently married women age 15-49"): 73.9,
    ("skilled_birth_attendance", "Live births in the 2 years preceding the survey"): 93.9,
    ("facility_delivery", "Live births in the 2 years preceding the survey"): 93.0,
    ("anaemia_women", "Women age 15-49 tested for anaemia"): 41.1,
    ("itn_household_ownership", "Households"): 77.5,
    ("health_insurance_coverage", "Men age 15-49"): 10.4,
    ("hiv_prevalence", HIV_W): 11.1,
    ("hiv_prevalence", HIV_M): 5.9,
    ("hiv_prevalence", HIV_T): 8.7,
    ("maternal_mortality_ratio", "Live births in the 7 years preceding the survey"): 187.0,
}
