"""Rwanda DHS 2019-20 final report (NISR, with MoH and ICF) -> tidy health rows.

Source: "Rwanda Demographic and Health Survey 2019-20 Final Report" (2019-20
RDHS, the sixth RDHS / "RDHS-VI"), NISR's own file
(statistics.gov.rw/sites/default/files/documents/2025-01/Rwanda DHS 2019-20_FINAL REPORT_N.pdf;
see sources/rwanda_dhs_2019.yaml). Fieldwork 9 November 2019 - July 2020
(suspended April-June 2020 for COVID-19), so period = 2019, reference_period =
"2019/20". DHS-7 layout.

Geography: 5 provinces printed under "Province" as City of Kigali, South,
West, North, East -> breakdown `region` (labels as printed). Appendix D prints
by the 30 districts: D.4 CPR, D.5 10-year neonatal mortality, D.6 child
nutrition, D.9 children under ITN -> breakdown `district`.

NOT IN THIS ROUND'S REPORT: HIV prevalence (blood was tested, but the final
report carries no HIV prevalence chapter: results were released separately);
ANC 8+ (DHS-7 tables stop at 4+); postnatal checks among stillbirths (DHS-7
covers live births only). ANC 4+ (Table 9.2) is printed by residence only.
"Fully vaccinated according to the national schedule" is the report's "all
age-appropriate vaccinations" column (topic fully_vaccinated_national).

Workarounds kept in this module (the shared engine is unchanged):
* Table 9.2 is transposed (rows = visit counts, columns = Urban/Rural/Total):
  its "4+" line is read directly.
* MMR (Table 14.5) is a 4-line summary: the MMR line ("203 125 281", estimate
  and 95% CI as -2SE/+2SE) is read directly.
* Table 11.3 (breastfeeding by age) has no background breakdown: the 0-1, 2-3,
  4-5 month rows are kept as age rows and the 0-5 row is the national figure.
* Men's Table 3.9.2 ends "Total 15-49", "50-59", "Total 15-59": the first is
  the national row, the other two are men age 15-59.
* Footnote legends "1 RAMA: ..." and "Notes:" are turned into "Note:" lines
  so they end the table.
* A national total printed by more than one table (district tables) is kept
  from the main table only.
* Table 8.3's "Birth size" rows are for the 5-year period (footnote 3), not
  the table's 10-year period: dropped.

Indices are 0-based among the row's numeric columns; each comment lists the
printed header order.
"""
from __future__ import annotations

import re

from .dhs_report import Col, TableSpec, parse_table, read_pdf_lines, to_frame

SURVEY = "Rwanda DHS 2019"
REFERENCE_PERIOD = "2019/20"
PERIOD = "2019"

HEADINGS = {"province": "region", "district": "district", "birth size": "size_at_birth",
            "cigarette use": "smoking_status"}
WRAPPED = {"normal (bmi 18.5-", "overweight/obese",   # mother's BMI labels in 11.1
           "does not smoke"}                           # 11.11

_WOMEN_5Y = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_WOMEN_2Y = "Women age 15-49 with a live birth in the 2 years preceding the survey (most recent birth)"
_CPR = {
    "CURRENTLY MARRIED WOMEN": "Currently married women age 15-49",
    "SEXUALLY ACTIVE UNMARRIED WOMEN": "Sexually active unmarried women age 15-49",
}
_DISTRICT = ("district", "District")

