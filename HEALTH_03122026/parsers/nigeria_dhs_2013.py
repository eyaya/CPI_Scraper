"""Nigeria DHS 2013 final report (NPC, with ICF International) -> tidy health rows.

Official name: "Nigeria Demographic and Health Survey 2013" (2013 NDHS, DHS-6).
Implemented by the National Population Commission (NPC); ICF International
provided financial and technical assistance (USAID-funded MEASURE DHS). The
National Bureau of Statistics (NBS) sat on the survey's steering committee but
is not an implementing partner. Source: NPC's own file, via the Wayback `id_`
capture of population.gov.ng/images/ndhs_data/ndhs_2013/2013_ndhs_final_report.pdf
(2016-02-12; see sources/nigeria_dhs_2013.yaml). Fieldwork 15 February - end of
June 2013, so period = 2013, reference_period = "2013".

GEOGRAPHY: six geopolitical zones under "Zone" -> breakdown `zone`; the 36
states + FCT-Abuja under "State" (each block introduced by its zone name) ->
breakdown `region`, breakdown_label "State".

NOT IN THIS ROUND (or not machine-readable here):
* CPR any/modern: Table 7.4 (current use by background characteristics) is
  printed transposed (characteristics as columns); not parsed.
* Health insurance: Tables 3.8.1/3.8.2 print the types and "None" only, no
  "any insurance" column (it would be derived).
* ORS+zinc: Table 10.8 prints ORS and zinc separately, no combined column.
* ANC 8+, fully vaccinated by national schedule (only "all basic"),
  anaemia (no haemoglobin testing), HIV prevalence (no HIV testing).
ANC 4+ is printed only by residence (Table 9.2 is transposed: residence as
columns, set beside body text) and is read with a small custom reader.
Breastfeeding (Table 11.3) is by age only: the "0-5" months row is the national
exclusive-breastfeeding figure, emitted as the total for "Youngest children age
0-5 months living with their mother"; 0-1 / 2-3 / 4-5 / 0-3 are the age rows.
MMR (Table 14.4) is a summary line, read with a regex (the 2008 NDHS figure
printed under it for comparison is not read).

Column positions were read off each printed header and checked against the
Total row. Indices are 0-based among the row's numeric columns.
"""
from __future__ import annotations

import re

from .dhs_report import Col, TableSpec, parse_table, read_pdf_lines, to_frame

SURVEY = "Nigeria DHS 2013"
REFERENCE_PERIOD = "2013"
PERIOD = "2013"

_ZONES = ("north central", "north east", "north west", "south east", "south south", "south west")
HEADINGS = {"zone": "zone", "state": "region", **{z: "region" for z in _ZONES},
            "age at birth": "mother_age", "birth size": "size_at_birth", "cigarette use": "smoking_status",
            "type of diarrhoea": "diarrhoea_type", "age (in years)": "age"}
WRAPPED = {"not interviewed and not in the", "not seen or no", "does not smoke", "primary",
           "overweight/obese (bmi",
           "secondary", "more than", "smokes cigarettes/"}

