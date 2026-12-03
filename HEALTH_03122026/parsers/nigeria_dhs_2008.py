"""Nigeria DHS 2008 final report (NPC, with ICF Macro) -> tidy health rows.

Official name: "Nigeria Demographic and Health Survey 2008" (2008 NDHS, DHS-5).
Implemented by the National Population Commission (NPC); ICF Macro provided
technical assistance and funding through MEASURE DHS. The National Bureau of
Statistics (NBS) is thanked in the foreword and lent a staff member to the
survey team, but is not an implementing partner. Fieldwork June - October
2008, so period = 2008, reference_period = "2008".

SOURCE: the DHS Program (ICF) copy, FR222 -- FALLBACK. NPC's own path
population.gov.ng/files/2008 NDHS FINAL REPORT.pdf is archived by the Wayback
Machine, but that file is a 4-page press release on the report, not the
report (see sources/nigeria_dhs_2008.yaml).

GEOGRAPHY: the chapter tables print the six geopolitical zones only (heading
"Zone" -> breakdown `zone`). States are printed in Appendix A ("Table A-9.1
Antenatal care: States", ...): the 36 states + FCT-Abuja under their zone
sub-headings -> breakdown `region`, breakdown_label "State". The appendix
Total rows repeat the chapter totals and are dropped.

NOT IN THIS ROUND (or not machine-readable here):
* CPR any/modern: Table 5.5 is printed transposed (characteristics as
  columns), Table A-5.5 (states) likewise; not parsed.
* Demand satisfied by MODERN methods: Table 7.3.1 prints only "percentage of
  demand satisfied" (any method).
* PNC within 2 days (mother): Table 9.7 prints only the timing distribution
  (<4h, 4-23h, 2 days, 3-41 days), no "within 2 days" column.
* Health insurance: Tables 3.8.1/3.8.2 print types and "No health insurance"
  only, no "any insurance" column (it would be derived).
* ORS+zinc, newborn PNC, fully vaccinated (national), ANC 8+, anaemia, HIV
  prevalence: not tabulated / not tested in this round.
ANC 4+ is printed only by residence (Table 9.2 is transposed) and is read with
a small custom reader. Breastfeeding (Table 11.3) is by age only: the "0-5"
months row is emitted as the total for "Youngest children age 0-5 months living
with their mother"; 0-1 / 2-3 / 4-5 / 0-3 are the age rows. MMR 545 is read
from Table 14.3 (period 0-6 years before the survey) with its 95% interval
from the chapter text (475 to 615). Table 11.1's comparison row "Total 2003"
(2003 NDHS) is dropped; Table 8.4 repeats Table 8.3's 10-year Total, kept once.

Column positions were read off each printed header and checked against the
Total row. Indices are 0-based among the row's numeric columns.
"""
from __future__ import annotations

import re

from .dhs_report import Col, TableSpec, parse_table, read_pdf_lines, to_frame

SURVEY = "Nigeria DHS 2008"
REFERENCE_PERIOD = "2008"
PERIOD = "2008"

_ZONES = ("north central", "north east", "north west", "south east", "south south", "south west")
HEADINGS = {"zone": "zone", "state": "region", **{z: "region" for z in _ZONES},
            "age at birth": "mother_age", "birth size": "size_at_birth",
            "type of diarrhoea": "diarrhoea_type", "age (in years)": "age"}
WRAPPED = {"not interviewed and not in the", "not interviewed, and not", "not seen or no",
           "does not smoke", "primary", "secondary", "more than", "overweight/obese",
           "smokes cigarettes/"}

