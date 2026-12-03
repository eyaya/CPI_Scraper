"""Rwanda DHS 2025 final report (NISR, with MoH and ICF) -> tidy health rows.

Source: "Rwanda Demographic and Health Survey 2025 Final Report" (2025 RDHS,
the seventh RDHS / "DHS7"), NISR's own file
(statistics.gov.rw/sites/default/files/documents/2026-08/2025 RDHS Final Report.pdf;
see sources/rwanda.yaml). Fieldwork 5 June - 25 October 2025, so period =
reference_period = 2025. DHS-8 layout.

Geography: 5 provinces (City of Kigali, Southern, Western, Northern, Eastern)
printed under the heading "Province" -> breakdown `region`. Appendix D prints
three of the wanted indicators by the 30 districts (D.3 CPR, D.4 child
nutrition, D.5 breastfeeding) -> breakdown `district`.

NOT IN THIS ROUND'S REPORT: anaemia (venous haemoglobin was measured, but the
report says results are published separately under the new WHO 2024 anaemia
guidelines); mosquito nets / ITN (no malaria chapter in the 2025 RDHS).

Workarounds kept in this module (the shared engine is unchanged):
* Table 8.1 and 12.5 print CIs as "17 (CI: 13, 20)"; lines are rewritten to the
  engine's "17 [13, 20]" form before parsing.
* MMR (Table 12.5) is a 4-line summary table, not a background table: the one
  MMR line is read directly.
* HIV tables (14.3, 14.4) print women / men / total side by side: one spec per
  sex. Their "Confidence interval (a-b)" lines are lifted out of the text and
  attached to the national rows.
* Men's tables (3.6.2, 14.3, 14.4) end with "Total 15-49", "50-59", "Total
  15-59": the first is the national row; the other two are men age 15-59
  (population "... 15-59", breakdown total / age 50-59). 14.4's 50-59 row
  repeats 14.3's and is dropped.
* Abbreviation legends under a table ("RAMA = ...", "ANC = ...") are turned
  into "Note:" lines (and "Notes:" into "Note:") so they end the table.
* A national total printed by more than one table (HIV 14.3 vs 14.4, district
  tables vs main tables) is kept from the main table only.

Indices are 0-based among the row's numeric columns; each comment lists the
printed header order.
"""
from __future__ import annotations

import re

from .dhs_report import Col, TableSpec, parse_table, read_pdf_lines, to_frame

SURVEY = "Rwanda DHS 2025"
REFERENCE_PERIOD = "2025"
PERIOD = "2025"

HEADINGS = {"province": "region", "district": "district", "religion": "religion"}
WRAPPED: set = set()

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
_DISTRICT = ("district", "District")
_HIV_POP = {"female": "Women age 15-49 tested for HIV", "male": "Men age 15-49 tested for HIV",
            "total": "Women and men age 15-49 tested for HIV"}


def _hiv_specs(table: str, title: str, header_end: str, default=None):
    # Women: % HIV+, N | Men: % HIV+, N | Total: % HIV+, N
    out = []
    for i, sex in enumerate(("female", "male", "total")):
        out.append(TableSpec(table, title, 6, [Col(2 * i, "hiv_prevalence", 2 * i + 1)],
                             population=_HIV_POP[sex], sex=sex, age_group="15-49",
                             header_end=header_end, default_breakdown=default))
    return out


