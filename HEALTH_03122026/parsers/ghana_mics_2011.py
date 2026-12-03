"""Ghana MICS 2011 final report (GSS) -> tidy health rows.

Official name: "Ghana Multiple Indicator Cluster Survey with an Enhanced
Malaria Module and Biomarker, 2011, Final Report" (MICS4). Carried out by the
Ghana Statistical Service (GSS); financial and technical support from UNICEF,
USAID, UNFPA, the Japanese Government, ICF Macro, the Ministry of Health /
National Malaria Control Programme and the Navrongo Health Research Centre
(which implemented the biomarker component). Source: GSS's own file
(statsghana.gov.gh/gssmain/fileUpload/pressrelease/MICS4_MAIN_REPORT.pdf, via
its Wayback `id_` capture; see sources/ghana_mics_2011.yaml). Fieldwork
mid-September - mid-December 2011 -> period 2011, reference_period "2011",
survey_type "mics".

Geography: the 10 regions -> breakdown `region`.

The PDF holds two printed A4 pages side by side on each A3 sheet: the reader
splits each sheet (SPREADS = True). MICS4 prints the Total row LAST.

Topic notes: ARI care sought is MICS4's "children with suspected pneumonia
taken to an appropriate provider" (CH.7), kept under its own population.
"All" (CH.2; "fully immunized" in the report text) is the MICS3/MICS4
full-immunisation measure (BCG, Polio 3, DPT 3, measles) -> fully_vaccinated_basic;
the report also calls it "all the recommended vaccinations", but prints yellow
fever as a separate column and no list of antigens. Zinc is the CH.6 "Pill or syrup: Zinc"
column. Post-natal health checks (RH.12 newborn, RH.14 mother) are MICS4's
health check after birth or a PNC visit within 2 days. Anaemia in children
6-59 months from the biomarker module (NU.15, any anaemia). Mortality rates
are for the 10-year period (CM.2 by background, CM.3 by demographic
characteristics; CM.3's Total repeats CM.2's and is kept once). Misprinted
cells / headings repaired typographically are listed in FIXES.

NOT IN THIS ROUND: demand satisfied by MODERN methods (RH.5 prints only demand
satisfied by any method); ANC 8+, ORS+zinc and anaemia in women (not
tabulated); low birth weight (NU.14 prints an ADJUSTED estimate for all last
births, not the share of weighed births below 2,500 g); health insurance
coverage (the NHI tables print "ever registered with NHIS", not current
coverage); HIV prevalence and maternal mortality (not measured).
"""
from __future__ import annotations

from .mics_report import Col, TableSpec, parse_report, to_frame

SURVEY = "Ghana MICS 2011"
REFERENCE_PERIOD = "2011"
PERIOD = "2011"
SPREADS = True

HEADINGS = {
    "mother's/caretaker's education": "education",
    "sex of child": "sex",
    "previous birth intervals": "birth_interval",
    "ecological zone": "ecological_zone",
    "ecological zones": "ecological_zone",
    "number of children": "number_of_children",
    "number of anc visits": "anc_visits",
    "type of health facility": "place_of_delivery",
}
WRAPPED = {"brong", "secondary", "not via", "public sector", "private sector"}

_W2 = "Women age 15-49 with a live birth in the last 2 years"
_F = dict(sex="female", age_group="15-49")
_MARRIED = "Currently married women age 15-49"
_U5 = "Children under age 5"
_MORT = "Births in the 10-year period preceding the survey"

