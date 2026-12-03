"""South Africa DHS 2016 final report (NDoH, Stats SA, SAMRC, with ICF) -> tidy health rows.

Official name: "South Africa Demographic and Health Survey 2016" (SADHS 2016),
DHS-7. Implemented by the National Department of Health (NDoH), Statistics
South Africa (Stats SA) and the South African Medical Research Council (SAMRC);
ICF provided technical assistance through The DHS Program. Stats SA is a named
implementing partner (it ran the fieldwork and published the Key Indicators
Report as its Report 03-00-09). Fieldwork June - November 2016 -> period 2016,
reference_period "2016".

Source: Stats SA hosts only the Key Indicators Report (May 2017) and a data
quality report under publications/Report 03-00-09/; no NSO-hosted copy of the
final report (January 2019) exists, so this is the FALLBACK copy from The DHS
Program (dhsprogram.com/pubs/pdf/FR337/FR337.pdf); see sources/south_africa.yaml.
Nine provinces -> breakdown `region`; "Population group" -> `population_group`.

South African conventions: residence is "Urban" / "Non-urban"; contraceptive
use (7.3.2) is tabulated for sexually active women (no married-women table by
background); demand for contraception (7.11.1) for in-union women (= the
house string "Currently married women", married or living together); health
insurance (medical aid) and adult anaemia are for age 15 and older.

Layout quirks handled in this module (the shared engine is unchanged):
* Table 9.2 (ANC visits) is printed transposed, by residence only: the "4+"
  row is read directly (_anc_by_residence).
* Table 13.4 (HIV) prints its national row as "Total 15-49" (read as Total)
  and "(<0.1)" for a near-zero cell (not a number: blanked, not emitted).
* Continued table pages carry a sideways running header that PyMuPDF returns
  as one-word lines ("Child", "(Continued…)", "Health", "•", page number):
  dropped before parsing.
* Tables 15.1 (health insurance) and 16.13.1 (anaemia in women) are for age
  15 and older and print "Total 15+" (read as the Total of the 15+ population)
  and "Total 15-49" (emitted separately, _totals_1549, as the national figure
  for women / men age 15-49).
* Table 11.3 (breastfeeding) is by age in months only, with no Total row: the
  exclusive-breastfeeding column is emitted for every printed age band.

NOT IN THIS ROUND: maternal_mortality_ratio (Chapter 14 estimates only the
pregnancy-related mortality ratio, a different quantity: deaths during
pregnancy or within 42 days whatever the cause); itn_household_ownership /
itn_use_children (no malaria chapter); neonatal mortality for the 10-year
breakdowns (Table 8.3 prints only infant, child and under-5 rates);
anc_8plus_visits (not tabulated).
"""
from __future__ import annotations

import re

from .dhs_report import Col, TableSpec, parse_table, read_pdf_lines, to_frame

SURVEY = "South Africa DHS 2016"
PERIOD = "2016"
REFERENCE_PERIOD = "2016"

HEADINGS = {
    "province": "region",
    "population group": "population_group",
    "religion": "religion",
    "employment (past 12 months)": "employment",
    "type of diarrhoea": "diarrhoea_type",
    "cigarette use": "smoking_status",
}
WRAPPED = {"not interviewed, but", "not interviewed, and not", "secondary", "primary", "more than", "western", "eastern", "northern", "north", "free", "don't know number of", "underweight (bmi", "normal (bmi", "overweight/obese", "overweight/obese (bmi", "thin (bmi", "normal", "overweight", "obese", "thin"}

_SAW = "Sexually active women age 15-49"
_CMW = "Currently married women age 15-49"
_WOMEN_5Y = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_WOMEN_2Y = "Women age 15-49 with a live birth in the 2 years preceding the survey (most recent birth)"
_BIRTHS_5Y = "Live births in the 5 years preceding the survey"
_NB_2Y = "Most recent live births in the 2 years preceding the survey"
_LBW = "Live births in the 5 years preceding the survey with a reported birth weight"
_ANTH = "Children under age 5 (de facto, measured)"
_ANC = "Children age 6-59 months tested for anaemia"
_ANW = "Women age 15 and older tested for anaemia"
_V = "Children age 12-23 months"
_HIV = {"female": "Women age 15-49 tested for HIV", "male": "Men age 15-49 tested for HIV",
        "total": "Women and men age 15-49 tested for HIV"}
