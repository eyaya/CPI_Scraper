"""Malawi DHS 2024 final report (NSO Malawi, with ICF) -> tidy health rows.

Official name: "Malawi Demographic and Health Survey 2024" (2024 MDHS), DHS-8.
Fieldwork May - August 2024, so period = 2024, reference_period = "2024".

SOURCE: the DHS Program (ICF) copy, FR398 (dhsprogram.com/pubs/pdf/FR398/FR398.pdf)
-- a FALLBACK. NSO Malawi's own publication page for the survey
(cms.nsomalawi.mw/api/web/publications, item "Malawi Demographic Health Survey
2024", published 2026-02-03) carries only the fact sheet, wall chart, Key
Indicators Report and chapter slide decks; no final-report PDF is on the NSO's
domain or in the Wayback Machine's captures of it (checked 2026-11-25). See
sources/malawi.yaml.

SUB-NATIONAL: the main report tabulates by region (Northern, Central,
Southern) only; unlike the 2010 and 2015-16 reports it has no appendix of
district tables, so there is no district breakdown in this round.

NOT IN THIS ROUND: HIV prevalence (the 2024 MDHS did no HIV testing; Chapter 13
covers HIV knowledge/behaviour only).

Module-level workarounds (no engine change):
* Table 8.1 prints CIs as "24 (CI: 20, 28)"; lines are rewritten to the
  engine's "24 [20, 28]" form before parsing (ci=True).
* Table 3.9.2 (men) prints "Total 15-49", then a "50-54" row and "Total 15-54":
  "Total 15-49" is read as the Total and the 15-54 extension rows are dropped
  (population is men age 15-49, as for women).
* Table 18.5 (maternal mortality ratio) is a short text box, not a background
  table: the MMR and its CI are read directly (_mmr below).

Column positions were read off each table's printed header and checked against
a data row; indices are 0-based among the row's numeric columns.
"""
from __future__ import annotations

import re

from .dhs_report import Col, TableSpec, parse_table, read_pdf_lines, to_frame

SURVEY = "Malawi DHS 2024"
PERIOD = "2024"
REFERENCE_PERIOD = "2024"

