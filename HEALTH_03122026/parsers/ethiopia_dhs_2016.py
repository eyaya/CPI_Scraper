"""Ethiopia DHS 2016 final report (CSA, with ICF) -> tidy health rows.

Official name: "Ethiopia Demographic and Health Survey 2016" (2016 EDHS,
DHS-7). Implemented by the Central Statistical Agency (CSA, now the Ethiopian
Statistics Service) at the request of the Federal Ministry of Health, with
technical assistance from ICF (The DHS Program). Source: CSA's own copy, as
served by statsethiopia.gov.et (Wayback `id_` capture; see
sources/ethiopia_dhs_2016.yaml). Fieldwork 18 January - 27 June 2016, so
period = reference_period = 2016.

GEOGRAPHY: 9 regional states and 2 city administrations (Addis Ababa, Dire
Dawa), heading "Region" -> breakdown `region` (11 rows).

NOT IN THIS ROUND:
* maternal mortality ratio: Table 13.4 prints only the PREGNANCY-RELATED
  mortality ratio (412, CI 273-551: deaths during pregnancy or within 2 months
  of it from any cause), a different indicator; not emitted.
* HIV prevalence: the 2016 EDHS did not test for HIV.
* ITN ownership / use: no malaria chapter in this round.
* health insurance: Tables 3.9.1/3.9.2 print coverage by type (social
  security, employer-based, community-based, private) and "None", with no
  "any coverage" column; not derived.
* ANC 8+ visits (DHS-8 only).

SPECIAL CASES: ANC 4+ visits is printed by residence only (Table 9.2, visits
as rows), read by `_anc4`; exclusive breastfeeding comes from Table 11.3, kept
for the age bands within 0-5 months only. Vaccination "all age appropriate"
-> fully_vaccinated_national (as for other DHS-7 rounds).

Column positions were read off each table's printed header and checked
against a data row; indices are 0-based among the row's numeric columns.
"""
from __future__ import annotations

import re

from .dhs_report import Col, TableSpec, parse_table, read_pdf_lines, to_frame

SURVEY = "Ethiopia DHS 2016"
REFERENCE_PERIOD = "2016"
PERIOD = "2016"

HEADINGS = {
    "antenatal care visits": "anc_visits",
    "birth size": "size_at_birth",
    "number of children ever born": "children_ever_born",
}
WRAPPED = {"normal (bmi 18.5-", "overweight/", "overweight/obese", "thin (bmi", "benishangul-"}

_CMW = "Currently married women age 15-49"
_WOMEN_5Y = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_WOMEN_2Y = "Women age 15-49 with a live birth in the 2 years preceding the survey (most recent birth)"
_BIRTHS_5Y = "Live births in the 5 years preceding the survey"
_NB_2Y = "Most recent live births in the 2 years preceding the survey"
_LBW = "Live births in the 5 years preceding the survey with a reported birth weight"
_CH1223 = "Children age 12-23 months"
_ARI = "Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey"
_DIAR = "Children under age 5 with diarrhoea in the 2 weeks preceding the survey"
_NUT = "Children under age 5 (de facto, measured)"
_EBF = "Youngest children under age 2 living with their mother"
_AN_CH = "Children age 6-59 months tested for anaemia"
_AN_W = "Women age 15-49 tested for anaemia"
_NMR5 = "Births in the 5-year period preceding the survey"
_NMR10 = "Births in the 10-year period preceding the survey"

