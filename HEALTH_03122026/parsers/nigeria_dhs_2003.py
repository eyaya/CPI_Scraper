"""Nigeria DHS 2003 final report (NPC, with ORC Macro) -> tidy health rows.

Official name: "Nigeria Demographic and Health Survey 2003" (2003 NDHS, DHS-4).
Conducted by the National Population Commission (NPC); ORC Macro provided
technical assistance (MEASURE DHS+). The National Bureau of Statistics (then
the Federal Office of Statistics) is not named as a partner. Source: NPC's own
file, via the Wayback `id_` capture of population.gov.ng/dhs2003_complete.pdf
(2006-06-24; see sources/nigeria_dhs_2003.yaml). Fieldwork March - August 2003,
so period = 2003, reference_period = "2003".

GEOGRAPHY: the report prints the six geopolitical zones under the heading
"Region" -> breakdown `zone` (no state estimates in this round).

NOT IN THIS ROUND (or not printed as such):
* ANC from a skilled provider and skilled birth attendance: Tables 9.1 / 9.6
  print the provider distribution only, no "skilled provider" column (would be
  derived).
* Demand satisfied by MODERN methods: Table 7.3 prints only "percentage of
  demand satisfied" (any method).
* Low birth weight: Table 9.7 prints the birth-weight distribution of ALL
  births (most "not weighed"), not the share < 2.5 kg among weighed births.
* ARI care seeking: Table 9.13 prints treatment sought for children with
  symptoms of ARI AND/OR fever, a different denominator; not used.
* Overweight (no weight-for-height > +2 SD column), zinc / ORS+zinc, newborn
  PNC, ANC 8+, fully vaccinated (national), anaemia, HIV prevalence, health
  insurance, maternal mortality ratio: not tabulated / not collected.
Anthropometry in this round uses the NCHS/CDC/WHO reference population (the
2008 NDHS re-tabulated 2003 on the WHO 2006 standards: stunting 42.4, not the
38.3 printed here); figures are kept as published.
The mother's postnatal check (Table 9.8) is printed only for women whose last
birth was delivered OUTSIDE a health facility; it is kept with that population.
ANC 4+ is printed only by residence (Table 9.2 is transposed) and is read with
a small custom reader. Breastfeeding (Table 11.2) is by age only: the "<6"
months row is emitted as the total for "Youngest children age 0-5 months living
with their mother"; <2 / 2-3 / 4-5 are the age rows. Table 8.4 repeats Table
8.3's 10-year Total, kept once. Dash rule lines in the text layer are dropped.

Column positions were read off each printed header and checked against the
Total row. Indices are 0-based among the row's numeric columns.
"""
from __future__ import annotations

import re

from .dhs_report import Col, TableSpec, parse_table, read_pdf_lines, to_frame

SURVEY = "Nigeria DHS 2003"
REFERENCE_PERIOD = "2003"
PERIOD = "2003"

HEADINGS = {"region": "zone", "age at birth": "mother_age", "sex of child": "sex",
            "type of diarrhoea": "diarrhoea_type", "birth size": "size_at_birth",
            "medical maternity care": "maternity_care", "mother's status": "mother_interview_status"}
WRAPPED = {"not interviewed and not in the", "mother not interviewed", "primary", "secondary", "more than"}

_CMW = "Currently married women age 15-49"
_NUT = "Children under age 5 (de facto, measured)"
_CH1223 = "Children age 12-23 months"
_BIRTHS_5Y = "Live births in the 5 years preceding the survey"
_WOMEN_5Y = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_PNC = ("Women age 15-49 whose most recent live birth in the 5 years preceding the survey "
        "was delivered outside a health facility")
