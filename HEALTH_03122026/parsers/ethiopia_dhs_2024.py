"""Ethiopia DHS 2024-25 final report (ESS, with ICF) -> tidy health rows.

Official name: "Ethiopia Demographic and Health Survey 2024-25" (2024-25 EDHS,
DHS-8). Implemented by the Ethiopian Statistical Service (ESS), with
technical assistance from ICF (The DHS Program); HIV testing with the
Ethiopian Public Health Institute (EPHI). Fieldwork August 2024 - April 2025,
so period = 2024 and reference_period = "2024/25".

SOURCE: ICF FALLBACK. ESS posted the full report on its own site
(ess.gov.et/wp-content/uploads/2026/07/ethiopia-demographic-and-health-
survey-edhs-2024_25-detail-report.pdf), but ess.gov.et does not resolve from
here and the only Wayback capture (2026-07-16) is cut off at 5 MiB (a PDF
with no readable pages). The DHS Program copy (FR399) is therefore used, as
the brief allows; see sources/ethiopia.yaml. Switch `url` to the ESS file
when it can be fetched.

GEOGRAPHY: regions as printed, heading "Region" -> breakdown `region`.

DHS-8 windows: ANC / delivery / PNC for the most recent live birth or
stillbirth in the 2 years preceding the survey; the ANC, delivery and
mother's-PNC tables print LIVE BIRTHS / STILLBIRTHS / LIVE BIRTHS AND
STILLBIRTHS blocks, each kept as its own population (as for Ghana 2022).
Cells printed "<0.1" / "(<0.1)" (HIV tables) are bounds, not values: not
emitted. Table 13.3 prints, under each region, a row "Urban" for the region's
urban areas: kept as breakdown `region_urban` ("Tigrai: Urban"), geography
the region. MMR 141 (CI 87-195) for the 7 years before the survey (Table 17.4).

NOT IN THIS ROUND:
* low birth weight: Table 10.1 prints only the share of births with a
  reported weight (no "< 2.5 kg" column).
* anaemia (no haemoglobin testing) and ITN ownership / use (no malaria
  module) in the 2024-25 EDHS.

Column positions were read off each printed header and checked against a
data row; indices are 0-based among the row's numeric columns.
"""
from __future__ import annotations

import re

from .dhs_report import Col, TableSpec, parse_table, read_pdf_lines, to_frame

SURVEY = "Ethiopia DHS 2024"
REFERENCE_PERIOD = "2024/25"
PERIOD = "2024"

HEADINGS = {
    "birth interval in months": "birth_interval",
    "previous birth interval": "birth_interval",
    "employment (last 12 months)": "employment",
    "religion": "religion",
    "child's age in months": "age",
}
WRAPPED = {"benishangul-", "not interviewed", "not interviewed,", "south west", "south", "central", "not seen or no", "clean fuel and", "no food cooked in", "smokes cigarettes/"}

_CMW = "Currently married women age 15-49"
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
_WOMEN_LB = _WOMEN_RECENT["LIVE BIRTHS"]
_LB = _BIRTHS_2Y["LIVE BIRTHS"]
_CH1223 = "Children age 12-23 months"
_ARI = "Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey"
_DIAR = "Children under age 5 with diarrhoea in the 2 weeks preceding the survey"
_NUT = "Children under age 5 (de facto, measured)"
_EBF = "Youngest children age 0-5 months living with their mother"
_NMR5 = "Births in the 5-year period preceding the survey"
_HIV_W = "Women age 15-49 tested for HIV"
_HIV_M = "Men age 15-49 tested for HIV"
_HIV_T = "Women and men age 15-49 tested for HIV"
_MMR_POP = "Live births in the 7 years preceding the survey"

