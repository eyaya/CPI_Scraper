"""Zimbabwe DHS 2015 final report (ZIMSTAT, with ICF International) -> tidy health rows.

Official name: "Zimbabwe Demographic and Health Survey 2015" (2015 ZDHS), DHS-7.
Implemented by the Zimbabwe National Statistics Agency (ZIMSTAT) with the
Ministry of Health and Child Care; ICF International provided technical
assistance through The DHS Program. Fieldwork July - December 2015 ->
period 2015, reference_period "2015".

Source: ZIMSTAT's own file on its former website
(www.zimstat.co.zw/sites/default/files/img/publications/Health/ZDHS_2015.pdf)
via its Wayback `id_` capture; see sources/zimbabwe_dhs_2015.yaml. Ten
provinces -> breakdown `region`.

DHS-7 conventions: ANC / delivery tables cover live births (most recent birth)
in the 5 years preceding the survey, postnatal tables the 2 years; birth weight
is for the 5 years. "All age appropriate vaccinations" is the national-schedule
measure -> fully_vaccinated_national. Anaemia in women (11.11.1) is one table
for pregnant and non-pregnant women (pregnancy-specific cut-offs).

Module-level workarounds (no engine change):
* Table 9.2 (ANC visits) is printed transposed, by residence only: the "4+"
  row is read directly (_anc_by_residence).
* Table 14.6 (HIV) prints "Total 15-49", then a men-only "50-54" / "Total
  15-54" block: "Total 15-49" is read as the Total, the 15-54 block dropped.
* Table 17.4 maternal mortality ratio ("MMR3 651 CI: (473, 829)") is read with a
  regex.
* Table 11.3 (breastfeeding) is by age in months only, with no Total row: the
  exclusive-breastfeeding column is emitted for every printed age band
  (population: youngest children under age 2 living with their mother).

NOT IN THIS ROUND: health_insurance_coverage (Tables 3.9.1/3.9.2 print the
types of insurance and "None" but no "any insurance" column, and nothing is
derived); anc_8plus_visits (not tabulated); a 5-year national neonatal rate by
background (Tables 8.2/8.3 are 10-year, printed without a Total row; Table 8.1
gives the 5-year rates by period).
"""
from __future__ import annotations

import re

from .dhs_report import Col, TableSpec, parse_table, read_pdf_lines, to_frame

SURVEY = "Zimbabwe DHS 2015"
PERIOD = "2015"
REFERENCE_PERIOD = "2015"

HEADINGS = {
    "province": "region",
    "religion": "religion",
    "birth size": "size_at_birth",
    "employment (last 12 months)": "employment",
    "number of children ever born": "children_ever_born",
}
WRAPPED = {"mashonaland", "matabeleland", "no food cooked in"}

_WOMEN_5Y = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_WOMEN_2Y = "Women age 15-49 with a live birth in the 2 years preceding the survey (most recent birth)"
_BIRTHS_5Y = "Live births in the 5 years preceding the survey"
_NB_2Y = "Most recent live births in the 2 years preceding the survey"
_LBW = "Live births in the 5 years preceding the survey with a reported birth weight"
_MORT10 = "Births in the 10-year period preceding the survey"
_CMW = "Currently married women age 15-49"
_ANTH = "Children under age 5 (de facto, measured)"
_ANC = "Children age 6-59 months tested for anaemia"
_ANW = "Women age 15-49 tested for anaemia"
_V = "Children age 12-23 months"
_HIV = {"female": "Women age 15-49 tested for HIV", "male": "Men age 15-49 tested for HIV",
        "total": "Women and men age 15-49 tested for HIV"}
_MORT = dict(unit="per_1000_live_births")
_PY = "based on 250-499 unweighted person-years"
_W = dict(sex="female", age_group="15-49")