SPECS = [
    # RAMA/RSSB, Employer, Mutuelle, Private, MMI, None, Any, N women
    TableSpec("3.9.1", "Health insurance coverage: Women", 8,
              [Col(6, "health_insurance_coverage", 7)],
              population="Women age 15-49", sex="female", age_group="15-49"),
    # RAMA/RSSB, Employer, Mutuelle, Private, MMI, Other, None, Any, N men
    TableSpec("3.9.2", "Health insurance coverage: Men", 9,
              [Col(7, "health_insurance_coverage", 8)],
              population="Men age 15-49", sex="male", age_group="15-49"),
    # Any, Any modern, F.ster, M.ster, Pill, IUD, Inj, Impl, M.condom, F.condom, EC, SDM, LAM,
    # Any trad, Rhythm, Withdrawal, Other, Not using, Total, N
    TableSpec("7.4", "Current use of contraception according to background", 20,
              [Col(0, "contraceptive_prevalence_any", 19),
               Col(1, "contraceptive_prevalence_modern", 19)],
              sections=_CPR, sex="female", age_group="15-49"),
    # Unmet (spacing, limiting, total), Met (x3), Demand (x3), N, % satisfied, % satisfied modern
    TableSpec("7.13.1", "Need and demand for family planning among currently married", 12,
              [Col(11, "fp_demand_satisfied_modern", 9)],
              population="Currently married women age 15-49", sex="female", age_group="15-49"),
    # NN, PNN, 1q0, 4q1, 5q0 (no CI printed)
    TableSpec("8.1", "Early childhood mortality rates", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 5-year period indicated",
              header_end=r"^the survey\b",
              default_breakdown=("years_preceding_survey", "Years preceding the survey")),
    TableSpec("8.2", "Five-year early childhood mortality rates", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 5-year period preceding the survey"),
    TableSpec("8.3", "Ten-year early childhood mortality rates", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 10-year period preceding the survey",
              paren_flag="based on 250-499 unweighted children"),
    # Doctor, Nurse/midwife, Auxiliary midwife, No ANC, Total, % skilled, N women
    TableSpec("9.1", "Antenatal care", 7,
              [Col(5, "anc_skilled_provider", 6)],
              population=_WOMEN_5Y, sex="female", age_group="15-49"),
    # Public, Private, Home, Other, Total, % in facility, N births
    TableSpec("9.5", "Place of delivery", 7,
              [Col(5, "facility_delivery", 6)],
              population="Live births in the 5 years preceding the survey"),
    # Doctor, Nurse/midwife, Aux. midwife, CHW, CHW mother & child, Other, No one, Total,
    # % skilled, % skin-to-skin, N births
    TableSpec("9.6", "Assistance during delivery", 11,
              [Col(8, "skilled_birth_attendance", 10)],
              population="Live births in the 5 years preceding the survey"),
    # <4h, 4-23h, 1-2d, 3-6d, 7-41d, DK, No PNC, Total, % PNC in 2 days, N women
    TableSpec("9.9", "Timing of first postnatal check for the mother", 10,
              [Col(8, "postnatal_check_mother_2days", 9)],
              population=_WOMEN_2Y, sex="female", age_group="15-49"),
    # <1h, 1-3h, 4-23h, 1-2d, 3-6d, DK, No PNC, Total, % PNC in 2 days, N births
    TableSpec("9.11", "Timing of first postnatal check for the newborn", 10,
              [Col(8, "postnatal_check_newborn_2days", 9)],
              population="Most recent live births in the 2 years preceding the survey"),
    # Size: very small, smaller, average+, DK, Total; % with reported weight, N births;
    # % < 2.5 kg, N births with reported weight
    TableSpec("10.1", "Child", 9,
              [Col(7, "low_birth_weight", 8)],
              population="Live births in the 5 years preceding the survey with a reported birth weight"),
    # BCG, DPT-HepB-Hib 1-3, OPV 0-3, IPV, PCV 1-3, Rota 1-2, MR1, all basic, all age-appropriate,
    # none, N(12-23m) | MR2, all age-appropriate (24-35m), N(24-35m)
    TableSpec("10.3", "Vaccinations by background characteristics", 22,
              [Col(3, "vaccination_dtp3", 18), Col(14, "vaccination_mcv1", 18),
               Col(15, "fully_vaccinated_basic", 18), Col(16, "fully_vaccinated_national", 18)],
              population="Children age 12-23 months", age_group="12-23 months"),
    # % ARI symptoms, N children, % care sought, % same/next day, N with ARI
    TableSpec("10.5", "Prevalence and treatment of symptoms of ARI", 5,
              [Col(2, "ari_care_sought", 4)],
              population="Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # ORS, RHF, ORS or RHF, Zinc, ORS+zinc, ORS or fluids, ORT, CF+ORT, Antibiotic, Antimotility,
    # IV, Home remedy, No treatment, N with diarrhoea
    TableSpec("10.10", "Oral rehydration therapy, zinc", 14,
              [Col(0, "diarrhoea_ors", 13), Col(3, "diarrhoea_zinc", 13),
               Col(4, "diarrhoea_ors_zinc", 13)],
              population="Children under age 5 with diarrhoea in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # HAZ: <-3, <-2, mean, N | WHZ: <-3, <-2, >+2, mean, N | WAZ: <-3, <-2, >+2, mean, N
    TableSpec("11.1", "Nutritional status of children", 14,
              [Col(1, "stunting", 3), Col(5, "wasting", 8), Col(6, "overweight", 8),
               Col(10, "underweight", 13)],
              population="Children under age 5 (de facto, measured)", age_group="0-59 months"),
    # Not bf, Exclusive, +water, +non-milk, +other milk, +complementary, Total, % currently bf,
    # N youngest living with mother, % bottle, N all children
    TableSpec("11.3", "Breastfeeding status by age", 11,
              [Col(1, "exclusive_breastfeeding", 8)],
              population="Youngest children age 0-5 months living with their mother",
              header_end=r"^months\b", default_breakdown=("age", "Age in months")),
    # Any, mild, moderate, severe, N
    TableSpec("11.8", "Prevalence of anemia in children", 5,
              [Col(0, "anaemia_children", 4)],
              population="Children age 6-59 months tested for anaemia", age_group="6-59 months"),
    TableSpec("11.11", "Prevalence of anemia in women", 5,
              [Col(0, "anaemia_women", 4)],
              population="Women age 15-49 tested for anaemia", sex="female", age_group="15-49"),
    # % any net, % ITN, avg nets, avg ITNs, N hh, % 1 net/2 persons any, ITN, N hh
    TableSpec("12.1", "Household possession of mosquito nets", 8,
              [Col(1, "itn_household_ownership", 4)], population="Households"),
    # % any net, % ITN, N children | in hh with ITN: % ITN, N
    TableSpec("12.7", "Use of mosquito nets by children", 5,
              [Col(1, "itn_use_children", 2)],
              population="Children under age 5 who stayed in the household the night before the survey",
              age_group="0-59 months"),
    # ---- Appendix D: by district (30 districts, no group heading) ----
    TableSpec("D.4", "Current use of contraception", 20,
              [Col(0, "contraceptive_prevalence_any", 19),
               Col(1, "contraceptive_prevalence_modern", 19)],
              population="Currently married women age 15-49", sex="female", age_group="15-49",
              header_end=r"^district\b", default_breakdown=_DISTRICT),
    TableSpec("D.5", "Ten-year early childhood mortality rates", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 10-year period preceding the survey",
              header_end=r"^district\b", default_breakdown=_DISTRICT),
    TableSpec("D.6", "Nutritional status of children", 14,
              [Col(1, "stunting", 3), Col(5, "wasting", 8), Col(6, "overweight", 8),
               Col(10, "underweight", 13)],
              population="Children under age 5 (de facto, measured)", age_group="0-59 months",
              header_end=r"^district\b", default_breakdown=_DISTRICT),
    TableSpec("D.9", "Use of mosquito nets by children", 5,
              [Col(1, "itn_use_children", 2)],
              population="Children under age 5 who stayed in the household the night before the survey",
              age_group="0-59 months", header_end=r"^district\b", default_breakdown=_DISTRICT),
]

_DROP_TOTAL = {"Table D.4", "Table D.5", "Table D.6", "Table D.9"}
_MEN_15_59 = {"Table 3.9.2"}
_EBF_AGES = {"0-1", "2-3", "4-5"}

_LEGEND_RE = re.compile(r"^\d?\s?[A-Z]{2,6}[:=] [A-Z]")
_MMR_RE = re.compile(r"^Maternal mortality ratio \(MMR\)\d?\s+(\d+)\s+(\d+)\s+(\d+)$")
_ANC4_RE = re.compile(r"^4\+ ([\d.]+) ([\d.]+) ([\d.]+)$")


def _rec(topic, population, value, table_ref, code, unit="percent", sex="total",
         age_group="Total", breakdown=None, ci=(None, None)):
    slug, label, val = breakdown or ("total", "Total", "Total")
    return {"topic": topic, "population": population, "sex": sex, "age_group": age_group,
            "breakdown": slug, "breakdown_label": label, "breakdown_value": val,
            "geography": "Total country", "value": value, "unit": unit,
            "ci_low": ci[0], "ci_high": ci[1], "base_n": None, "flag": "",
            "table_ref": table_ref, "series_code": code}


def _prepare(pages):
    """Rewrite legend lines; read the MMR and ANC 4+ lines directly."""
    extra = []
    out = []
    for lines in pages:
        new, table = [], None
        for l in lines:
            if l.startswith("Notes:"):
                l = "Note:" + l[len("Notes:"):]
            if _LEGEND_RE.match(l):
                l = "Note: " + l          # "1 RAMA: Rwandaise ..." legend ends a table
            m = re.match(r"^Table (\d+\.\d+(?:\.\d+)?)\s", l)
            if m:
                table = m.group(1)
            if table == "14.5" and (m := _MMR_RE.match(l)):
                extra.append(_rec("maternal_mortality_ratio",
                                  "Live births in the 5-year period preceding the survey",
                                  float(m.group(1)), "Table 14.5", "T14.5:mmr",
                                  unit="per_100000_live_births", sex="female",
                                  ci=(float(m.group(2)), float(m.group(3)))))
            if table == "9.2" and (m := _ANC4_RE.match(l)):
                u, r, t = (float(x) for x in m.groups())
                for v, bd in ((u, ("residence", "Residence", "Urban")),
                              (r, ("residence", "Residence", "Rural")), (t, None)):
                    extra.append(_rec("anc_4plus_visits", _WOMEN_5Y, v, "Table 9.2", "T9.2:4+",
                                      sex="female", age_group="15-49", breakdown=bd))
            new.append(l)
        out.append(new)
    topics = sorted(r["topic"] for r in extra)
    if topics != ["anc_4plus_visits"] * 3 + ["maternal_mortality_ratio"]:
        raise ValueError(f"Table 9.2 / 14.5 direct reads failed: {topics}")
    return out, extra


def _men_15_59(r: dict) -> dict:
    v = r["breakdown_value"].replace("–", "-")
    if v not in ("Total 15-49", "50-59", "Total 15-59"):
        return r
    if v != "Total 15-49":
        r["population"] = r["population"].replace("15-49", "15-59")
    if v.startswith("Total"):
        r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total",
                 geography="Total country", age_group=v.split()[1])
    else:
        r.update(breakdown="age", breakdown_label="Age", geography="Total country",
                 age_group=r["breakdown_value"])
    return r


def parse_records(local_path: str) -> list[dict]:
    pages, extra = _prepare(read_pdf_lines(local_path))
    recs: list[dict] = []
    for spec in SPECS:
        for r in parse_table(pages, spec, HEADINGS, WRAPPED):
            if r["table_ref"] in _MEN_15_59:
                r = _men_15_59(r)
            if r["table_ref"] == "Table 11.3":
                if r["breakdown_value"] == "0-5":
                    r.update(breakdown="total", breakdown_label="Total",
                             breakdown_value="Total", age_group="0-5 months")
                elif r["breakdown_value"] not in _EBF_AGES:
                    continue
            if r["table_ref"] == "Table 8.3" and r["breakdown"] == "size_at_birth":
                continue         # 5-year rates (footnote 3) in a 10-year table
            if r["breakdown"] == "total" and r["table_ref"] in _DROP_TOTAL:
                continue
            recs.append(r)
    return recs + extra


def parse(local_path: str):
    return to_frame(parse_records(local_path), SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"rwanda_dhs_2019": parse}
# Retained source + printed national totals, replayed by tests/test_offline.py.
SOURCE_FILE = ("Rwanda", "rwanda_dhs_2019_final_report.pdf")
CHECKS = {
    ("stunting", "Children under age 5 (de facto, measured)"): 33.1,
    ("underweight", "Children under age 5 (de facto, measured)"): 7.7,
    ("contraceptive_prevalence_modern", "Currently married women age 15-49"): 58.4,
    ("exclusive_breastfeeding", "Youngest children age 0-5 months living with their mother"): 80.9,
    ("anc_4plus_visits", _WOMEN_5Y): 47.2,
    ("itn_use_children", "Children under age 5 who stayed in the household the night before the survey"): 55.6,
    ("maternal_mortality_ratio", "Live births in the 5-year period preceding the survey"): 203.0,
    ("neonatal_mortality_rate", "Births in the 5-year period preceding the survey"): 19.0,
}
