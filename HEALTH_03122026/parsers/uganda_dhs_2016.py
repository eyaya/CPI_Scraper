"""Uganda DHS 2016 final report (UBOS, with ICF) -> tidy health rows.

Source: "Uganda Demographic and Health Survey 2016" main report, UBOS's own
file (ubos.org/wp-content/uploads/publications/07_2018UDHS_2016_FInal.pdf;
see sources/uganda_dhs_2016.yaml). Official short name "UDHS 2016".
Fieldwork 20 June - 16 December 2016, so period = reference_period = 2016.

Geography: the report prints 15 regions (South Central, North Central,
Kampala, Busoga, ..., Ankole) -> `region`; it also prints a "Special area"
group (Island districts, Mountain districts, Greater Kampala) -> breakdown
`special_area` (overlapping groupings, not regions).

NOT IN THIS ROUND: HIV prevalence (no HIV testing; the 2016 Uganda
Population-based HIV Impact Assessment tested instead); health insurance
coverage (Tables 3.9.1/3.9.2 print coverage by type only among those who had
heard of insurance, no "any coverage" column - not derived).

SPECIAL CASES: ANC 4+ visits is printed by residence only (Table 9.2, visits
as rows), read by `_anc4`; the MMR is one line with its CI (Table 15.4), read
by `_mmr`; exclusive breastfeeding comes from Table 11.3, kept for the age
bands within 0-5 months only. `_pages` marks the report's un-prefixed table
notes ("An asterisk indicates ...", "ORS = ...") as notes so they end a table.

Column positions below were read off each table's printed header and checked
against a row (comment shows the header order). Indices are 0-based among the
row's numeric columns.
"""
from __future__ import annotations

import re

from .dhs_report import Col, TableSpec, parse_table, read_pdf_lines, to_frame

SURVEY = "Uganda DHS 2016"
REFERENCE_PERIOD = "2016"
PERIOD = "2016"

HEADINGS = {
    "disability status": "disability_status",
    "mother's disability status": "disability_status",
    "special area": "special_area",
    "number of living children": "living_children",
    "mother's interview status": "mother_interview_status",
    "number of children ever born": "children_ever_born",
    "birth size": "size_at_birth",
}
WRAPPED = {
    "a lot of difficulty or", "some or no difficulty", "island", "mountain",
    "normal (bmi 18.5-", "overweight/",
}

_WOMEN_5Y = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_WOMEN_2Y = "Women age 15-49 with a live birth in the 2 years preceding the survey (most recent birth)"
_BIRTHS_5Y = "Live births in the 5 years preceding the survey"