HEADINGS: dict = {}
WRAPPED: set = {"not seen or no"}   # "Not seen or no" + "longer has" (vaccination card)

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
    # Social security, Other employer-based, Mutual/community, Private commercial, Other,
    # None, Any health insurance, N
    TableSpec("3.9.1", "Health insurance coverage: Women", 8,
              [Col(6, "health_insurance_coverage", 7)],
              population="Women age 15-49", sex="female", age_group="15-49"),
    TableSpec("3.9.2", "Health insurance coverage: Men", 8,
              [Col(6, "health_insurance_coverage", 7)],
              population="Men age 15-49", sex="male", age_group="15-49"),
    # Any, Any modern, F.ster, IUD, Inj, Implants, Pill, M.condom, Other modern, Any trad,
    # Rhythm, Withdrawal, Other trad, Not using, Total, N
    TableSpec("7.4.2", "Current use of contraception according to background", 16,
              [Col(0, "contraceptive_prevalence_any", 15),
               Col(1, "contraceptive_prevalence_modern", 15)],
              sections={"CURRENTLY MARRIED WOMEN": "Currently married women age 15-49",
                        "SEXUALLY ACTIVE UNMARRIED WOMEN": "Sexually active unmarried women age 15-49"},
              sex="female", age_group="15-49"),
    # Unmet (spacing, limiting, total), Met (x3), Demand (x3), N, % satisfied, % satisfied modern
    TableSpec("7.15.1", "Need and demand for family planning among currently married", 12,
              [Col(11, "fp_demand_satisfied_modern", 9)],
              population="Currently married women age 15-49", sex="female", age_group="15-49"),
    # NN (CI), PNN (CI), 1q0 (CI), 4q1 (CI), 5q0 (CI)
    TableSpec("8.1", "Early childhood mortality rates", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 5-year period indicated",
              header_end=r"^the survey \(NN\)", ci=True,
              default_breakdown=("years_preceding_survey", "Years preceding the survey")),
    # NN, PNN, 1q0, 4q1, 5q0
    TableSpec("8.2", "Five-year early childhood mortality rates", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 5-year period preceding the survey"),
    TableSpec("8.3", "Ten-year early childhood mortality rates", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 10-year period preceding the survey",
              paren_flag="based on 250-499 children"),
    # Doctor/CO/MA, Nurse/midwife, Patient attendant, Relative/friend, Other, No ANC, Total,
    # % skilled, N women
    TableSpec("9.1", "Antenatal care", 9,
              [Col(7, "anc_skilled_provider", 8)],
              sections=_WOMEN_RECENT, sex="female", age_group="15-49"),
    # Visits: None, 1, 2-3, 4-7, 8+, DK, Total, 4+ ; months at 1st: No ANC, <4, 4-6, 7+, DK,
    # Total; N women, median months, N with ANC
    TableSpec("9.2", "Number of antenatal care visits", 17,
              [Col(7, "anc_4plus_visits", 14), Col(4, "anc_8plus_visits", 14)],
              sections=_WOMEN_RECENT, sex="female", age_group="15-49"),
    # Public, CHAM/Mission/IHAM, Private non-NGO, Private NGO, Home, Other, Total,
    # % in facility, N births
    TableSpec("9.7", "Place of delivery", 9,
              [Col(7, "facility_delivery", 8)], sections=_BIRTHS_2Y),
    # Doctor/CO/MA, Nurse/midwife, Patient att., TBA, Relative/other, No one, Total,
    # % skilled, N, % skin-to-skin, N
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
    # Size: very small, smaller, average+, DK, Total; weight: written, mother, either; N;
    # % < 2.5 kg; N with reported weight
    TableSpec("10.1", "Child", 11,
              [Col(9, "low_birth_weight", 10)],
              population="Live births in the 2 years preceding the survey with a reported birth weight"),
    # BCG, DPT-HepB-Hib 1-3, OPV0, OPV1-3, IPV, PCV1-3, Rota1-2, MR1, fully basic,
    # fully national, none, N(12-23m) | MR2, fully national(24-35m), N(24-35m)
    TableSpec("10.4", "Vaccinations by background characteristics", 22,
              [Col(3, "vaccination_dtp3", 18), Col(14, "vaccination_mcv1", 18),
               Col(15, "fully_vaccinated_basic", 18), Col(16, "fully_vaccinated_national", 18)],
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
    # Any, mild, moderate, severe, mean Hb, N
    TableSpec("11.12", "Prevalence of anaemia in children", 6,
              [Col(0, "anaemia_children", 5)],
              population="Children age 6-59 months tested for anaemia", age_group="6-59 months"),
    TableSpec("11.17", "Prevalence of anaemia in women", 6,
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
]

_CI = re.compile(r"(\d+(?:\.\d+)?) \(CI: (\d+(?:\.\d+)?), (\d+(?:\.\d+)?)\)")
_MMR_POP = "Live births in the 7 years preceding the survey"


def _prep(pages: list[list[str]]) -> list[list[str]]:
    out = []
    for lines in pages:
        new = []
        in_392 = False
        for s in lines:
            if s.startswith("Table 3.9.2 Health insurance coverage: Men"):
                in_392 = True
            elif s.startswith("Table "):
                in_392 = False
            if in_392:
                if s.startswith("Total 15–49 "):
                    s = "Total " + s[len("Total 15–49 "):]
                elif s.startswith(("50–54 ", "Total 15–54 ")):
                    continue
            if s.strip() == "CI = Confidence interval":   # table 8.1 legend, not a row
                continue
            if s.startswith("Notes:"):                    # the engine stops at "Note:"
                s = "Note:" + s[len("Notes:"):]
            new.append(_CI.sub(r"\1 [\2, \3]", s))
        out.append(new)
    return out


def _mmr(pages: list[list[str]]) -> list[dict]:
    """Table 18.5: 'Maternal mortality ratio (MMR)2 224' then '(CI: 150, 297)'."""
    hits = [pi for pi, p in enumerate(pages)
            if sum("...." in l for l in p) < 3
            and any(l.startswith("Table 18.5 Maternal mortality ratio") for l in p)]
    if not hits:
        raise ValueError("Table 18.5 'Maternal mortality ratio' not found")
    lines = pages[hits[-1]]
    for i, s in enumerate(lines):
        m = re.match(r"^Maternal mortality ratio \(MMR\)\d? (\d+)$", s)
        if m:
            ci = re.match(r"^\(CI: (\d+), (\d+)\)$", lines[i + 1].strip())
            if not ci:
                raise ValueError("Table 18.5: MMR confidence interval not found")
            return [{
                "topic": "maternal_mortality_ratio", "population": _MMR_POP,
                "sex": "female", "age_group": "15-49", "breakdown": "total",
                "breakdown_label": "Total", "breakdown_value": "Total",
                "geography": "Total country", "value": float(m.group(1)),
                "unit": "per_100000_live_births", "ci_low": float(ci.group(1)),
                "ci_high": float(ci.group(2)), "base_n": None, "flag": "",
                "table_ref": "Table 18.5", "series_code": "T18.5:mmr",
            }]
    raise ValueError("Table 18.5: MMR row not found")


def parse(local_path: str):
    pages = _prep(read_pdf_lines(local_path))
    recs: list[dict] = []
    for spec in SPECS:
        recs.extend(parse_table(pages, spec, HEADINGS, WRAPPED))
    recs.extend(_mmr(pages))
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"malawi_dhs_2024": parse}
# Retained source + printed national totals, replayed by tests/test_offline.py.
SOURCE_FILE = ("Malawi", "malawi_dhs_2024_final_report.pdf")
CHECKS = {
    ("stunting", "Children under age 5 (de facto, measured)"): 37.8,
    ("wasting", "Children under age 5 (de facto, measured)"): 1.8,
    ("underweight", "Children under age 5 (de facto, measured)"): 9.7,
    ("exclusive_breastfeeding", "Youngest children age 0-5 months living with their mother"): 60.1,
    ("vaccination_dtp3", "Children age 12-23 months"): 84.8,
    ("contraceptive_prevalence_modern", "Currently married women age 15-49"): 66.4,
    ("fp_demand_satisfied_modern", "Currently married women age 15-49"): 82.1,
    ("skilled_birth_attendance", "Live births in the 2 years preceding the survey"): 96.3,
    ("facility_delivery", "Live births in the 2 years preceding the survey"): 96.9,
    ("anaemia_women", "Women age 15-49 tested for anaemia"): 35.7,
    ("anaemia_children", "Children age 6-59 months tested for anaemia"): 56.1,
    ("itn_household_ownership", "Households"): 58.5,
    ("health_insurance_coverage", "Men age 15-49"): 1.8,
    ("maternal_mortality_ratio", _MMR_POP): 224.0,
}
