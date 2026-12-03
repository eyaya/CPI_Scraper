"""Malawi DHS 2010 final report (NSO Malawi, with ICF Macro) -> tidy health rows.

Official name: "Malawi Demographic and Health Survey 2010" (2010 MDHS), DHS-6.
Fieldwork June - November 2010, so period = 2010, reference_period = "2010".

Source: NSO Malawi's own file on its former website
(www.nsomalawi.mw/images/stories/data_on_line/demography/MDHS2010/
MDHS2010 report.pdf) via its Wayback `id_` capture; see
sources/malawi_dhs_2010.yaml.

Breakdowns: every main table by background characteristics (region = Northern /
Central / Southern), plus the Appendix A district tables ("...: Districts",
slug `district`). The 2010 district tables print 27 districts: Nkhata Bay and
Likoma are combined ("Nkhata Bay and Likoma"). Region sub-headings and region /
national "Total" rows of the district tables are dropped before parsing (they
repeat the main tables). There is no district HIV table in this round.

DHS-6 conventions: delivery, ANC and postnatal tables cover live births (most
recent birth) in the 5 years preceding the survey; ARI care is "sought from a
health facility or provider"; anaemia in women is tabulated separately for
non-pregnant (11.11.1) and pregnant (11.11.2) women -- each its own population.

Module-level workarounds (no engine change):
* Table 9.2 (ANC visits) is printed transposed, by residence only: the "4+"
  visits row is read directly (_anc_by_residence).
* Table 14.5 (HIV) prints "Total 15-49", "50-54" and "Total men 15-54":
  "Total 15-49" is read as the Total and the 15-54 extension dropped.
* Table 16.3 maternal mortality ratio (no CI printed) is read directly (_mmr).
* A few cells print with a stray space inside the parentheses ("(72.9 )");
  they are closed up before parsing.
* Table 11.3 (breastfeeding) is by age in months only, without a Total row: the
  exclusive-breastfeeding column is emitted for every printed age band.

NOT IN THIS ROUND: demand satisfied by modern methods (7.3.1 prints only total
demand satisfied), DPT3/MCV national-schedule "fully vaccinated" (only "all
basic vaccinations"), ORS+zinc (not tabulated), postnatal check for the newborn
(no such table), ANC 8+ visits, health insurance (not asked).
"""
from __future__ import annotations

import re

from .dhs_report import Col, TableSpec, parse_table, read_pdf_lines, to_frame

SURVEY = "Malawi DHS 2010"
PERIOD = "2010"
REFERENCE_PERIOD = "2010"

HEADINGS = {
    "birth size": "size_at_birth",
    "ethnicity": "ethnicity",
    "religion": "religion",
    "employment (past 12 months)": "employment",
    "type of diarrhoea": "diarrhoea_type",
    "age in years": "age",
}
WRAPPED = {"overweight/obese—bmi", "overweight/obese", "not interviewed,", "nkhata bay"}

_WOMEN_5Y = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_BIRTHS_5Y = "Live births in the 5 years preceding the survey"
_LBW = "Live births in the 5 years preceding the survey with a reported birth weight"
_MORT10 = "Births in the 10-year period preceding the survey"
_CMW = "Currently married women age 15-49"
_ARI = "Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey"
_DIA = "Children under age 5 with diarrhoea in the 2 weeks preceding the survey"
_ANTH = "Children under age 5 (de facto, measured)"
_ANC = "Children age 6-59 months tested for anaemia"
_ANW_NP = "Non-pregnant women age 15-49 tested for anaemia"
_ANW_P = "Pregnant women age 15-49 tested for anaemia"
_ITNC = "Children under age 5 who stayed in the household the night before the survey"
_V = "Children age 12-23 months"
_HIV = {"female": "Women age 15-49 tested for HIV", "male": "Men age 15-49 tested for HIV",
        "total": "Women and men age 15-49 tested for HIV"}
_MORT = dict(unit="per_1000_live_births")
_PY = "based on 250-499 unweighted person-years"

