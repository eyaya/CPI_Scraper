"""Ghana DHS 2022 final report (GSS, with ICF) -> tidy health rows.

Source: "Ghana Demographic and Health Survey 2022" main report, GSS's own file
(statsghana.gov.gh/gssmain/fileUpload/pressrelease/Ghana DHS 2022 FINAL.pdf,
via its Wayback `id_` capture; see sources/ghana.yaml). Fieldwork 17 October
2022 - 14 January 2023, so period = 2022, reference_period = "2022/23".

NOT IN THIS ROUND: maternal mortality ratio (no adult/maternal mortality
chapter) and HIV prevalence (no HIV testing). Those topics come from other
rounds: MMR from the 2017 Ghana Maternal Health Survey (ghana_gmhs_2017), HIV from the 2014 GDHS (ghana_dhs_2014).

Column positions below were read off each table's printed header and checked
against a row (comment shows the header order). Indices are 0-based among the
row's numeric columns.
"""
from __future__ import annotations

from .dhs_report import Col, TableSpec, parse_report, to_frame

SURVEY = "Ghana DHS 2022"
REFERENCE_PERIOD = "2022/23"
PERIOD = "2022"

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
    # Any, Any modern, F.ster, M.ster, IUD, Inj, Impl, Pill, M.condom, EC, SDM, LAM,
    # Other modern, Any trad, Rhythm, Withdrawal, Other trad, Not using, Total, N
    TableSpec("7.4", "Current use of contraception according to background", 20,
              [Col(0, "contraceptive_prevalence_any", 19),
               Col(1, "contraceptive_prevalence_modern", 19)],
              population="Currently married women age 15-49", sex="female", age_group="15-49"),
    # Unmet (spacing, limiting, total), Met (x3), Demand (x3), N, % satisfied, % satisfied modern
    TableSpec("7.15.1", "Need and demand for family planning among currently married", 12,
              [Col(11, "fp_demand_satisfied_modern", 9)],
              population="Currently married women age 15-49", sex="female", age_group="15-49"),
    # NN [CI], PNN [CI], 1q0 [CI], 4q1 [CI], 5q0 [CI]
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
              paren_flag="based on 250-499 children"),
    # Doctor, Nurse/midwife, TBA, CHW, Other, No ANC, Total, % skilled, N women
    TableSpec("9.1", "Antenatal care", 9,
              [Col(7, "anc_skilled_provider", 8)],
              sections=_WOMEN_RECENT, sex="female", age_group="15-49"),
    # Visits: None, 1, 2, 3, 4-7, 8+, DK, Total, 4+ ; months at 1st: No ANC, <4, 4-6, 7+, DK, Total;
    # N women, median months, N with ANC
    TableSpec("9.2", "Number of antenatal care visits", 18,
              [Col(8, "anc_4plus_visits", 15), Col(5, "anc_8plus_visits", 15)],
              sections=_WOMEN_RECENT, sex="female", age_group="15-49"),
    # Public, Private medical, NGO, Home, Other, Total, % in facility, N births
    TableSpec("9.7", "Place of delivery", 8,
              [Col(6, "facility_delivery", 7)], sections=_BIRTHS_2Y),
    # Doctor, Nurse/midwife, TBA, CHW, Relative, No one, Total, % skilled, N, % skin-to-skin, N
    TableSpec("9.9", "Assistance during delivery", 11,
              [Col(7, "skilled_birth_attendance", 8)], sections=_BIRTHS_2Y),
    # <4h, 4-23h, 1-2d, 3-6d, 7-41d, DK, No PNC, Total, % PNC in 2 days, N women
    TableSpec("9.11", "Timing of first postnatal check for the mother", 10,
              [Col(8, "postnatal_check_mother_2days", 9)],
              sections=_WOMEN_RECENT, sex="female", age_group="15-49"),
    # <1h, 1-3h, 4-23h, 1-2d, 3-6d, DK, No PNC, Total, % PNC in 2 days, N births
    TableSpec("9.14", "Timing of first postnatal check for the newborn", 10,
              [Col(8, "postnatal_check_newborn_2days", 9)],
              population="Most recent live births in the 2 years preceding the survey"),
    # Size: very small, smaller, average+, DK, Total; weight reported: written, mother, either;
    # N births; % < 2.5 kg; N births with reported weight
    TableSpec("10.1", "Child", 11,
              [Col(9, "low_birth_weight", 10)],
              population="Live births in the 2 years preceding the survey with a reported birth weight"),
    # BCG, HepB0, DPT1-3, OPV0-3, IPV, PCV1-3, Rota1-2, MR1, YF, fully basic, fully national,
    # none, N(12-23m) | MR2, MenA, fully national(24-35m), N(24-35m)
    TableSpec("10.4", "Vaccinations by background characteristics", 25,
              [Col(4, "vaccination_dtp3", 20), Col(15, "vaccination_mcv1", 20),
               Col(17, "fully_vaccinated_basic", 20), Col(18, "fully_vaccinated_national", 20)],
              population="Children age 12-23 months", age_group="12-23 months"),
    # % ARI symptoms, N children, % care sought, % same/next day, N with ARI
    TableSpec("10.6", "Children with symptoms of ARI", 5,
              [Col(2, "ari_care_sought", 4)],
              population="Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # ORS, Zinc, ORS+zinc, ORS+CF, ORS+zinc+CF, ORS or fluids, RHF, ORT, ORT+CF, Antibiotic,
    # Antimotility, IV, Home remedy, DK, No treatment, N with diarrhoea
    TableSpec("10.11", "Oral rehydration salts, zinc", 16,
              [Col(0, "diarrhoea_ors", 15), Col(1, "diarrhoea_zinc", 15),
               Col(2, "diarrhoea_ors_zinc", 15)],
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
    # Any, mild, moderate, severe, N
    TableSpec("11.12", "Prevalence of anaemia in children", 5,
              [Col(0, "anaemia_children", 4)],
              population="Children age 6-59 months tested for anaemia", age_group="6-59 months"),
    TableSpec("11.17", "Prevalence of anaemia in women", 5,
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
    # Covered, not covered ever registered, never registered, Total, N | NHIS, mutual, private, N
    TableSpec("14.1.1", "Health insurance coverage: Women", 9,
              [Col(0, "health_insurance_coverage", 4)],
              population="Women age 15-49", sex="female", age_group="15-49"),
    TableSpec("14.1.2", "Health insurance coverage: Men", 9,
              [Col(0, "health_insurance_coverage", 4)],
              population="Men age 15-49", sex="male", age_group="15-49"),
]


def parse(local_path: str):
    return to_frame(parse_report(local_path, SPECS), SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"ghana_dhs": parse}
# Retained source + printed national totals, replayed by tests/test_offline.py.
SOURCE_FILE = ("Ghana", "ghana_dhs_2022_final_report.pdf")
CHECKS = {
    ("stunting", "Children under age 5 (de facto, measured)"): 17.4,
    ("wasting", "Children under age 5 (de facto, measured)"): 6.0,
    ("exclusive_breastfeeding", "Youngest children age 0-5 months living with their mother"): 52.6,
    ("vaccination_dtp3", "Children age 12-23 months"): 89.0,
    ("contraceptive_prevalence_modern", "Currently married women age 15-49"): 27.8,
    ("fp_demand_satisfied_modern", "Currently married women age 15-49"): 46.5,
    ("skilled_birth_attendance", "Live births in the 2 years preceding the survey"): 87.6,
    ("anaemia_women", "Women age 15-49 tested for anaemia"): 41.1,
    ("health_insurance_coverage", "Men age 15-49"): 73.4,
}