_EBF = "Youngest children age 0-5 months living with their mother"
_HH = "Households"
_ITN_CH = "Children under age 5 who stayed in the household the night before the survey"
_F = dict(sex="female", age_group="15-49")
_NMR = [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")]
_EXPO = "based on 250-499 unweighted person-years of exposure"

SPECS = [
    # Any, Any modern, F.ster, Pill, IUD, Inj, Condom, LAM, EC, Any trad, Periodic abst.,
    # Withdrawal, Other, Not using, Total, N
    TableSpec("5.5", "Current use of contraception by background", 16,
              [Col(0, "contraceptive_prevalence_any", 15),
               Col(1, "contraceptive_prevalence_modern", 15)], population=_CMW, **_F),
    # label "0-4 1999-2003": NN, PNN, 1q0, 4q1, 5q0
    TableSpec("8.1", "Early childhood mortality rates", 5, _NMR,
              population="Births in the 5-year period indicated", header_end=r"^the survey\b",
              default_breakdown=("years_preceding_survey", "Years preceding the survey")),
    # 10-year rates: 8.3 background, 8.4 demographic characteristics
    TableSpec("8.3", "Early childhood mortality rates by background", 5, _NMR,
              population="Births in the 10-year period preceding the survey", paren_flag=_EXPO),
    TableSpec("8.4", "Early childhood mortality rates by demographic", 5, _NMR,
              population="Births in the 10-year period preceding the survey", paren_flag=_EXPO),
    # Any facility, Public, Private, Home, Other, Missing, Total, N births
    TableSpec("9.5", "Place of delivery", 8, [Col(0, "facility_delivery", 7)], population=_BIRTHS_5Y),
    # Within 2 days, 3-6 days, 7-41 days, DK, No PNC, Total, N women
    TableSpec("9.8", "Postnatal care by background", 7,
              [Col(0, "postnatal_check_mother_2days", 6)], population=_PNC, **_F),
    # BCG, DPT1-3, Polio0-3, Measles, All, None, % card, N
    TableSpec("9.11", "Vaccinations by background characteristics", 13,
              [Col(3, "vaccination_dtp3", 12), Col(8, "vaccination_mcv1", 12),
               Col(9, "fully_vaccinated_basic", 12)], population=_CH1223, age_group="12-23 months"),
    # % taken to provider, ORS packets, RHF, ORS or RHF, Increased fluids, ORS/RHF or increased,
    # Pill/syrup, Injection, IV, Home remedy, Missing, No treatment, N
    TableSpec("9.18", "Diarrhoea treatment", 13, [Col(1, "diarrhoea_ors", 12)],
              population="Children under age 5 with diarrhoea in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # % >=1 net, % >1 net, % >=1 ITN, % >1 ITN, N households
    TableSpec("10.1", "Ownership of mosquito nets", 5, [Col(2, "itn_household_ownership", 4)],
              population=_HH),
    # % any net, % ITN, N children
    TableSpec("10.2", "Use of mosquito nets by children", 3, [Col(1, "itn_use_children", 2)],
              population=_ITN_CH, age_group="0-59 months"),
    # Not bf, Exclusive, +water, +water-based liquids, +other milk, +complementary, Total, N,
    # % bottle, N  (by age in months only)
    TableSpec("11.2", "Breastfeeding status by child", 10, [Col(1, "exclusive_breastfeeding", 7)],
              population=_EBF, header_end=r"^Age in months\b",
              default_breakdown=("age", "Age in months")),
    # HAZ: <-3, <-2, mean | WHZ: <-3, <-2, mean | WAZ: <-3, <-2, mean | N children
    TableSpec("11.10", "Nutritional status of children", 10,
              [Col(1, "stunting", 9), Col(4, "wasting", 9), Col(7, "underweight", 9)],
              population=_NUT, age_group="0-59 months"),
]

_RULE = re.compile(r"^[–—\-\s�]+$")


def _pages(path: str) -> list[list[str]]:
    return [[l for l in p if not _RULE.match(l)] for p in read_pdf_lines(path)]


def _anc4(pages, table="9.2", pop=_WOMEN_5Y) -> list[dict]:
    """Table 9.2 is transposed (Urban, Rural, Total as columns): read the '4+'
    row and the 'Number of women' row (matched at the END of a line)."""
    title = re.compile(rf"^Table {re.escape(table)}\s+Number of antenatal care visits")
    for p in pages:
        if sum("...." in l for l in p) >= 3 or not any(title.match(l) for l in p):
            continue
        four = [m for l in p if (m := re.search(r"(?:^|\s)4\+ ([\d.]+) ([\d.]+) ([\d.]+)$", l))]
        num = [m for l in p if (m := re.search(r"Number of women ([\d,]+) ([\d,]+) ([\d,]+)$", l))]
        if len(four) == 1 and len(num) == 1:
            v = [float(x) for x in four[0].groups()]
            n = [float(x.replace(",", "")) for x in num[0].groups()]
            return [{"topic": "anc_4plus_visits", "population": pop, "sex": "female",
                     "age_group": "15-49", "breakdown": bd,
                     "breakdown_label": "Residence" if bd != "total" else "Total",
                     "breakdown_value": lab, "geography": "Total country", "value": val,
                     "unit": "percent", "ci_low": None, "ci_high": None, "base_n": base,
                     "flag": "", "table_ref": f"Table {table}", "series_code": f"T{table}:4+"}
                    for (lab, bd), val, base in zip((("Urban", "residence"), ("Rural", "residence"),
                                                     ("Total", "total")), v, n)]
    raise ValueError(f"Table {table}: ANC 4+ row not found")


def _tidy(recs: list[dict]) -> list[dict]:
    out = []
    for r in recs:
        v, t = r["breakdown_value"], r["table_ref"]
        if t == "Table 8.4" and r["breakdown"] == "total":
            continue                                 # same 10-year total as Table 8.3
        if t == "Table 8.1":                         # "0-4 1999-2003" -> "0-4"
            r["breakdown_value"] = v.split()[0]
        if t == "Table 11.2":                        # exclusive breastfeeding: under 6 months only
            if v == "<6":
                r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total",
                         age_group="0-5 months")
            elif v not in ("<2", "2-3", "4-5"):
                continue
        out.append(r)
    return out


def parse_pages(pages, specs=SPECS) -> list[dict]:
    out: list[dict] = []
    for spec in specs:
        out.extend(parse_table(pages, spec, HEADINGS, WRAPPED))
    return _tidy(out) + _anc4(pages)


def parse(local_path: str):
    return to_frame(parse_pages(_pages(local_path)), SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"nigeria_dhs_2003": parse}
# Retained source + printed national totals, replayed by tests/test_offline.py.
SOURCE_FILE = ("Nigeria", "nigeria_dhs_2003_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_any", _CMW): 12.6,
    ("contraceptive_prevalence_modern", _CMW): 8.2,
    ("stunting", _NUT): 38.3,
    ("wasting", _NUT): 9.2,
    ("underweight", _NUT): 28.7,
    ("exclusive_breastfeeding", _EBF): 17.2,
    ("vaccination_dtp3", _CH1223): 21.4,
    ("vaccination_mcv1", _CH1223): 35.9,
    ("fully_vaccinated_basic", _CH1223): 12.9,
    ("facility_delivery", _BIRTHS_5Y): 32.6,
    ("anc_4plus_visits", _WOMEN_5Y): 47.4,
    ("postnatal_check_mother_2days", _PNC): 23.2,
    ("diarrhoea_ors", "Children under age 5 with diarrhoea in the 2 weeks preceding the survey"): 18.2,
    ("itn_household_ownership", _HH): 2.2,
    ("itn_use_children", _ITN_CH): 1.2,
}
