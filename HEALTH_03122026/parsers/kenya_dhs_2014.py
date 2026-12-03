"""Kenya DHS 2014 final report (KNBS, with ICF) -> tidy health rows.

Official name: "Kenya Demographic and Health Survey 2014" (2014 KDHS, DHS-7).
Source: KNBS's own file (knbs.or.ke/wp-content/uploads/2023/09/Kenya-
Demographic-and-Health-Survey-2014-Full-Report.pdf; see
sources/kenya_dhs_2014.yaml). Fieldwork 7 May - 20 October 2014, so period =
2014, reference_period = "2014".

GEOGRAPHY. Background tables (X.Y) print the 8 former provinces under a
"Region" heading; county tables (X.YC) print the 47 counties, each province's
counties preceded by an unlabelled province subtotal row. So that `region`
means the same unit for every topic in this round, province rows go to
breakdown `former_province` in EVERY table (including tables with no county
twin: 7.12, 8.2, 9.7, 9.9, 10.1, 10.4, 10.7) and only counties are `region`.
The province subtotals inside X.YC are dropped (they repeat X.Y). Nairobi is
both a province and a county: in X.YC it is kept as the county.

NOT IN THIS ROUND: HIV prevalence (no HIV testing in 2014 KDHS), anaemia (no
biomarker testing), health insurance (Tables 14.10.1/14.10.2 print each scheme
and "None" but no "any insurance" column, and 100 - None would be derived),
ANC 4+ visits (Table 9.2 is transposed: residence/region as columns), ANC 8+
and DHS-8-only indicators (fully vaccinated by national schedule is printed as
"fully vaccinated", footnote: BCG, measles, 3x DPT-HepB-Hib, polio, PCV).
Exclusive breastfeeding comes from Table 11.3 (by age in months only, no
Total row); only the under-6-month rows are kept (0-1, 2-3, 4-5, 0-3, 0-5).
Maternal mortality ratio is read from the summary line under Table 17.3
("Maternal mortality ratio (MMR)3 362 CI: (254, 471)"), 7 years preceding
the survey.

Column positions below were read off each table's printed header and checked
against a data row; indices are 0-based among the numeric columns.
"""
from __future__ import annotations

import re

from .dhs_report import Col, TableSpec, parse_table, read_pdf_lines, to_frame

SURVEY = "Kenya DHS 2014"
REFERENCE_PERIOD = "2014"
PERIOD = "2014"

_PROVINCES = {"Coast", "North Eastern", "Eastern", "Central", "Rift Valley", "Western",
              "Nyanza", "Nairobi"}
_HEAD_SHARED = {
    "county": "region",
    "type of diarrhoea": "diarrhoea_type",
    "birth size": "size_at_birth",
}
# provinces are former_province in every table, so region = counties only
_HEAD_PROV = {**_HEAD_SHARED, "region": "former_province"}
WRAPPED = {"primary", "no food cooked in", "smokes cigarettes/"}

_COUNTY_HDR = r"^County\b(?!,)"
_COUNTY = ("region", "County")

_MARRIED = "Currently married women age 15-49"
_BIRTHS_5Y = "Live births in the 5 years preceding the survey"
_WOMEN_5Y = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_PNC_M = "Women age 15-49 with a live birth in the 2 years preceding the survey (most recent birth)"
_PNC_NB = "Most recent live births in the 2 years preceding the survey"
_LBW = "Live births in the 5 years preceding the survey with a reported birth weight"
_CH1223 = "Children age 12-23 months"
_ARI = "Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey"
_DIAR = "Children under age 5 with diarrhoea in the 2 weeks preceding the survey"
_NUT = "Children under age 5 (de facto, measured)"
_EBF = "Youngest children under age 2 living with their mother"
_HH = "Households"
_ITN_CH = "Children under age 5 who stayed in the household the night before the survey"
_MMR_POP = "Live births in the 7 years preceding the survey"