SPECS = [
    # De jure household population: % any insurance, N persons | type (7 cols) Total, N insured
    TableSpec("2.14", "Health insurance coverage", 10,
              [Col(0, "health_insurance_coverage", 1)],
              population="De jure household population"),
    # Mutuelle, RAMA/RSSB, MMI, Private, Employer, Other, None, Any, N women
    TableSpec("3.6.1", "Health insurance coverage: Women", 9,
              [Col(7, "health_insurance_coverage", 8)],
              population="Women age 15-49", sex="female", age_group="15-49"),
    # Mutuelle, RAMA/RSSB, MMI, Private, Employer, None, Any, N men
    TableSpec("3.6.2", "Health insurance coverage: Men", 8,
              [Col(6, "health_insurance_coverage", 7)],
              population="Men age 15-49", sex="male", age_group="15-49"),
    # Any, Any modern, F.ster, M.ster, IUD, Inj, Impl, Pill, M.condom, F.condom, EC, SDM, LAM,
    # Other modern, Any trad, Rhythm, Withdrawal, Other trad, Not using, Total, N
    TableSpec("7.4.2", "Current use of contraception according to background", 21,
              [Col(0, "contraceptive_prevalence_any", 20),
               Col(1, "contraceptive_prevalence_modern", 20)],
              sections=_CPR, sex="female", age_group="15-49"),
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
              paren_flag="based on 250-499 unweighted children"),
    # Doctor, Nurse/midwife, Auxiliary midwife, TBA, CHW, Other, No ANC, Total, % skilled, N women
    TableSpec("9.1", "Antenatal care", 10,
              [Col(8, "anc_skilled_provider", 9)],
              sections=_WOMEN_RECENT, sex="female", age_group="15-49"),
    # Visits: None, 1, 2-3, 4-7, 8+, DK, Total, 4+ ; months at 1st: No ANC, <4, 4-6, 7+, DK, Total;
    # N women, median months, N with ANC
    TableSpec("9.2", "Number of antenatal care visits", 17,
              [Col(7, "anc_4plus_visits", 14), Col(4, "anc_8plus_visits", 14)],
              sections=_WOMEN_RECENT, sex="female", age_group="15-49"),
    # Public, Private medical, Home, Other, Total, % in facility, N births
    TableSpec("9.7.1", "Place of delivery", 7,
              [Col(5, "facility_delivery", 6)], sections=_BIRTHS_2Y),
    # Doctor, Nurse/midwife, Aux. midwife, CHW, CHW in charge of mother & child, Relative,
    # No one, Total, % skilled, N, % skin-to-skin, N
    TableSpec("9.9", "Assistance during delivery", 12,
              [Col(8, "skilled_birth_attendance", 9)], sections=_BIRTHS_2Y),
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
    # BCG, DPT-HepB-Hib 1-3, OPV 0-3, IPV, PCV 1-3, Rota 1-2, MR1, fully basic, fully national,
    # none, N(12-23m) | MR2, fully national (24-35m), N(24-35m)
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
    TableSpec("10.13", "Oral rehydration salts, zinc", 16,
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
    # ---- Appendix D: by district (30 districts, no group heading) ----
    TableSpec("D.3", "Current use of contraception", 21,
              [Col(0, "contraceptive_prevalence_any", 20),
               Col(1, "contraceptive_prevalence_modern", 20)],
              population="Currently married women age 15-49", sex="female", age_group="15-49",
              header_end=r"^district\b", default_breakdown=_DISTRICT),
    TableSpec("D.4", "Nutritional status of children", 13,
              [Col(1, "stunting", 3), Col(5, "wasting", 8), Col(6, "overweight", 8),
               Col(10, "underweight", 12)],
              population="Children under age 5 (de facto, measured)", age_group="0-59 months",
              header_end=r"^district\b", default_breakdown=_DISTRICT),
    TableSpec("D.5", "Breastfeeding status according to age", 7,
              [Col(0, "exclusive_breastfeeding", 2)],
              population="Youngest children age 0-5 months living with their mother",
              age_group="0-5 months", header_end=r"^district\b", default_breakdown=_DISTRICT),
]
# HIV prevalence: by age first (it owns the men 50-59 row), then by
# socioeconomic characteristics (incl. province; owns the national rows).
SPECS += _hiv_specs("14.3", "HIV prevalence by age", r"^age\b", default=("age", "Age"))
SPECS += _hiv_specs("14.4", "HIV prevalence by socioeconomic", r"^(socioeconomic\s+)?characteristic\b")

# National rows printed again in another table: keep the main table's copy only.
_DROP_TOTAL = {"Table 14.3", "Table D.3", "Table D.4", "Table D.5"}
# Men's tables that print "Total 15-49", then "50-59" and "Total 15-59"
_MEN_15_59 = {"Table 3.6.2", "Table 14.3", "Table 14.4"}
# ... where "50-59" is a repeat of the age table's row
_DROP_50_59 = {"Table 14.4"}

_ABBR_RE = re.compile(r"^[A-Z]{2,6} = [A-Z]")
_CI_RE = re.compile(r"\(CI:\s*([\d.]+),\s*([\d.]+)\)")
_HIV_CI_RE = re.compile(r"^Confidence interval((?:\s+\([\d.]+[–-][\d.]+\))+)$")
_MMR_RE = re.compile(r"^Maternal mortality ratio \(MMR\)\d?\s+(\d+)\s+\[(\d+), (\d+)\]$")


