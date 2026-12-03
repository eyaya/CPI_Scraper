"""Tanzania DHS-MIS 2022 final report (NBS and OCGS Zanzibar, with ICF) -> tidy health rows.

Official name: "Tanzania Demographic and Health Survey and Malaria Indicator
Survey 2022" (2022 TDHS-MIS). Source: NBS's own file on nbs.go.tz
(uploads/statistics/documents/en-1705490100-Tanzania_DHS-MIS_2022_Final_Report.pdf;
see sources/tanzania.yaml). Fieldwork 24 February - 21 July 2022, so period =
2022, reference_period = "2022".

Geography: the report prints three geographic groupings, kept as separate
breakdowns: "Mainland/Zanzibar" -> `mainland_zanzibar` (Mainland, its Urban /
Rural, Zanzibar, Unguja, Pemba; the Urban / Rural rows nested under Mainland
are relabelled "Mainland urban" / "Mainland rural" so they cannot be confused
with the national residence rows), "Zone" -> `zone` (8 Mainland zones plus
Zanzibar), and "Region" -> `region` (31 regions: 26 Mainland + 5 Zanzibar).

NOT IN THIS ROUND: HIV prevalence (no HIV testing; HIV comes from the THIS
surveys), low birth weight (the report says too few births were weighed to
present it), zinc and ORS+zinc for diarrhoea (not tabulated in Table 10.11).

Workarounds kept inside this module (the shared engine is unchanged):
* CIs are printed "24 (CI: 20, 29)"; pages are normalised to the engine's
  "24 [20, 29]" form before parsing.
* MMR (Table 14.4) is a one-line summary table, read with a regex.
* "Total 15-49" in the men's insurance table is the national total row.

Column positions were read off each printed header and checked against the
Total row. Indices are 0-based among the row's numeric columns.
"""
from __future__ import annotations

import re

from .dhs_report import Col, TableSpec, parse_table, read_pdf_lines, to_frame

SURVEY = "Tanzania DHS 2022"
REFERENCE_PERIOD = "2022"
PERIOD = "2022"

HEADINGS = {
    "mainland/zanzibar": "mainland_zanzibar",
    "mainland/ zanzibar": "mainland_zanzibar",
    "zone": "zone",
    "malaria rapid test result": "malaria_rdt_result",
}
WRAPPED = {"kaskazini", "southern", "south west", "primary", "religious/"}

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

