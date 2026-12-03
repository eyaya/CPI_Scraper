"""Kenya Mini DHS 2025 (2025-26 Kenya Mini DHS) final report (KNBS, MOH, with ICF) -> tidy health rows.

Official name: "Kenya Mini Demographic and Health Survey 2025-26" (2025-26
KMDHS: DHS-8 questionnaires with fewer modules), implemented by the Kenya
National Bureau of Statistics (KNBS) with the Ministry of Health; ICF (The DHS
Program) technical assistance; report dated October 2026. Source: KNBS's own
file (knbs.or.ke/wp-content/uploads/2026/11/2025-26-Kenya-Mini-Demographic-and-
Health-Survey.pdf; see sources/kenya_mdhs_2025.yaml). Fieldwork November 2025 -
February 2026 -> by the house convention (first fieldwork year) SURVEY
"Kenya Mini DHS 2025", period 2025, reference_period "2025/26".

LAYOUT (as the 2022 KDHS): Table X.Y gives background characteristics and
Table X.YC, where printed, the 47 counties -> breakdown `region` (counties are
the first-level admin unit). The national Total is kept from X.Y only. Same
page clean-up as kenya_dhs_2022, plus confidence intervals printed
"19 (CI: 15-23)" (en dash) normalised to the engine's "(CI: 15, 23)".

COVERS: CPR any/modern (7.4.2/C), demand satisfied by modern methods
(7.14.1/C), neonatal mortality (8.1 by 5-year window with CI; 8.2 5-year by
background; 8.3 10-year), ANC skilled (9.1/C), ANC 4+ and 8+ (9.2/C),
facility delivery (9.7/C), SBA (9.9/C), PNC within 2 days for the mother
(9.11/C) and newborn (9.14/C), low birth weight (10.1/C), DTP3 / MR1 / fully
vaccinated basic and national schedule (10.4), ARI care sought (10.6.1), ORS
/ zinc / ORS+zinc (10.11), exclusive breastfeeding (11.3), ITN households
(12.1/C), children under ITN (12.6/C), health insurance (2.11/C), maternal
mortality ratio for the 7 years before the survey, with CI (15.4).

NOT IN THIS ROUND: stunting / wasting / overweight / underweight (the Mini
DHS has no anthropometry), anaemia and HIV prevalence (no biomarkers),
disability (no disability table).
"""
from __future__ import annotations

import re

from .dhs_report import Col, TableSpec, parse_table, read_pdf_lines, to_frame

SURVEY = "Kenya Mini DHS 2025"
REFERENCE_PERIOD = "2025/26"
PERIOD = "2025"

HEADINGS = {
    "county": "region",
    "malaria burden": "malaria_burden",
    "endemicity zone": "malaria_endemicity_zone",
}
WRAPPED = {
    "faith-based", "married/living", "divorced or", "highland epidemic",
    "smokes cigarettes/", "elgeyo-", "tharaka-", "taita/", "clean fuel and", "solid fuel and",
    "other fuel and", "solid fuels and", "other fuels and", "no food cooked in", "moderate to high", "low to moderate",
}

_COUNTY_HDR = r"^County\b(?!,)"
_COUNTY = ("region", "County")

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
_MARRIED = "Currently married women age 15-49"
_PNC_NB = "Most recent live births in the 2 years preceding the survey"
_LBW = "Live births in the 2 years preceding the survey with a reported birth weight"
_CH1223 = "Children age 12-23 months"
_ARI = "Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey"
_DIAR = "Children under age 5 with diarrhoea in the 2 weeks preceding the survey"
_EBF = "Youngest children age 0-5 months living with their mother"
_HH = "Households"
_ITN_CH = "Children under age 5 who stayed in the household the night before the survey"
_INS = "De jure household population"
_MMR_POP = "Live births in the 7 years preceding the survey"
_NMR5 = "Births in the 5-year period preceding the survey"


def _pair(table, title, title_c, ncols, cols, pop=None, sections=None, pop_c=None,
          ncols_c=None, cols_c=None, **kw):
    """The background-characteristics table and its county (C) twin."""
    main = TableSpec(table, title, ncols, cols, population=pop or "", sections=sections, **kw)
    county = TableSpec(table + "C", title_c, ncols_c or ncols, cols_c or cols,
                       population=pop_c or pop or (sections or {}).get("LIVE BIRTHS")
                       or (sections or {}).get("CURRENTLY MARRIED WOMEN"),
                       sections=sections, header_end=_COUNTY_HDR, default_breakdown=_COUNTY, **kw)
    return [main, county]


