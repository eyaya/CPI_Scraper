"""Ghana MICS 2006 final report (GSS) -> tidy health rows.

Official name: "Monitoring the situation of children, women, and men:
Multiple Indicator Cluster Survey 2006" (MICS3). Conducted by the Ghana
Statistical Service (GSS) in collaboration with the Ministry of Health,
UNICEF Ghana and Macro International. Source: NO copy on GSS's own site or in
the Wayback Machine's GSS captures (checked: statsghana.gov.gh and all its
sub-domains); the report is read from UNICEF's MICS copy (mics-surveys-prod
S3 bucket, via its Wayback `id_` capture of 2022-01-24) - the UNICEF MICS
FALLBACK; see sources/ghana_mics_2006.yaml. Main fieldwork from August 2006
(interviewer training 17-31 July 2006) -> period 2006, reference_period
"2006", survey_type "mics".

Geography: the 10 regions -> breakdown `region`.

MICS3 prints the Total row LAST and often no "Background characteristic"
header line. "All" (CH.2) is MICS indicator 31, full immunisation (BCG,
Polio 3, DPT 3, measles; yellow fever is a separate column) ->
fully_vaccinated_basic. ARI care sought is "children with suspected pneumonia
taken to an appropriate provider" (CH.6, MICS indicator 23). ORS is "fluid
from ORS packet" (CH.4). RH.4 prints both skilled attendance and delivery in a
health facility.

NOT IN THIS ROUND: neonatal mortality (MICS3 estimates infant and under-five
mortality INDIRECTLY, Table CM.1; no neonatal rate); ANC 4+ / 8+ visits,
zinc, ORS+zinc, post-natal checks, demand satisfied, health insurance (not
tabulated); low birth weight (NU.8 prints an ADJUSTED estimate for all
births, not the share of weighed births below 2,500 g); anaemia, HIV
prevalence and maternal mortality (not measured).
"""
from __future__ import annotations

from .mics_report import Col, TableSpec, parse_report, to_frame

SURVEY = "Ghana MICS 2006"
REFERENCE_PERIOD = "2006"
PERIOD = "2006"

HEADINGS = {
    "mother's/caretaker's education": "education",
    "education of household head": "household_head_education",
}
WRAPPED: set = set()
# p67: Table CH.10 is printed beside a column of running text (from x = 350)
SPLIT = {67: 345}

_W2 = "Women age 15-49 with a live birth in the last 2 years"
_F = dict(sex="female", age_group="15-49")
_MARRIED = "Currently married women age 15-49"
_U5 = "Children under age 5"

