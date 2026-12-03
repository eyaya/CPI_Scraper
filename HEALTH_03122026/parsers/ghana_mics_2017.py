"""Ghana MICS 2017-18 final report (GSS) -> tidy health rows.

Official name: "Ghana Multiple Indicator Cluster Survey (MICS 2017/18),
Survey Findings Report" (MICS6). Conducted by the Ghana Statistical Service
(GSS) in collaboration with the Ministry of Health, Ghana Health Service,
Ministry of Education, Ghana Education Service, Ministry of Sanitation and
Water Resources and Ministry of Gender, Children and Social Protection, as
part of the Global MICS Programme; technical support from UNICEF, funding from
the Government, UNICEF, KOICA, UNDP, USAID and the World Bank (SRF-CF).
Source: GSS's own file (statsghana.gov.gh/gssmain/fileUpload/pressrelease/
MICS%206.pdf, via its Wayback `id_` capture; see sources/ghana_mics_2017.yaml).
Fieldwork 15 October 2017 - 15 January 2018 -> period 2017, reference_period
"2017/18", survey_type "mics".

Geography: the 10 (pre-2019) regions -> breakdown `region`.

Read with the shared MICS reader (mics_report): table ids carry the chapter
code ("TC.1.2"); wide tables printed rotated are turned upright by the reader;
labels centred around their numbers line are rejoined. Column positions were
read off each printed header and checked against the Total row (comments give
the header order; indices are 0-based among the numeric columns).

Report quirks kept as printed: Table TM.4.1 prints no Volta row (9 regions);
Table TM.3.3 prints no 45-49 row and puts its 40-44 row above the repeated
header on its second page (the reader keeps it); "JSSJHS/Middle" (TC.1.2) is
the report's spelling. TC.1.2 is split by columns: part 1 (12-23 months:
DTP3 = Pentavalent 3, MCV1 = Measles-Rubella 1, full basic) has no "Number"
column, so those rows carry no base_n; part 2 ("Cont'd": 24-35 months, basic
antigens and all antigens = national schedule, MICS TC.11b) has one. CS.2 and
CS.3 print the same national 5-year neonatal rate; it is kept once (CS.2).
Misprinted rows repaired typographically are listed in FIXES.

NOT IN THIS ROUND: low birth weight (TM.7.1 prints only the percentage of
infants WEIGHED at birth, no percentage below 2,500 g); anaemia, HIV
prevalence and maternal mortality (no biomarker, HIV-testing or sisterhood
module).
"""
from __future__ import annotations

from .mics_report import Col, TableSpec, parse_report, to_frame

SURVEY = "Ghana MICS 2017"
REFERENCE_PERIOD = "2017/18"
PERIOD = "2017"

HEADINGS = {
    "sex of newborn": "sex",
    "number of antenatal care visits": "anc_visits",
    "school attendance": "school_attendance",
}
WRAPPED: set = set()

_W2 = "Women age 15-49 with a live birth in the last 2 years"
_F = dict(sex="female", age_group="15-49")
_MARRIED = "Currently married women age 15-49"
_U5 = "Children under age 5"