# District tables: two-line header "District of ..." / "residence ...". The
# lookahead keeps captions such as "residence, Malawi 2010" from matching.
_DIST = dict(header_end=r"^residence\s+\S", default_breakdown=("district", "District"))


def _spec_set(prefix: str, extra: dict) -> list[TableSpec]:
    """Specs shared by a main table and its Appendix A district table."""
    t = lambda tid: f"{prefix}{tid}"
    k = extra
    return [
        # Any, Any modern, F.ster, M.ster, Pill, IUD, Inj, Impl, M.condom, F.condom, Any trad,
        # Rhythm, Withdrawal, Folk, Not using, Total, N
        TableSpec(t("5.5" if prefix == "" else "5.5.1"), "Current use of contraception by background",
                  17, [Col(0, "contraceptive_prevalence_any", 16),
                       Col(1, "contraceptive_prevalence_modern", 16)],
                  population=_CMW, sex="female", age_group="15-49", **k),
        # Doctor/CO, Nurse/midwife, Patient att., HSA, TBA, Other, No one, Missing, Total,
        # % skilled, N
        TableSpec(t("9.1"), "Antenatal care", 11, [Col(9, "anc_skilled_provider", 10)],
                  population=_WOMEN_5Y, sex="female", age_group="15-49", **k),
        # Public, Private, Home, Other, Missing, Total, % facility, N births
        TableSpec(t("9.5"), "Place of delivery", 8,
                  [Col(6, "facility_delivery", 7)], population=_BIRTHS_5Y, **k),
        # Doctor/CO, Nurse/midwife, Patient att., TBA, Relative, No one, DK, Total, % skilled,
        # % C-section, N births
        TableSpec(t("9.6"), "Assistance during delivery", 11,
                  [Col(8, "skilled_birth_attendance", 10)], population=_BIRTHS_5Y, **k),
        # <4h, 4-23h, 2 days, 3-41 days, DK, No PNC, Total, % in first 2 days, N women
        TableSpec(t("9.7"), "Timing of first postnatal checkup", 9,
                  [Col(7, "postnatal_check_mother_2days", 8)],
                  population=_WOMEN_5Y, sex="female", age_group="15-49", **k),
        # Weight: <2.5, 2.5+, Total, N with weight | % reported | size: v.small, smaller,
        # average+, DK, Total, N births
        TableSpec(t("10.1"), "Child’s weight and size at birth", 11,
                  [Col(0, "low_birth_weight", 3)], population=_LBW, **k),
        # BCG, DPT1-3, Polio0-3, Measles, all basic, none, % card seen, N
        TableSpec(t("10.3"), "Vaccinations by background characteristics", 13,
                  [Col(3, "vaccination_dtp3", 12), Col(8, "vaccination_mcv1", 12),
                   Col(9, "fully_vaccinated_basic", 12)],
                  population=_V, age_group="12-23 months", **k),
        # % ARI, N children, % sought from facility/provider, N with ARI
        TableSpec(t("10.6"), "Prevalence and treatment of symptoms of ARI", 4,
                  [Col(2, "ari_care_sought", 3)], population=_ARI, age_group="0-59 months", **k),
        # Sought, ORS, Increased fluids, ORT or incr., Antibiotic, Antimotility, Zinc, IV,
        # Home remedy, Missing, No treatment, N with diarrhoea
        TableSpec(t("10.10"), "Diarrhoea treatment", 12,
                  [Col(1, "diarrhoea_ors", 11), Col(6, "diarrhoea_zinc", 11)],
                  population=_DIA, age_group="0-59 months", **k),
        # HAZ: <-3, <-2, mean | WHZ: <-3, <-2, >+2, mean | WAZ: <-3, <-2, >+2, mean | N
        TableSpec(t("11.1"), "Nutritional status of children", 12,
                  [Col(1, "stunting", 11), Col(4, "wasting", 11), Col(5, "overweight", 11),
                   Col(8, "underweight", 11)],
                  population=_ANTH, age_group="0-59 months", **k),
        # Any, mild, moderate, severe, N
        TableSpec(t("11.7"), "Prevalence of anaemia in children", 5,
                  [Col(0, "anaemia_children", 4)], population=_ANC, age_group="6-59 months", **k),
        TableSpec(t("11.11.1"), "Prevalence of anaemia in nonpregnant women", 5,
                  [Col(0, "anaemia_women", 4)], population=_ANW_NP, sex="female",
                  age_group="15-49", **k),
        # Any net: >=1, >1, avg | ITN: >=1, >1, avg | LLIN: >=1, >1, avg | N households
        TableSpec(t("12.1"), "Household possession of mosquito nets", 10,
                  [Col(3, "itn_household_ownership", 9)], population="Households", **k),
        # % any, ITN, LLIN, N | in hh with ITN: % ITN, N
        TableSpec(t("12.3"), "Use of mosquito nets by children", 6,
                  [Col(1, "itn_use_children", 3)], population=_ITNC, age_group="0-59 months", **k),
    ]