_NUT = "Children under age 5 (de facto, measured)"
_CH1223 = "Children age 12-23 months"
_BIRTHS_5Y = "Live births in the 5 years preceding the survey"
_WOMEN_5Y = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_LBW = "Live births in the 5 years preceding the survey with a reported birth weight"
_EBF = "Youngest children age 0-5 months living with their mother"
_HH = "Households"
_ITN_CH = "Children under age 5 who stayed in the household the night before the survey"
_MMR_POP = "Live births in the 7 years preceding the survey"
_F = dict(sex="female", age_group="15-49")
_NMR = [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")]
_EXPO = "based on 250-499 unweighted person-years of exposure"
_STATE = r"^State of residence\b(?!,)"   # not the caption's "state of residence, Nigeria 2008"


def _pair(table, title, ncols, cols, **kw):
    """The chapter table (zones) and its Appendix A twin (states)."""
    return [TableSpec(table, title, ncols, cols, **kw),
            TableSpec(f"A-{table}", title, ncols, cols, header_end=_STATE, **kw)]


SPECS = [
    # label "0-4 2003-2008": NN, PNN, 1q0, 4q1, 5q0
    TableSpec("8.1", "Early childhood mortality rates", 5, _NMR,
              population="Births in the 5-year period indicated", header_end=r"^the survey\b",
              default_breakdown=("years_preceding_survey", "Years preceding the survey")),
    # 10-year rates: 8.3 socio-economic, 8.4 demographic characteristics
    TableSpec("8.3", "Childhood mortality rates by socio-economic", 5, _NMR,
              population="Births in the 10-year period preceding the survey", paren_flag=_EXPO),
    TableSpec("8.4", "Early childhood mortality rates by demographic", 5, _NMR,
              population="Births in the 10-year period preceding the survey", paren_flag=_EXPO),
    # Doctor, Nurse/midwife, Aux, CHW, TBA, Other, No one, Missing, Total, % skilled, N women
    *_pair("9.1", "Antenatal care", 11, [Col(9, "anc_skilled_provider", 10)],
           population=_WOMEN_5Y, **_F),
    # Public, Private, Home, Other, Missing, Total, % in facility, N births
    *_pair("9.5", "Place of delivery", 8, [Col(6, "facility_delivery", 7)], population=_BIRTHS_5Y),
    # Doctor, Nurse/midwife, Aux, TBA, Relative/other, No one, DK/missing, Total, % skilled,
    # % C-section, N births
    *_pair("9.6", "Assistance during delivery", 11,
           [Col(8, "skilled_birth_attendance", 10)], population=_BIRTHS_5Y),
    # Weight: <2.5 kg, 2.5+, Total, N with weight | % with reported weight | size: very small,
    # smaller, average+, DK, Total, N births
    TableSpec("10.1", "Child's weight and size at birth", 11, [Col(0, "low_birth_weight", 3)],
              population=_LBW),
    # BCG, DPT1-3, Polio0-3, Measles, All basic, None, % card seen, N
    TableSpec("10.3", "Vaccinations by background characteristics", 13,
              [Col(3, "vaccination_dtp3", 12), Col(8, "vaccination_mcv1", 12),
               Col(9, "fully_vaccinated_basic", 12)], population=_CH1223, age_group="12-23 months",
              header_end=r"^BCG\b"),   # the "Background characteristic" stub is not in the text layer
    TableSpec("A-10.3", "Vaccinations by state of residence", 13,
              [Col(3, "vaccination_dtp3", 12), Col(8, "vaccination_mcv1", 12),
               Col(9, "fully_vaccinated_basic", 12)], population=_CH1223, age_group="12-23 months",
              header_end=_STATE),
    # % ARI symptoms, N children, % advice/treatment from facility or provider, % antibiotics, N
    TableSpec("10.8", "Prevalence and treatment of symptoms of ARI", 5, [Col(2, "ari_care_sought", 4)],
              population="Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # % care sought, ORS, RHF, ORS or RHF, Increased fluids, ORT or increased, Antibiotic,
    # Antimotility, Zinc, IV, Home remedy, Missing, No treatment, N
    TableSpec("10.12", "Diarrhoeal treatment", 14,
              [Col(1, "diarrhoea_ors", 13), Col(8, "diarrhoea_zinc", 13)],
              population="Children under age 5 with diarrhoea in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # HAZ: <-3, <-2, mean | WHZ: <-3, <-2, >+2, mean | WAZ: <-3, <-2, >+2, mean | N children
    *_pair("11.1", "Nutritional status of children", 12,
           [Col(1, "stunting", 11), Col(4, "wasting", 11), Col(5, "overweight", 11),
            Col(8, "underweight", 11)], population=_NUT, age_group="0-59 months"),
    # Not bf, Exclusive, +water, +non-milk, +other milk, +complementary, Total, % currently bf,
    # N youngest, % bottle, N all  (by age in months only)
    TableSpec("11.3", "Breastfeeding status by age", 11, [Col(1, "exclusive_breastfeeding", 8)],
              population=_EBF, header_end=r"^months\b",
              default_breakdown=("age", "Age in months")),
    # Any net: % >=1, % >1, avg | ever-treated: x3 | ITN: % >=1, % >1, avg | N households
    *_pair("12.1", "Ownership of mosquito nets", 10, [Col(6, "itn_household_ownership", 9)],
           population=_HH),
    # % any net, % ever-treated, % ITN, N children | in hh with ITN: % ITN, N
    *_pair("12.2", "Use of mosquito nets by children", 6, [Col(2, "itn_use_children", 3)],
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
            return [_rec("anc_4plus_visits", pop, bd, "Residence", val, base, table,
                         f"T{table}:4+", value_label=lab)
                    for (lab, bd), val, base in zip((("Urban", "residence"), ("Rural", "residence"),
                                                     ("Total", "total")), v, n)]
    raise ValueError(f"Table {table}: ANC 4+ row not found")


def _mmr(pages, table="14.3") -> list[dict]:
    """Table 14.3 line 'Maternal mortality ratio (MMR)2 545' (the table sits
    beside body text, so matched anywhere in a line); 95% interval from the
    chapter text 'ranges from 475 to 615'."""
    val, ci = [], []
    for p in pages:
        if sum("...." in l for l in p) >= 3:
            continue
        for l in p:
            if m := re.search(r"Maternal mortality ratio \(MMR\)\d?\s+(\d+)$", l):
                val.append(float(m.group(1)))
            if m := re.search(r"for the estimate ranges from (\d+) to (\d+) maternal deaths", l):
                ci.append((float(m.group(1)), float(m.group(2))))
    if len(val) != 1 or len(ci) != 1:
        raise ValueError(f"Table {table}: MMR not found (value={val}, ci={ci})")
    return [_rec("maternal_mortality_ratio", _MMR_POP, "total", "Total", val[0], None, table,
                 f"T{table}:mmr", unit="per_100000_live_births", lo=ci[0][0], hi=ci[0][1])]


def _tidy(recs: list[dict]) -> list[dict]:
    out = []
    for r in recs:
        v, t = r["breakdown_value"], r["table_ref"]
        if t.startswith("Table A-") and r["breakdown"] == "total":
            continue                                 # appendix repeats the chapter total
        if t == "Table 8.4" and r["breakdown"] == "total":
            continue                                 # same 10-year total as Table 8.3
        if t == "Table 11.1" and v.startswith("Total 2003"):
            continue                                 # 2003 NDHS comparison row
        if t == "Table 8.1":                         # "0-4 2003-2008" -> "0-4"
            r["breakdown_value"] = v.split()[0]
        if t == "Table 11.3":                        # exclusive breastfeeding: under 6 months only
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


PARSERS = {"nigeria_dhs_2008": parse}
# Retained source + printed national totals, replayed by tests/test_offline.py.
SOURCE_FILE = ("Nigeria", "nigeria_dhs_2008_final_report.pdf")
CHECKS = {
    ("stunting", _NUT): 40.6,
    ("wasting", _NUT): 13.9,
    ("underweight", _NUT): 23.1,
    ("exclusive_breastfeeding", _EBF): 13.1,
    ("vaccination_dtp3", _CH1223): 35.4,
    ("vaccination_mcv1", _CH1223): 41.4,
    ("fully_vaccinated_basic", _CH1223): 22.7,
    ("skilled_birth_attendance", _BIRTHS_5Y): 38.9,
    ("facility_delivery", _BIRTHS_5Y): 35.0,
    ("anc_skilled_provider", _WOMEN_5Y): 57.7,
    ("anc_4plus_visits", _WOMEN_5Y): 44.8,
    ("low_birth_weight", _LBW): 7.6,
    ("itn_household_ownership", _HH): 8.0,
    ("itn_use_children", _ITN_CH): 5.5,
    ("maternal_mortality_ratio", _MMR_POP): 545.0,
}