_F = dict(sex="female", age_group="15-49")
_NMR = [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")]
_EXPO = "based on 250-499 unweighted person-years of exposure"

SPECS = [
    # Any, Any modern, F.ster, Pill, IUD, Inj, Implants, Other, Any trad, Rhythm, Withdrawal,
    # Not using, Total, N women
    TableSpec("7.4", "Current use of contraception according to background", 14,
              [Col(0, "contraceptive_prevalence_any", 13),
               Col(1, "contraceptive_prevalence_modern", 13)], population=_CMW, **_F),
    # Unmet (spacing, limiting, total), Met (x3), Demand (x3), % satisfied, % satisfied modern, N
    TableSpec("7.10.1", "Need and demand for family planning among currently married", 12,
              [Col(10, "fp_demand_satisfied_modern", 11)], population=_CMW, **_F),
    # NN, PNN, 1q0, 4q1, 5q0 by 5-year period (no CI)
    TableSpec("8.1", "Early childhood mortality rates", 5, _NMR,
              population="Births in the 5-year period indicated", header_end=r"^the survey\b",
              default_breakdown=("years_preceding_survey", "Years preceding the survey")),
    # 10-year rates, no Total row
    TableSpec("8.2", "Early childhood mortality rates according to socioeconomic", 5, _NMR,
              population=_NMR10, paren_flag=_EXPO),
    TableSpec("8.3", "Early childhood mortality rates according to demographic", 5, _NMR,
              population=_NMR10, paren_flag=_EXPO),
    # Doctor, Nurse/midwife, Health officer, HEW, TBA, Other, No ANC, Total, % skilled, N
    TableSpec("9.1", "Antenatal care", 10, [Col(8, "anc_skilled_provider", 9)],
              population=_WOMEN_5Y, **_F),
    # Public, Private, NGO, Home, Other, Total, % facility, N births
    TableSpec("9.8", "Place of delivery", 8, [Col(6, "facility_delivery", 7)], population=_BIRTHS_5Y),
    # Doctor, Nurse/midwife, HO, HEW, TBA, Relative, Other, No one, Total, % skilled, N
    TableSpec("9.9", "Assistance during delivery", 11, [Col(9, "skilled_birth_attendance", 10)],
              population=_BIRTHS_5Y),
    # <4h, 4-23h, 1-2d, 3-6d, 7-41d, DK, No PNC, Total, % in 2 days, N women
    TableSpec("9.12", "Timing of first postnatal check-up for the mother", 10,
              [Col(8, "postnatal_check_mother_2days", 9)], population=_WOMEN_2Y, **_F),
    # <1h, 1-3h, 4-23h, 1-2d, 3-6d, DK, No PNC, Total, % in 2 days, N births
    TableSpec("9.14", "Timing of first postnatal check for the newborn", 10,
              [Col(8, "postnatal_check_newborn_2days", 9)], population=_NB_2Y),
    # Size: very small, smaller, average+, DK, Total; % with weight, N births; % <2.5 kg, N
    TableSpec("10.1", "Child", 9, [Col(7, "low_birth_weight", 8)], population=_LBW),
    # BCG, DPT1-3, Polio1-3, PCV1-3, RV1-2, Measles, all basic, all age-appropriate, none, N
    TableSpec("10.3", "Vaccinations by background characteristics", 17,
              [Col(3, "vaccination_dtp3", 16), Col(12, "vaccination_mcv1", 16),
               Col(13, "fully_vaccinated_basic", 16), Col(14, "fully_vaccinated_national", 16)],
              population=_CH1223, age_group="12-23 months"),
    # % ARI, N children | % care sought facility/provider, % same/next day, N with ARI
    TableSpec("10.8", "Prevalence and treatment of symptoms of ARI", 5,
              [Col(2, "ari_care_sought", 4)], population=_ARI, age_group="0-59 months"),
    # ORS, RHF, ORS or RHF, Zinc, ORS+zinc, ORS or incr., ORT, ORT+CF, Antibiotic,
    # Antimotility, IV, Home remedy, No treatment, N
    TableSpec("10.13", "Oral rehydration therapy, zinc", 14,
              [Col(0, "diarrhoea_ors", 13), Col(3, "diarrhoea_zinc", 13),
               Col(4, "diarrhoea_ors_zinc", 13)], population=_DIAR, age_group="0-59 months"),
    # HAZ: <-3, <-2, mean, N | WHZ: <-3, <-2, >+2, mean, N | WAZ: <-3, <-2, >+2, mean, N
    TableSpec("11.1", "Nutritional status of children", 14,
              [Col(1, "stunting", 3), Col(5, "wasting", 8), Col(6, "overweight", 8),
               Col(10, "underweight", 13)], population=_NUT, age_group="0-59 months"),
    # Not bf, Exclusive, +water, +non-milk, +other milk, +compl., Total, % bf, N youngest,
    # % bottle, N all
    TableSpec("11.3", "Breastfeeding status according to age", 11,
              [Col(1, "exclusive_breastfeeding", 8)], population=_EBF,
              header_end=r"^months\b", default_breakdown=("age", "Age in months")),
    # Any, mild, moderate, severe, N
    TableSpec("11.7", "Prevalence of anaemia in children", 5, [Col(0, "anaemia_children", 4)],
              population=_AN_CH, age_group="6-59 months"),
    TableSpec("11.11.1", "Prevalence of anaemia in women", 5, [Col(0, "anaemia_women", 4)],
              population=_AN_W, **_F),
]


def _anc4(pages) -> list[dict]:
    """Table 9.2 prints ANC visits as ROWS by residence (Urban, Rural, Total
    columns): read the '4+' row of the 'Number of ANC visits' block."""
    rx = re.compile(r"^Table 9\.2\s+Number of antenatal care visits")
    for lines in pages:
        if sum("...." in l for l in lines) >= 3 or not any(rx.match(l) for l in lines):
            continue
        i = next(k for k, l in enumerate(lines) if rx.match(l))
        nrow = next(l for l in lines[i:] if l.startswith("Number of women "))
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
    """'Exclusively breastfed' is the EBF indicator only for bands within 0-5 months."""
    out = []
    for r in recs:
        if r["topic"] == "exclusive_breastfeeding" and r["breakdown"] != "total":
            if int(re.split(r"[-–]", r["breakdown_value"])[-1]) > 5:
                continue
        out.append(r)
    return out


_NOTE_STARTS = ("An asterisk indicates", "Figures in parentheses are based", "ORS = ", "RHF = ")


def _pages(path: str) -> list[list[str]]:
    """Engine page lines; un-prefixed table notes ("An asterisk indicates ...")
    are marked as notes so they end a table, and the page-foot "(Continued...)"
    loses its parenthesis so the engine reads it as the end of the page."""
    def fix(l):
        if l.startswith(_NOTE_STARTS):
            return "Note: " + l
        if l.startswith("(Continued"):
            return l[1:]
        return l
    return [[fix(l) for l in p] for p in read_pdf_lines(path)]


def parse(local_path: str):
    pages = _pages(local_path)
    recs = [r for spec in SPECS for r in parse_table(pages, spec, HEADINGS, WRAPPED)
            # Table 8.3 birth-size rows are 5-year rates (footnote 3): another population
            if not (spec.table == "8.3" and r["breakdown"] == "size_at_birth")]
    for r in recs:                  # "Benishangul-" wrapped above "Gumuz"
        if r["breakdown_value"] == "Benishangul- Gumuz":
            r["breakdown_value"] = r["geography"] = "Benishangul-Gumuz"
    recs = _ebf_under6(recs) + _anc4(pages)
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"ethiopia_dhs_2016": parse}
SOURCE_FILE = ("Ethiopia", "ethiopia_dhs_2016_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_any", _CMW): 35.9,
    ("contraceptive_prevalence_modern", _CMW): 35.3,
    ("fp_demand_satisfied_modern", _CMW): 60.6,
    ("anc_skilled_provider", _WOMEN_5Y): 62.4,
    ("anc_4plus_visits", _WOMEN_5Y): 31.8,
    ("facility_delivery", _BIRTHS_5Y): 26.2,
    ("skilled_birth_attendance", _BIRTHS_5Y): 27.7,
    ("vaccination_dtp3", _CH1223): 53.2,
    ("vaccination_mcv1", _CH1223): 54.3,
    ("fully_vaccinated_basic", _CH1223): 38.5,
    ("stunting", _NUT): 38.4,
    ("wasting", _NUT): 9.9,
    ("underweight", _NUT): 23.6,
    ("anaemia_children", _AN_CH): 56.9,
    ("anaemia_women", _AN_W): 23.6,
}