SPECS = [
    # WAZ <-2, <-3 | HAZ <-2, <-3 | WHZ <-2, <-3, >+2 | N children
    TableSpec("NU.1", "Child malnutrition", 8,
              [Col(0, "underweight", 7), Col(2, "stunting", 7), Col(4, "wasting", 7),
               Col(6, "overweight", 7)],
              population=_U5, age_group="0-59 months"),
    # 0-3m: % exclusive, N | 0-5m: % exclusive, N | 6-9m: % bm + solid, N | 12-15m: % bf, N |
    # 20-23m: % bf, N
    TableSpec("NU.3", "Breastfeeding", 10, [Col(2, "exclusive_breastfeeding", 3)],
              population="Living children age 0-5 months", age_group="0-5 months"),
    # BCG, Polio 0-3, Measles (MMR), DPT 1-3, All, Yellow fever, None, % with card, N
    TableSpec("CH.2", "Vaccinations by background characteristics", 14,
              [Col(8, "vaccination_dtp3", 13), Col(5, "vaccination_mcv1", 13),
               Col(9, "fully_vaccinated_basic", 13)],
              population="Children age 12-23 months", age_group="12-23 months"),
    # % had diarrhoea, N children | ORS packet, recommended homemade fluid, no treatment,
    # ORT use rate, N with diarrhoea
    TableSpec("CH.4", "Oral rehydration treatment", 7, [Col(2, "diarrhoea_ors", 6)],
              population="Children under age 5 with diarrhoea in the last 2 weeks",
              age_group="0-59 months"),
    # % ARI, N | govt hospital, govt health centre, govt health post, village health worker,
    # mobile/outreach, other public, private hospital/clinic, private physician, pharmacy,
    # relative/friend, chemical shop, any appropriate provider, N with suspected pneumonia
    TableSpec("CH.6", "Care seeking for suspected pneumonia", 15,
              [Col(13, "ari_care_sought", 14)],
              population="Children under age 5 with suspected pneumonia in the last 2 weeks",
              age_group="0-59 months"),
    # % with any net, % with ITN, N households
    TableSpec("CH.10", "Availability of insecticide-treated nets", 3,
              [Col(1, "itn_household_ownership", 2)], population="Households"),
    # any bednet, ITN, untreated, don't know if treated, don't know if slept under,
    # did not sleep under, N children
    TableSpec("CH.11", "Children sleeping under bednets", 7, [Col(1, "itn_use_children", 6)],
              population="Children under age 5 who stayed in the household the night before the survey",
              age_group="0-59 months"),
    # Not using, F.ster, Pill, IUD, Inj, Implants, Condom, F.condom, Diaphragm, LAM,
    # Periodic abstinence, Withdrawal, Other, Total, Any modern, Any trad., Any, N
    TableSpec("RH.1", "Use of contraception", 18,
              [Col(16, "contraceptive_prevalence_any", 17),
               Col(14, "contraceptive_prevalence_modern", 17)],
              population=_MARRIED, **_F),
    # Doctor, Nurse/midwife, Auxiliary midwife, TBA, CHW, Relative/friend, Other/missing,
    # No ANC, Total, % skilled, N women
    TableSpec("RH.2", "Antenatal care provider", 11, [Col(9, "anc_skilled_provider", 10)],
              population=_W2, **_F),
    # Doctor, Nurse/midwife, Trained TBA, Untrained TBA, Relative/friend, Other/missing,
    # No attendant, Total, % skilled, % in health facility, N women
    TableSpec("RH.4", "Assistance during delivery", 11,
              [Col(8, "skilled_birth_attendance", 10), Col(9, "facility_delivery", 10)],
              population=_W2, **_F),
]

FIXES: dict = {}


def parse(local_path: str):
    recs = parse_report(local_path, SPECS, HEADINGS, WRAPPED, fixes=FIXES, split=SPLIT)
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD, survey_type="mics")


PARSERS = {"ghana_mics_2006": parse}
SOURCE_FILE = ("Ghana", "ghana_mics_2006_final_report.pdf")
CHECKS = {
    ("underweight", _U5): 17.8,
    ("stunting", _U5): 22.4,
    ("wasting", _U5): 5.4,
    ("overweight", _U5): 1.3,
    ("exclusive_breastfeeding", "Living children age 0-5 months"): 54.4,
    ("vaccination_dtp3", "Children age 12-23 months"): 83.5,
    ("vaccination_mcv1", "Children age 12-23 months"): 85.4,
    ("fully_vaccinated_basic", "Children age 12-23 months"): 73.4,
    ("diarrhoea_ors", "Children under age 5 with diarrhoea in the last 2 weeks"): 28.8,
    ("ari_care_sought", "Children under age 5 with suspected pneumonia in the last 2 weeks"): 33.6,
    ("itn_household_ownership", "Households"): 18.7,
    ("itn_use_children", "Children under age 5 who stayed in the household the night before the survey"): 21.8,
    ("contraceptive_prevalence_any", _MARRIED): 16.6,
    ("contraceptive_prevalence_modern", _MARRIED): 13.6,
    ("anc_skilled_provider", _W2): 92.1,
    ("skilled_birth_attendance", _W2): 49.7,
    ("facility_delivery", _W2): 48.7,
}
