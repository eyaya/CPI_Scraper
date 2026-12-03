"""Zambia DHS 2018 final report (ZamStats, with MoH, UTH-VL and ICF) -> tidy health rows.

Source: "Zambia Demographic and Health Survey 2018" (2018 ZDHS) final report,
published 2019, the Zambia Statistics Agency's own file
(zamstats.gov.zm/wp-content/uploads/2023/12/2018-Zambia-Demographic-and-Health-Survey.pdf;
byte-identical to the DHS Program's FR361). Fieldwork July 2018 - January 2019
-> period 2018, reference_period "2018/19". See sources/zambia_dhs_2018.yaml.

DHS-7 layout, so windows differ from DHS-8: ANC, delivery and birth weight are
for births in the 5 years preceding the survey; postnatal checks for the most
recent birth in the 2 years. The round tested for HIV (Chapter 14) and has a
maternal mortality chapter (Chapter 15).

Departures from the DHS-8 layout handled here (the shared engine is unchanged):
* Table 9.2 (ANC visits) is printed by residence only, transposed (rows are
  visit counts, columns Urban / Rural / Total): the "4+" row is read directly.
  No 8+ visits column in this round.
* Table 11.3 (breastfeeding status) is by age only, for youngest children
  under 2: exclusive breastfeeding is kept for the 0-1, 2-3 and 4-5 month rows
  and the "0-5" row (emitted as the Total); the other age rows are not in the
  0-5 month population.
* Table 10.3 prints "All age-appropriate vaccinations" (footnote 4: BCG, DPT3,
  OPV 0-3, PCV3, Rota2, MR1 = the national schedule) -> fully_vaccinated_national.
* Men's insurance and HIV tables print "Total 15-49" then a men-only "50-59" /
  "Total 15-59" block: the first becomes "Total", the 15-59 block is dropped.
  14.3 and 14.5 repeat 14.4's national total; their Total rows are not emitted.
* MMR (Table 15.4) is a key-figure list: "252 CI: (158-347)" read with a regex.
"""
from __future__ import annotations

import re

from .dhs_report import HEADINGS as _BASE_HEADINGS
from .dhs_report import Col, TableSpec, _norm_heading, _table_pages, parse_table, read_pdf_lines, to_frame

SURVEY = "Zambia DHS 2018"
REFERENCE_PERIOD = "2018/19"
PERIOD = "2018"

