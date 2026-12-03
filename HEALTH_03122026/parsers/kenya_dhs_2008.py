"""Kenya DHS 2008-09 final report (KNBS, with ICF Macro) -> tidy health rows.

Official name: "Kenya Demographic and Health Survey 2008-09" (2008-09 KDHS,
DHS-5). Source: KNBS's own file (knbs.or.ke/wp-content/uploads/2024/05/
2008-Kenya-Demographic-and-Health-Survey-KDHS-2008.pdf; see
sources/kenya_dhs_2008.yaml). Fieldwork 13 November 2008 - late February
2009, so period = 2008, reference_period = "2008/09".

GEOGRAPHY: the report predates the 2010 constitution's counties and prints
only the 8 provinces (heading "Province"), so provinces -> breakdown `region`.

NOT IN THIS ROUND (or not machine-readable here):
* CPR any/modern: Table 5.x (current use by background characteristics) is
  printed rotated and transposed (characteristics as columns); not parsed.
* Demand satisfied by MODERN methods: Table 7.3 prints only "percentage of
  demand satisfied" (any method).
* ANC 4+ visits: Table 9.3 is by residence only, with characteristics as
  columns, set inside body text.
* PNC within 2 days: Table 9.9 prints only the timing distribution (<4h,
  4-23h, 2 days, ...), no "within 2 days" column; summing would be derived.
* ORS+zinc, newborn PNC, fully vaccinated (national), ANC 8+, health
  insurance, anaemia: not tabulated in this round.
HIV prevalence IS in this round (Tables 14.3 by age, 14.5 by socioeconomic
characteristics; women, men and total as three populations). Maternal
mortality ratio is read from Table 17.3 ("ratio ... 488", 10 years before the
survey) with the 95% interval printed in the chapter text (333 to 643).

Column positions below were read off each table's printed header and checked
against a data row; indices are 0-based among the numeric columns.
"""
from __future__ import annotations

import re

from .dhs_report import Col, TableSpec, parse_table, read_pdf_lines, to_frame

SURVEY = "Kenya DHS 2008"
REFERENCE_PERIOD = "2008/09"
PERIOD = "2008"

HEADINGS = {
    "province": "region",
    "type of diarrhoea": "diarrhoea_type",
    "birth size": "size_at_birth",
    "age in years": "age",
    "ethnicity": "ethnicity",
    "religion": "religion",
    "employment (last 12 months)": "employment",
}
WRAPPED = {"primary", "wood/straw/dung/other", "overweight/obese", "smokes cigarettes/"}

_BIRTHS_5Y = "Live births in the 5 years preceding the survey"
_WOMEN_5Y = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_LBW = "Live births in the 5 years preceding the survey with a reported birth weight"
_CH1223 = "Children age 12-23 months"
_ARI = "Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey"
_DIAR = "Children under age 5 with diarrhoea in the 2 weeks preceding the survey"
_NUT = "Children under age 5 (de facto, measured)"
_EBF = "Youngest children under age 3 living with their mother"
_HH = "Households"
_ITN_CH = "Children under age 5 who stayed in the household the night before the survey"
_HIV_W = "Women age 15-49 tested for HIV"
_HIV_M = "Men age 15-49 tested for HIV"
_HIV_T = "Women and men age 15-49 tested for HIV"
_MMR_POP = "Live births in the 10 years preceding the survey"