SPECS = [
    # No method, F.ster, M.ster, IUD, Inj, Impl, Pill, M.condom, F.condom, Diaphragm, LAM,
    # Periodic abst., Withdrawal, Other, Any modern, Any traditional, Any method, N women
    TableSpec("TM.3.1", "Use of contraception (currently married/in union)", 18,
              [Col(16, "contraceptive_prevalence_any", 17),
               Col(14, "contraceptive_prevalence_modern", 17)],
              population=_MARRIED, **_F),
    # Unmet (spacing, limiting, total), Met (x3), Demand (x3), N women, % satisfied any,
    # % satisfied modern, N with need
    TableSpec("TM.3.3", "Need for contraception (currently married/in union)", 13,
              [Col(11, "fp_demand_satisfied_modern", 12)],
              population=_MARRIED, **_F),
    # Doctor, Nurse/midwife, CHO/nurse, TBA, CHW, Trad. practitioner, Other/missing, No ANC,
    # Total, % skilled (1+), N women
    TableSpec("TM.4.1", "Antenatal care coverage", 11,
              [Col(9, "anc_skilled_provider", 10)], population=_W2, **_F),
    # Visits: None, 1-3, 4+, 8+, DK/missing; months at first: No ANC, <4, 4-5, 6-7, 8+, Total;
    # N women, median months, N with ANC
    TableSpec("TM.4.2", "Number of antenatal care visits", 14,
              [Col(2, "anc_4plus_visits", 11), Col(3, "anc_8plus_visits", 11)],
              population=_W2, **_F),
    # Public, Private, Home, Other, Total, % in health facility, N women
    TableSpec("TM.6.1", "Place of delivery", 7,
              [Col(5, "facility_delivery", 6)], population=_W2, **_F),
    # Doctor, Nurse/midwife, Other qualified, TBA, CHW, Relative/friend, Other/missing,
    # No attendant, Total, % skilled, C-section (before onset, after onset, total), N women
    TableSpec("TM.6.2", "Assistance during delivery", 14,
              [Col(9, "skilled_birth_attendance", 13)], population=_W2, **_F),
    # Check in facility/home, PNC visit: same day, 1 day, 2 days, 3-6 days, after 1st week,
    # no PNC, DK/missing, Total, % post-natal health check (2 days), N last live births
    TableSpec("TM.8.2", "Post-natal health checks for newborns", 11,
              [Col(9, "postnatal_check_newborn_2days", 10)],
              population="Last live births in the last 2 years"),
    # Check in facility/home, PNC visit: same day, 1 day, 2 days, 3-6 days, after 1st week,
    # no PNC, Total, % post-natal health check (2 days), N women
    TableSpec("TM.8.7", "Post-natal health checks for mothers", 10,
              [Col(8, "postnatal_check_mother_2days", 9)], population=_W2, **_F),
    # NN, PNN, IMR, CMR, U5MR (five-year period)
    TableSpec("CS.2", "Early childhood mortality rates by socioeconomic", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 5-year period preceding the survey"),
    TableSpec("CS.3", "Early childhood mortality rates by demographic", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 5-year period preceding the survey"),
    # BCG, Polio at birth, OPV1-3, Penta1-3, PCV1-3, Rota1-2, Measles-Rubella (MCV1), MenAfriVac,
    # Vitamin A at 6 months, Full (basic) [A], None   (no N column in this part)
    TableSpec("TC.1.2", "Vaccinations by background characteristics", 18,
              [Col(7, "vaccination_dtp3"), Col(13, "vaccination_mcv1"),
               Col(16, "fully_vaccinated_basic")],
              population="Children age 12-23 months", age_group="12-23 months"),
    # 12-23m: cards, cards seen, N | 24-35m: Yellow fever, MR2, Vitamin A at 16m, Basic
    # antigens [A], All antigens [12] (TC.11b, national schedule), cards, cards seen, N
    TableSpec("TC.1.2", "Vaccinations by background characteristics, Cont", 11,
              [Col(6, "fully_vaccinated_basic", 10), Col(7, "fully_vaccinated_national", 10)],
              population="Children age 24-35 months", age_group="24-35 months"),
    # ORS packet, Any ORS, Homemade fluid, ORS or homemade, Zinc, ORS and zinc, N with diarrhoea
    TableSpec("TC.3.3", "Oral rehydration solutions", 7,
              [Col(1, "diarrhoea_ors", 6), Col(4, "diarrhoea_zinc", 6), Col(5, "diarrhoea_ors_zinc", 6)],
              population="Children under age 5 with diarrhoea in the last 2 weeks",
              age_group="0-59 months"),
    # Sought from: Public, Private, CHW, Other, A health facility or provider, No advice;
    # % given antibiotics, N with ARI | antibiotic source: Public, Private, CHW, Other,
    # A health facility, N given antibiotics
    TableSpec("TC.5.1", "Care-seeking for and antibiotic treatment", 14,
              [Col(4, "ari_care_sought", 7)],
              population="Children under age 5 with symptoms of ARI in the last 2 weeks",
              age_group="0-59 months"),
    # % any net, % ITN, avg any, avg ITN, % net per 2 persons any, ITN, N households
    TableSpec("TC.6.1", "Household possession of mosquito nets", 7,
              [Col(1, "itn_household_ownership", 6)], population="Households"),
    # % spent last night in hh, N children | % any net, % ITN, N | in hh with ITN: % ITN, N
    TableSpec("TC.6.7", "Use of mosquito nets by children", 7,
              [Col(3, "itn_use_children", 4)],
              population="Children under age 5 who stayed in the household the night before the survey",
              age_group="0-59 months"),
    # 0-5m: % exclusive, % predominant, N | 12-15m: % bf, N | 20-23m: % bf, N
    TableSpec("TC.7.3", "Breastfeeding status", 7,
              [Col(0, "exclusive_breastfeeding", 2)],
              population="Living children age 0-5 months", age_group="0-5 months"),
    # WAZ: <-2, <-3, mean, N | HAZ: <-2, <-3, mean, N | WHZ: <-2, <-3, >+2, >+3, mean, N
    TableSpec("TC.8.1", "Nutritional status of children", 14,
              [Col(0, "underweight", 3), Col(4, "stunting", 7), Col(8, "wasting", 13),
               Col(10, "overweight", 13)],
              population=_U5, age_group="0-59 months"),
    # % any health insurance, N | among insured: NHIS, employer, private, other, N insured
    TableSpec("EQ.2.1W", "Health insurance coverage (women)", 7,
              [Col(0, "health_insurance_coverage", 1)], population="Women age 15-49", **_F),
    TableSpec("EQ.2.1M", "Health insurance coverage (men)", 7,
              [Col(0, "health_insurance_coverage", 1)], population="Men age 15-49",
              sex="male", age_group="15-49"),
    TableSpec("EQ.2.2", "Health insurance coverage (children age 5-17", 7,
              [Col(0, "health_insurance_coverage", 1)], population="Children age 5-17",
              age_group="5-17"),
    TableSpec("EQ.2.3", "Health insurance coverage (children under age 5)", 7,
              [Col(0, "health_insurance_coverage", 1)], population=_U5, age_group="0-59 months"),
]

# Misprinted rows as extracted -> as meant. Only typography is repaired (a doubled
# bracket, a blank cell that would shift the columns); no figure is changed.
FIXES = {
    "TC.5.1": {
        # "((53.3)": doubled opening bracket
        "12-23 (45.5) (23.3) (2.9) (0.0) ((53.3) (31.1) (38.1) 50 * * * * * 19":
            "12-23 (45.5) (23.3) (2.9) (0.0) (53.3) (31.1) (38.1) 50 * * * * * 19",
        # Volta: the antibiotic-source block prints four '*' for its five (suppressed) cells
        "Volta (18.0) (18.5) (4.1) (4.6) (18.6) (58.9) (26.2) 36 * * * * 9":
            "Volta (18.0) (18.5) (4.1) (4.6) (18.6) (58.9) (26.2) 36 * * * * * 9",
    },
    "EQ.2.2": {
        # a printed category with no figures in any column
        "No informationA": None,
    },
}


def parse(local_path: str):
    recs = parse_report(local_path, SPECS, HEADINGS, WRAPPED, fixes={k: v for k, v in FIXES.items() if v})
    # CS.2 and CS.3 both print the same national 5-year rate: keep it once (from CS.2)
    recs = [r for r in recs if not (r["table_ref"] == "Table CS.3" and r["breakdown"] == "total")]
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD, survey_type="mics")


PARSERS = {"ghana_mics_2017": parse}
SOURCE_FILE = ("Ghana", "ghana_mics_2017_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_any", _MARRIED): 27.2,
    ("contraceptive_prevalence_modern", _MARRIED): 24.3,
    ("fp_demand_satisfied_modern", _MARRIED): 39.9,
    ("anc_skilled_provider", _W2): 97.1,
    ("anc_4plus_visits", _W2): 85.0,
    ("anc_8plus_visits", _W2): 26.4,
    ("facility_delivery", _W2): 77.9,
    ("skilled_birth_attendance", _W2): 78.9,
    ("postnatal_check_newborn_2days", "Last live births in the last 2 years"): 90.6,
    ("postnatal_check_mother_2days", _W2): 84.6,
    ("neonatal_mortality_rate", "Births in the 5-year period preceding the survey"): 27.0,
    ("vaccination_dtp3", "Children age 12-23 months"): 90.5,
    ("vaccination_mcv1", "Children age 12-23 months"): 86.5,
    ("fully_vaccinated_basic", "Children age 12-23 months"): 78.1,
    ("fully_vaccinated_basic", "Children age 24-35 months"): 75.3,
    ("fully_vaccinated_national", "Children age 24-35 months"): 73.6,
    ("diarrhoea_ors", "Children under age 5 with diarrhoea in the last 2 weeks"): 47.8,
    ("diarrhoea_zinc", "Children under age 5 with diarrhoea in the last 2 weeks"): 37.1,
    ("diarrhoea_ors_zinc", "Children under age 5 with diarrhoea in the last 2 weeks"): 27.2,
    ("ari_care_sought", "Children under age 5 with symptoms of ARI in the last 2 weeks"): 55.5,
    ("itn_household_ownership", "Households"): 56.7,
    ("itn_use_children", "Children under age 5 who stayed in the household the night before the survey"): 48.6,
    ("exclusive_breastfeeding", "Living children age 0-5 months"): 42.9,
    ("stunting", _U5): 17.5,
    ("wasting", _U5): 6.8,
    ("overweight", _U5): 1.4,
    ("underweight", _U5): 12.6,
    ("health_insurance_coverage", "Women age 15-49"): 55.6,
    ("health_insurance_coverage", "Men age 15-49"): 40.2,
    ("health_insurance_coverage", "Children age 5-17"): 56.5,
    ("health_insurance_coverage", _U5): 58.4,
}