SPECS = (
    _spec_set("", {})
    + [
        # Unmet (x3), Met (x3), Demand (x3), % satisfied, N  -- no "satisfied by modern"
        # NN, PNN, 1q0, 4q1, 5q0 (row label carries the calendar period, e.g. "0-4 2005-2010")
        TableSpec("8.1", "Early childhood mortality rates", 5,
                  [Col(0, "neonatal_mortality_rate", **_MORT)],
                  population="Births in the 5-year period indicated",
                  header_end=r"^the survey estimated",
                  default_breakdown=("years_preceding_survey", "Years preceding the survey")),
        TableSpec("8.3", "Early childhood mortality rates by socioeconomic", 5,
                  [Col(0, "neonatal_mortality_rate", **_MORT)], population=_MORT10, paren_flag=_PY),
        TableSpec("8.4", "Early childhood mortality rates by demographic", 5,
                  [Col(0, "neonatal_mortality_rate", **_MORT)], population=_MORT10, paren_flag=_PY),
        TableSpec("11.11.2", "Prevalence of anaemia in pregnant women", 5,
                  [Col(0, "anaemia_women", 4)], population=_ANW_P, sex="female", age_group="15-49"),
        # Not bf, Exclusive, +water, +non-milk, +other milk, +complementary, Total,
        # % currently bf, N youngest <2 with mother, % bottle, N all <2
        TableSpec("11.3", "Breastfeeding status by age", 11,
                  [Col(1, "exclusive_breastfeeding", 8)],
                  population="Youngest children under age 2 living with their mother",
                  header_end=r"^Age in months feeding",
                  default_breakdown=("age", "Age in months")),
    ]
    + [TableSpec("14.5", "HIV prevalence by socioeconomic", 6, [Col(i, "hiv_prevalence", i + 1)],
                 population=_HIV[sex], sex=sex, age_group="15-49")
       for i, sex in ((0, "female"), (2, "male"), (4, "total"))]
    + _spec_set("A-", _DIST)
)

_AGE_TOTAL_TABLES = ("14.5",)
_REGIONS = {"Northern", "Central", "Southern"}
_MMR_POP = "Live births in the 7 years preceding the survey"


def _prep(pages: list[list[str]]) -> list[list[str]]:
    """Normalise lines before the engine reads them (see module docstring)."""
    out = []
    for lines in pages:
        toc = sum("...." in l for l in lines) >= 3
        new, tid = [], None
        for s in lines:
            if not toc and s.startswith("Table "):
                m = re.match(r"^Table ([A-]*[\d.]*\d)", s)
                tid = m.group(1) if m else None
            if tid in _AGE_TOTAL_TABLES:
                if s.startswith("Total 15-49 "):
                    s = "Total " + s[len("Total 15-49 "):]
                elif s.startswith(("50-54 ", "Total men 15-54 ")):
                    continue
            if tid and tid.startswith("A-"):   # Appendix A: district tables
                if s.strip() in _REGIONS or s.startswith("Total ") or s.startswith("(Continued"):
                    continue
            new.append(re.sub(r"\((\d[\d.,]*) \)", r"(\g<1>)", s))   # "(72.9 )" -> "(72.9)"
        out.append(new)
    return out


