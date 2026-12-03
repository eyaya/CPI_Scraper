"""Malawi DHS 2015-16 final report (NSO Malawi, with ICF) -> tidy health rows.

Official name: "Malawi Demographic and Health Survey 2015-16" (MDHS 2015-16),
DHS-7. Fieldwork October 2015 - February 2016, so period = 2015,
reference_period = "2015/16".

Source: NSO Malawi's own file on its former website
(www.nsomalawi.mw/images/stories/data_on_line/demography/mdhs2015_16/
MDHS 2015-16 Final Report.pdf) via its Wayback `id_` capture; see
sources/malawi_dhs_2015.yaml.

Breakdowns: every main table by background characteristics (region = Northern /
Central / Southern), plus the Appendix A district tables ("...: Districts", 28
districts, slug `district`). In the district tables the region sub-headings and
the region / national "Total" rows are dropped before parsing: they repeat the
main tables' region and national figures (and the national Total would
duplicate the main table's key).

DHS-7 conventions differ from DHS-8: delivery / ANC tables cover live births
(most recent birth) in the 5 years preceding the survey, birth weight is for
the 5 years too, and there are no stillbirth blocks. Vaccination "all age
appropriate vaccinations" is the national-schedule measure ->
fully_vaccinated_national.

Module-level workarounds (no engine change):
* Table 9.2 (ANC visits) is printed transposed, by residence only: the "4+"
  visits row is read directly (_anc_by_residence).
* Tables 14.4 / A-14.3 (HIV) and similar print "Total 15-49", then "50-54" and
  "Total 15-54" rows for men: "Total 15-49" is read as the Total, the 15-54
  extension dropped.
* Table 15.4 maternal mortality ratio is read directly (_mmr).
* Table 11.3 (breastfeeding) is by age in months only, with no Total row: the
  exclusive-breastfeeding column is emitted for every printed age band
  (population: youngest children under age 2 living with their mother).

NOT IN THIS ROUND: health insurance coverage (Tables 3.9.1/3.9.2 print only
employer-based, private commercial and "None" -- no "any insurance" column, and
nothing is derived); ANC 8+ visits (not tabulated); DHS-8-only indicators.
"""
from __future__ import annotations

import re

from .dhs_report import Col, TableSpec, parse_table, read_pdf_lines, to_frame

SURVEY = "Malawi DHS 2015"
PERIOD = "2015"
REFERENCE_PERIOD = "2015/16"

HEADINGS = {
    "birth size": "size_at_birth",
    "ethnic group": "ethnicity",
    "religion": "religion",
    "employment (last 12 months)": "employment",
}
WRAPPED = {"overweight/obese", "not interviewed,", "seventh day adventist/"}

_WOMEN_5Y = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_WOMEN_2Y = "Women age 15-49 with a live birth in the 2 years preceding the survey (most recent birth)"
_BIRTHS_5Y = "Live births in the 5 years preceding the survey"
_NB_2Y = "Most recent live births in the 2 years preceding the survey"
_LBW = "Live births in the 5 years preceding the survey with a reported birth weight"
_MORT10 = "Births in the 10-year period preceding the survey"
_CMW = "Currently married women age 15-49"
_ARI = "Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey"
_DIA = "Children under age 5 with diarrhoea in the 2 weeks preceding the survey"
_ANTH = "Children under age 5 (de facto, measured)"
_ANC = "Children age 6-59 months tested for anaemia"
_ANW = "Women age 15-49 tested for anaemia"
_ITNC = "Children under age 5 who stayed in the household the night before the survey"
_HIV = {"female": "Women age 15-49 tested for HIV", "male": "Men age 15-49 tested for HIV",
        "total": "Women and men age 15-49 tested for HIV"}

_DIST = dict(header_end=r"^(?-i:District)\b", default_breakdown=("district", "District"))