_F = dict(sex="female", age_group="15-49")
_NMR = [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")]
_EXPO = "based on 250-499 unweighted months of exposure"


def _hiv(table, title, **kw):
    """Women / Men / Total columns are three populations: one spec each."""
    return [TableSpec(table, title, 6, [Col(i, "hiv_prevalence", i + 1)], population=pop,
                      sex=sex, age_group="15-49", **kw)
            for i, pop, sex in ((0, _HIV_W, "female"), (2, _HIV_M, "male"), (4, _HIV_T, "total"))]


SPECS = [
    # Years preceding survey (label incl. calendar years): NN, PNN, 1q0, 4q1, 5q0
    TableSpec("8.1", "Early childhood mortality rates", 5, _NMR,
              population="Births in the 5-year period indicated", header_end=r"^the survey\b",
              default_breakdown=("years_preceding_survey", "Years preceding the survey")),
    # 10-year rates, no Total row: 8.2 socioeconomic, 8.3 demographic characteristics
    TableSpec("8.2", "Early childhood mortality rates by socioeconomic", 5, _NMR,
              population="Births in the 10-year period preceding the survey",
              header_end=r"^characteristics?\b", paren_flag=_EXPO),
    TableSpec("8.3", "Early childhood mortality rates by demographic", 5, _NMR,
              population="Births in the 10-year period preceding the survey", paren_flag=_EXPO),
    # Doctor, Nurse/midwife, CHW, TBA, Other, No one, Missing, Total, % skilled, N women
    TableSpec("9.1", "Antenatal care", 10, [Col(8, "anc_skilled_provider", 9)],
              population=_WOMEN_5Y, **_F),
    # Public, Private, Home, En route, Other/missing, Total, % in facility, N births
    TableSpec("9.6", "Place of delivery", 8, [Col(6, "facility_delivery", 7)], population=_BIRTHS_5Y),
    # Doctor, Nurse/midwife, Other HW, TBA, Relative/other, No one, DK, Total, % skilled,
    # % C-section, N births
    TableSpec("9.8", "Assistance during delivery", 11, [Col(8, "skilled_birth_attendance", 10)],
              population=_BIRTHS_5Y),
    # Reported weight: <2.5 kg, 2.5+, Total, N with weight | % with reported weight; size:
    # very small, smaller, average+, DK, Total, N births
    TableSpec("10.1", "Child", 11, [Col(0, "low_birth_weight", 3)], population=_LBW),
    # BCG, DPT-HepB-Hib 1-3, Polio 0-3, Measles, All basic, Yellow fever, None, % card, N
    TableSpec("10.3", "Vaccinations by background", 14,
              [Col(3, "vaccination_dtp3", 13), Col(8, "vaccination_mcv1", 13),
               Col(9, "fully_vaccinated_basic", 13)], population=_CH1223, age_group="12-23 months"),
    # % ARI, N children | % advice/treatment from facility or provider, % antibiotics, N with ARI
    TableSpec("10.4", "Prevalence and treatment of symptoms of ARI", 5,
              [Col(2, "ari_care_sought", 4)], population=_ARI, age_group="0-59 months"),
    # % care sought, ORS packets, homemade, either, increased, ORT or increased, antibiotic,
    # antimotility, zinc, IV, home remedy, no treatment, N
    TableSpec("10.7", "Diarrhoea treatment", 13,
              [Col(1, "diarrhoea_ors", 12), Col(8, "diarrhoea_zinc", 12)],
              population=_DIAR, age_group="0-59 months"),
    # HAZ: <-3, <-2, mean | WHZ: <-3, <-2, >+2, mean | WAZ: <-3, <-2, >+2, mean | N children
    TableSpec("11.1", "Nutritional status of children", 12,
              [Col(1, "stunting", 11), Col(4, "wasting", 11), Col(5, "overweight", 11),
               Col(8, "underweight", 11)], population=_NUT, age_group="0-59 months"),
    # Not bf, Exclusive, +water, +non-milk, +other milk, +complementary, Total, % currently bf,
    # N youngest, % bottle, N all  (by age in months only)
    TableSpec("11.4", "Breastfeeding status by age", 11, [Col(1, "exclusive_breastfeeding", 8)],
              population=_EBF, header_end=r"^Age in months\b",
              default_breakdown=("age", "Age in months")),
    # Any net: % >=1, % >1, avg | ever-treated: x3 | ITN: % >=1, % >1, avg | N households
    TableSpec("12.1", "Ownership of mosquito nets", 10,
              [Col(6, "itn_household_ownership", 9)], population=_HH),
    # % any net, % ever-treated, % ITN, N children
    TableSpec("12.2", "Use of mosquito nets by children", 4,
              [Col(2, "itn_use_children", 3)], population=_ITN_CH, age_group="0-59 months"),
    # Women %, N | Men %, N | Total %, N
    *_hiv("14.3", "HIV prevalence by age", header_end=r"^Age\b",
          default_breakdown=("age", "Age")),
    *_hiv("14.5", "HIV prevalence by socioeconomic"),
]

_MARGIN = {"•", "|"}


def _clean_pages(pages: list[list[str]]) -> list[list[str]]:
    out = []
    for lines in pages:
        keep = []
        for line in lines:
            s = line.strip()
            if s in _MARGIN:
                continue
            s = re.sub(r"^•\s*(?=Table\s)", "", s)
            s = re.sub(r"(?<!\S)–(?=\d)", "-", s)
            s = re.sub(r"^Notes:", "Note:", s)
            if s.startswith("Total men 15-54"):    # men 15-54 is another population
                continue
            s = re.sub(r"^Total 15-49 ", "Total ", s)
            keep.append(s)
        out.append(keep)
    return out


def _mmr(pages: list[list[str]]) -> list[dict]:
    """MMR from Table 17.3 ("ratiob - - 488"), CI from the chapter text."""
    val = ci = None
    for lines in pages:
        if not any("Table 17.3 Maternal mortality" in l for l in lines):
            continue
        for l in lines:
            m = re.match(r"^ratio\w?\s+-\s+-\s+(\d+)$", l)
            if m:
                val = float(m.group(1))
            m = re.search(r"from (\d+) to (\d+) for the 2008-09", l)
            if m:
                ci = (float(m.group(1)), float(m.group(2)))
    if val is None or ci is None:
        raise ValueError(f"Table 17.3: MMR not found (value={val}, ci={ci})")
    return [{
        "topic": "maternal_mortality_ratio", "population": _MMR_POP, "sex": "female",
        "age_group": "15-49", "breakdown": "total", "breakdown_label": "Total",
        "breakdown_value": "Total", "geography": "Total country", "value": val,
        "unit": "per_100000_live_births", "ci_low": ci[0], "ci_high": ci[1], "base_n": None,
        "flag": "", "table_ref": "Table 17.3", "series_code": "T17.3:MMR",
    }]


def parse_pages(pages: list[list[str]], specs=None) -> list[dict]:
    recs: list[dict] = []
    for spec in specs or SPECS:
        rows = parse_table(pages, spec, HEADINGS, WRAPPED)
        if spec.table == "8.1":                 # "0-4 2004-2008" -> "0-4"
            for r in rows:
                r["breakdown_value"] = r["breakdown_value"].split()[0]
        if spec.table == "11.4":                # exclusive breastfeeding is an under-6-month figure
            rows = [r for r in rows if r["breakdown_value"] in {"0-1", "2-3", "4-5", "0-3", "0-5"}]
        if spec.table == "14.3":                # national Total kept from 14.5; men 50-54 out of 15-49
            rows = [r for r in rows if r["breakdown"] != "total" and r["breakdown_value"] != "50-54"]
        for r in rows:                          # a number glued onto a label = wrong ncols
            if re.search(r"\s\(?\d[\d,]*\.\d+\)?$", r["breakdown_value"]):
                raise ValueError(f"Table {spec.table}: numeric label {r['breakdown_value']!r}")
        recs.extend(rows)
    if specs is None:
        recs.extend(_mmr(pages))
    return recs


def parse(local_path: str):
    pages = _clean_pages(read_pdf_lines(local_path))
    return to_frame(parse_pages(pages), SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"kenya_dhs_2008": parse}
# Retained source + printed national totals, replayed by tests/test_offline.py.
SOURCE_FILE = ("Kenya", "kenya_dhs_2008_09_final_report.pdf")
CHECKS = {
    ("stunting", _NUT): 35.3,
    ("wasting", _NUT): 6.7,
    ("underweight", _NUT): 16.1,
    ("vaccination_dtp3", _CH1223): 86.4,
    ("vaccination_mcv1", _CH1223): 85.0,
    ("fully_vaccinated_basic", _CH1223): 77.4,
    ("facility_delivery", _BIRTHS_5Y): 42.6,
    ("skilled_birth_attendance", _BIRTHS_5Y): 43.8,
    ("anc_skilled_provider", _WOMEN_5Y): 91.5,
    ("itn_household_ownership", _HH): 55.7,
    ("hiv_prevalence", _HIV_W): 8.0,
    ("hiv_prevalence", _HIV_M): 4.3,
    ("hiv_prevalence", _HIV_T): 6.3,
    ("maternal_mortality_ratio", _MMR_POP): 488.0,
}
