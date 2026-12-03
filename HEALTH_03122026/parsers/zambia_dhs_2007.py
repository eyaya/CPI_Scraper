"""Zambia DHS 2007 final report (CSO, with MoH, TDRC, UNZA and Macro International) -> tidy health rows.

Official name: "Zambia Demographic and Health Survey 2007" (2007 ZDHS), DHS-5.
Implemented by the Central Statistical Office (CSO, now the Zambia Statistics
Agency) with the Ministry of Health, the Tropical Diseases Research Centre (TDRC)
and the University of Zambia (UNZA); technical assistance from Macro International
(MEASURE DHS). Fieldwork April - October 2007 -> period 2007, reference_period
"2007".

Source: CSO's own file on its former website
(www.zamstats.gov.zm/media/2007_zdhs_final_report.pdf) via its Wayback `id_`
capture; see sources/zambia_dhs_2007.yaml.

DHS-5 conventions: ANC and postnatal tables cover the most recent live birth in
the 5 years preceding the survey; delivery and birth weight cover all live births
in the 5 years; breastfeeding covers youngest children under three (the 0-5
month rows are kept, the "0-5" row is the Total).

Module-level workarounds (no engine change):
* Table 9.2 (ANC visits) is printed transposed, by residence only: the "4+" row
  and "Number of women" row are read directly (_anc4).
* Tables 14.5 / 14.6 (HIV) print "Total 15-49", a men-only "50-59" row and
  "Total men 15-59": "Total 15-49" becomes "Total", the 15-59 rows are dropped;
  14.6 repeats 14.5's national total, so its Total row is not emitted.
* Table 11.3 (breastfeeding status) is by age only: exclusive breastfeeding is
  kept for the 0-1, 2-3, 4-5 month rows and the "0-5" row (the Total).
* Table 15.4 maternal mortality ratio (0-6 years before the survey, no CI
  printed) is read from its "Maternal mortality ratio" line (_mmr).
* Child mortality by background (8.3, 8.4) is for the 10-year period and has no
  Total; the national NMR is 8.1's (5-year windows, no CI printed).

NOT IN THIS ROUND: demand satisfied by modern methods (Table 7.3.1 prints only
total demand satisfied); postnatal check of the mother within 2 days (Table 9.8
prints the timing distribution "less than 4 hours / 4-23 hours / 2 days" without
a "within two days" figure, and figures are never derived); postnatal check of
the newborn (not tabulated); zinc and ORS+zinc (no zinc column in 10.9); anaemia
(no haemoglobin testing in 2007); health insurance (Tables 3.8.1/3.8.2 print each
scheme and "None" but no "any insurance" column); ANC 8+; national-schedule
vaccination (basic vaccinations only).
"""
from __future__ import annotations

import re

from .dhs_report import Col, TableSpec, parse_table, read_pdf_lines, to_frame

SURVEY = "Zambia DHS 2007"
PERIOD = "2007"
REFERENCE_PERIOD = "2007"

HEADINGS = {
    "province": "region",
    "age in years": "age",
    "religion": "religion",
    "employment (past 12 months)": "employment",
    "type of union": "union_type",
    "male circumcision": "circumcision",
    "times slept away from home in past 12 months": "times_away",
    "time away in past 12 months": "time_away",
    "currently pregnant": "maternity_status",
    "antenatal care visits": "anc_visits",
    "type of diarrhoea": "diarrhoea_type",
    "birth size": "size_at_birth",
    "anc for last birth in the past 3 years": "anc_last_birth",
}
WRAPPED = {"overweight/obese", "thin", "normal", "not interviewed, and not", "not interviewed, but in", "anc provided by other than the"}

_CMW = "Currently married women age 15-49"
_LB5 = "Live births in the 5 years preceding the survey"
_WOMEN_LB5 = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_LBW = "Live births in the 5 years preceding the survey with a reported birth weight"
_V = "Children age 12-23 months"
_ARI = "Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey"
_DIA = "Children under age 5 with diarrhoea in the 2 weeks preceding the survey"
_ANTH = "Children under age 5 (de facto, measured)"
_EBF = "Youngest children age 0-5 months living with their mother"
_ITNC = "Children under age 5 who stayed in the household the night before the survey"
_MORT10 = "Births in the 10-year period preceding the survey"
HIV_W = "Women age 15-49 tested for HIV"
HIV_M = "Men age 15-49 tested for HIV"
HIV_T = "Women and men age 15-49 tested for HIV"
MMR_POP = "Live births in the 7 years preceding the survey"
_MORT = dict(unit="per_1000_live_births")


def _hiv(table, title):
    # Women: % HIV positive, N | Men: % HIV positive, N | Total: % HIV positive, N
    return [TableSpec(table, title, 6, [Col(i, "hiv_prevalence", i + 1)], population=pop,
                      sex=sex, age_group="15-49")
            for i, sex, pop in ((0, "female", HIV_W), (2, "male", HIV_M), (4, "total", HIV_T))]