_MORT = dict(unit="per_1000_live_births")
_W = dict(sex="female", age_group="15-49")

SPECS = [
    # Any, Any modern, F.ster, M.ster, Pill, IUD, Inj 3-month, Inj 2-month, Implants,
    # M.condom, F.condom, EC, Other, Any trad, Rhythm, Withdrawal, Not using, Total, N
    TableSpec("7.3.2", "Current use of contraception according to background", 19,
              [Col(0, "contraceptive_prevalence_any", 18),
               Col(1, "contraceptive_prevalence_modern", 18)], population=_SAW, **_W),
    # Unmet (x3), Met (x3), Demand (x3), N, % satisfied, % satisfied modern
    TableSpec("7.11.1", "Need and demand for contraception among in-union", 12,
              [Col(11, "fp_demand_satisfied_modern", 9)], population=_CMW, **_W),
    # NN, PNN, 1q0, 4q1, 5q0 (5-year periods)
    TableSpec("8.1", "Early childhood mortality rates", 5,
              [Col(0, "neonatal_mortality_rate", **_MORT)],
              population="Births in the 5-year period indicated",
              header_end=r"^Years preceding the survey \(NN\)",
              default_breakdown=("years_preceding_survey", "Years preceding the survey")),
    TableSpec("8.2", "Five-year early childhood mortality rates", 5,
              [Col(0, "neonatal_mortality_rate", **_MORT)],
              population="Births in the 5-year period preceding the survey"),
    # Doctor, Nurse/midwife, CHW, TBA, Other, No ANC, Total, % skilled, N
    TableSpec("9.1", "Antenatal care", 9, [Col(7, "anc_skilled_provider", 8)],
              population=_WOMEN_5Y, **_W),
    # Public, Private, Home, Other, Total, % facility, N births
    TableSpec("9.5", "Place of delivery", 7, [Col(5, "facility_delivery", 6)],
              population=_BIRTHS_5Y),
    # Doctor, Nurse/midwife, TBA, Relative/friend/other, No one, Total, % skilled, N
    TableSpec("9.6", "Assistance during delivery", 8,
              [Col(6, "skilled_birth_attendance", 7)], population=_BIRTHS_5Y),
    # <4h, 4-23h, 1-2d, 3-6d, 7-41d, DK, No PNC, Total, % in 2 days, N women
    TableSpec("9.9", "Timing of first postnatal check for the mother", 10,
              [Col(8, "postnatal_check_mother_2days", 9)], population=_WOMEN_2Y, **_W),
    # <1h, 1-3h, 4-23h, 1-2d, 3-6d, DK, No PNC, Total, % in 2 days, N births
    TableSpec("9.11", "Timing of first postnatal check for the newborn", 10,
              [Col(8, "postnatal_check_newborn_2days", 9)], population=_NB_2Y),
    # Very small, smaller, average+, DK, Total, % reported, N, % <2.5 kg, N
    TableSpec("10.1", "Child’s size and weight at birth", 9,
              [Col(7, "low_birth_weight", 8)], population=_LBW),
    # BCG, OPV0-1, DTaP-IPV-Hib1-3, HepB1-3, PCV1-3, RV1-2, Measles1, all basic,
    # all age-appropriate, none, N (12-23m) | DTaP booster, Measles2, all age-appr., N (24-35m)
    TableSpec("10.4", "Vaccinations by background characteristics", 23,
              [Col(5, "vaccination_dtp3", 18), Col(14, "vaccination_mcv1", 18),
               Col(15, "fully_vaccinated_basic", 18), Col(16, "fully_vaccinated_national", 18)],
              population=_V, age_group="12-23 months"),
    # % ARI, N children, % advice/treatment sought, % same/next day, N with ARI
    TableSpec("10.8", "Prevalence and treatment of symptoms of ARI", 5,
              [Col(2, "ari_care_sought", 4)],
              population="Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # ORS, RHF, ORS or RHF, Zinc, ORS+zinc, ORS or incr., ORT, CF+ORT, CF+ORT+zinc,
    # Antibiotic, Antimotility, IV, Home remedy, No treatment, N
    TableSpec("10.14", "Oral rehydration therapy, zinc", 15,
              [Col(0, "diarrhoea_ors", 14), Col(3, "diarrhoea_zinc", 14),
               Col(4, "diarrhoea_ors_zinc", 14)],
              population="Children under age 5 with diarrhoea in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # HAZ: <-3, <-2, mean, N | WHZ: <-3, <-2, >+2, mean, N | WAZ: <-3, <-2, >+2, mean, N
    TableSpec("11.1", "Nutritional status of children", 14,
              [Col(1, "stunting", 3), Col(5, "wasting", 8), Col(6, "overweight", 8),
               Col(10, "underweight", 13)], population=_ANTH, age_group="0-59 months"),
    # Not bf, Exclusive, +water, +non-milk, +other milk, +complementary, Total,
    # % currently bf, N youngest <2 with mother, % bottle, N all <2
    TableSpec("11.3", "Breastfeeding status by age", 11,
              [Col(1, "exclusive_breastfeeding", 8)],
              population="Youngest children under age 2 living with their mother",
              header_end=r"^months feeding",
              default_breakdown=("age", "Age in months")),
    # Any, mild, moderate, severe, N
    TableSpec("11.10", "Prevalence of anaemia in children", 5, [Col(0, "anaemia_children", 4)],
              population=_ANC, age_group="6-59 months"),
    TableSpec("16.13.1", "Prevalence of anaemia in women", 5, [Col(0, "anaemia_women", 4)],
              population=_ANW, sex="female", age_group="15+"),
    # Women: % covered, N | Men: % covered, N
    TableSpec("15.1", "Health insurance coverage", 4, [Col(0, "health_insurance_coverage", 1)],
              population="Women age 15 and older", sex="female", age_group="15+"),
    TableSpec("15.1", "Health insurance coverage", 4, [Col(2, "health_insurance_coverage", 3)],
              population="Men age 15 and older", sex="male", age_group="15+"),
] + [
    # Women: %, N | Men: %, N | Total: %, N
    TableSpec("13.4", "HIV prevalence by sociodemographic characteristics: Women and men age 15-49",
              6, [Col(i, "hiv_prevalence", i + 1)], population=_HIV[sex], sex=sex,
              age_group="15-49")
    for i, sex in ((0, "female"), (2, "male"), (4, "total"))
]


_AGE15 = ("15.1", "16.13.1")
_NUM = r"([\d,]+(?:\.\d+)?)"


def _totals_1549(pages) -> list[dict]:
    """Tables 15.1 / 16.13.1 (age 15+) also print a "Total 15-49" row: emitted as the
    national figure for the 15-49 population, comparable with other DHS rounds."""
    out = []
    ins = _last_page(pages, "Table 15.1 Health insurance coverage")
    m = next((re.match(rf"^Total 15-49 {_NUM} {_NUM} {_NUM} {_NUM}$", l) for l in ins
              if l.startswith("Total 15-49 ")), None)
    ane = _last_page(pages, "Table 16.13.1 Prevalence of anaemia in women")
    a = next((re.match(rf"^Total 15-49 {_NUM} {_NUM} {_NUM} {_NUM} {_NUM}$", l) for l in ane
              if l.startswith("Total 15-49 ")), None)
    if not (m and a):
        raise ValueError("Tables 15.1 / 16.13.1: 'Total 15-49' row not found")
    f = lambda g: float(g.replace(",", ""))
    out.append(_rec("health_insurance_coverage", "Women age 15-49", "total", "Total", "Total",
                    f(m.group(1)), base=f(m.group(2)), table="15.1", code="T15.1:c0:15-49", **_W))
    out.append(_rec("health_insurance_coverage", "Men age 15-49", "total", "Total", "Total",
                    f(m.group(3)), base=f(m.group(4)), table="15.1", code="T15.1:c2:15-49",
                    sex="male", age_group="15-49"))
    out.append(_rec("anaemia_women", "Women age 15-49 tested for anaemia", "total", "Total",
                    "Total", f(a.group(1)), base=f(a.group(5)), table="16.13.1",
                    code="T16.13.1:c0:15-49", **_W))
    return out


def _prep(pages: list[list[str]]) -> list[list[str]]:
    out = []
    for lines in pages:
        toc = sum("...." in l for l in lines) >= 3
        new, tid = [], None
        for s in lines:
            if not toc and s.startswith("Table "):
                m = re.match(r"^Table ([\d.]*\d)", s)
                tid = m.group(1) if m else None
            # sideways running header on continued table pages: "Child" / "(Continued…)" /
            # "Health" / "•" / page number, one word per line
            if re.fullmatch(r"\(Continued\W*\)|•|Child|Health|\d{1,3}", s.strip()):
                continue
            if tid in _AGE15 and not toc:
                if s.startswith("Total 15+ "):
                    s = "Total " + s[len("Total 15+ "):]
                elif s.startswith("Total 15-49 "):
                    continue      # read separately by _totals_1549
            if tid == "13.4":
                if s.startswith("Total 15-49 "):
                    s = "Total " + s[len("Total 15-49 "):]
                s = re.sub(r"(?<=\s)\(<0\.1\)(?=\s|$)", "na", s)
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


def _anc_by_residence(pages) -> list[dict]:
    """Table 9.2 is transposed (rows = visit categories, columns = Urban, Non-urban, Total)."""
    lines = _last_page(pages, "Table 9.2 Number of antenatal care visits")
    num = r"([\d,]+(?:\.\d+)?)"
    four = next((re.match(rf"^4\+ {num} {num} {num}$", s) for s in lines
                 if re.match(r"^4\+ ", s)), None)
    nw = next((re.match(rf"^Number of women {num} {num} {num}$", s) for s in lines
               if s.startswith("Number of women ")), None)
    if not (four and nw):
        raise ValueError("Table 9.2: '4+' or 'Number of women' row not found")
    out = []
    for i, lab in enumerate(("Urban", "Non-urban", "Total")):
        slug, bl = ("total", "Total") if lab == "Total" else ("residence", "Residence")
        out.append(_rec("anc_4plus_visits", _WOMEN_5Y, slug, bl, lab, float(four.group(i + 1)),
                        base=float(nw.group(i + 1).replace(",", "")), table="9.2",
                        code="T9.2:4+", **_W))
    return out


def parse(local_path: str):
    raw = read_pdf_lines(local_path)
    extra = _totals_1549(raw)
    pages = _prep(raw)
    recs: list[dict] = []
    for spec in SPECS:
        recs.extend(parse_table(pages, spec, HEADINGS, WRAPPED))
    recs.extend(_anc_by_residence(pages))
    recs.extend(extra)
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"south_africa_dhs_2016": parse}
SOURCE_FILE = ("South_Africa", "south_africa_dhs_2016_final_report.pdf")
CHECKS = {
    ("hiv_prevalence", _HIV["female"]): 27.3,
    ("hiv_prevalence", _HIV["male"]): 14.4,
    ("hiv_prevalence", _HIV["total"]): 21.2,
    ("neonatal_mortality_rate", "Births in the 5-year period preceding the survey"): 21.0,
    ("contraceptive_prevalence_modern", _SAW): 59.3,
    ("anc_4plus_visits", _WOMEN_5Y): 75.5,
    ("contraceptive_prevalence_any", _SAW): 59.6,
    ("fp_demand_satisfied_modern", _CMW): 77.8,
    ("skilled_birth_attendance", _BIRTHS_5Y): 96.7,
    ("facility_delivery", _BIRTHS_5Y): 95.9,
    ("stunting", _ANTH): 27.4,
    ("vaccination_dtp3", _V): 65.0,
    ("anaemia_children", _ANC): 61.3,
    ("anaemia_women", "Women age 15-49 tested for anaemia"): 33.3,
    ("health_insurance_coverage", "Women age 15 and older"): 15.5,
}
