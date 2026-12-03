"""Ethiopia Mini DHS 2019 final report (EPHI with CSA, and ICF) -> tidy health rows.

Official name: "Ethiopia Mini Demographic and Health Survey 2019" (2019
EMDHS). Implemented by the Ethiopian Public Health Institute (EPHI) in
partnership with the Central Statistical Agency (CSA, now the Ethiopian
Statistics Service) and the Federal Ministry of Health; ICF provided
technical assistance through The DHS Program. CSA is a named implementing
partner, so the round counts under the statistics-office rule.

SOURCE: ICF FALLBACK. No copy is held on CSA/ESS's sites (statsethiopia.gov.et,
ess.gov.et: none in their Wayback captures); the report is published by EPHI
and The DHS Program (FR363). See sources/ethiopia_mdhs_2019.yaml.
Data collection March - June 2019, so period = reference_period = 2019.

GEOGRAPHY: 9 regional states and 2 city administrations, heading "Region"
-> breakdown `region` (11 rows).

SPECIAL CASES: ANC 4+ by residence only (Table 7.2, read by `_anc4`);
exclusive breastfeeding from Table 9.3 for the age bands within 0-5 months;
vaccination "all age-appropriate" -> fully_vaccinated_national (as in 2016).

NOT IN THIS ROUND (not in the mini questionnaire): demand satisfied by
modern methods (no unmet-need table), ARI, diarrhoea treatment, low birth
weight, anaemia, ITN, HIV, maternal mortality, health insurance.

Column positions were read off each printed header and checked against a
data row; indices are 0-based among the row's numeric columns.
"""
from __future__ import annotations

import re

from .dhs_report import Col, TableSpec, parse_table, read_pdf_lines, to_frame

SURVEY = "Ethiopia Mini DHS 2019"
REFERENCE_PERIOD = "2019"
PERIOD = "2019"

HEADINGS = {
    "antenatal care visits": "anc_visits",
    "birth interval in months": "birth_interval",
    "previous birth interval": "birth_interval",
    "mother's nutritional status": "mother_nutritional_status",
}
WRAPPED = {"benishangul-", "not interviewed", "not interviewed,", "normal (bmi 18.5-",
           "overweight/obese", "thin (bmi", "found in health", "not found in health", "no card or no", "seen in health"}

_CMW = "Currently married women age 15-49"
_WOMEN_5Y = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_WOMEN_2Y = "Women age 15-49 with a live birth in the 2 years preceding the survey (most recent birth)"
_BIRTHS_5Y = "Live births in the 5 years preceding the survey"
_NB_2Y = "Most recent live births in the 2 years preceding the survey"
_CH1223 = "Children age 12-23 months"
_NUT = "Children under age 5 (de facto, measured)"
_EBF = "Youngest children under age 2 living with their mother"
_NMR5 = "Births in the 5-year period preceding the survey"
_NMR10 = "Births in the 10-year period preceding the survey"