def _last_page(pages, title):
    hits = [pi for pi, p in enumerate(pages)
            if sum("...." in l for l in p) < 3 and any(l.startswith(title) for l in p)]
    if not hits:
        raise ValueError(f"{title!r} not found")
    return pages[hits[-1]]


def _rec(topic, population, slug, blabel, bval, value, unit="percent", base=None,
         table="", code="", sex="total", age_group="Total"):
    return {"topic": topic, "population": population, "sex": sex, "age_group": age_group,
            "breakdown": slug, "breakdown_label": blabel, "breakdown_value": bval,
            "geography": "Total country", "value": value, "unit": unit, "ci_low": None,
            "ci_high": None, "base_n": base, "flag": "", "table_ref": f"Table {table}",
            "series_code": code}


def _anc_by_residence(pages) -> list[dict]:
    """Table 9.2 is transposed (rows = visit categories, columns = Urban, Rural, Total)."""
    lines = _last_page(pages, "Table 9.2 Number of antenatal care visits")
    num = r"([\d,]+(?:\.\d+)?)"
    four = next((re.match(rf"^4\+ {num} {num} {num}$", s) for s in lines
                 if re.match(r"^4\+ ", s)), None)
    nw = next((re.match(rf"^Number of women {num} {num} {num}$", s) for s in lines
               if s.startswith("Number of women ")), None)
    if not (four and nw):
        raise ValueError("Table 9.2: '4+' or 'Number of women' row not found")
    out = []
    for i, lab in enumerate(("Urban", "Rural", "Total")):
        slug, bl = ("total", "Total") if lab == "Total" else ("residence", "Residence")
        out.append(_rec("anc_4plus_visits", _WOMEN_5Y, slug, bl, lab, float(four.group(i + 1)),
                        base=float(nw.group(i + 1).replace(",", "")), table="9.2",
                        code="T9.2:4+", sex="female", age_group="15-49"))
    return out


def _mmr(pages) -> list[dict]:
    lines = _last_page(pages, "Table 16.3 Maternal mortality")
    for s in lines:
        m = re.match(r"^Maternal mortality ratio[a-z]? (\d+)$", s)
        if m:
            return [_rec("maternal_mortality_ratio", _MMR_POP, "total", "Total", "Total",
                         float(m.group(1)), unit="per_100000_live_births", table="16.3",
                         code="T16.3:mmr", sex="female", age_group="15-49")]
    raise ValueError("Table 16.3: MMR row not found")


def parse(local_path: str):
    pages = _prep(read_pdf_lines(local_path))
    recs: list[dict] = []
    for spec in SPECS:
        recs.extend(parse_table(pages, spec, HEADINGS, WRAPPED))
    recs.extend(_anc_by_residence(pages))
    recs.extend(_mmr(pages))
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"malawi_dhs_2010": parse}
SOURCE_FILE = ("Malawi", "malawi_dhs_2010_final_report.pdf")
CHECKS = {
    ("stunting", _ANTH): 47.1,
    ("contraceptive_prevalence_modern", _CMW): 42.2,
    ("contraceptive_prevalence_any", _CMW): 46.1,
    ("skilled_birth_attendance", _BIRTHS_5Y): 71.4,
    ("facility_delivery", _BIRTHS_5Y): 73.2,
    ("anc_skilled_provider", _WOMEN_5Y): 94.7,
    ("anc_4plus_visits", _WOMEN_5Y): 45.5,
    ("postnatal_check_mother_2days", _WOMEN_5Y): 43.0,
    ("hiv_prevalence", _HIV["female"]): 12.9,
    ("hiv_prevalence", _HIV["male"]): 8.1,
    ("hiv_prevalence", _HIV["total"]): 10.6,
    ("anaemia_women", _ANW_P): 37.5,
    ("maternal_mortality_ratio", _MMR_POP): 675.0,
}
