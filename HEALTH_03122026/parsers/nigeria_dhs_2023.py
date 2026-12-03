"""Nigeria DHS 2023-24 final report (NPC, with ICF) -> tidy health rows.

Official name: "Nigeria Demographic and Health Survey 2024" (2024 NDHS, DHS-8).
Implemented by the National Population Commission (NPC) under the aegis of the
Federal Ministry of Health and Social Welfare, with technical assistance from
ICF (The DHS Program). The National Bureau of Statistics (NBS) is not named as
an implementing partner. Source: NPC's own file, served by NPC's website CMS
(nationalpopulation.gov.ng/publications -> cdn.sanity.io/files/5otlgtiz/
production/85827e6e....pdf; see sources/nigeria.yaml). Fieldwork December
2023 - May 2024, so SURVEY "Nigeria DHS 2023", period = 2023, reference_period
= "2023/24".

GEOGRAPHY: the report prints the six geopolitical zones under "Zone"
(breakdown `zone`) and the 36 states + FCT-Abuja under "State", each block of
states introduced by its zone name as a sub-heading. States are the first-level
admin unit -> breakdown `region`; their breakdown_label is set to "State"
(the zone sub-heading is not a breakdown of its own).

NOT IN THIS ROUND: maternal mortality ratio (no maternal mortality chapter),
HIV prevalence (no HIV testing), low birth weight (Table 10.1 prints no
"< 2.5 kg" column: fewer than 90% of births had a reported weight, so the
report does not present it).

Workarounds kept inside this module (the shared engine is unchanged):
* abbreviation legends under a table ("CI = confidence interval") are
  marked as notes so the table ends there;
* in the men's insurance table, "Total 15-49" is the national total and the
  men 50-59 / "Total 15-59" rows (another population) are dropped.

Column positions were read off each printed header and checked against the
Total row. Indices are 0-based among the row's numeric columns.
"""
from __future__ import annotations

import re

from .dhs_report import Col, TableSpec, parse_table, read_pdf_lines, to_frame

SURVEY = "Nigeria DHS 2023"
REFERENCE_PERIOD = "2023/24"
PERIOD = "2023"