_F = dict(sex="female", age_group="15-49")
_NMR = [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")]

SPECS = [
    # Any, Any modern, F.ster, Pill, IUD, Inj, Implants, M.condom, EC, SDM, LAM, Other, Any trad,
    # Rhythm, Withdrawal, Other, Not using, Total, N
    TableSpec("5.4", "Current use of contraception according to background", 19,
              [Col(0, "contraceptive_prevalence_any", 18),
               Col(1, "contraceptive_prevalence_modern", 18)], population=_CMW, **_F),
    # NN, PNN, 1q0, 4q1, 5q0 by 5-year period
    TableSpec("6.1", "Early childhood mortality rates", 5, _NMR,
              population="Births in the 5-year period indicated", header_end=r"^the survey\b",
              default_breakdown=("years_preceding_survey", "Years preceding the survey")),
    TableSpec("6.2", "Five-year early childhood mortality rates", 5, _NMR, population=_NMR5),
    TableSpec("6.3", "Ten-year early childhood mortality rates", 5, _NMR, population=_NMR10,
              paren_flag="based on 250-499 unweighted person-years of exposure"),
    # Doctor, Nurse/midwife, HO, HEW, TBA, Other, No ANC, Total, % skilled, N women
    TableSpec("7.1", "Antenatal care", 10, [Col(8, "anc_skilled_provider", 9)],
              population=_WOMEN_5Y, **_F),
    # Public, Private, NGO, Home, Other, Total, % facility, N births
    TableSpec("7.5", "Place of delivery", 8, [Col(6, "facility_delivery", 7)], population=_BIRTHS_5Y),
    # Doctor, Nurse/midwife, HO, HEW, TBA, Relative/other, No one, Total, % skilled, N births
    TableSpec("7.6", "Assistance during delivery", 10, [Col(8, "skilled_birth_attendance", 9)],
              population=_BIRTHS_5Y),
    # <4h, 4-23h, 1-2d, 3-6d, 7-41d, DK, No PNC, Total, % in 2 days, N women
    TableSpec("7.8", "Timing of first postnatal check for the mother", 10,
              [Col(8, "postnatal_check_mother_2days", 9)], population=_WOMEN_2Y, **_F),
    # <1h, 1-3h, 4-23h, 1-2d, 3-6d, DK, No PNC, Total, % in 2 days, N births
    TableSpec("7.10", "Timing of first postnatal check for the newborn", 10,
              [Col(8, "postnatal_check_newborn_2days", 9)], population=_NB_2Y),
    # BCG, DPT1-3, Polio0-3, IPV, PCV1-3, Rota1-2, MCV1, all basic, all age-appropriate, none,
    # N (12-23m) | MCV2, all age-appropriate (24-35m), N (24-35m)
    TableSpec("8.2", "Vaccinations by background characteristics", 22,
              [Col(3, "vaccination_dtp3", 18), Col(14, "vaccination_mcv1", 18),
               Col(15, "fully_vaccinated_basic", 18), Col(16, "fully_vaccinated_national", 18)],
              population=_CH1223, age_group="12-23 months"),
    # HAZ: <-3, <-2, mean, N | WHZ: <-3, <-2, >+2, mean, N | WAZ: <-3, <-2, >+2, mean, N
    TableSpec("9.1", "Nutritional status of children", 14,
              [Col(1, "stunting", 3), Col(5, "wasting", 8), Col(6, "overweight", 8),
               Col(10, "underweight", 13)], population=_NUT, age_group="0-59 months"),
    # Not bf, Excl, +water, +non-milk, +milk, +compl., Total, % bf, N youngest, % bottle, N all
    TableSpec("9.3", "Breastfeeding status by age", 11, [Col(1, "exclusive_breastfeeding", 8)],
              population=_EBF, header_end=r"^months\b", default_breakdown=("age", "Age in months")),
]


def _anc4(pages) -> list[dict]:
    """Table 7.2 prints ANC visits as ROWS by residence (Urban, Rural, Total)."""
    rx = re.compile(r"^Table 7\.2\s+Number of antenatal care visits")
    for lines in pages:
        if sum("...." in l for l in lines) >= 3 or not any(rx.match(l) for l in lines):
            continue
        n = v = None
        for l in lines:
            m = re.match(r"^Number of women\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)$", l)
            if m and n is None:
                n = [float(x.replace(",", "")) for x in m.groups()]
            m = re.match(r"^4\+\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)$", l)
            if m and v is None:
                v = [float(x) for x in m.groups()]
        if v:
            n = n or [None] * 3
            return [{"topic": "anc_4plus_visits", "population": _WOMEN_5Y, "sex": "female",
                     "age_group": "15-49", "breakdown": slug, "breakdown_label": lab,
                     "breakdown_value": val, "geography": "Total country", "value": v[k],
                     "unit": "percent", "ci_low": None, "ci_high": None, "base_n": n[k],
                     "flag": "", "table_ref": "Table 7.2", "series_code": f"T7.2:c{k}"}
                    for k, (slug, lab, val) in enumerate([("residence", "Residence", "Urban"),
                                                          ("residence", "Residence", "Rural"),
                                                          ("total", "Total", "Total")])]
    raise ValueError("Table 7.2 '4+' row not found")


_NOTE_STARTS = ("An asterisk indicates", "Figures in parentheses are based")
_EBF_BANDS = {"0-1", "2-3", "4-5", "0-3", "0-5"}


def _pages(path: str) -> list[list[str]]:
    """Engine page lines; un-prefixed notes become "Note: ..."; the page-foot
    "(Continued...)" loses its parenthesis."""
    def fix(l):
        if l.startswith(_NOTE_STARTS):
            return "Note: " + l
        if l.startswith("(Continued"):
            return l[1:]
        return l
    return [[fix(l) for l in p] for p in read_pdf_lines(path)]


def parse(local_path: str):
    pages = _pages(local_path)
    recs = []
    for spec in SPECS:
        rows = parse_table(pages, spec, HEADINGS, WRAPPED)
        if spec.table == "9.3":              # EBF is an under-6-month indicator
            rows = [r for r in rows if r["breakdown_value"] in _EBF_BANDS]
        recs.extend(rows)
    for r in recs:                           # "Benishangul-" wrapped above "Gumuz"
        if r["breakdown_value"] == "Benishangul- Gumuz":
            r["breakdown_value"] = "Benishangul-Gumuz"
            if r["breakdown"] == "region":
                r["geography"] = "Benishangul-Gumuz"
    recs += _anc4(pages)
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"ethiopia_mdhs_2019": parse}
SOURCE_FILE = ("Ethiopia", "ethiopia_mdhs_2019_final_report.pdf")
CHECKS = {
    ("anc_4plus_visits", _WOMEN_5Y): 43.0,
    ("contraceptive_prevalence_any", _CMW): 41.4,
    ("contraceptive_prevalence_modern", _CMW): 40.5,
    ("neonatal_mortality_rate", _NMR5): 33.0,
    ("anc_skilled_provider", _WOMEN_5Y): 73.6,
    ("facility_delivery", _BIRTHS_5Y): 47.5,
    ("skilled_birth_attendance", _BIRTHS_5Y): 49.8,
    ("vaccination_dtp3", _CH1223): 61.1,
    ("fully_vaccinated_basic", _CH1223): 44.1,
    ("stunting", _NUT): 36.8,
    ("wasting", _NUT): 7.0,
    ("underweight", _NUT): 21.3,
}