_CMW = "Currently married women age 15-49"
_NUT = "Children under age 5 (de facto, measured)"
_CH1223 = "Children age 12-23 months"
_BIRTHS_5Y = "Live births in the 5 years preceding the survey"
_WOMEN_5Y = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_WOMEN_2Y = "Women age 15-49 with a live birth in the 2 years preceding the survey (most recent birth)"
_LBW = "Live births in the 5 years preceding the survey with a reported birth weight"
_EBF = "Youngest children age 0-5 months living with their mother"
_HH = "Households"
_ITN_CH = "Children under age 5 who stayed in the household the night before the survey"
_MMR_POP = "Live births in the 7 years preceding the survey"
_F = dict(sex="female", age_group="15-49")
_NMR = [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")]
_EXPO = "based on 250-499 unweighted person-years of exposure"

SPECS = [
    # Unmet (spacing, limiting, total), Met (x3), Demand (x3), % satisfied, % satisfied modern, N
    TableSpec("7.13.1", "Need and demand for family planning among currently married", 12,
              [Col(10, "fp_demand_satisfied_modern", 11)], population=_CMW, **_F),
    # label "0-4 2009-2013": NN, PNN, 1q0, 4q1, 5q0
    TableSpec("8.1", "Early childhood mortality rates", 5, _NMR,
              population="Births in the 5-year period indicated", header_end=r"^the survey\b",
              default_breakdown=("years_preceding_survey", "Years preceding the survey")),
    # 10-year rates, no Total row: 8.2 socioeconomic, 8.3 demographic characteristics
    TableSpec("8.2", "Early childhood mortality rates by socioeconomic", 5, _NMR,
              population="Births in the 10-year period preceding the survey", paren_flag=_EXPO),
    TableSpec("8.3", "Early childhood mortality rates by demographic", 5, _NMR,
              population="Births in the 10-year period preceding the survey", paren_flag=_EXPO),
    # Doctor, Nurse/midwife, Aux nurse/midwife, CHEW, TBA, Other, Missing, No ANC, Total,
    # % skilled, N women
    TableSpec("9.1", "Antenatal care", 11, [Col(9, "anc_skilled_provider", 10)],
              population=_WOMEN_5Y, **_F),
    # Public, Private, Home, Other, Missing, Total, % in facility, N births
    TableSpec("9.5", "Place of delivery", 8, [Col(6, "facility_delivery", 7)], population=_BIRTHS_5Y),
    # Doctor, Nurse/midwife, Aux, CHEW, TBA, Relative/other, No one, DK/missing, Total,
    # % skilled, % C-section, N births
    TableSpec("9.7", "Assistance during delivery", 12,
              [Col(9, "skilled_birth_attendance", 11)], population=_BIRTHS_5Y),
    # <4h, 4-23h, 1-2d, 3-6d, 7-41d, DK, No PNC, Total, % PNC in 2 days, N women
    TableSpec("9.8", "Timing of first postnatal checkup", 10,
              [Col(8, "postnatal_check_mother_2days", 9)], population=_WOMEN_2Y, **_F),
    # <1h, 1-3h, 4-23h, 1-2d, 3-6d, DK, No PNC, Total, % PNC in 2 days, N births
    TableSpec("9.10", "Timing of first postnatal checkup for the newborn", 10,
              [Col(8, "postnatal_check_newborn_2days", 9)],
              population="Most recent live births in the 2 years preceding the survey"),
    # Size: very small, smaller, average+, DK, Total; % reported weight, N births; % <2.5 kg, N
    TableSpec("10.1", "Child", 9, [Col(7, "low_birth_weight", 8)], population=_LBW),
    # BCG, DPT1-3, Polio0-3, Measles, All basic, None, % card seen, N
    TableSpec("10.3", "Vaccinations by background characteristics", 13,
              [Col(3, "vaccination_dtp3", 12), Col(8, "vaccination_mcv1", 12),
               Col(9, "fully_vaccinated_basic", 12)],
              population=_CH1223, age_group="12-23 months"),
    # % ARI symptoms, N children, % advice/treatment from facility or provider, % antibiotics, N
    TableSpec("10.5", "Prevalence and treatment of symptoms of ARI", 5, [Col(2, "ari_care_sought", 4)],
              population="Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # % care sought, ORS, RHF, ORS or RHF, Increased fluids, ORT or increased, Antibiotic,
    # Antimotility, Zinc, IV, Home remedy, Missing, No treatment, N
    TableSpec("10.8", "Diarrhoea treatment", 14,
              [Col(1, "diarrhoea_ors", 13), Col(8, "diarrhoea_zinc", 13)],
              population="Children under age 5 with diarrhoea in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # HAZ: <-3, <-2, mean | WHZ: <-3, <-2, >+2, mean | WAZ: <-3, <-2, >+2, mean | N children
    TableSpec("11.1", "Nutritional status of children", 12,
              [Col(1, "stunting", 11), Col(4, "wasting", 11), Col(5, "overweight", 11),
               Col(8, "underweight", 11)], population=_NUT, age_group="0-59 months"),
    # Not bf, Exclusive, +water, +non-milk, +other milk, +complementary, Total, % currently bf,
    # N youngest, % bottle, N all  (by age in months only)
    TableSpec("11.3", "Breastfeeding status by age", 11, [Col(1, "exclusive_breastfeeding", 8)],
              population=_EBF, header_end=r"^months\b",
              default_breakdown=("age", "Age in months")),
    # % any net, ITN, LLIN | avg any, ITN, LLIN | N hh | % 1 net/2 persons any, ITN, LLIN | N hh
    TableSpec("12.1", "Household possession of mosquito nets", 11,
              [Col(1, "itn_household_ownership", 6)], population=_HH),
    # % any net, % ITN, % LLIN, % ITN or IRS, N children | in hh with ITN: % ITN, N
    TableSpec("12.7", "Use of mosquito nets by children", 7, [Col(1, "itn_use_children", 4)],
              population=_ITN_CH, age_group="0-59 months"),
]


def _line(line: str) -> str:
    if re.match(r"^CI\s*[:=]\s*confidence interval|^[A-Z][A-Za-z/]{1,10} = [A-Z]", line, re.I):
        return "Note: " + line
    return line


def _pages(path: str) -> list[list[str]]:
    return [[_line(l) for l in p] for p in read_pdf_lines(path)]


def _rec(topic, pop, bd, label, value, base, table, code, unit="percent", lo=None, hi=None, **kw):
    r = {"topic": topic, "population": pop, "sex": "female", "age_group": "15-49",
         "breakdown": bd, "breakdown_label": label if bd != "total" else "Total",
         "breakdown_value": kw.pop("value_label", "Total"), "geography": "Total country",
         "value": value, "unit": unit, "ci_low": lo, "ci_high": hi, "base_n": base, "flag": "",
         "table_ref": f"Table {table}", "series_code": code}
    r.update(kw)
    return r


def _anc4(pages, table="9.2", pop=_WOMEN_5Y) -> list[dict]:
    """Table 9.2 is transposed (Urban, Rural, Total as columns): read the '4+'
    row and the 'Number of women' row. The table sits beside body text, so
    the rows are matched at the END of a line."""
    title = re.compile(rf"^Table {re.escape(table)}\s+Number of antenatal care visits")
    for p in pages:
        if sum("...." in l for l in p) >= 3 or not any(title.match(l) for l in p):
            continue
        four = [m for l in p if (m := re.search(r"(?:^|\s)4\+ ([\d.]+) ([\d.]+) ([\d.]+)$", l))]
        num = [m for l in p if (m := re.search(r"Number of women ([\d,]+) ([\d,]+) ([\d,]+)$", l))]
        if len(four) == 1 and len(num) == 1:
            v = [float(x) for x in four[0].groups()]
            n = [float(x.replace(",", "")) for x in num[0].groups()]
            return [_rec("anc_4plus_visits", pop, bd, "Residence", val, base, table,
                         f"T{table}:4+", value_label=lab)
                    for (lab, bd), val, base in zip((("Urban", "residence"), ("Rural", "residence"),
                                                     ("Total", "total")), v, n)]
    raise ValueError(f"Table {table}: ANC 4+ row not found")


def _mmr(pages, table="14.4") -> list[dict]:
    """'Maternal mortality ratio (MMR)3 576 (CI : 500-652)'; lines after an
    earlier-survey caption ('2008 NDHS') are that survey's figure, not read."""
    rx = re.compile(r"^Maternal mortality ratio \(MMR\)\d?\s+(\d+)\s+\(CI\s*:\s*(\d+)\s*[-–,]\s*(\d+)\)")
    hits = []
    for p in pages:
        if any(l.startswith(f"Table {table} Maternal mortality") for l in p) and sum("...." in l for l in p) < 3:
            for l in p:
                if re.match(r"^\d{4} NDHS$", l):
                    break
                if m := rx.match(l):
                    hits.append(m)
    if len(hits) != 1:
        raise ValueError(f"Table {table} MMR line: expected 1 match, got {len(hits)}")
    v, lo, hi = (float(x) for x in hits[0].groups())
    return [_rec("maternal_mortality_ratio", _MMR_POP, "total", "Total", v, None, table,
                 f"T{table}:mmr", unit="per_100000_live_births", lo=lo, hi=hi)]


def _tidy(recs: list[dict]) -> list[dict]:
    out = []
    for r in recs:
        v = r["breakdown_value"]
        if r["table_ref"] == "Table 8.1":            # "0-4 2009-2013" -> "0-4"
            r["breakdown_value"] = v.split()[0]
        if r["table_ref"] == "Table 11.3":           # exclusive breastfeeding: under 6 months only
            if v == "0-5":
                r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total",
                         age_group="0-5 months")
            elif v not in ("0-1", "2-3", "4-5", "0-3"):
                continue
        if r["breakdown"] == "region":
            r["breakdown_label"] = "State"
        out.append(r)
    return out


def parse_pages(pages, specs=SPECS) -> list[dict]:
    out: list[dict] = []
    for spec in specs:
        out.extend(parse_table(pages, spec, HEADINGS, WRAPPED))
    return _tidy(out) + _anc4(pages) + _mmr(pages)


def parse(local_path: str):
    return to_frame(parse_pages(_pages(local_path)), SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"nigeria_dhs_2013": parse}
# Retained source + printed national totals, replayed by tests/test_offline.py.
SOURCE_FILE = ("Nigeria", "nigeria_dhs_2013_final_report.pdf")
CHECKS = {
    ("stunting", _NUT): 36.8,
    ("wasting", _NUT): 18.0,
    ("underweight", _NUT): 28.7,
    ("exclusive_breastfeeding", _EBF): 17.4,
    ("vaccination_dtp3", _CH1223): 38.2,
    ("vaccination_mcv1", _CH1223): 42.1,
    ("fully_vaccinated_basic", _CH1223): 25.3,
    ("fp_demand_satisfied_modern", _CMW): 31.3,
    ("skilled_birth_attendance", _BIRTHS_5Y): 38.1,
    ("facility_delivery", _BIRTHS_5Y): 35.8,
    ("anc_skilled_provider", _WOMEN_5Y): 60.6,
    ("anc_4plus_visits", _WOMEN_5Y): 51.1,
    ("low_birth_weight", _LBW): 8.1,
    ("itn_household_ownership", _HH): 49.5,
    ("itn_use_children", _ITN_CH): 16.6,
    ("maternal_mortality_ratio", _MMR_POP): 576.0,
}