def _spec_set(prefix: str, extra: dict) -> list[TableSpec]:
    """Specs shared by a main table and its Appendix A district table."""
    t = lambda tid: f"{prefix}{tid}"
    k = extra
    return [
        # Any, Any modern, F.ster, M.ster, Pill, IUD, Inj, Impl, M.condom, Other, Any trad,
        # Rhythm, Withdrawal, Other, Not using, Total, N
        TableSpec(t("7.3"), "Current use of contraception", 17,
                  [Col(0, "contraceptive_prevalence_any", 16),
                   Col(1, "contraceptive_prevalence_modern", 16)],
                  population=_CMW, sex="female", age_group="15-49", **k),
        # Unmet (x3), Met (x3), Demand (x3), % satisfied, % satisfied modern, N
        TableSpec(t("7.12.1"), "Need and demand for family planning among currently married", 12,
                  [Col(10, "fp_demand_satisfied_modern", 11)],
                  population=_CMW, sex="female", age_group="15-49", **k),
        # Place: Public, Private, Home, Other, Total, % facility, N births
        TableSpec(t("9.5"), "Place of delivery", 7,
                  [Col(5, "facility_delivery", 6)], population=_BIRTHS_5Y, **k),
        # Doctor/CO/MA, Nurse/midwife, Patient att., TBA, Relative/other, No one, Total,
        # % skilled, N births
        TableSpec(t("9.6"), "Assistance during delivery", 9,
                  [Col(7, "skilled_birth_attendance", 8)], population=_BIRTHS_5Y, **k),
        # <4h, 4-23h, 1-2d, 3-6d, 7-41d, DK, No PNC, Total, % PNC in 2 days, N women
        TableSpec(t("9.9"), "Timing of first postnatal check for the mother", 10,
                  [Col(8, "postnatal_check_mother_2days", 9)],
                  population=_WOMEN_2Y, sex="female", age_group="15-49", **k),
        # <1h, 1-3h, 4-23h, 1-2d, 3-6d, DK, No PNC, Total, % PNC in 2 days, N births
        TableSpec(t("9.11"), "Timing of first postnatal check for the newborn", 10,
                  [Col(8, "postnatal_check_newborn_2days", 9)], population=_NB_2Y, **k),
        # Very small, smaller, average+, DK, Total, % reported weight, N, % <2.5 kg, N
        TableSpec(t("10.1"), "Child’s size and weight at birth", 9,
                  [Col(7, "low_birth_weight", 8)], population=_LBW, **k),
        # BCG, DPT1-3, OPV0-3, PCV1-3, Rota1-2, Measles1, all basic, all age-appropriate,
        # none, N(12-23m) | Measles2, all age-appropriate (24-35m), N(24-35m)
        TableSpec(t("10.3"), "Vaccinations", 21,
                  [Col(3, "vaccination_dtp3", 17), Col(13, "vaccination_mcv1", 17),
                   Col(14, "fully_vaccinated_basic", 17), Col(15, "fully_vaccinated_national", 17)],
                  population="Children age 12-23 months", age_group="12-23 months", **k),
        # ORS, RHF, ORS or RHF, Zinc, ORS+zinc, ORS or incr. fluids, ORT, ORT+CF, Antibiotic,
        # Antimotility, IV, Home remedy, DK, No treatment, N with diarrhoea
        TableSpec(t("10.9"), "Oral rehydration therapy, zinc", 15,
                  [Col(0, "diarrhoea_ors", 14), Col(3, "diarrhoea_zinc", 14),
                   Col(4, "diarrhoea_ors_zinc", 14)],
                  population=_DIA, age_group="0-59 months", **k),
        # HAZ: <-3, <-2, mean, N | WHZ: <-3, <-2, >+2, mean, N | WAZ: <-3, <-2, >+2, mean, N
        TableSpec(t("11.1"), "Nutritional status of children", 14,
                  [Col(1, "stunting", 3), Col(5, "wasting", 8), Col(6, "overweight", 8),
                   Col(10, "underweight", 13)],
                  population=_ANTH, age_group="0-59 months", **k),
        # Any, mild, moderate, severe, N
        TableSpec(t("11.7"), "Prevalence of anaemia in children", 5,
                  [Col(0, "anaemia_children", 4)], population=_ANC, age_group="6-59 months", **k),
        TableSpec(t("11.12"), "Prevalence of anaemia in women", 5,
                  [Col(0, "anaemia_women", 4)], population=_ANW, sex="female",
                  age_group="15-49", **k),
        # % any, ITN, LLIN; avg any, ITN, LLIN; N hh; per-2 any, ITN, LLIN; N hh
        TableSpec(t("12.1"), "Household possession of mosquito nets", 11,
                  [Col(1, "itn_household_ownership", 6)], population="Households", **k),
        # % any, ITN, LLIN, ITN or IRS, N | in hh with ITN: % ITN, N
        TableSpec(t("12.8"), "Use of mosquito nets by children", 7,
                  [Col(1, "itn_use_children", 4)], population=_ITNC, age_group="0-59 months", **k),
    ]