_ZONES = ("north central", "north east", "north west", "south east", "south south", "south west")
HEADINGS = {"zone": "zone", "state": "region", **{z: "region" for z in _ZONES}}
WRAPPED = {"not interviewed and not in the", "private sector (non-", "not seen or no", "primary", "secondary", "more than", "smokes cigarettes/"}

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
_CMW = "Currently married women age 15-49"
_NUT = "Children under age 5 (de facto, measured)"
_CH1223 = "Children age 12-23 months"
_F = dict(sex="female", age_group="15-49")
_NMR = [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")]

SPECS = [
    # Any, Any modern, F.ster, IUD, Inj, Impl, Pill, M.condom, EC, LAM, Other, Any trad,
    # Rhythm, Withdrawal, Other, Not using, Total, N
    TableSpec("7.4.2", "Current use of contraception according to background", 18,
              [Col(0, "contraceptive_prevalence_any", 17),
               Col(1, "contraceptive_prevalence_modern", 17)],
              sections={"CURRENTLY MARRIED WOMEN": _CMW,
                        "SEXUALLY ACTIVE UNMARRIED WOMEN": "Sexually active unmarried women age 15-49"},
              **_F),
    # Unmet (spacing, limiting, total), Met (x3), Demand (x3), N, % satisfied, % satisfied modern
    TableSpec("7.14.1", "Need and demand for family planning among currently married", 12,
              [Col(11, "fp_demand_satisfied_modern", 9)], population=_CMW, **_F),
    # NN (CI), PNN (CI), 1q0 (CI), 4q1 (CI), 5q0 (CI); label "0-4 2020-2024"
    TableSpec("8.1", "Early childhood mortality rates", 5, _NMR,
              population="Births in the 5-year period indicated",
              header_end=r"^survey\b", ci=True,
              default_breakdown=("years_preceding_survey", "Years preceding the survey")),
    # NN, PNN, 1q0, 4q1, 5q0 (child's sex and residence only)
    TableSpec("8.2", "Five-year early childhood mortality rates", 5, _NMR,
              population="Births in the 5-year period preceding the survey"),
    TableSpec("8.3", "Ten-year early childhood mortality rates", 5, _NMR,
              population="Births in the 10-year period preceding the survey",
              paren_flag="based on 250-499 unweighted children"),
    # Doctor, Nurse/midwife, CHEW, Auxiliary midwife, CHW, TBA, Other, No ANC, Total,
    # % skilled, N women
    TableSpec("9.1", "Antenatal care", 11, [Col(9, "anc_skilled_provider", 10)],
              sections=_WOMEN_RECENT, **_F),
    # Visits: None, 1, 2-3, 4-7, 8+, DK, Total, 4+ ; months at 1st: No ANC, <4, 4-6, 7+, DK, Total;
    # N women, median months, N with ANC
    TableSpec("9.2", "Number of antenatal care visits", 17,
              [Col(7, "anc_4plus_visits", 14), Col(4, "anc_8plus_visits", 14)],
              sections=_WOMEN_RECENT, **_F),
    # Public, Private medical (non-NGO), NGO, Home, Other, Total, % in facility, N births
    TableSpec("9.8", "Place of delivery", 8, [Col(6, "facility_delivery", 7)], sections=_BIRTHS_2Y),
    # Doctor, Nurse/midwife, CHEW, Auxiliary midwife, TBA, Relative/other, No one, Total,
    # % skilled, N births, % skin-to-skin, N live births
    TableSpec("9.10", "Assistance during delivery", 12,
              [Col(8, "skilled_birth_attendance", 9)], sections=_BIRTHS_2Y),
    # <4h, 4-23h, 1-2d, 3-6d, 7-41d, DK, No PNC, Total, % PNC in 2 days, N women
    TableSpec("9.16", "Timing of first postnatal check for the mother", 10,
              [Col(8, "postnatal_check_mother_2days", 9)], sections=_WOMEN_RECENT, **_F),
    # <1h, 1-3h, 4-23h, 1-2d, 3-6d, DK, No PNC, Total, % PNC in 2 days, N births
    TableSpec("9.19", "Timing of first postnatal check for the newborn", 10,
              [Col(8, "postnatal_check_newborn_2days", 9)],
              population="Most recent live births in the 2 years preceding the survey"),
    # BCG, HepB0, DPT1-3, OPV0-3, IPV1-2, PCV1-3, Rota1-3, Measles1, YF, MenA, fully basic,
    # fully national, none, N(12-23m) | Measles2, fully national (24-35m), N(24-35m)
    TableSpec("10.4", "Vaccinations by background characteristics", 27,
              [Col(4, "vaccination_dtp3", 23), Col(17, "vaccination_mcv1", 23),
               Col(20, "fully_vaccinated_basic", 23), Col(21, "fully_vaccinated_national", 23)],
              population=_CH1223, age_group="12-23 months"),
    # % ARI symptoms, N children, % care sought, % same/next day, N with ARI
    TableSpec("10.6", "Children with symptoms of ARI", 5, [Col(2, "ari_care_sought", 4)],
              population="Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # ORS, Zinc, ORS+zinc, ORS+CF, ORS+zinc+CF, ORS or fluids, RHF, ORT, ORT+CF, Antibiotic,
    # Antimotility, IV, Home remedy, DK, No treatment, N with diarrhoea
    TableSpec("10.13", "Oral rehydration salts, zinc", 16,
              [Col(0, "diarrhoea_ors", 15), Col(1, "diarrhoea_zinc", 15),
               Col(2, "diarrhoea_ors_zinc", 15)],
              population="Children under age 5 with diarrhoea in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # HAZ: <-3, <-2, mean, N | WHZ: <-3, <-2, >+2, mean, N | WAZ: <-3, <-2, mean, N
    TableSpec("11.1", "Nutritional status of children", 13,
              [Col(1, "stunting", 3), Col(5, "wasting", 8), Col(6, "overweight", 8),
               Col(10, "underweight", 12)], population=_NUT, age_group="0-59 months"),
    # 0-5m: % exclusive, % mixed milk, N | 12-23m: % currently bf, N | 0-23m: % bottle, N
    TableSpec("11.4", "Breastfeeding status according to age", 7,
              [Col(0, "exclusive_breastfeeding", 2)],
              population="Youngest children age 0-5 months living with their mother",
              age_group="0-5 months"),
    # Any, mild, moderate, severe, mean Hb, N
    TableSpec("11.12", "Prevalence of anaemia in children", 6, [Col(0, "anaemia_children", 5)],
              population="Children age 6-59 months tested for anaemia", age_group="6-59 months"),
    TableSpec("11.17", "Prevalence of anaemia in women", 6, [Col(0, "anaemia_women", 5)],
              population="Women age 15-49 tested for anaemia", **_F),
    # % any net, % ITN, avg nets, avg ITNs, N hh, % 1 net/2 persons any, ITN, N hh
    TableSpec("12.1", "Household possession of mosquito nets", 8,
              [Col(1, "itn_household_ownership", 4)], population="Households"),
    # % any net, % ITN, N children | in hh with ITN: % ITN, N
    TableSpec("12.6", "Use of mosquito nets by children", 5, [Col(1, "itn_use_children", 2)],
              population="Children under age 5 who stayed in the household the night before the survey",
              age_group="0-59 months"),
    # Social security, Employer-based, MHO/community, Private commercial, Other, None, Any, N
    TableSpec("3.9.1", "Health insurance coverage: Women", 8,
              [Col(6, "health_insurance_coverage", 7)], population="Women age 15-49", **_F),
    TableSpec("3.9.2", "Health insurance coverage: Men", 8,
              [Col(6, "health_insurance_coverage", 7)],
              population="Men age 15-49", sex="male", age_group="15-49"),
]


def _line(line: str) -> str:
    if re.match(r"^CI\s*[:=]\s*confidence interval|^[A-Z][A-Za-z/]{1,10} = [A-Z]", line, re.I):
        return "Note: " + line
    return line


def _pages(path: str) -> list[list[str]]:
    return [[_line(l) for l in p] for p in read_pdf_lines(path)]


def _tidy(recs: list[dict]) -> list[dict]:
    out = []
    for r in recs:
        v = r["breakdown_value"]
        if r["table_ref"] == "Table 3.9.2":
            if re.fullmatch(r"Total 15[–-]49", v):
                r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total",
                         geography="Total country")
            elif re.fullmatch(r"Total 15[–-]59|50[–-]59", v):
                continue
        if r["table_ref"] == "Table 8.1":            # "0–4 2020–2024" -> "0–4"
            r["breakdown_value"] = v.split()[0]
        if r["breakdown"] == "region":
            r["breakdown_label"] = "State"
        out.append(r)
    return out


def parse_pages(pages, specs=SPECS) -> list[dict]:
    out: list[dict] = []
    for spec in specs:
        out.extend(parse_table(pages, spec, HEADINGS, WRAPPED))
    return _tidy(out)


def parse(local_path: str):
    return to_frame(parse_pages(_pages(local_path)), SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"nigeria_dhs_2023": parse}
# Retained source + printed national totals, replayed by tests/test_offline.py.
SOURCE_FILE = ("Nigeria", "nigeria_dhs_2023_24_final_report.pdf")
CHECKS = {
    ("stunting", _NUT): 39.5,
    ("wasting", _NUT): 8.4,
    ("underweight", _NUT): 26.6,
    ("exclusive_breastfeeding", "Youngest children age 0-5 months living with their mother"): 28.8,
    ("vaccination_dtp3", _CH1223): 53.4,
    ("vaccination_mcv1", _CH1223): 51.4,
    ("contraceptive_prevalence_modern", _CMW): 15.3,
    ("fp_demand_satisfied_modern", _CMW): 37.1,
    ("skilled_birth_attendance", "Live births in the 2 years preceding the survey"): 45.7,
    ("facility_delivery", "Live births in the 2 years preceding the survey"): 43.3,
    ("anaemia_women", "Women age 15-49 tested for anaemia"): 46.7,
    ("anaemia_children", "Children age 6-59 months tested for anaemia"): 58.1,
    ("itn_household_ownership", "Households"): 59.2,
    ("health_insurance_coverage", "Men age 15-49"): 4.1,
}