SPECS = [
    # Any, Any modern, F.ster, Pill, IUD, Inj, Impl, M.condom, F.condom, LAM, Any trad, Rhythm,
    # Withdrawal, Other, Not using, Total, N women
    TableSpec("5.5", "Current use of contraception by background", 17,
              [Col(0, "contraceptive_prevalence_any", 16), Col(1, "contraceptive_prevalence_modern", 16)],
              population=_CMW, sex="female", age_group="15-49"),
    # NN, PNN, 1q0, 4q1, 5q0 by 5-year period preceding the survey
    TableSpec("8.1", "Early childhood mortality rates", 5,
              [Col(0, "neonatal_mortality_rate", **_MORT)],
              population="Births in the 5-year period indicated", header_end=r"^the survey\b",
              default_breakdown=("years_preceding_survey", "Years preceding the survey")),
    TableSpec("8.3", "Early childhood mortality rates by socioeconomic", 5,
              [Col(0, "neonatal_mortality_rate", **_MORT)], population=_MORT10,
              paren_flag="based on 250-499 unweighted cases"),
    TableSpec("8.4", "Early childhood mortality rates by demographic", 5,
              [Col(0, "neonatal_mortality_rate", **_MORT)], population=_MORT10,
              header_end=r"^characteristic\b", paren_flag="based on 250-499 unweighted cases"),
    # Doctor, Clinical officer, Nurse/midwife, TBA, Other, No one, Missing, Total, % skilled, N
    TableSpec("9.1", "Antenatal care", 10, [Col(8, "anc_skilled_provider", 9)],
              population=_WOMEN_LB5, sex="female", age_group="15-49"),
    # Public, Private, Home, Other, Missing, Total, % facility, N births
    TableSpec("9.5", "Place of delivery", 8, [Col(6, "facility_delivery", 7)], population=_LB5),
    # Doctor, CO, Nurse/midwife, TBA, Relative/other, No one, DK/missing, Total, % skilled,
    # % C-section, N births
    TableSpec("9.6", "Assistance during delivery", 11,
              [Col(8, "skilled_birth_attendance", 10)], population=_LB5),
    # <2.5 kg, 2.5+, Total, N with weight, % with reported weight | size: very small,
    # smaller, average+, DK, Total, N births
    TableSpec("10.1", "Children's weight and size at birth", 11,
              [Col(0, "low_birth_weight", 3)], population=_LBW),
    # BCG, DPT1-3, Polio0-4, Measles, All basic, None, % card seen, N
    TableSpec("10.3", "Vaccinations by background characteristics", 14,
              [Col(3, "vaccination_dtp3", 13), Col(9, "vaccination_mcv1", 13),
               Col(10, "fully_vaccinated_basic", 13)],
              population=_V, age_group="12-23 months"),
    # % ARI, N children, % advice/treatment from facility/provider, % antibiotics, N with ARI
    TableSpec("10.5", "Prevalence and treatment of symptoms of ARI", 5,
              [Col(2, "ari_care_sought", 4)], population=_ARI, age_group="0-59 months"),
    # Sought, ORS, RHF, ORS or RHF, Incr. fluids, ORT or incr., Antibiotic, Antimotility,
    # IV, Home remedy, No treatment, N with diarrhoea
    TableSpec("10.9", "Diarrhoea treatment", 12, [Col(1, "diarrhoea_ors", 11)],
              population=_DIA, age_group="0-59 months"),
    # HAZ: <-3, <-2, mean | WHZ: <-3, <-2, >+2, mean | WAZ: <-3, <-2, >+2, mean | N
    TableSpec("11.1", "Nutritional status of children", 12,
              [Col(1, "stunting", 11), Col(4, "wasting", 11), Col(5, "overweight", 11),
               Col(8, "underweight", 11)],
              population=_ANTH, age_group="0-59 months"),
    # Not bf, Exclusive, +water, +non-milk, +other milk, +complementary, Total,
    # % currently bf, N youngest, % bottle, N
    TableSpec("11.3", "Breastfeeding status by age", 11, [Col(1, "exclusive_breastfeeding", 8)],
              population=_EBF, age_group="0-5 months", header_end=r"^in months\b",
              default_breakdown=("age", "Age in months")),
    # Any net: >=1, >1, avg | ever-treated: >=1, >1, avg | ITN: >=1, >1, avg | N households
    TableSpec("12.1", "Ownership of mosquito nets", 10,
              [Col(6, "itn_household_ownership", 9)], population="Households"),
    # % any net, ever-treated, ITN, N children
    TableSpec("12.2", "Use of mosquito nets by children", 4,
              [Col(2, "itn_use_children", 3)], population=_ITNC, age_group="0-59 months"),
    *_hiv("14.5", "HIV prevalence by socio-economic"),
    *_hiv("14.6", "HIV prevalence by demographic"),
]