def _hiv(tid: str, title: str, extra: dict) -> list[TableSpec]:
    # Women: %, N | Men: %, N | Total: %, N
    return [TableSpec(tid, title, 6, [Col(i, "hiv_prevalence", i + 1)], population=_HIV[sex],
                      sex=sex, age_group="15-49", **extra)
            for i, sex in ((0, "female"), (2, "male"), (4, "total"))]


SPECS = (
    _spec_set("", {})
    + [
        # Doctor/CO/MA, Nurse/midwife, Patient att., HSA, TBA, No ANC, Total, % skilled, N
        TableSpec("9.1", "Antenatal care", 9, [Col(7, "anc_skilled_provider", 8)],
                  population=_WOMEN_5Y, sex="female", age_group="15-49"),
        # Same plus "Other" before No ANC (10 columns)
        TableSpec("A-9.1", "Antenatal care: Districts", 10, [Col(8, "anc_skilled_provider", 9)],
                  population=_WOMEN_5Y, sex="female", age_group="15-49", **_DIST),
        # NN, PNN, 1q0, 4q1, 5q0
        TableSpec("8.1", "Early childhood mortality rates", 5,
                  [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
                  population="Births in the 5-year period indicated",
                  header_end=r"^survey \(NN\)",
                  default_breakdown=("years_preceding_survey", "Years preceding the survey")),
        TableSpec("8.2", "Early childhood mortality rates according to socioeconomic", 5,
                  [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
                  population=_MORT10, paren_flag="based on 250-499 unweighted person-years"),
        TableSpec("8.3", "Early childhood mortality rates according to demographic", 5,
                  [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
                  population=_MORT10, paren_flag="based on 250-499 unweighted person-years"),
        TableSpec("A-8.2", "Early childhood mortality rates: Districts", 5,
                  [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
                  population=_MORT10, paren_flag="based on 250-499 unweighted person-years",
                  **_DIST),
        # % ARI, N, % care sought, % same/next day, N with ARI (district table has no care)
        TableSpec("10.5", "Prevalence and treatment of symptoms of ARI", 5,
                  [Col(2, "ari_care_sought", 4)], population=_ARI, age_group="0-59 months"),
        # Not bf, Exclusive, +water, +non-milk, +other milk, +complementary, Total,
        # % currently bf, N youngest <2 with mother, % bottle, N all <2
        TableSpec("11.3", "Breastfeeding status according to age", 11,
                  [Col(1, "exclusive_breastfeeding", 8)],
                  population="Youngest children under age 2 living with their mother",
                  header_end=r"^months feeding",
                  default_breakdown=("age", "Age in months")),
    ]
    + _spec_set("A-", _DIST)
    + _hiv("14.4", "HIV prevalence according to socioeconomic", {})
    + _hiv("A-14.3", "HIV prevalence: Districts", _DIST)
)

# Tables printing "Total 15-49" + "50-54" + "Total 15-54" rows.
_AGE_TOTAL_TABLES = ("14.4", "A-14.3")
_REGIONS = {"Northern", "Central", "Southern"}
_MMR_POP = "Live births in the 7 years preceding the survey"
_ANC_POP = _WOMEN_5Y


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
                elif s.startswith(("50-54 ", "Total 15-54 ")):
                    continue
            if tid and tid.startswith("A-"):   # Appendix A: district tables
                if s.strip() in _REGIONS or s.startswith("Total ") or s.startswith("(Continued"):
                    continue
            new.append(s)
        out.append(new)
    return out


def _last_page(pages, title):
    hits = [pi for pi, p in enumerate(pages)
            if sum("...." in l for l in p) < 3 and any(l.startswith(title) for l in p)]
    if not hits:
        raise ValueError(f"{title!r} not found")
    return pages[hits[-1]]


def _rec(topic, population, slug, blabel, bval, value, unit="percent", lo=None, hi=None,
         base=None, table="", code="", sex="total", age_group="Total"):
    return {"topic": topic, "population": population, "sex": sex, "age_group": age_group,
            "breakdown": slug, "breakdown_label": blabel, "breakdown_value": bval,
            "geography": "Total country", "value": value, "unit": unit, "ci_low": lo,
            "ci_high": hi, "base_n": base, "flag": "", "table_ref": f"Table {table}",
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
        out.append(_rec("anc_4plus_visits", _ANC_POP, slug, bl, lab, float(four.group(i + 1)),
                        base=float(nw.group(i + 1).replace(",", "")), table="9.2",
                        code="T9.2:4+", sex="female", age_group="15-49"))
    return out


def _mmr(pages) -> list[dict]:
    lines = _last_page(pages, "Table 15.4 Maternal mortality")
    for s in lines:
        m = re.match(r"^Maternal mortality ratio \(MMR\)\d? (\d+) \(CI: (\d+)-(\d+)\)$", s)
        if m:
            return [_rec("maternal_mortality_ratio", _MMR_POP, "total", "Total", "Total",
                         float(m.group(1)), unit="per_100000_live_births",
                         lo=float(m.group(2)), hi=float(m.group(3)), table="15.4",
                         code="T15.4:mmr", sex="female", age_group="15-49")]
    raise ValueError("Table 15.4: MMR row not found")


def parse(local_path: str):
    pages = _prep(read_pdf_lines(local_path))
    recs: list[dict] = []
    for spec in SPECS:
        recs.extend(parse_table(pages, spec, HEADINGS, WRAPPED))
    recs.extend(_anc_by_residence(pages))
    recs.extend(_mmr(pages))
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"malawi_dhs_2015": parse}
SOURCE_FILE = ("Malawi", "malawi_dhs_2015_final_report.pdf")
CHECKS = {
    ("stunting", _ANTH): 37.1,
    ("wasting", _ANTH): 2.7,
    ("underweight", _ANTH): 11.7,
    ("contraceptive_prevalence_modern", _CMW): 58.1,
    ("fp_demand_satisfied_modern", _CMW): 74.6,
    ("vaccination_dtp3", "Children age 12-23 months"): 93.0,
    ("fully_vaccinated_basic", "Children age 12-23 months"): 75.8,
    ("skilled_birth_attendance", _BIRTHS_5Y): 89.8,
    ("facility_delivery", _BIRTHS_5Y): 91.4,
    ("anc_4plus_visits", _ANC_POP): 50.6,
    ("anaemia_children", _ANC): 62.6,
    ("anaemia_women", _ANW): 32.7,
    ("itn_household_ownership", "Households"): 56.9,
    ("hiv_prevalence", _HIV["female"]): 10.8,
    ("hiv_prevalence", _HIV["male"]): 6.4,
    ("hiv_prevalence", _HIV["total"]): 8.8,
    ("maternal_mortality_ratio", _MMR_POP): 439.0,
}