HEADINGS = {
    "currently pregnant": "maternity_status",
    "time away in past 12 months": "time_away",
    "times slept away from home in past 12 months": "times_away",
    "employment (past 12 months)": "employment",
    "cigarette use": "smoking_status",
    "birth size": "size_at_birth",
    "province": "region",
    "religion": "religion",
    "employment (last 12 months)": "employment",
    "type of union": "union_type",
    "anc for last birth in the last 3 years": "anc_last_birth",
    "anc for last birth in the last 2 years": "anc_last_birth",
}
WRAPPED = {"anc provided by other than the", "away only for less than 1 month at", "away for more than 1 month at", "does not smoke", "don't know/"}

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
    # Any, Any modern, F.ster, Pill, IUD, Inj, Impl, M.condom, SDM, LAM, Other modern,
    # Any trad, Rhythm, Withdrawal, Other trad, Not using, Total, N women.
    # Currently married women first (no section line), then SEXUALLY ACTIVE UNMARRIED WOMEN.
    TableSpec("7.4", "Current use of contraception according to background", 18,
              [Col(0, "contraceptive_prevalence_any", 17),
               Col(1, "contraceptive_prevalence_modern", 17)],
              population="Currently married women age 15-49",
              sections={"SEXUALLY ACTIVE UNMARRIED WOMEN": "Sexually active unmarried women age 15-49"},
              sex="female", age_group="15-49"),
    # Unmet (spacing, limiting, total), Met (x3), Demand (x3), N, % satisfied, % satisfied modern
    TableSpec("7.13.1", "Need and demand for family planning among currently married", 12,
              [Col(11, "fp_demand_satisfied_modern", 9)],
              population="Currently married women age 15-49", sex="female", age_group="15-49"),
    # (label carries the approximate calendar years) NN, PNN, 1q0, 4q1, 5q0
    TableSpec("8.1", "Early childhood mortality rates", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 5-year period indicated", header_end=r"^the survey\b",
              default_breakdown=("years_preceding_survey", "Years preceding the survey")),
    # NN, PNN, 1q0, 4q1, 5q0
    TableSpec("8.2", "Five-year early childhood mortality rates", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 5-year period preceding the survey"),
    TableSpec("8.3", "Ten-year early childhood mortality rates", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 10-year period preceding the survey",
              paren_flag="based on 250-499 unweighted person-years of exposure"),
    # Doctor, Nurse/midwife, Clinical officer, CHA, TBA, CHW, Other, No ANC, Total, % skilled, N
    TableSpec("9.1", "Antenatal care", 11,
              [Col(9, "anc_skilled_provider", 10)],
              population=_WOMEN_LB5, sex="female", age_group="15-49"),
    # Public, Private, Home, Other, Total, % in facility, N births
    TableSpec("9.5", "Place of delivery", 7,
              [Col(5, "facility_delivery", 6)], population=_LB5),
    # Doctor, Nurse/midwife, Clinical officer, CHA, TBA, CHW, Relative/friend, Other, No one,
    # Total, % skilled, % skin-to-skin, N births
    TableSpec("9.6", "Assistance during delivery", 13,
              [Col(10, "skilled_birth_attendance", 12)], population=_LB5),
    # <4h, 4-23h, 1-2d, 3-6d, 7-41d, DK/missing, No PNC, Total, % PNC in 2 days, N women
    TableSpec("9.9", "Timing of first postnatal check for the mother", 10,
              [Col(8, "postnatal_check_mother_2days", 9)],
              population=_WOMEN_LB2, sex="female", age_group="15-49"),
    # <1h, 1-3h, 4-23h, 1-2d, 3-6d, DK, No PNC, Total, % PNC in 2 days, N births
    TableSpec("9.11", "Timing of first postnatal check for the newborn", 10,
              [Col(8, "postnatal_check_newborn_2days", 9)],
              population="Most recent live births in the 2 years preceding the survey"),
    # Size: very small, smaller, average+, DK, Total; % with reported weight, N births;
    # % < 2.5 kg, N births with reported weight
    TableSpec("10.1", "Child", 9,
              [Col(7, "low_birth_weight", 8)],
              population="Live births in the 5 years preceding the survey with a reported birth weight"),
    # BCG, DPT1-3, OPV0-3, PCV1-3, Rota1-2, MR1, all basic, all age-appropriate, none, N(12-23m)
    # | MR2, all age-appropriate (24-35m), N(24-35m)
    TableSpec("10.3", "Vaccinations by background characteristics", 21,
              [Col(3, "vaccination_dtp3", 17), Col(13, "vaccination_mcv1", 17),
               Col(14, "fully_vaccinated_basic", 17), Col(15, "fully_vaccinated_national", 17)],
              population="Children age 12-23 months", age_group="12-23 months"),
    # % ARI symptoms, N children, % care sought, % same/next day, N with ARI
    TableSpec("10.5", "Prevalence and treatment of symptoms of ARI", 5,
              [Col(2, "ari_care_sought", 4)],
              population="Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # ORS, RHF, ORS or RHF, Zinc, ORS+zinc, ORS or fluids, ORT, ORT+CF, Antibiotic, Antimotility,
    # IV, Home remedy, DK, No treatment, N with diarrhoea
    TableSpec("10.11", "Oral rehydration therapy, zinc", 15,
              [Col(0, "diarrhoea_ors", 14), Col(3, "diarrhoea_zinc", 14),
               Col(4, "diarrhoea_ors_zinc", 14)],
              population="Children under age 5 with diarrhoea in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # HAZ: <-3, <-2, mean, N | WHZ: <-3, <-2, >+2, mean, N | WAZ: <-3, <-2, >+2, mean, N
    TableSpec("11.1", "Nutritional status of children", 14,
              [Col(1, "stunting", 3), Col(5, "wasting", 8), Col(6, "overweight", 8),
               Col(10, "underweight", 13)],
              population="Children under age 5 (de facto, measured)", age_group="0-59 months"),
    # Not bf, Exclusively bf, +water, +non-milk liquids, +other milk, +complementary, Total,
    # % currently bf, N youngest, % bottle, N all  (age rows 0-1, 2-3, 4-5; "0-5" -> Total)
    TableSpec("11.3", "Breastfeeding status by age", 11,
              [Col(1, "exclusive_breastfeeding", 8)],
              population="Youngest children age 0-5 months living with their mother",
              age_group="0-5 months", header_end=r"^months\b",
              default_breakdown=("age", "Age in months")),
    # Any, mild, moderate, severe, N
    TableSpec("11.8", "Prevalence of anaemia in children", 5,
              [Col(0, "anaemia_children", 4)],
              population="Children age 6-59 months tested for anaemia", age_group="6-59 months"),
    TableSpec("11.11", "Prevalence of anaemia in women", 5,
              [Col(0, "anaemia_women", 4)],
              population="Women age 15-49 tested for anaemia", sex="female", age_group="15-49"),
    # % any net, % ITN, avg nets, avg ITNs, N hh, % 1 net/2 persons any, ITN, N hh
    TableSpec("12.1", "Household possession of mosquito nets", 8,
              [Col(1, "itn_household_ownership", 4)], population="Households"),
    # % any net, % ITN, N children | in hh with ITN: % ITN, N
    TableSpec("12.7", "Use of mosquito nets by children", 5,
              [Col(1, "itn_use_children", 2)],
              population="Children under age 5 who stayed in the household the night before the survey",
              age_group="0-59 months"),
    # Social security, employer-based, mutual/community, private commercial, Other, None, Any, N
    TableSpec("3.9.1", "Health insurance coverage: Women", 8,
              [Col(6, "health_insurance_coverage", 7)],
              population="Women age 15-49", sex="female", age_group="15-49"),
    TableSpec("3.9.2", "Health insurance coverage: Men", 8,
              [Col(6, "health_insurance_coverage", 7)],
              population="Men age 15-49", sex="male", age_group="15-49"),
    *_hiv("14.3", "HIV prevalence by age", r"^age positive\b", default_breakdown=("age", "Age")),
    *_hiv("14.4", "HIV prevalence by socioeconomic"),
    *_hiv("14.5", "HIV prevalence by demographic"),
]

# Tables printing "Total 15-49" then a men-only "50-59" / "Total 15-59" block.
_TOTAL_1549 = [("3.9.2", "Health insurance coverage: Men"),
               ("14.3", "HIV prevalence by age"),
               ("14.4", "HIV prevalence by socioeconomic"),
               ("14.5", "HIV prevalence by demographic")]
# Tables repeating 14.4's national total: Total rows read (guard) but not emitted.
_DROP_TOTAL = {"14.3", "14.5"}
_NO_TOTAL = {"8.3"}   # printed without a Total row
_EBF_AGES = {"0-1", "2-3", "4-5"}


def _edit_table(pages, table, title):
    for pi, li in _table_pages(pages, TableSpec(table, title, 1, [])):
        out = pages[pi][:li + 1]
        for s in pages[pi][li + 1:]:
            if re.match(r"^(50[-–]59|Total 15[-–]59|Confidence interval)\b", s):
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


def _rec(topic, population, value, table, code, breakdown="total", label="Total", bval="Total",
         sex="total", age_group="Total", unit="percent", lo=None, hi=None, base=None):
    return {"topic": topic, "population": population, "sex": sex, "age_group": age_group,
            "breakdown": breakdown, "breakdown_label": label, "breakdown_value": bval,
            "geography": "Total country", "value": value, "unit": unit, "ci_low": lo,
            "ci_high": hi, "base_n": base, "flag": "", "table_ref": f"Table {table}",
            "series_code": code}


def _anc4(pages):
    """Table 9.2 (transposed, by residence): the '4+' visits row and 'Number of women'."""
    pi, li = _table_pages(pages, TableSpec("9.2", "Number of antenatal care visits", 1, []))[0]
    lines = pages[pi][li:]
    hdr = next(s for s in lines if re.match(r"^and timing of first visit Urban Rural Total$", s))
    four = next(s for s in lines if s.startswith("4+ "))
    num = next(s for s in lines if s.startswith("Number of women "))
    v = [float(x) for x in four.split()[1:]]
    n = [float(x.replace(",", "")) for x in num.split()[3:]]
    if not (hdr and len(v) == 3 and len(n) == 3):
        raise ValueError(f"Table 9.2: unexpected layout {four!r} / {num!r}")
    out = []
    for (bval, slug, label), val, base in zip(
            [("Urban", "residence", "Residence"), ("Rural", "residence", "Residence"),
             ("Total", "total", "Total")], v, n):
        out.append(_rec("anc_4plus_visits", _WOMEN_LB5, val, "9.2", "T9.2:4plus", slug, label,
                        bval, sex="female", age_group="15-49", base=base))
    return out


def _mmr(pages):
    """Table 15.4 key figures: 'Maternal mortality ratio (MMR)2 252 CI: (158-347)'."""
    pi, li = _table_pages(pages, TableSpec("15.4", "Maternal mortality ratio", 1, []))[0]
    for s in pages[pi][li:]:
        m = re.match(r"^Maternal mortality ratio \(MMR\)\d?\s+(\d+)\s+CI:\s*\((\d+)[-–](\d+)\)$", s)
        if m:
            v, lo, hi = map(float, m.groups())
            return [_rec("maternal_mortality_ratio", MMR_POP, v, "15.4", "T15.4:mmr", sex="female",
                         age_group="15-49", unit="per_100000_live_births", lo=lo, hi=hi)]
    raise ValueError("Table 15.4: MMR line not found")


def _line(s: str) -> str:
    # "Notes:" ends a table like "Note:" (the engine stops on "Note:" only)
    s = re.sub(r"^Notes:", "Note:", s)
    # "Birth order 2": a heading whose footnote marker is printed after a space
    # would match the engine's page-footer pattern and end the table early;
    # attach the marker as the engine expects ("Birth order2").
    m = re.match(r"^(\D*[A-Za-z)]) (\d)$", s)
    if m and _norm_heading(m.group(1)) in {**_BASE_HEADINGS, **HEADINGS}:
        s = m.group(1) + m.group(2)
    return s


def read_pages(local_path: str) -> list[list[str]]:
    pages = [[_line(s) for s in p] for p in read_pdf_lines(local_path)]
    for table, title in _TOTAL_1549:
        _edit_table(pages, table, title)
    _edit_ebf(pages)
    return pages


def parse_specs(pages, specs) -> list[dict]:
    """parse_table for each spec, plus a guard: every population a background
    table emits must reach its Total row (a table cut short raises)."""
    recs = []
    for spec in specs:
        got = parse_table(pages, spec, HEADINGS, WRAPPED)
        if spec.table != "8.1" and spec.table not in _NO_TOTAL:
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


PARSERS = {"zambia_dhs_2018": parse}
# Retained source + printed national totals, replayed by tests/test_offline.py.
SOURCE_FILE = ("Zambia", "zambia_dhs_2018_final_report.pdf")
CHECKS = {
    ("stunting", "Children under age 5 (de facto, measured)"): 34.6,
    ("wasting", "Children under age 5 (de facto, measured)"): 4.2,
    ("underweight", "Children under age 5 (de facto, measured)"): 11.8,
    ("exclusive_breastfeeding", "Youngest children age 0-5 months living with their mother"): 69.9,
    ("vaccination_dtp3", "Children age 12-23 months"): 92.1,
    ("contraceptive_prevalence_modern", "Currently married women age 15-49"): 47.5,
    ("fp_demand_satisfied_modern", "Currently married women age 15-49"): 68.5,
    ("skilled_birth_attendance", _LB5): 80.4,
    ("facility_delivery", _LB5): 83.8,
    ("anc_4plus_visits", _WOMEN_LB5): 63.5,
    ("low_birth_weight", "Live births in the 5 years preceding the survey with a reported birth weight"): 8.5,
    ("anaemia_women", "Women age 15-49 tested for anaemia"): 31.1,
    ("itn_household_ownership", "Households"): 78.3,
    ("hiv_prevalence", HIV_W): 14.2,
    ("hiv_prevalence", HIV_M): 7.5,
    ("hiv_prevalence", HIV_T): 11.1,
    ("maternal_mortality_ratio", MMR_POP): 252.0,
}