_HIV_TABLES = ("14.5", "14.6")
_DROP_TOTAL = {"14.6"}
_EBF_AGES = {"0-1", "2-3", "4-5"}


def _prep(pages: list[list[str]]) -> list[list[str]]:
    out = []
    for lines in pages:
        toc = sum("...." in l for l in lines) >= 3
        new, tid = [], None
        for s in lines:
            if not toc and re.match(r"^Table \d", s):
                m = re.match(r"^Table ([\d.]*\d)", s)
                tid = m.group(1) if m else None
            if tid in _HIV_TABLES:
                if s.startswith("Total 15-49 "):
                    s = "Total " + s[len("Total 15-49 "):]
                elif re.match(r"^(50-59|Total men 15-59) ", s):
                    continue
            if tid == "11.3":
                age = s.split(" ", 1)[0]
                if re.fullmatch(r"\d+-\d+", age) and len(s.split()) == 12:
                    if age == "0-5":
                        s = "Total " + s.split(" ", 1)[1]
                    elif age not in _EBF_AGES:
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


def _rec(topic, population, slug, blabel, bval, value, unit="percent", base=None,
         table="", code="", sex="total", age_group="Total"):
    return {"topic": topic, "population": population, "sex": sex, "age_group": age_group,
            "breakdown": slug, "breakdown_label": blabel, "breakdown_value": bval,
            "geography": "Total country", "value": value, "unit": unit, "ci_low": None,
            "ci_high": None, "base_n": base, "flag": "", "table_ref": f"Table {table}",
            "series_code": code}


def _anc4(pages) -> list[dict]:
    """Table 9.2 is transposed (rows = visit categories, columns = Urban, Rural, Total)."""
    lines = _last_page(pages, "Table 9.2 Number of antenatal care visits")
    num = r"([\d,]+(?:\.\d+)?)"
    four = [re.match(rf"^4\+ {num} {num} {num}$", s) for s in lines]
    nw = [re.match(rf"^Number of women {num} {num} {num}$", s) for s in lines]
    four, nw = [m for m in four if m], [m for m in nw if m]
    if len(four) != 1 or len(nw) != 1:
        raise ValueError("Table 9.2: '4+' or 'Number of women' row not found once")
    out = []
    for i, lab in enumerate(("Urban", "Rural", "Total")):
        slug, bl = ("total", "Total") if lab == "Total" else ("residence", "Residence")
        out.append(_rec("anc_4plus_visits", _WOMEN_LB5, slug, bl, lab, float(four[0].group(i + 1)),
                        base=float(nw[0].group(i + 1).replace(",", "")), table="9.2",
                        code="T9.2:4+", sex="female", age_group="15-49"))
    return out


def _mmr(pages) -> list[dict]:
    lines = _last_page(pages, "Table 15.4 Direct estimates of maternal mortality")
    for s in lines:
        m = re.match(r"^Maternal mortality ratio\d? (\d+) \d+ \d+$", s)
        if m:
            return [_rec("maternal_mortality_ratio", MMR_POP, "total", "Total", "Total",
                         float(m.group(1)), unit="per_100000_live_births", table="15.4",
                         code="T15.4:mmr", sex="female", age_group="15-49")]
    raise ValueError("Table 15.4: MMR row not found")


def parse(local_path: str):
    pages = _prep(read_pdf_lines(local_path))
    recs: list[dict] = []
    for spec in SPECS:
        got = parse_table(pages, spec, HEADINGS, WRAPPED)
        if spec.table in _DROP_TOTAL:
            got = [r for r in got if r["breakdown"] != "total"]
        recs.extend(got)
    recs.extend(_anc4(pages))
    recs.extend(_mmr(pages))
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"zambia_dhs_2007": parse}
SOURCE_FILE = ("Zambia", "zambia_dhs_2007_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_any", _CMW): 40.8,
    ("contraceptive_prevalence_modern", _CMW): 32.7,
    ("anc_skilled_provider", _WOMEN_LB5): 93.7,
    ("anc_4plus_visits", _WOMEN_LB5): 60.3,
    ("facility_delivery", _LB5): 47.7,
    ("skilled_birth_attendance", _LB5): 46.5,
    ("low_birth_weight", _LBW): 9.3,
    ("vaccination_dtp3", _V): 79.7,
    ("fully_vaccinated_basic", _V): 67.6,
    ("stunting", _ANTH): 45.4,
    ("underweight", _ANTH): 14.6,
    ("exclusive_breastfeeding", _EBF): 60.9,
    ("itn_household_ownership", "Households"): 53.3,
    ("itn_use_children", _ITNC): 28.5,
    ("hiv_prevalence", HIV_W): 16.1,
    ("hiv_prevalence", HIV_M): 12.3,
    ("hiv_prevalence", HIV_T): 14.3,
    ("maternal_mortality_ratio", MMR_POP): 591.0,
}