SPECS = [
    # Any, Any modern, F.ster, M.ster, IUD, Inj, Impl, Pill, M.condom, F.condom, EC, SDM, LAM,
    # Any trad, Rhythm, Withdrawal, Other, Not using, Total, N
    TableSpec("7.4.2", "Current use of contraception according to background", 20,
              [Col(0, "contraceptive_prevalence_any", 19),
               Col(1, "contraceptive_prevalence_modern", 19)],
              sections={"CURRENTLY MARRIED WOMEN": "Currently married women age 15-49",
                        "SEXUALLY ACTIVE UNMARRIED WOMEN": "Sexually active unmarried women age 15-49"},
              sex="female", age_group="15-49"),
    # Unmet (spacing, limiting, total), Met (x3), Demand (x3), N, % satisfied, % satisfied modern
    TableSpec("7.14.1", "Need and demand for family planning among currently married", 12,
              [Col(11, "fp_demand_satisfied_modern", 9)],
              population="Currently married women age 15-49", sex="female", age_group="15-49"),
    # NN [CI], PNN [CI], 1q0 [CI], 4q1 [CI], 5q0 [CI]
    TableSpec("8.1", "Early childhood mortality rates", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 5-year period indicated",
              header_end=r"^the survey\b", ci=True,
              default_breakdown=("years_preceding_survey", "Years preceding the survey")),
    # NN, PNN, 1q0, 4q1, 5q0 (child's sex and residence only in this round)
    TableSpec("8.2", "Five-year childhood mortality rates", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 5-year period preceding the survey"),
    TableSpec("8.3.1", "Ten-year childhood mortality rates according to additional", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 10-year period preceding the survey",
              paren_flag="based on 250-499 unweighted children"),
    TableSpec("8.3.2", "Ten-year childhood mortality rates according to geographic", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 10-year period preceding the survey",
              header_end=r"^geographic region\b",
              paren_flag="based on 250-499 unweighted children"),
    # Doctor/AMO, Clinical officer, Nurse/midwife, Assistant nurse, MCH aide, No ANC, Total,
    # % skilled, N women
    TableSpec("9.1", "Antenatal care", 9,
              [Col(7, "anc_skilled_provider", 8)],
              sections=_WOMEN_RECENT, sex="female", age_group="15-49"),
    # Visits: None, 1, 2-3, 4-7, 8+, DK, Total, 4+ ; months at 1st: No ANC, <4, 4-6, 7+, DK, Total;
    # N women, median months, N with ANC
    TableSpec("9.2", "Number of antenatal care visits", 17,
              [Col(7, "anc_4plus_visits", 14), Col(4, "anc_8plus_visits", 14)],
              sections=_WOMEN_RECENT, sex="female", age_group="15-49"),
    # Public, Religious/voluntary, Private medical, Home, Other, Total, % in facility, N births
    TableSpec("9.7", "Place of delivery", 8,
              [Col(6, "facility_delivery", 7)], sections=_BIRTHS_2Y),
    # Doctor/AMO, CO, Nurse/midwife, Asst nurse, MCH aide, CHW, TBA, Relative, No one, Total,
    # % skilled, N births, % skin-to-skin, N live births
    TableSpec("9.9", "Assistance during delivery", 14,
              [Col(10, "skilled_birth_attendance", 11)], sections=_BIRTHS_2Y),
    # <4h, 4-23h, 1-2d, 3-6d, 7-41d, DK, No PNC, Total, % PNC in 2 days, N women
    TableSpec("9.17", "Timing of first postnatal check for the mother", 10,
              [Col(8, "postnatal_check_mother_2days", 9)],
              sections=_WOMEN_RECENT, sex="female", age_group="15-49"),
    # <1h, 1-3h, 4-23h, 1-2d, 3-6d, DK, No PNC, Total, % PNC in 2 days, N births
    TableSpec("9.20", "Timing of first postnatal check for the newborn", 10,
              [Col(8, "postnatal_check_newborn_2days", 9)],
              population="Most recent live births in the 2 years preceding the survey"),
    # BCG, DPT1-3, OPV0, OPV1-3, IPV, PCV1-3, Rota1-2, MR1, fully basic, fully national, none,
    # N(12-23m) | MR2, fully national(24-35m), N(24-35m)
    TableSpec("10.4", "Vaccinations by background characteristics", 22,
              [Col(3, "vaccination_dtp3", 18), Col(14, "vaccination_mcv1", 18),
               Col(15, "fully_vaccinated_basic", 18), Col(16, "fully_vaccinated_national", 18)],
              population="Children age 12-23 months", age_group="12-23 months"),
    # % ARI symptoms, N children, % care sought, % same/next day, N with ARI
    TableSpec("10.6", "Children with symptoms of ARI", 5,
              [Col(2, "ari_care_sought", 4)],
              population="Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # ORS, ORS+CF, ORS or fluids, RHF, ORT, ORT+CF, Antibiotic, Antimotility, IV, Home remedy,
    # DK, No treatment, N with diarrhoea  (no zinc columns in this round)
    TableSpec("10.11", "Oral rehydration salts, continued feeding", 13,
              [Col(0, "diarrhoea_ors", 12)],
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
    # Any, mild, moderate, severe, N  (capillary blood, standard biomarker subsample)
    TableSpec("11.13.1", "Prevalence of anaemia in children: Capillary", 5,
              [Col(0, "anaemia_children", 4)],
              population="Children age 6-59 months tested for anaemia", age_group="6-59 months"),
    TableSpec("11.14.1", "Prevalence of anaemia in women: Capillary", 5,
              [Col(0, "anaemia_women", 4)],
              population="Women age 15-49 tested for anaemia", sex="female", age_group="15-49"),
    # % any net, % ITN, avg nets, avg ITNs, N hh, % 1 net/2 persons any, ITN, N hh
    TableSpec("12.1", "Household possession of mosquito nets", 8,
              [Col(1, "itn_household_ownership", 4)], population="Households"),
    # % any net, % ITN, N children | in hh with ITN: % ITN, N
    TableSpec("12.6", "Use of mosquito nets by children", 5,
              [Col(1, "itn_use_children", 2)],
              population="Children under age 5 who stayed in the household the night before the survey",
              age_group="0-59 months"),
    # NSSF/SHIB, Employer-based, MHO/community-based, Other/DK, None, Any, N
    TableSpec("3.9.1", "Health insurance coverage: Women", 7,
              [Col(5, "health_insurance_coverage", 6)],
              population="Women age 15-49", sex="female", age_group="15-49"),
    TableSpec("3.9.2", "Health insurance coverage: Men", 7,
              [Col(5, "health_insurance_coverage", 6)],
              population="Men age 15-49", sex="male", age_group="15-49"),
]

_CI = re.compile(r"\(CI:\s*([\d.]+),\s*([\d.]+)\)")
_MMR = re.compile(r"^Maternal mortality ratio \(MMR\)\d?\s+(\d+)\s+\[(\d+),\s*(\d+)\]")


def _line(line: str) -> str:
    # "24 (CI: 20, 29)" -> "24 [20, 29]". Abbreviation legends printed under a
    # table ("CI = confidence interval", "NSSF = National Social Security
    # Fund") are footnotes: marked as notes so the table ends there.
    if re.match(r"^CI\s*:\s*confidence interval|^[A-Z][A-Za-z/]{1,10} = [A-Z]", line, re.I):
        return "Note: " + line
    return _CI.sub(r"[\1, \2]", line)


def _pages(path: str) -> list[list[str]]:
    return [[_line(l) for l in p] for p in read_pdf_lines(path)]


def _mmr(pages) -> list[dict]:
    """Table 14.4: one summary line 'Maternal mortality ratio (MMR)2 104 [59, 149]'."""
    title = re.compile(r"^Table 14\.4\s+Maternal mortality ratio")
    hits = []
    for p in pages:
        if any(title.match(l) for l in p) and sum("...." in l for l in p) < 3:
            hits += [m for l in p if (m := _MMR.match(l))]
    if len(hits) != 1:
        raise ValueError(f"Table 14.4 MMR line: expected 1 match, got {len(hits)}")
    v, lo, hi = (float(x) for x in hits[0].groups())
    return [{"topic": "maternal_mortality_ratio",
             "population": "Live births in the 7 years preceding the survey",
             "sex": "female", "age_group": "15-49", "breakdown": "total",
             "breakdown_label": "Total", "breakdown_value": "Total",
             "geography": "Total country", "value": v, "unit": "per_100000_live_births",
             "ci_low": lo, "ci_high": hi, "base_n": None, "flag": "",
             "table_ref": "Table 14.4", "series_code": "T14.4:mmr"}]


def _tidy(recs: list[dict]) -> list[dict]:
    """Relabel Mainland's nested Urban/Rural; 'Total 15-49' is the total row."""
    current, block = None, None
    for r in recs:
        if (r["table_ref"], r["population"]) != block:   # Mainland/Zanzibar state per table block
            block, current = (r["table_ref"], r["population"]), None
        v = r["breakdown_value"]
        if re.fullmatch(r"Total 15[–-]49", v):
            r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total",
                     geography="Total country")
            continue
        if r["breakdown"] != "mainland_zanzibar":
            continue
        r["breakdown_label"] = r["breakdown_label"].replace("/ ", "/")   # heading split over 2 lines
        if v in ("Mainland", "Zanzibar"):
            current = v
        elif v in ("Urban", "Rural"):
            if current is None:
                raise ValueError(f"{r['table_ref']}: {v} before Mainland/Zanzibar")
            r["breakdown_value"] = f"{current} {v.lower()}"
    return recs


def parse_pages(pages, specs=SPECS) -> list[dict]:
    out: list[dict] = []
    for spec in specs:
        out.extend(parse_table(pages, spec, HEADINGS, WRAPPED))
    return _tidy(out)


def parse(local_path: str):
    pages = _pages(local_path)
    recs = parse_pages(pages) + _mmr(pages)
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"tanzania_dhs_2022": parse}
# Retained source + printed national totals, replayed by tests/test_offline.py.
SOURCE_FILE = ("Tanzania", "tanzania_dhs_mis_2022_final_report.pdf")
CHECKS = {
    ("stunting", "Children under age 5 (de facto, measured)"): 30.0,
    ("wasting", "Children under age 5 (de facto, measured)"): 3.3,
    ("underweight", "Children under age 5 (de facto, measured)"): 12.1,
    ("exclusive_breastfeeding", "Youngest children age 0-5 months living with their mother"): 64.3,
    ("vaccination_dtp3", "Children age 12-23 months"): 90.0,
    ("contraceptive_prevalence_modern", "Currently married women age 15-49"): 31.1,
    ("fp_demand_satisfied_modern", "Currently married women age 15-49"): 53.1,
    ("skilled_birth_attendance", "Live births in the 2 years preceding the survey"): 85.0,
    ("facility_delivery", "Live births in the 2 years preceding the survey"): 81.2,
    ("anaemia_women", "Women age 15-49 tested for anaemia"): 41.5,
    ("anaemia_children", "Children age 6-59 months tested for anaemia"): 59.1,
    ("itn_household_ownership", "Households"): 67.4,
    ("health_insurance_coverage", "Men age 15-49"): 6.8,
    ("maternal_mortality_ratio", "Live births in the 7 years preceding the survey"): 104.0,
}