SPECS = [
    # NMR, PNMR, IMR, CMR, U5MR (10-year period)
    TableSpec("CM.2", "Early childhood mortality rates by background", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")], population=_MORT),
    TableSpec("CM.3", "Early childhood mortality rates by demographic", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")], population=_MORT),
    # WAZ <-2, <-3, mean, N | HAZ <-2, <-3, mean, N | WHZ <-2, <-3, >+2, mean, N
    TableSpec("NU.1", "Nutritional status of children", 13,
              [Col(0, "underweight", 3), Col(4, "stunting", 7), Col(8, "wasting", 12),
               Col(10, "overweight", 12)],
              population=_U5, age_group="0-59 months"),
    # 0-5m: % exclusive, % predominant, N | 12-15m: % bf, N | 20-23m: % bf, N
    TableSpec("NU.3", "Breastfeeding", 7, [Col(0, "exclusive_breastfeeding", 2)],
              population="Living children age 0-5 months", age_group="0-5 months"),
    # Mild, Moderate, Severe, Any anaemia, N children ("Table NU. 15" in print)
    TableSpec("NU.15", "Prevalence of Anaemia in children", 5,
              [Col(3, "anaemia_children", 4)],
              population="Children age 6-59 months tested for anaemia", age_group="6-59 months"),
    # BCG, Polio 0-3, DPT/HepB/Hib 1-3, Measles, Yellow fever, None, All, % card seen, N
    TableSpec("CH.2", "Vaccinations by background characteristics", 14,
              [Col(7, "vaccination_dtp3", 13), Col(8, "vaccination_mcv1", 13),
               Col(11, "fully_vaccinated_basic", 13)],
              population="Children age 12-23 months", age_group="12-23 months"),
    # % had diarrhoea, N children | ORS, coconut water, rice water/kenkey, other RHF,
    # any RHF, ORS or RHF, N with diarrhoea
    TableSpec("CH.4", "Oral rehydration solutions", 9, [Col(2, "diarrhoea_ors", 8)],
              population="Children under age 5 with diarrhoea in the last 2 weeks",
              age_group="0-59 months"),
    # ORS or increased fluids, ORT, ORT + continued feeding | pill/syrup: antibiotic,
    # antimotility, zinc, other, unknown | injection: antibiotic, non-antibiotic, unknown |
    # IV, home remedy, other, not given any, N with diarrhoea
    TableSpec("CH.6", "Oral rehydration therapy with continued feeding", 16,
              [Col(5, "diarrhoea_zinc", 15)],
              population="Children under age 5 with diarrhoea in the last 2 weeks",
              age_group="0-59 months"),
    # % suspected pneumonia, N | taken to: govt hospital, govt health centre, other public,
    # private hospital/clinic, private pharmacy, other private medical, relative/friend,
    # other, any appropriate provider | % given antibiotics, N with suspected pneumonia
    TableSpec("CH.7", "Care seeking for suspected pneumonia", 13,
              [Col(10, "ari_care_sought", 12)],
              population="Children under age 5 with suspected pneumonia in the last 2 weeks",
              age_group="0-59 months"),
    # % any net, % ITN, % ITN seen hanging, % LLIN, avg any, avg ITN, avg LLIN, N hh |
    # per 2 persons: any, ITN, LLIN, N hh with a person who stayed last night
    TableSpec("MB.2", "Household possession of mosquito nets", 12,
              [Col(1, "itn_household_ownership", 7)], population="Households"),
    # % any net, % ITN, % LLIN, % ITN or IRS, N children | in hh with ITN: % ITN, N
    TableSpec("MB.4", "Use of mosquito nets by children", 7, [Col(1, "itn_use_children", 4)],
              population="Children under age 5 who stayed in the household the night before the survey",
              age_group="0-59 months"),
    # Not using, F.ster, M.ster, IUD, Inj, Implants, Pill, M.condom, F.condom, Diaphragm,
    # LAM, Periodic abstinence, Withdrawal, LNG-IUS, Other, Any modern, Any trad., Any, N
    TableSpec("RH.4", "Use of contraception", 19,
              [Col(17, "contraceptive_prevalence_any", 18),
               Col(15, "contraceptive_prevalence_modern", 18)],
              population=_MARRIED, **_F),
    # Doctor, Nurse/midwife, Auxiliary midwife, TBA, CHW, Other/missing, No ANC, Total,
    # % skilled, N women
    TableSpec("RH.6", "Antenatal care provider", 10, [Col(8, "anc_skilled_provider", 9)],
              population=_W2, **_F),
    # No ANC, 1, 2, 3, 4+, Missing/DK, Total, N women
    TableSpec("RH.7", "Number of antenatal care visits", 8, [Col(4, "anc_4plus_visits", 7)],
              population=_W2, **_F),
    # Doctor, Nurse/midwife, Auxiliary midwife, TBA, CHW, Relative/friend, Other/missing,
    # No attendant, Total, % skilled, % C-section, N women
    TableSpec("RH.9", "Assistance during delivery", 12, [Col(9, "skilled_birth_attendance", 11)],
              population=_W2, **_F),
    # Public, Private, Home, Other, Total, % in facility, N women
    TableSpec("RH.10", "Place of delivery", 7, [Col(5, "facility_delivery", 6)],
              population=_W2, **_F),
    # Check in facility/home, PNC: same day, 1 day, 2 days, 3-6 days, after 1st week,
    # no PNC, Missing/DK, Total, % post-natal health check, N last births
    TableSpec("RH.12", "Post-natal health checks for newborns", 11,
              [Col(9, "postnatal_check_newborn_2days", 10)],
              population="Last live births in the last 2 years"),
    TableSpec("RH.14", "Post-natal health checks for mothers", 11,
              [Col(9, "postnatal_check_mother_2days", 10)], population=_W2, **_F),
]

# Misprinted cells or headings as extracted -> as meant (typography only).
FIXES = {
    "RH.4": {   # "16.,6": stray comma (Eastern, any traditional method)
        "Eastern 57.2 2.2 0.0 1.0 9.4 3.5 8.4 1.7 0.0 0.0 0.6 15.5 0.4 0.0 0.0 26.2 16.,6 42.8 752":
            "Eastern 57.2 2.2 0.0 1.0 9.4 3.5 8.4 1.7 0.0 0.0 0.6 15.5 0.4 0.0 0.0 26.2 16.6 42.8 752",
    },
    "RH.6": {   # the region block is headed "Residence" (the residence block follows)
        ("Residence", 1): "Region",
    },
}


def parse(local_path: str):
    recs = parse_report(local_path, SPECS, HEADINGS, WRAPPED, fixes=FIXES, spreads=SPREADS)
    # CM.2 and CM.3 both print the national 10-year rate: keep it once (from CM.2)
    recs = [r for r in recs if not (r["table_ref"] == "Table CM.3" and r["breakdown"] == "total")]
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD, survey_type="mics")


PARSERS = {"ghana_mics_2011": parse}
SOURCE_FILE = ("Ghana", "ghana_mics_2011_final_report.pdf")
CHECKS = {
    ("neonatal_mortality_rate", _MORT): 32.0,
    ("stunting", _U5): 22.7,
    ("wasting", _U5): 6.2,
    ("overweight", _U5): 2.6,
    ("underweight", _U5): 13.4,
    ("exclusive_breastfeeding", "Living children age 0-5 months"): 45.7,
    ("anaemia_children", "Children age 6-59 months tested for anaemia"): 57.0,
    ("vaccination_dtp3", "Children age 12-23 months"): 92.9,
    ("vaccination_mcv1", "Children age 12-23 months"): 93.7,
    ("fully_vaccinated_basic", "Children age 12-23 months"): 84.4,
    ("diarrhoea_ors", "Children under age 5 with diarrhoea in the last 2 weeks"): 35.0,
    ("diarrhoea_zinc", "Children under age 5 with diarrhoea in the last 2 weeks"): 0.1,
    ("ari_care_sought", "Children under age 5 with suspected pneumonia in the last 2 weeks"): 41.3,
    ("itn_household_ownership", "Households"): 48.9,
    ("itn_use_children", "Children under age 5 who stayed in the household the night before the survey"): 39.0,
    ("contraceptive_prevalence_any", _MARRIED): 34.7,
    ("contraceptive_prevalence_modern", _MARRIED): 23.4,
    ("anc_skilled_provider", _W2): 96.4,
    ("anc_4plus_visits", _W2): 86.6,
    ("skilled_birth_attendance", _W2): 68.4,
    ("facility_delivery", _W2): 67.4,
    ("postnatal_check_newborn_2days", "Last live births in the last 2 years"): 83.3,
    ("postnatal_check_mother_2days", _W2): 82.5,
}