_F = dict(sex="female", age_group="15-49")
_NMR = [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")]


def _hiv(table, title, **kw):
    """Women / Men / Total (% positive, N) = three populations."""
    return [TableSpec(table, title, 6, [Col(i, "hiv_prevalence", i + 1)], population=pop,
                      sex=sex, age_group="15-49", **kw)
            for i, pop, sex in ((0, _HIV_W, "female"), (2, _HIV_M, "male"), (4, _HIV_T, "total"))]


SPECS = [
    # Any, Any modern, F.ster, M.ster, IUD, Inj, Impl, Pill, M.condom, F.condom, EC, SDM, LAM,
    # Any trad, Rhythm, Withdrawal, Not using, Total, N
    TableSpec("7.4.2", "Current use of contraception according to background", 19,
              [Col(0, "contraceptive_prevalence_any", 18),
               Col(1, "contraceptive_prevalence_modern", 18)],
              sections={"CURRENTLY MARRIED WOMEN": _CMW,
                        "SEXUALLY ACTIVE UNMARRIED WOMEN": "Sexually active unmarried women age 15-49"},
              **_F),
    # Unmet (sp, lim, tot), Met (x3), Demand (x3), N, % satisfied, % satisfied modern
    TableSpec("7.13.1", "Need and demand for family planning among currently married", 12,
              [Col(11, "fp_demand_satisfied_modern", 9)], population=_CMW, **_F),
    # NN (CI), PNN (CI), 1q0 (CI), 4q1 (CI), 5q0 (CI)
    TableSpec("8.1", "Early childhood mortality rates", 5, _NMR,
              population="Births in the 5-year period indicated", header_end=r"^survey\b",
              ci=True, default_breakdown=("years_preceding_survey", "Years preceding the survey")),
    TableSpec("8.2", "Five-year early childhood mortality rates", 5, _NMR, population=_NMR5),
    TableSpec("8.3", "Ten-year early childhood mortality rates", 5, _NMR,
              population="Births in the 10-year period preceding the survey",
              paren_flag="based on 250-499 children"),
    # Doctor, Nurse, Midwife, Health officer, HEW, TBA, Other, No ANC, Total, % skilled, N
    TableSpec("9.1", "Antenatal care", 11, [Col(9, "anc_skilled_provider", 10)],
              sections=_WOMEN_RECENT, **_F),
    # Contacts: None, 1, 2-3, 4-7, 8+, DK, Total, 4+ | months: No ANC, <4, 4-6, 7+, DK, Total |
    # N women, median months, N with ANC
    TableSpec("9.2", "Number of antenatal care visits", 17,
              [Col(7, "anc_4plus_visits", 14), Col(4, "anc_8plus_visits", 14)],
              sections=_WOMEN_RECENT, **_F),
    # Public, Private non-NGO, Private NGO, Home, Other, Total, % facility, N births
    TableSpec("9.8", "Place of delivery", 8, [Col(6, "facility_delivery", 7)], sections=_BIRTHS_2Y),
    # Doctor, Nurse, Midwife, HO, HEW, TBA, Other, No one, Total, % skilled, N | % skin-to-skin, N
    TableSpec("9.10", "Assistance during delivery", 13, [Col(9, "skilled_birth_attendance", 10)],
              sections=_BIRTHS_2Y),
    # <4h, 4-23h, 1-2d, 3-6d, 7-41d, DK, No PNC, Total, % in 2 days, N women
    TableSpec("9.16", "Timing of first postnatal check for the mother", 10,
              [Col(8, "postnatal_check_mother_2days", 9)], sections=_WOMEN_RECENT, **_F),
    # <1h, 1-3h, 4-23h, 1-2d, 3-6d, DK, No PNC, Total, % in 2 days, N births
    TableSpec("9.21", "Timing of first postnatal check for the newborn", 10,
              [Col(8, "postnatal_check_newborn_2days", 9)],
              population="Most recent live births in the 2 years preceding the survey"),
    # BCG, DTP1-3, OPV0-3, IPV1-2, PCV1-3, Rota1-2, MCV1, fully basic, fully national, none,
    # N (12-23m) | MCV2, fully national (24-35m), N (24-35m)
    TableSpec("10.4", "Vaccinations by background characteristics", 23,
              [Col(3, "vaccination_dtp3", 19), Col(15, "vaccination_mcv1", 19),
               Col(16, "fully_vaccinated_basic", 19), Col(17, "fully_vaccinated_national", 19)],
              population=_CH1223, age_group="12-23 months"),
    # % ARI, N children | % care sought, % same/next day, N with ARI
    TableSpec("10.6", "Children with symptoms of ARI", 5, [Col(2, "ari_care_sought", 4)],
              population=_ARI, age_group="0-59 months"),
    # ORS, Zinc, ORS+zinc, ORS+CF, ORS+zinc+CF, ORS or fluids, RHF, ORT, ORT+CF, Antibiotic,
    # Antimotility, IV, Home remedy, DK, No treatment, N
    TableSpec("10.12", "Oral rehydration salts, zinc", 16,
              [Col(0, "diarrhoea_ors", 15), Col(1, "diarrhoea_zinc", 15),
               Col(2, "diarrhoea_ors_zinc", 15)], population=_DIAR, age_group="0-59 months"),
    # HAZ: <-3, <-2, mean, N | WHZ: <-3, <-2, >+2, mean, N | WAZ: <-3, <-2, mean, N
    TableSpec("11.1", "Nutritional status of children", 13,
              [Col(1, "stunting", 3), Col(5, "wasting", 8), Col(6, "overweight", 8),
               Col(10, "underweight", 12)], population=_NUT, age_group="0-59 months"),
    # 0-5m: % exclusive, % mixed milk, N | 12-23m: % bf, N | 0-23m: % bottle, N
    TableSpec("11.4", "Breastfeeding status according to age", 7,
              [Col(0, "exclusive_breastfeeding", 2)], population=_EBF, age_group="0-5 months"),
    # Employer, Community-based, Private, Other, None, Any, N
    TableSpec("3.9.1", "Health insurance coverage: Women", 7,
              [Col(5, "health_insurance_coverage", 6)],
              population="Women age 15-49", **_F),
    TableSpec("3.9.2", "Health insurance coverage: Men", 7,
              [Col(5, "health_insurance_coverage", 6)],
              population="Men age 15-49", sex="male", age_group="15-49"),
    *_hiv("13.2", "HIV prevalence by age", header_end=r"^Age\b", default_breakdown=("age", "Age")),
    *_hiv("13.3", "HIV prevalence by socioeconomic"),
]


def _pages(path: str) -> list[list[str]]:
    """Engine page lines: en dashes between digits become hyphens ("15–19");
    "<0.1" cells read as suppressed; HIV "Confidence interval" lines and the
    men-only "Total 15–59" / "50–59" lines dropped; "Total 15-49" -> "Total"."""
    out = []
    for lines in read_pdf_lines(path):
        keep = []
        for l in lines:
            s = re.sub(r"(?<=\d)–(?=\d)", "-", l.strip())
            s = re.sub(r"(?<!\S)\(?<0\.1\)?(?!\S)", "*", s)
            if s.startswith(("Confidence interval", "Total 15-59", "50-59 na ")):
                continue
            s = re.sub(r"^Total 15-49 ", "Total ", s)
            keep.append(s)
        out.append(_label_urban(keep))
    return out


def _label_urban(lines: list[str]) -> list[str]:
    """Table 13.3 prints, under each region, a row "Urban" for that region's urban
    areas; name it after the region ("Tigrai: Urban") while the region block is
    read, so it is never mistaken for another region's (a suppressed region row
    must not shift the attribution)."""
    if not any(l.startswith("Table 13.3 HIV prevalence by socioeconomic") for l in lines):
        return lines
    out, in_region, region = [], False, None
    for l in lines:
        if l == "Region":
            in_region = True
        elif in_region and not re.search(r"\d", l):
            in_region = False                  # next group heading ("Education")
        elif in_region:
            label = " ".join(l.split()[:-6])
            if label == "Urban":
                l = f"{region}: {l}"
            else:
                region = label
        out.append(l)
    return out


def _mmr(pages) -> dict:
    """Table 17.4: 'Maternal mortality ratio (MMR)2 141 (CI: 87–195)'."""
    for lines in pages:
        if not any(l.startswith("Table 17.4 Maternal mortality ratio") for l in lines):
            continue
        for l in lines:
            m = re.match(r"^Maternal mortality ratio \(MMR\)\d?\s+(\d+)\s+\(CI:\s*(\d+)\s*[-–]\s*(\d+)\)", l)
            if m:
                v, lo, hi = map(float, m.groups())
                return {"topic": "maternal_mortality_ratio", "population": _MMR_POP,
                        "sex": "female", "age_group": "15-49", "breakdown": "total",
                        "breakdown_label": "Total", "breakdown_value": "Total",
                        "geography": "Total country", "value": v, "unit": "per_100000_live_births",
                        "ci_low": lo, "ci_high": hi, "base_n": None, "flag": "",
                        "table_ref": "Table 17.4", "series_code": "T17.4:mmr"}
    raise ValueError("Table 17.4 MMR not found")


def parse(local_path: str):
    pages = _pages(local_path)
    recs = []
    for spec in SPECS:
        rows = parse_table(pages, spec, HEADINGS, WRAPPED)
        if spec.table == "8.1":              # "0-4 2020/21-2024/25" -> "0-4"
            for r in rows:
                r["breakdown_value"] = r["breakdown_value"].split()[0]
        if spec.table in ("13.2", "13.3", "3.9.2"):   # men 50-59 / 15-59: other populations
            rows = [r for r in rows if r["breakdown_value"] not in ("50-59", "Total 15-59")]
        if spec.table == "13.2":             # national Total kept from 13.3
            rows = [r for r in rows if r["breakdown"] != "total"]
        if spec.table == "13.3":             # "Tigrai: Urban" rows (see _label_urban)
            for r in rows:
                if r["breakdown"] == "region" and r["breakdown_value"].endswith(": Urban"):
                    r.update(breakdown="region_urban", breakdown_label="Region (urban areas)",
                             geography=r["breakdown_value"][:-len(": Urban")])
        recs.extend(rows)
    for r in recs:                           # "Benishangul-" wrapped above "Gumuz"
        if r["breakdown_value"] == "Benishangul- Gumuz":
            r["breakdown_value"] = "Benishangul-Gumuz"
            if r["breakdown"] == "region":
                r["geography"] = "Benishangul-Gumuz"
    recs.append(_mmr(pages))
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"ethiopia_dhs_2024": parse}
SOURCE_FILE = ("Ethiopia", "ethiopia_dhs_2024_25_final_report.pdf")
CHECKS = {
    ("maternal_mortality_ratio", _MMR_POP): 141.0,
    ("contraceptive_prevalence_modern", _CMW): 34.5,
    ("fp_demand_satisfied_modern", _CMW): 67.7,
    ("neonatal_mortality_rate", _NMR5): 25.0,
    ("anc_skilled_provider", _WOMEN_LB): 78.1,
    ("anc_4plus_visits", _WOMEN_LB): 53.0,
    ("facility_delivery", _LB): 61.4,
    ("skilled_birth_attendance", _LB): 64.0,
    ("vaccination_dtp3", _CH1223): 39.8,
    ("vaccination_mcv1", _CH1223): 51.1,
    ("fully_vaccinated_basic", _CH1223): 30.1,
    ("stunting", _NUT): 39.9,
    ("wasting", _NUT): 4.7,
    ("underweight", _NUT): 18.3,
    ("exclusive_breastfeeding", _EBF): 57.3,
    ("health_insurance_coverage", "Women age 15-49"): 45.7,
    ("health_insurance_coverage", "Men age 15-49"): 52.1,
    ("hiv_prevalence", _HIV_W): 1.0,
    ("hiv_prevalence", _HIV_M): 0.5,
    ("hiv_prevalence", _HIV_T): 0.8,
}