SPECS = [
    # Any, Any modern, F.ster, M.ster, Pill, IUD, Inj, Impl, M.condom, F.condom, EC, SDM, LAM,
    # Other modern, Any trad, Rhythm, Withdrawal, Other, Not using, Total, N
    TableSpec("7.4.1", "Current use of contraception according to background", 21,
              [Col(0, "contraceptive_prevalence_any", 20),
               Col(1, "contraceptive_prevalence_modern", 20)],
              sections={"CURRENTLY MARRIED WOMEN": "Currently married women age 15-49",
                        "SEXUALLY ACTIVE UNMARRIED WOMEN": "Sexually active unmarried women age 15-49"},
              sex="female", age_group="15-49"),
    # Unmet (spacing, limiting, total), Met (x3), Demand (x3), N, % satisfied, % satisfied modern
    TableSpec("7.13.1", "Need and demand for family planning among currently married", 12,
              [Col(11, "fp_demand_satisfied_modern", 9)],
              population="Currently married women age 15-49", sex="female", age_group="15-49"),
    # NN, PNN, 1q0, 4q1, 5q0 (no CI printed)
    TableSpec("8.1", "Early childhood mortality rates", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 5-year period indicated", header_end=r"^survey\b",
              default_breakdown=("years_preceding_survey", "Years preceding the survey")),
    TableSpec("8.2", "Five-year early childhood mortality rates", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 5-year period preceding the survey"),
    TableSpec("8.3", "Ten-year early childhood mortality rates", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 10-year period preceding the survey",
              paren_flag="based on 250-499 children"),
    # Doctor, Nurse/midwife, Medical assistant/clinical officer, Nursing aide, TBA, Other,
    # No ANC, Total, % skilled, N women
    TableSpec("9.1", "Antenatal care", 10,
              [Col(8, "anc_skilled_provider", 9)],
              population=_WOMEN_5Y, sex="female", age_group="15-49"),
    # Public, Private, Home, Other, Total, % in facility, N births
    TableSpec("9.5", "Place of delivery", 7,
              [Col(5, "facility_delivery", 6)], population=_BIRTHS_5Y),
    # Doctor, Nurse/midwife, Med.asst/CO, Nursing aide, TBA, Relative/other, No one, DK,
    # Total, % skilled, N births
    TableSpec("9.6", "Assistance during delivery", 11,
              [Col(9, "skilled_birth_attendance", 10)], population=_BIRTHS_5Y),
    # <4h, 4-23h, 1-2d, 3-6d, 7-41d, DK, No PNC, Total, % PNC in 2 days, N women
    TableSpec("9.9", "Timing of first postnatal check for the mother", 10,
              [Col(8, "postnatal_check_mother_2days", 9)],
              population=_WOMEN_2Y, sex="female", age_group="15-49"),
    # <1h, 1-3h, 4-23h, 1-2d, 3-6d, DK, No PNC, Total, % PNC in 2 days, N births
    TableSpec("9.11", "Timing of first postnatal check for the newborn", 10,
              [Col(8, "postnatal_check_newborn_2days", 9)],
              population="Most recent live births in the 2 years preceding the survey"),
    # Size: very small, smaller, average+, DK, Total; % with reported weight, N births;
    # % < 2.5 kg, N births with reported weight
    TableSpec("10.1", "Child", 9,
              [Col(7, "low_birth_weight", 8)],
              population="Live births in the 5 years preceding the survey with a reported birth weight"),
    # BCG, DPT-HepB-Hib 1-3, Polio 0-3, IPV, PCV 1-3, Rota 1-3, Measles, all basic,
    # all age-appropriate, none, N
    TableSpec("10.3", "Vaccinations by background characteristics", 20,
              [Col(3, "vaccination_dtp3", 19), Col(15, "vaccination_mcv1", 19),
               Col(16, "fully_vaccinated_basic", 19), Col(17, "fully_vaccinated_national", 19)],
              population="Children age 12-23 months", age_group="12-23 months"),
    # % ARI symptoms, N children, % care sought from facility/provider, % same/next day, N with ARI
    TableSpec("10.5", "Prevalence and treatment of symptoms of ARI", 5,
              [Col(2, "ari_care_sought", 4)],
              population="Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # ORS, RHF, ORS or RHF, Zinc, ORS+zinc, ORS or incr. fluids, ORT, ORT+CF, Antibiotic,
    # Antimotility, IV, Home remedy, Missing, No treatment, N with diarrhoea
    TableSpec("10.10", "Oral rehydration therapy, zinc", 15,
              [Col(0, "diarrhoea_ors", 14), Col(3, "diarrhoea_zinc", 14),
               Col(4, "diarrhoea_ors_zinc", 14)],
              population="Children under age 5 with diarrhoea in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # HAZ: <-3, <-2, mean, N | WHZ: <-3, <-2, >+2, mean, N | WAZ: <-3, <-2, >+2, mean, N
    TableSpec("11.1", "Nutritional status of children", 14,
              [Col(1, "stunting", 3), Col(5, "wasting", 8), Col(6, "overweight", 8),
               Col(10, "underweight", 13)],
              population="Children under age 5 (de facto, measured)", age_group="0-59 months"),
    # Not bf, Exclusive, +water, +non-milk, +other milk, +compl. foods, Total, % currently bf,
    # N youngest, % bottle, N all children
    TableSpec("11.3", "Breastfeeding status by age", 11,
              [Col(1, "exclusive_breastfeeding", 8)],
              population="Youngest children under age 2 living with their mother",
              header_end=r"^months\b", default_breakdown=("age", "Age in months")),
    # Any, mild, moderate, severe, N
    TableSpec("11.8", "Prevalence of anaemia in children", 5,
              [Col(0, "anaemia_children", 4)],
              population="Children age 6-59 months tested for anaemia", age_group="6-59 months"),
    TableSpec("11.13.1", "Prevalence of anaemia in women", 5,
              [Col(0, "anaemia_women", 4)],
              population="Women age 15-49 tested for anaemia", sex="female", age_group="15-49"),
    # % any net, % ITN, avg nets, avg ITNs, N hh, % 1 net/2 persons any, ITN, N hh
    TableSpec("12.1", "Household possession of mosquito nets", 8,
              [Col(1, "itn_household_ownership", 4)], population="Households"),
    # % any net, % ITN, N children | in hh with ITN: % ITN, N
    TableSpec("12.7", "Use of mosquito nets by children", 5,
              [Col(1, "itn_use_children", 2)],
              population="Children under age 5 who stayed in the household the night before the survey",
              age_group="0-59 months"),
]


def _mmr(pages, table: str, title: str) -> dict:
    """Table 15.4 prints the MMR as one line: 'Maternal mortality ratio (MMR)2 336 CI: (272,401)'."""
    rx = re.compile(rf"^Table {re.escape(table)}\s+{re.escape(title)}")
    for pi, lines in enumerate(pages):
        if sum("...." in l for l in lines) >= 3 or not any(rx.match(l) for l in lines):
            continue
        for l in lines:
            m = re.match(r"^Maternal mortality ratio \(MMR\)\d*\s+(\d+)\s+CI:\s*\((\d+),\s*(\d+)\)", l)
            if m:
                v, lo, hi = map(float, m.groups())
                return {"topic": "maternal_mortality_ratio",
                        "population": "Live births in the 7 years preceding the survey",
                        "sex": "female", "age_group": "15-49", "breakdown": "total",
                        "breakdown_label": "Total", "breakdown_value": "Total",
                        "geography": "Total country", "value": v, "unit": "per_100000_live_births",
                        "ci_low": lo, "ci_high": hi, "base_n": None, "flag": "",
                        "table_ref": f"Table {table}", "series_code": f"T{table}:mmr"}
    raise ValueError(f"Table {table} MMR line not found")


def _anc4(pages) -> list[dict]:
    """Table 9.2 prints ANC visits as ROWS by residence (Urban, Rural, Total columns):
    read the '4+' row of the 'Number of ANC visits' block."""
    rx = re.compile(r"^Table 9\.2\s+Number of antenatal care visits")
    for lines in pages:
        if sum("...." in l for l in lines) >= 3 or not any(rx.match(l) for l in lines):
            continue
        i = next(k for k, l in enumerate(lines) if rx.match(l))
        nrow = next(l for l in lines[i:] if l.startswith("Number of women"))
        n = [float(x.replace(",", "")) for x in nrow.split()[-3:]]
        for l in lines[i:]:
            m = re.match(r"^4\+\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)$", l)
            if m:
                out = []
                for k, (slug, lab, val) in enumerate([("residence", "Residence", "Urban"),
                                                      ("residence", "Residence", "Rural"),
                                                      ("total", "Total", "Total")]):
                    out.append({"topic": "anc_4plus_visits", "population": _WOMEN_5Y,
                                "sex": "female", "age_group": "15-49", "breakdown": slug,
                                "breakdown_label": lab, "breakdown_value": val,
                                "geography": "Total country", "value": float(m.group(k + 1)),
                                "unit": "percent", "ci_low": None, "ci_high": None,
                                "base_n": n[k], "flag": "", "table_ref": "Table 9.2",
                                "series_code": f"T9.2:c{k}"})
                return out
    raise ValueError("Table 9.2 '4+' row not found")


def _ebf_under6(recs: list[dict]) -> list[dict]:
    """Table 11.3 prints breastfeeding status for every age band to 23 months;
    'exclusively breastfed' is the EBF indicator only for bands within 0-5 months."""
    out = []
    for r in recs:
        if r["topic"] == "exclusive_breastfeeding":
            hi = int(re.split(r"[-–]", r["breakdown_value"])[-1])
            if hi > 5:
                continue
        out.append(r)
    return out


def _pages(path: str) -> list[list[str]]:
    """Engine page lines, with the report's un-prefixed table notes ("An asterisk
    indicates ...", printed without "Note:") marked as notes so they end the table."""
    def fix(l):
        if l.startswith(_NOTE_STARTS):
            return "Note: " + l
        if l.startswith("(Continued"):      # "(Continued…)" at a page foot
            return l[1:]
        return l
    return [[fix(l) for l in p] for p in read_pdf_lines(path)]


_NOTE_STARTS = ("An asterisk indicates", "Figures in parentheses are based", "ORS = ", "RHF = ",
                "SDM = ", "LAM = ")


def parse(local_path: str):
    pages = _pages(local_path)
    recs = [r for spec in SPECS for r in parse_table(pages, spec, HEADINGS, WRAPPED)]
    recs = _ebf_under6(recs) + _anc4(pages) + [_mmr(pages, "15.4", "Maternal mortality ratio")]
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"uganda_dhs_2016": parse}
SOURCE_FILE = ("Uganda", "uganda_dhs_2016_final_report.pdf")
CHECKS = {
    ("stunting", "Children under age 5 (de facto, measured)"): 28.9,
    ("wasting", "Children under age 5 (de facto, measured)"): 3.5,
    ("underweight", "Children under age 5 (de facto, measured)"): 10.5,
    ("contraceptive_prevalence_modern", "Currently married women age 15-49"): 34.8,
    ("fp_demand_satisfied_modern", "Currently married women age 15-49"): 51.7,
    ("neonatal_mortality_rate", "Births in the 5-year period preceding the survey"): 27.0,
    ("skilled_birth_attendance", _BIRTHS_5Y): 74.2,
    ("facility_delivery", _BIRTHS_5Y): 73.4,
    ("vaccination_dtp3", "Children age 12-23 months"): 78.6,
    ("fully_vaccinated_basic", "Children age 12-23 months"): 55.2,
    ("anaemia_children", "Children age 6-59 months tested for anaemia"): 52.8,
    ("anaemia_women", "Women age 15-49 tested for anaemia"): 31.7,
    ("itn_household_ownership", "Households"): 78.4,
    ("anc_4plus_visits", _WOMEN_5Y): 59.9,
    ("maternal_mortality_ratio", "Live births in the 7 years preceding the survey"): 336.0,
}