_F = dict(sex="female", age_group="15-49")
_NMR = [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")]

SPECS = [
    # Any, Any modern, F.ster, M.ster, IUD, Inj, Impl, Pill, M.condom, F.condom, EC, SDM, LAM,
    # Other modern, Any trad, Rhythm, Withdrawal, Other trad, Not using, Total, N women
    # (the county twin drops one modern-method column: 20)
    *_pair("7.4.2", "Current use of contraception according to background",
           "Current use of contraception: County level", 21,
           [Col(0, "contraceptive_prevalence_any", 20), Col(1, "contraceptive_prevalence_modern", 20)],
           sections=_CPR, pop_c=_MARRIED, ncols_c=20,
           cols_c=[Col(0, "contraceptive_prevalence_any", 19),
                   Col(1, "contraceptive_prevalence_modern", 19)], **_F),
    # Unmet (spacing, limiting, total), Met (x3), Demand (x3), N, % satisfied, % satisfied modern
    *_pair("7.14.1", "Need and demand for family planning among currently married",
           "Need and demand for family planning among currently married", 12,
           [Col(11, "fp_demand_satisfied_modern", 9)], pop=_MARRIED, **_F),
    # Years before survey + calendar years: NN, PNN, 1q0, 4q1, 5q0, each with CI
    TableSpec("8.1", "Early childhood mortality rates", 5, _NMR, ci=True,
              population="Births in the 5-year period indicated", header_end=r"^the survey\b",
              default_breakdown=("years_preceding_survey", "Years preceding the survey")),
    TableSpec("8.2", "Five-year early childhood mortality rates", 5, _NMR, population=_NMR5),
    TableSpec("8.3", "Ten-year early childhood mortality rates", 5, _NMR,
              population="Births in the 10-year period preceding the survey",
              paren_flag="based on 250-499 unweighted exposed persons"),
    # Doctor, Nurse/midwife/CO, CHW, TBA, No ANC, Total, % skilled, N women
    *_pair("9.1", "Antenatal care", "Antenatal care: County level", 8,
           [Col(6, "anc_skilled_provider", 7)], sections=_WOMEN_RECENT, **_F),
    # Visits: None, 1, 2-3, 4-7, 8+, DK, Total, 4+ ; months at 1st: No ANC, <4, 4-6, 7+, DK, Total;
    # N women, median months, N with ANC
    *_pair("9.2", "Number of antenatal care visits", "Number of antenatal care visits", 17,
           [Col(7, "anc_4plus_visits", 14), Col(4, "anc_8plus_visits", 14)],
           sections=_WOMEN_RECENT, **_F),
    # Public, Private non-NGO, Private NGO, FBO, Home, Other, Total, % in facility, N births
    *_pair("9.7", "Place of delivery", "Place of delivery: County level", 9,
           [Col(7, "facility_delivery", 8)], sections=_BIRTHS_2Y),
    # Doctor, Nurse/midwife/CO, TBA, Relative, No one, Total, % skilled, N, % skin-to-skin, N
    *_pair("9.9", "Assistance during delivery", "Assistance during delivery: County level", 10,
           [Col(6, "skilled_birth_attendance", 7)], sections=_BIRTHS_2Y),
    # <4h, 4-23h, 1-2d, 3-6d, 7-41d, DK, No PNC, Total, % PNC in 2 days, N women
    *_pair("9.11", "Timing of first postnatal check for the mother",
           "Timing of first postnatal check for the mother: County level", 10,
           [Col(8, "postnatal_check_mother_2days", 9)], sections=_WOMEN_RECENT, **_F),
    # <1h, 1-3h, 4-23h, 1-2d, 3-6d, DK, No PNC, Total, % PNC in 2 days, N births
    *_pair("9.14", "Timing of first postnatal check for the newborn",
           "Timing of first postnatal check for the newborn: County level", 10,
           [Col(8, "postnatal_check_newborn_2days", 9)], pop=_PNC_NB),
    # Size: very small, smaller, average+, DK, Total; weight: written, mother, either;
    # N births; % < 2.5 kg; N births with reported weight
    *_pair("10.1", "Child", "Child", 11, [Col(9, "low_birth_weight", 10)], pop=_LBW),
    # BCG, DPT1-3, OPV0-3, IPV, PCV1-3, Rota1-3, MR1, YF, fully basic, fully national, none,
    # N(12-23m) | MR2, fully national (24-35m), N(24-35m)   (no county twin)
    TableSpec("10.4", "Vaccinations by background characteristics", 24,
              [Col(3, "vaccination_dtp3", 20), Col(15, "vaccination_mcv1", 20),
               Col(17, "fully_vaccinated_basic", 20), Col(18, "fully_vaccinated_national", 20)],
              population=_CH1223, age_group="12-23 months"),
    # % ARI symptoms, N children, % care sought, % same/next day, N with ARI
    TableSpec("10.6.1", "Children with symptoms of acute respiratory", 5,
              [Col(2, "ari_care_sought", 4)], population=_ARI, age_group="0-59 months"),
    # ORS, Zinc, ORS+zinc, ORS+CF, ORS+zinc+CF, ORS or fluids, RHF, ORT, ORT+CF, Antibiotic,
    # Antimotility, IV, Home remedy, No treatment, N with diarrhoea
    TableSpec("10.11", "Oral rehydration salts, zinc", 15,
              [Col(0, "diarrhoea_ors", 14), Col(1, "diarrhoea_zinc", 14),
               Col(2, "diarrhoea_ors_zinc", 14)], population=_DIAR, age_group="0-59 months"),
    # 0-5m: % exclusive, % mixed milk, N | 12-23m: % currently bf, N | 0-23m: % bottle, N
    TableSpec("11.3", "Breastfeeding status according to age", 7,
              [Col(0, "exclusive_breastfeeding", 2)], population=_EBF, age_group="0-5 months"),
    # % any net, % ITN, avg nets, avg ITNs, N hh, % 1 net/2 persons any, ITN, N hh
    *_pair("12.1", "Household possession of mosquito nets",
           "Household possession of mosquito nets by county", 8,
           [Col(1, "itn_household_ownership", 4)], pop=_HH),
    # % any net, % ITN, N children | in hh with ITN: % ITN, N
    *_pair("12.6", "Use of mosquito nets by children", "Use of mosquito nets by children", 5,
           [Col(1, "itn_use_children", 2)], pop=_ITN_CH, age_group="0-59 months"),
    # SHA, Private, Community-based, County scheme, Employer-managed, None/DK, Any, N persons
    *_pair("2.11", "Health insurance coverage", "Health insurance coverage: County level", 8,
           [Col(6, "health_insurance_coverage", 7)], pop=_INS),
]

# stray margin text on KNBS landscape pages (chapter name split into words)
_MARGIN = {"•", "Child", "Health", "Child Health", "Family", "Planning", "Family Planning",
           "Nutrition", "Malaria", "(Continued…)", "(Continued...)", "Continued…"}


def _clean_pages(pages: list[list[str]]) -> list[list[str]]:
    out = []
    for lines in pages:
        keep = []
        for line in lines:
            s = line.strip()
            if s in _MARGIN or re.fullmatch(r"\d{1,3}", s):
                continue
            s = re.sub(r"^•\s*(?=Table\s)", "", s)
            s = re.sub(r"(?<!\S)–(?=\d)", "-", s)      # en-dash minus on z-scores
            if re.match(r"^[A-Za-z][\w/-]{0,12} = \S", s):  # "NGO = ..." legend ends a table
                s = "Note: " + s
            s = re.sub(r"^Notes:", "Note:", s)
            s = re.sub(r"\(CI: (\d+)[–-](\d+)\)", r"(CI: \1, \2)", s)
            keep.append(s)
        out.append(keep)
    return out


def parse_pages(pages: list[list[str]], specs=None) -> list[dict]:
    recs: list[dict] = []
    for spec in specs or SPECS:
        rows = parse_table(pages, spec, HEADINGS, WRAPPED)
        if spec.table.endswith("C"):            # national Total already read from X.Y
            rows = [r for r in rows if r["breakdown"] != "total"]
        if spec.table == "8.1":                 # "0-4 2021-2025" -> "0-4" (calendar years dropped)
            for r in rows:
                r["breakdown_value"] = r["breakdown_value"].split()[0]
        for r in rows:                          # "Elgeyo- Marakwet" (wrapped at the hyphen)
            r["breakdown_value"] = re.sub(r"(?<=\w)- (?=[A-Z])", "-", r["breakdown_value"])
            if r["breakdown"] == "region":
                r["geography"] = r["breakdown_value"]
        for r in rows:                          # a number glued onto a label = wrong ncols
            if re.search(r"\s\(?\d[\d,]*\.\d+\)?$", r["breakdown_value"]):
                raise ValueError(f"Table {spec.table}: numeric label {r['breakdown_value']!r}")
        recs.extend(rows)
    return recs


def _mmr(pages: list[list[str]]) -> list[dict]:
    """Table 15.4: 'Maternal mortality ratio (MMR)2 263 (CI: 121, 405)'."""
    for lines in pages:
        if not any(l.startswith("Table 15.4 Maternal mortality ratio") for l in lines):
            continue
        for l in lines:
            m = re.match(r"^Maternal mortality ratio \(MMR\)\d*\s+(\d+)\s+\(CI:\s*(\d+),\s*(\d+)\)", l)
            if m:
                v, lo, hi = map(float, m.groups())
                return [{"topic": "maternal_mortality_ratio", "population": _MMR_POP, "sex": "female",
                         "age_group": "15-49", "breakdown": "total", "breakdown_label": "Total",
                         "breakdown_value": "Total", "geography": "Total country", "value": v,
                         "unit": "per_100000_live_births", "ci_low": lo, "ci_high": hi,
                         "base_n": None, "flag": "", "table_ref": "Table 15.4",
                         "series_code": "T15.4:MMR"}]
    raise ValueError("Table 15.4: MMR line not found")


def parse(local_path: str):
    pages = _clean_pages(read_pdf_lines(local_path))
    return to_frame(parse_pages(pages) + _mmr(pages), SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"kenya_mdhs_2025": parse}
# Retained source + printed national totals, replayed by tests/test_offline.py.
SOURCE_FILE = ("Kenya", "kenya_dhs_2025_26_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_any", _MARRIED): 60.7,
    ("contraceptive_prevalence_modern", _MARRIED): 56.1,
    ("fp_demand_satisfied_modern", _MARRIED): 73.7,
    ("anc_skilled_provider", _WOMEN_RECENT["LIVE BIRTHS"]): 97.9,
    ("anc_4plus_visits", _WOMEN_RECENT["LIVE BIRTHS"]): 72.4,
    ("anc_8plus_visits", _WOMEN_RECENT["LIVE BIRTHS"]): 9.5,
    ("facility_delivery", _BIRTHS_2Y["LIVE BIRTHS"]): 91.1,
    ("skilled_birth_attendance", _BIRTHS_2Y["LIVE BIRTHS"]): 91.9,
    ("postnatal_check_mother_2days", _WOMEN_RECENT["LIVE BIRTHS"]): 84.6,
    ("postnatal_check_newborn_2days", _PNC_NB): 85.5,
    ("low_birth_weight", _LBW): 9.1,
    ("vaccination_dtp3", _CH1223): 89.9,
    ("vaccination_mcv1", _CH1223): 88.7,
    ("fully_vaccinated_basic", _CH1223): 79.5,
    ("fully_vaccinated_national", _CH1223): 45.6,
    ("ari_care_sought", _ARI): 74.5,
    ("diarrhoea_ors", _DIAR): 41.4,
    ("diarrhoea_zinc", _DIAR): 36.2,
    ("diarrhoea_ors_zinc", _DIAR): 26.2,
    ("exclusive_breastfeeding", _EBF): 71.5,
    ("itn_household_ownership", _HH): 40.6,
    ("itn_use_children", _ITN_CH): 41.7,
    ("health_insurance_coverage", _INS): 40.3,
    ("neonatal_mortality_rate", _NMR5): 19.0,
    ("maternal_mortality_ratio", _MMR_POP): 263.0,
}