_F = dict(sex="female", age_group="15-49")
_NMR = [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")]


def _pair(table, title, ncols, cols, pop, **kw):
    """Background table (provinces -> former_province) and its county twin (same title)."""
    return [TableSpec(table, title, ncols, cols, population=pop, **kw),
            TableSpec(table + "C", title, ncols, cols, population=pop,
                      header_end=_COUNTY_HDR, default_breakdown=_COUNTY, **kw)]


SPECS = [
    # Any, Any modern, F.ster, M.ster, Pill, IUD, Inj, Impl, M.condom, F.condom, LAM, Other modern,
    # Any trad, Rhythm, Withdrawal, Other, Not using, Total, N women
    *_pair("7.4", "Current use of contraception by", 19,
           [Col(0, "contraceptive_prevalence_any", 18), Col(1, "contraceptive_prevalence_modern", 18)],
           _MARRIED, **_F),
    # Unmet (x3), Met (x3), Demand (x3), % satisfied, % satisfied modern, N women
    TableSpec("7.12", "Need and demand for family planning among currently married", 12,
              [Col(10, "fp_demand_satisfied_modern", 11)], population=_MARRIED, **_F),
    # Years preceding survey (label incl. calendar years): NN, PNN, 1q0, 4q1, 5q0
    TableSpec("8.1", "Early childhood mortality rates", 5, _NMR,
              population="Births in the 5-year period indicated", header_end=r"^the survey\b",
              default_breakdown=("years_preceding_survey", "Years preceding the survey")),
    # 10-year rates, no Total row: 8.2 socioeconomic, 8.3 demographic characteristics
    TableSpec("8.2", "Early childhood mortality rates by socioeconomic", 5, _NMR,
              population="Births in the 10-year period preceding the survey",
              paren_flag="based on 250-499 unweighted exposed persons"),
    TableSpec("8.3", "Early childhood mortality rates by demographic", 5, _NMR,
              population="Births in the 10-year period preceding the survey",
              paren_flag="based on 250-499 unweighted exposed persons"),
    # Doctor, Nurse/midwife, CHW, TBA, Missing, No ANC, Total, % skilled, N women
    *_pair("9.1", "Antenatal care", 9, [Col(7, "anc_skilled_provider", 8)], _WOMEN_5Y, **_F),
    # Public, Private, Home, Other, Missing, Total, % in facility, N births
    *_pair("9.5", "Place of delivery", 8, [Col(6, "facility_delivery", 7)], _BIRTHS_5Y),
    # Doctor, Nurse/midwife, CHW, TBA, Relative, Other, No one, DK, Total, % skilled, % C-section, N
    *_pair("9.6", "Assistance during delivery", 12, [Col(9, "skilled_birth_attendance", 11)], _BIRTHS_5Y),
    # <4h, 4-23h, 1-2d, 3-6d, 7-41d, DK, No PNC, Total, % PNC in 2 days, N women
    TableSpec("9.7", "Timing of first postnatal checkup for the mother", 10,
              [Col(8, "postnatal_check_mother_2days", 9)], population=_PNC_M, **_F),
    # <1h, 1-3h, 4-23h, 1-2d, 3-6d, DK, No PNC, Total, % PNC in 2 days, N births
    TableSpec("9.9", "Timing of first postnatal checkup for the newborn", 10,
              [Col(8, "postnatal_check_newborn_2days", 9)], population=_PNC_NB),
    # Size: very small, smaller, average+, DK, Total; % with reported weight, N births;
    # % < 2.5 kg, N births with reported weight
    TableSpec("10.1", "Child", 9, [Col(7, "low_birth_weight", 8)], population=_LBW),
    # BCG, DPT1-3, Polio0-3, Measles, all basic, PCV1-3, fully vaccinated (national), none,
    # % card seen, N children
    *_pair("10.3", "Vaccinations by", 17,
           [Col(3, "vaccination_dtp3", 16), Col(8, "vaccination_mcv1", 16),
            Col(9, "fully_vaccinated_basic", 16), Col(13, "fully_vaccinated_national", 16)],
           _CH1223, age_group="12-23 months"),
    # % ARI, N children | % advice/treatment from facility or provider, % antibiotics, N with ARI
    TableSpec("10.4", "Prevalence and treatment of symptoms of ARI", 5,
              [Col(2, "ari_care_sought", 4)], population=_ARI, age_group="0-59 months"),
    # % care sought, ORS packets, ORS+zinc, homemade fluids, either ORS or homemade, increased fluids,
    # ORT or increased, antibiotic, antimotility, zinc, IV, home remedy, missing, no treatment, N
    TableSpec("10.7", "Diarrhoea treatment", 15,
              [Col(1, "diarrhoea_ors", 14), Col(9, "diarrhoea_zinc", 14),
               Col(2, "diarrhoea_ors_zinc", 14)], population=_DIAR, age_group="0-59 months"),
    # HAZ: <-3, <-2, mean | WHZ: <-3, <-2, >+2, mean | WAZ: <-3, <-2, >+2, mean | N children
    *_pair("11.1", "Nutritional status of children", 12,
           [Col(1, "stunting", 11), Col(4, "wasting", 11), Col(5, "overweight", 11),
            Col(8, "underweight", 11)], _NUT, age_group="0-59 months"),
    # Not bf, Exclusive, +water, +non-milk, +other milk, +complementary, Total, % currently bf,
    # N youngest, % bottle, N all  (by age in months only)
    TableSpec("11.3", "Breastfeeding status by age", 11, [Col(1, "exclusive_breastfeeding", 8)],
              population=_EBF, header_end=r"^months\b", default_breakdown=("age", "Age in months")),
    # % any net, ITN, LLIN; avg any, ITN, LLIN; N hh; % 1 net/2 persons any, ITN, LLIN; N hh
    *_pair("12.1", "Household possession of mosquito nets", 11,
           [Col(1, "itn_household_ownership", 6)], _HH),
    # % any net, ITN, LLIN, N children | in hh with ITN: % ITN, N
    *_pair("12.5", "Use of mosquito nets by children", 6,
           [Col(1, "itn_use_children", 3)], _ITN_CH, age_group="0-59 months"),
]

_MARGIN = {"•"}


def _clean_pages(pages: list[list[str]]) -> list[list[str]]:
    out = []
    for lines in pages:
        keep = []
        for line in lines:
            s = line.strip()
            if s in _MARGIN:
                continue
            s = re.sub(r"^•\s*(?=Table\s)", "", s)
            s = re.sub(r"(?<=[A-Za-z])[†‡]+", "", s)     # "Mombasa†‡" footnote marks
            s = re.sub(r"(?<!\S)–(?=\d)", "-", s)
            s = re.sub(r"^Notes:", "Note:", s)
            keep.append(s)
            # Some tables run straight into body text with no Note line; a
            # Total row always closes a table in this report, so close it.
            if re.match(r"^Total\s.*\d$", s):
                keep.append("Note: [end of table]")
        out.append(keep)
    return out


def _mmr(pages: list[list[str]]) -> list[dict]:
    """The MMR summary line under Table 17.3 (not a table row)."""
    rx = re.compile(r"^Maternal mortality ratio \(MMR\)\d?\s+([\d,]+)\s+CI:\s*\(([\d,]+),\s*([\d,]+)\)")
    hits = []
    for pi, lines in enumerate(pages):
        if not any(l.startswith("Table 17.3 Maternal mortality") for l in lines):
            continue
        for l in lines:
            m = rx.match(l)
            if m:
                hits.append(tuple(float(g.replace(",", "")) for g in m.groups()))
    if len(hits) != 1:
        raise ValueError(f"Table 17.3: expected one MMR line, found {len(hits)}")
    v, lo, hi = hits[0]
    return [{
        "topic": "maternal_mortality_ratio", "population": _MMR_POP, "sex": "female",
        "age_group": "15-49", "breakdown": "total", "breakdown_label": "Total",
        "breakdown_value": "Total", "geography": "Total country", "value": v,
        "unit": "per_100000_live_births", "ci_low": lo, "ci_high": hi, "base_n": None,
        "flag": "", "table_ref": "Table 17.3", "series_code": "T17.3:MMR",
    }]


def parse_pages(pages: list[list[str]], specs=None) -> list[dict]:
    recs: list[dict] = []
    for spec in specs or SPECS:
        rows = parse_table(pages, spec, _HEAD_PROV, WRAPPED)
        if spec.table.endswith("C"):
            # national Total is read from X.Y; province subtotal rows repeat X.Y
            rows = [r for r in rows if r["breakdown"] != "total"
                    and not (r["breakdown_value"] in _PROVINCES and r["breakdown_value"] != "Nairobi")]
        if spec.table == "8.1":                 # "0-4 2010-2014" -> "0-4"
            for r in rows:
                r["breakdown_value"] = r["breakdown_value"].split()[0]
        if spec.table == "11.3":                # exclusive breastfeeding is an under-6-month figure
            rows = [r for r in rows if r["breakdown_value"] in {"0-1", "2-3", "4-5", "0-3", "0-5"}]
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


PARSERS = {"kenya_dhs_2014": parse}
# Retained source + printed national totals, replayed by tests/test_offline.py.
SOURCE_FILE = ("Kenya", "kenya_dhs_2014_final_report.pdf")
CHECKS = {
    ("stunting", _NUT): 26.0,
    ("wasting", _NUT): 4.0,
    ("underweight", _NUT): 11.0,
    ("vaccination_dtp3", _CH1223): 89.9,
    ("vaccination_mcv1", _CH1223): 87.1,
    ("fully_vaccinated_basic", _CH1223): 79.4,
    ("contraceptive_prevalence_modern", _MARRIED): 53.2,
    ("fp_demand_satisfied_modern", _MARRIED): 70.7,
    ("facility_delivery", _BIRTHS_5Y): 61.2,
    ("skilled_birth_attendance", _BIRTHS_5Y): 61.8,
    ("anc_skilled_provider", _WOMEN_5Y): 95.5,
    ("itn_household_ownership", _HH): 58.7,
    ("maternal_mortality_ratio", _MMR_POP): 362.0,
}