SPECS = [
    # Any, Any modern, F.ster, M.ster, Pill, IUCD, Inj, Impl, M.condom, F.condom, LAM,
    # Any trad, Rhythm, Withdrawal, Other, Not using, Total, N women
    TableSpec("7.4", "Current use of contraception by background", 18,
              [Col(0, "contraceptive_prevalence_any", 17),
               Col(1, "contraceptive_prevalence_modern", 17)], population=_CMW, **_W),
    # Unmet (x3), Met (x3), Demand (x3), % satisfied, % satisfied modern, N
    TableSpec("7.9.1", "Need and demand for family planning among currently married", 12,
              [Col(10, "fp_demand_satisfied_modern", 11)], population=_CMW, **_W),
    # (label carries the calendar period, e.g. "0-4 2010-2015") NN, PNN, 1q0, 4q1, 5q0
    TableSpec("8.1", "Early childhood mortality rates", 5,
              [Col(0, "neonatal_mortality_rate", **_MORT)],
              population="Births in the 5-year period indicated",
              header_end=r"^the survey estimated",
              default_breakdown=("years_preceding_survey", "Years preceding the survey")),
    TableSpec("8.2", "Early childhood mortality rates according to socioeconomic", 5,
              [Col(0, "neonatal_mortality_rate", **_MORT)], population=_MORT10, paren_flag=_PY),
    TableSpec("8.3", "Early childhood mortality rates according to demographic", 5,
              [Col(0, "neonatal_mortality_rate", **_MORT)], population=_MORT10, paren_flag=_PY),
    # Doctor, Nurse, Nurse midwife, TBA, Village health worker, No ANC, Total, % skilled, N
    TableSpec("9.1", "Antenatal care", 9, [Col(7, "anc_skilled_provider", 8)],
              population=_WOMEN_5Y, **_W),
    # Public, Private medical, Mission hospital/clinic, Home, Other, Total, % facility, N births
    TableSpec("9.5", "Place of delivery", 8, [Col(6, "facility_delivery", 7)],
              population=_BIRTHS_5Y),
    # Doctor, Nurse, Nurse midwife, TBA, VHW, Relative/other, No one, Total, % skilled, N
    TableSpec("9.6", "Assistance during delivery", 10,
              [Col(8, "skilled_birth_attendance", 9)], population=_BIRTHS_5Y),
    # <4h, 4-23h, 1-2d, 3-6d, 7-41d, DK/missing, No PNC, Total, % in 2 days, N women
    TableSpec("9.8", "Timing of first postnatal check for the mother", 10,
              [Col(8, "postnatal_check_mother_2days", 9)], population=_WOMEN_2Y, **_W),
    # <1h, 1-3h, 4-23h, 1-2d, 3-6d, DK/missing, No PNC, Total, % in 2 days, N births
    TableSpec("9.10", "Timing of first postnatal check for the newborn", 10,
              [Col(8, "postnatal_check_newborn_2days", 9)], population=_NB_2Y),
    # Very small, smaller, average+, DK, Total, % reported weight, N, % <2.5 kg, N
    TableSpec("10.1", "Child’s size and weight at birth", 9,
              [Col(7, "low_birth_weight", 8)], population=_LBW),
    # BCG, DPT-HepB-Hib1-3, Polio1-3, PCV1-3, Rota1-2, Measles, all basic,
    # all age-appropriate, none, N
    TableSpec("10.3", "Vaccinations by background characteristics", 17,
              [Col(3, "vaccination_dtp3", 16), Col(12, "vaccination_mcv1", 16),
               Col(13, "fully_vaccinated_basic", 16), Col(14, "fully_vaccinated_national", 16)],
              population=_V, age_group="12-23 months"),
    # % ARI, N children, % sought from facility/provider, N with ARI
    TableSpec("10.5", "Prevalence and treatment of symptoms of ARI", 4,
              [Col(2, "ari_care_sought", 3)],
              population="Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # Sought, ORS, RHF, ORS or RHF, Zinc, ORS+zinc, ORS or incr. fluids, ORT, CF+ORT,
    # Antibiotic, Antimotility, IV, No treatment, N with diarrhoea
    TableSpec("10.9", "Diarrhoea treatment", 14,
              [Col(1, "diarrhoea_ors", 13), Col(4, "diarrhoea_zinc", 13),
               Col(5, "diarrhoea_ors_zinc", 13)],
              population="Children under age 5 with diarrhoea in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # HAZ: <-3, <-2, mean, N | WHZ: <-3, <-2, >+2, mean, N | WAZ: <-3, <-2, >+2, mean, N
    TableSpec("11.1", "Nutritional status of children", 14,
              [Col(1, "stunting", 3), Col(5, "wasting", 8), Col(6, "overweight", 8),
               Col(10, "underweight", 13)], population=_ANTH, age_group="0-59 months"),
    # Not bf, Exclusive, +water, +non-milk, +other milk, +complementary, Total,
    # % currently bf, N youngest <2 with mother, % bottle, N all <2
    TableSpec("11.3", "Breastfeeding status according to age", 11,
              [Col(1, "exclusive_breastfeeding", 8)],
              population="Youngest children under age 2 living with their mother",
              header_end=r"^in months feeding",
              default_breakdown=("age", "Age in months")),
    # Any, mild, moderate, severe, N
    TableSpec("11.7", "Prevalence of anaemia in children", 5, [Col(0, "anaemia_children", 4)],
              population=_ANC, age_group="6-59 months"),
    TableSpec("11.11.1", "Prevalence of anaemia in women", 5, [Col(0, "anaemia_women", 4)],
              population=_ANW, **_W),
    # % any net, % ITN/LLIN, avg any, avg ITN, N hh | per-2: any, ITN, N hh
    TableSpec("12.1", "Household possession of mosquito nets", 8,
              [Col(1, "itn_household_ownership", 4)], population="Households"),
    # % any, ITN, ITN or IRS, N | in hh with ITN: % ITN, N
    TableSpec("12.7", "Use of mosquito nets by children", 6, [Col(1, "itn_use_children", 3)],
              population="Children under age 5 who stayed in the household the night before the survey",
              age_group="0-59 months"),
] + [
    # Women: %, N | Men: %, N | Total: %, N
    TableSpec("14.6", "HIV prevalence by socioeconomic", 6, [Col(i, "hiv_prevalence", i + 1)],
              population=_HIV[sex], sex=sex, age_group="15-49")
    for i, sex in ((0, "female"), (2, "male"), (4, "total"))
]

_AGE_TOTAL_TABLES = ("14.6",)
_MMR_POP = "Live births in the 7 years preceding the survey"


def _prep(pages: list[list[str]]) -> list[list[str]]:
    out = []
    for lines in pages:
        toc = sum("...." in l for l in lines) >= 3
        new, tid = [], None
        for s in lines:
            if not toc and s.startswith("Table "):
                m = re.match(r"^Table ([\d.]*\d)", s)
                tid = m.group(1) if m else None
            if tid in _AGE_TOTAL_TABLES:
                if s.startswith("Total 15-49 "):
                    s = "Total " + s[len("Total 15-49 "):]
                elif s.startswith(("50-54 ", "Total 15-54 ")):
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
        out.append(_rec("anc_4plus_visits", _WOMEN_5Y, slug, bl, lab, float(four.group(i + 1)),
                        base=float(nw.group(i + 1).replace(",", "")), table="9.2",
                        code="T9.2:4+", **_W))
    return out


def _mmr(pages) -> list[dict]:
    lines = _last_page(pages, "Table 17.4 Maternal mortality")
    for s in lines:
        m = re.match(r"^Maternal mortality ratio MMR\d? (\d+) CI: \((\d+), (\d+)\)$", s)
        if m:
            return [_rec("maternal_mortality_ratio", _MMR_POP, "total", "Total", "Total",
                         float(m.group(1)), unit="per_100000_live_births",
                         lo=float(m.group(2)), hi=float(m.group(3)), table="17.4",
                         code="T17.4:mmr", **_W)]
    raise ValueError("Table 17.4: MMR row not found")


def parse(local_path: str):
    pages = _prep(read_pdf_lines(local_path))
    recs: list[dict] = []
    for spec in SPECS:
        recs.extend(parse_table(pages, spec, HEADINGS, WRAPPED))
    recs.extend(_anc_by_residence(pages))
    recs.extend(_mmr(pages))
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"zimbabwe_dhs_2015": parse}
SOURCE_FILE = ("Zimbabwe", "zimbabwe_dhs_2015_final_report.pdf")
CHECKS = {
    ("anc_4plus_visits", _WOMEN_5Y): 75.7,
    ("maternal_mortality_ratio", _MMR_POP): 651.0,
    ("stunting", _ANTH): 26.8,
    ("wasting", _ANTH): 3.2,
    ("contraceptive_prevalence_modern", _CMW): 65.8,
    ("contraceptive_prevalence_any", _CMW): 66.8,
    ("fp_demand_satisfied_modern", _CMW): 85.2,
    ("skilled_birth_attendance", _BIRTHS_5Y): 78.1,
    ("facility_delivery", _BIRTHS_5Y): 77.0,
    ("vaccination_dtp3", _V): 83.4,
    ("fully_vaccinated_basic", _V): 76.0,
    ("anaemia_women", _ANW): 26.8,
    ("itn_household_ownership", "Households"): 47.9,
    ("hiv_prevalence", _HIV["female"]): 16.7,
    ("hiv_prevalence", _HIV["male"]): 10.5,
    ("hiv_prevalence", _HIV["total"]): 13.8,
}