def _prepare(pages):
    """Rewrite engine-unfriendly lines; return (pages, MMR record, HIV CIs).

    HIV CIs: Table 14.3 prints "Confidence interval (2.4-3.2) (1.1-1.9) (1.9-2.5)"
    under "Total 15-49" (women, men, total) and "(1.4-2.2)" under the men's
    "Total 15-59"; they are lifted out and attached to the national rows."""
    hiv_ci: dict = {}
    mmr = None
    out = []
    for lines in pages:
        new = []
        table = None
        for l in lines:
            l = _CI_RE.sub(r"[\1, \2]", l)
            if l.startswith("Notes:"):
                l = "Note:" + l[len("Notes:"):]
            if _ABBR_RE.match(l):
                l = "Note: " + l      # "RAMA = ..." legend under a table ends it
            m = re.match(r"^Table (\d+\.\d+(?:\.\d+)?)\s", l)
            if m:
                table = m.group(1)
            m = _HIV_CI_RE.match(l)
            if m and table == "14.3":
                cis = [tuple(float(x) for x in re.split(r"[–-]", c))
                       for c in re.findall(r"\(([^)]*)\)", m.group(1))]
                if len(cis) == 3:
                    hiv_ci.update({("15-49", "female"): cis[0], ("15-49", "male"): cis[1],
                                   ("15-49", "total"): cis[2]})
                elif len(cis) == 1:
                    hiv_ci[("15-59", "male")] = cis[0]
                continue
            if table == "12.5" and (m := _MMR_RE.match(l)):
                mmr = {"topic": "maternal_mortality_ratio",
                       "population": "Live births in the 5-year period preceding the survey",
                       "sex": "female", "age_group": "Total", "breakdown": "total",
                       "breakdown_label": "Total", "breakdown_value": "Total",
                       "geography": "Total country", "value": float(m.group(1)),
                       "unit": "per_100000_live_births", "ci_low": float(m.group(2)),
                       "ci_high": float(m.group(3)), "base_n": None, "flag": "",
                       "table_ref": "Table 12.5", "series_code": "T12.5:mmr"}
            new.append(l)
        out.append(new)
    if mmr is None:
        raise ValueError("Table 12.5 MMR line not found")
    if len(hiv_ci) != 4:
        raise ValueError(f"Table 14.3 confidence intervals not found: {hiv_ci}")
    return out, mmr, hiv_ci


def _men_15_59(r: dict) -> dict | None:
    """Relabel the "Total 15-49" / "50-59" / "Total 15-59" rows of men's tables."""
    v = r["breakdown_value"].replace("–", "-")
    if v not in ("Total 15-49", "50-59", "Total 15-59"):
        return r
    if v == "50-59" and r["table_ref"] in _DROP_50_59:
        return None
    if v != "Total 15-49":
        if r["sex"] != "male":
            raise ValueError(f"{r['table_ref']}: {v} row for sex={r['sex']}")
        r["population"] = r["population"].replace("15-49", "15-59")
    if v.startswith("Total"):
        r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total",
                 geography="Total country", age_group=v.split()[1])
    else:
        r.update(breakdown="age", breakdown_label="Age", geography="Total country",
                 age_group=r["breakdown_value"])
    return r


def parse_records(local_path: str) -> list[dict]:
    pages, mmr, hiv_ci = _prepare(read_pdf_lines(local_path))
    recs: list[dict] = []
    for spec in SPECS:
        for r in parse_table(pages, spec, HEADINGS, WRAPPED):
            if r["table_ref"] in _MEN_15_59 and (r := _men_15_59(r)) is None:
                continue
            if r["breakdown"] == "total" and r["table_ref"] in _DROP_TOTAL:
                continue
            if r["topic"] == "hiv_prevalence" and r["breakdown"] == "total":
                r["ci_low"], r["ci_high"] = hiv_ci[(r["age_group"], r["sex"])]
            recs.append(r)
    return recs + [mmr]


def parse(local_path: str):
    return to_frame(parse_records(local_path), SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"rwanda_dhs_2025": parse}
# Retained source + printed national totals, replayed by tests/test_offline.py.
SOURCE_FILE = ("Rwanda", "rwanda_dhs_2025_final_report.pdf")
CHECKS = {
    ("stunting", "Children under age 5 (de facto, measured)"): 26.8,
    ("wasting", "Children under age 5 (de facto, measured)"): 0.9,
    ("underweight", "Children under age 5 (de facto, measured)"): 6.1,
    ("contraceptive_prevalence_modern", "Currently married women age 15-49"): 64.2,
    ("fp_demand_satisfied_modern", "Currently married women age 15-49"): 82.1,
    ("anc_4plus_visits", "Women age 15-49 with a live birth in the 2 years preceding the survey (most recent birth)"): 77.5,
    ("vaccination_dtp3", "Children age 12-23 months"): 97.5,
    ("health_insurance_coverage", "Men age 15-49"): 88.2,
    ("health_insurance_coverage", "De jure household population"): 86.0,
    ("health_insurance_coverage", "Women age 15-49"): 87.4,
    ("hiv_prevalence", "Women age 15-49 tested for HIV"): 2.8,
    ("hiv_prevalence", "Men age 15-49 tested for HIV"): 1.5,
    ("maternal_mortality_ratio", "Live births in the 5-year period preceding the survey"): 149.0,
}
