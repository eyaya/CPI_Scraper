"""Kenya DHS 2022 final report (KNBS, with ICF) -> tidy health rows.

Official name: "Kenya Demographic and Health Survey 2022" (2022 KDHS), Main
Report Volume 1 (chapters; Volume 2 holds only the appendices: sample design,
sampling errors, data quality). Source: KNBS's own file
(knbs.or.ke/wp-content/uploads/2023/08/Kenya-Demographic-and-Health-Survey-2022-
Main-Report-Volume-1.pdf; see sources/kenya.yaml). Fieldwork 17 February -
31 July 2022, so period = 2022, reference_period = "2022".

LAYOUT: every indicator is printed twice. Table X.Y gives background
characteristics (residence, education, wealth, age, ...) and Table X.YC gives
the 47 counties (first column headed "County", no group heading). Counties are
Kenya's first-level admin unit -> breakdown `region`. The former provinces are
not printed. The national Total is printed in both tables; it is kept from X.Y
only (the X.YC copy would duplicate the key).

NOT IN THIS ROUND: maternal mortality ratio (no adult/maternal mortality
chapter), HIV prevalence (no HIV testing; KDHS 2022 is not an AIS), anaemia in
children and women (no biomarker testing in 2022 KDHS).

PAGE CLEAN-UP (done here, not in the shared engine): KNBS's layout puts a
"•" bullet before some table titles ("• Table 10.4 ..."), prints the chapter
name in the margin of landscape pages as stray one-word lines ("Child",
"Health", "(Continued…)", page numbers), and prints negative z-scores with an
en dash ("–0.5"). `_clean_pages` strips those so the engine sees DHS-standard
lines. Column positions below were read off each table's printed header and
checked against a data row; indices are 0-based among the numeric columns.
"""
from __future__ import annotations

import re

from .dhs_report import Col, TableSpec, parse_table, read_pdf_lines, to_frame

SURVEY = "Kenya DHS 2022"
REFERENCE_PERIOD = "2022"
PERIOD = "2022"

HEADINGS = {
    "county": "region",
    "endemicity zone": "malaria_endemicity_zone",
}
WRAPPED = {
    "faith-based", "married/living", "divorced or", "highland epidemic",
    "smokes cigarettes/",
}

_COUNTY_HDR = r"^County\b(?!,)"
_COUNTY = ("region", "County")

_BIRTHS_2Y = {
    "LIVE BIRTHS": "Live births in the 2 years preceding the survey",
    "STILLBIRTHS": "Stillbirths in the 2 years preceding the survey",
    "LIVE BIRTHS AND STILLBIRTHS": "Live births and stillbirths in the 2 years preceding the survey",
}
_WOMEN_RECENT = {
    "LIVE BIRTHS": "Women age 15-49 with a live birth in the 2 years preceding the survey (most recent birth)",
    "STILLBIRTHS": "Women age 15-49 with a stillbirth in the 2 years preceding the survey (most recent birth)",
    "LIVE BIRTHS AND STILLBIRTHS": "Women age 15-49 with a live birth and/or stillbirth in the 2 years preceding the survey (most recent birth)",
}
_CPR = {
    "CURRENTLY MARRIED WOMEN": "Currently married women age 15-49",
    "SEXUALLY ACTIVE UNMARRIED WOMEN": "Sexually active unmarried women age 15-49",
}
_MARRIED = "Currently married women age 15-49"
_PNC_NB = "Most recent live births in the 2 years preceding the survey"
_LBW = "Live births in the 2 years preceding the survey with a reported birth weight"
_CH1223 = "Children age 12-23 months"
_ARI = "Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey"
_DIAR = "Children under age 5 with diarrhoea in the 2 weeks preceding the survey"
_NUT = "Children under age 5 (de facto, measured)"
_EBF = "Youngest children age 0-5 months living with their mother"
_HH = "Households"
_ITN_CH = "Children under age 5 who stayed in the household the night before the survey"
_INS = "De jure household population"
_DIS_W = "De facto female household population age 15 and over"
_DIS_M = "De facto male household population age 15 and over"


def _pair(table, title, title_c, ncols, cols, pop=None, sections=None, pop_c=None, **kw):
    """The background-characteristics table and its county (C) twin."""
    main = TableSpec(table, title, ncols, cols, population=pop or "", sections=sections, **kw)
    county = TableSpec(table + "C", title_c, ncols, cols,
                       population=pop_c or pop or (sections or {}).get("LIVE BIRTHS")
                       or (sections or {}).get("CURRENTLY MARRIED WOMEN"),
                       header_end=_COUNTY_HDR, default_breakdown=_COUNTY, **kw)
    return [main, county]


_F = dict(sex="female", age_group="15-49")
_NMR = [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")]

SPECS = [
    # Any, Any modern, F.ster, M.ster, IUD, Inj, Impl, Pill, M.condom, F.condom, EC, SDM, LAM,
    # Other modern, Any trad, Rhythm, Withdrawal, Other trad, Not using, Total, N women
    *_pair("7.4.2", "Current use of contraception according to background",
           "Current use of contraception according to county", 21,
           [Col(0, "contraceptive_prevalence_any", 20), Col(1, "contraceptive_prevalence_modern", 20)],
           sections=_CPR, pop_c=_MARRIED, **_F),
    # Unmet (spacing, limiting, total), Met (x3), Demand (x3), N, % satisfied, % satisfied modern
    *_pair("7.15.1", "Need and demand for family planning among currently married",
           "Need and demand for family planning among currently married", 12,
           [Col(11, "fp_demand_satisfied_modern", 9)], pop=_MARRIED, **_F),
    # Years before survey (label incl. calendar years): NN, PNN, 1q0, 4q1, 5q0 (no CI printed)
    TableSpec("8.1", "Early childhood mortality rates", 5, _NMR,
              population="Births in the 5-year period indicated", header_end=r"^the survey\b",
              default_breakdown=("years_preceding_survey", "Years preceding the survey")),
    TableSpec("8.2", "Five-year early childhood mortality rates", 5, _NMR,
              population="Births in the 5-year period preceding the survey"),
    *_pair("8.3", "Ten-year early childhood mortality rates", "Ten-year early childhood mortality rates by county",
           5, _NMR, pop="Births in the 10-year period preceding the survey",
           paren_flag="based on 250-499 unweighted exposed persons"),
    # Doctor, Nurse/midwife/CO, CHW, TBA, No ANC, Total, % skilled, N women
    *_pair("9.1", "Antenatal care", "Antenatal care by county", 8,
           [Col(6, "anc_skilled_provider", 7)], sections=_WOMEN_RECENT, **_F),
    # Visits: None, 1, 2-3, 4-7, 8+, DK, Total, 4+ ; months at 1st: No ANC, <4, 4-6, 7+, DK, Total;
    # N women, median months, N with ANC
    *_pair("9.2", "Number of antenatal care visits", "Number of antenatal care visits", 17,
           [Col(7, "anc_4plus_visits", 14), Col(4, "anc_8plus_visits", 14)],
           sections=_WOMEN_RECENT, **_F),
    # Public, Private non-NGO, Private NGO, FBO, Home, Other, Total, % in facility, N births
    *_pair("9.7", "Place of delivery", "Place of delivery by county", 9,
           [Col(7, "facility_delivery", 8)], sections=_BIRTHS_2Y),
    # Doctor, Nurse/midwife/CO, TBA, Relative, No one, Total, % skilled, N, % skin-to-skin, N
    *_pair("9.9", "Assistance during delivery", "Assistance during delivery by county", 10,
           [Col(6, "skilled_birth_attendance", 7)], sections=_BIRTHS_2Y),
    # <4h, 4-23h, 1-2d, 3-6d, 7-41d, DK, No PNC, Total, % PNC in 2 days, N women
    *_pair("9.11", "Timing of first postnatal check for the mother",
           "Timing of first postnatal check for the mother by county", 10,
           [Col(8, "postnatal_check_mother_2days", 9)], sections=_WOMEN_RECENT, **_F),
    # <1h, 1-3h, 4-23h, 1-2d, 3-6d, DK, No PNC, Total, % PNC in 2 days, N births
    *_pair("9.14", "Timing of first postnatal check for the newborn",
           "Timing of first postnatal check for the newborn by county", 10,
           [Col(8, "postnatal_check_newborn_2days", 9)], pop=_PNC_NB),
    # Size: very small, smaller, average+, DK, Total; weight: written, mother, either;
    # N births; % < 2.5 kg; N births with reported weight
    *_pair("10.1", "Child", "Child", 11, [Col(9, "low_birth_weight", 10)], pop=_LBW),
    # BCG, DPT1-3, OPV0-3, IPV, PCV1-3, Rota1-2, MR1, fully basic, fully national, none,
    # N(12-23m) | MR2, fully national (24-35m), N(24-35m)
    *_pair("10.4", "Vaccinations by background characteristics", "Vaccinations by county", 22,
           [Col(3, "vaccination_dtp3", 18), Col(14, "vaccination_mcv1", 18),
            Col(15, "fully_vaccinated_basic", 18), Col(16, "fully_vaccinated_national", 18)],
           pop=_CH1223, age_group="12-23 months"),
    # % ARI symptoms, N children, % care sought, % same/next day, N with ARI
    *_pair("10.6", "Children with symptoms of ARI", "Children with symptoms of ARI", 5,
           [Col(2, "ari_care_sought", 4)], pop=_ARI, age_group="0-59 months"),
    # ORS, Zinc, ORS+zinc, ORS+CF, ORS+zinc+CF, ORS or fluids, RHF, ORT, ORT+CF, Antibiotic,
    # Antimotility, IV, Home remedy, DK, No treatment, N with diarrhoea  (no county twin)
    TableSpec("10.11", "Oral rehydration salts, zinc", 16,
              [Col(0, "diarrhoea_ors", 15), Col(1, "diarrhoea_zinc", 15),
               Col(2, "diarrhoea_ors_zinc", 15)], population=_DIAR, age_group="0-59 months"),
    # HAZ: <-3, <-2, mean, N | WHZ: <-3, <-2, >+2, mean, N | WAZ: <-3, <-2, mean, N
    *_pair("11.1", "Nutritional status of children", "Nutritional status of children by county", 13,
           [Col(1, "stunting", 3), Col(5, "wasting", 8), Col(6, "overweight", 8),
            Col(10, "underweight", 12)], pop=_NUT, age_group="0-59 months"),
    # 0-5m: % exclusive, % mixed milk, N | 12-23m: % currently bf, N | 0-23m: % bottle, N (no county twin)
    TableSpec("11.4", "Breastfeeding status according to age", 7,
              [Col(0, "exclusive_breastfeeding", 2)], population=_EBF, age_group="0-5 months"),
    # % any net, % ITN, avg nets, avg ITNs, N hh, % 1 net/2 persons any, ITN, N hh
    *_pair("12.1", "Household possession of mosquito nets",
           "Household possession of mosquito nets by county", 8,
           [Col(1, "itn_household_ownership", 4)], pop=_HH),
    # % any net, % ITN, N children | in hh with ITN: % ITN, N
    *_pair("12.6", "Use of mosquito nets by children", "Use of mosquito nets by children", 5,
           [Col(1, "itn_use_children", 2)], pop=_ITN_CH, age_group="0-59 months"),
    # NHIF, Private/commercial, Community-based, Other, None/DK, Any, N persons
    *_pair("2.19", "Health insurance coverage", "Health insurance coverage by county", 7,
           [Col(5, "health_insurance_coverage", 6)], pop=_INS),
    # No difficulty, Seeing, Hearing, Communicating, Remembering, Walking, Washing (some+),
    # At least one domain: Some, A lot, Cannot, A lot or cannot | >1 domain, N
    *_pair("2.15.1", "Disability among adults according to background characteristics: Women",
           "Disability among adults according to county: Women", 13,
           [Col(10, "disability_prevalence", 12)], pop=_DIS_W, sex="female", age_group="15+"),
    # Men's table adds a "Don't know" domain column before the summary block (14 cols);
    # its county twin does not (13 cols)
    TableSpec("2.15.2", "Disability among adults according to background characteristics: Men", 14,
              [Col(11, "disability_prevalence", 13)], population=_DIS_M, sex="male", age_group="15+"),
    TableSpec("2.15.2C", "Disability among adults according to county: Men", 13,
              [Col(10, "disability_prevalence", 12)], population=_DIS_M, sex="male", age_group="15+",
              header_end=_COUNTY_HDR, default_breakdown=_COUNTY),
]

# stray margin text on KNBS landscape pages (chapter name split into words)
_MARGIN = {"•", "Child", "Health", "Child Health", "Family", "Planning", "Family Planning",
           "Nutrition", "Malaria", "(Continued…)", "(Continued...)", "Continued…"}


def _clean_pages(pages: list[list[str]]) -> list[list[str]]:
    out = []
    for lines in pages:
        keep = []
        for line in lines:
            s = line.strip()
            if s in _MARGIN or re.fullmatch(r"\d{1,3}", s):
                continue
            s = re.sub(r"^•\s*(?=Table\s)", "", s)
            s = re.sub(r"(?<!\S)–(?=\d)", "-", s)      # en-dash minus on z-scores
            if re.match(r"^[A-Za-z][\w/-]{0,12} = \S", s):  # "NGO = ..." legend ends a table
                s = "Note: " + s
            s = re.sub(r"^Notes:", "Note:", s)
            keep.append(s)
        out.append(keep)
    return out


def parse_pages(pages: list[list[str]], specs=None) -> list[dict]:
    recs: list[dict] = []
    for spec in specs or SPECS:
        rows = parse_table(pages, spec, HEADINGS, WRAPPED)
        if spec.table.endswith("C"):            # national Total already read from X.Y
            rows = [r for r in rows if r["breakdown"] != "total"]
        if spec.table == "8.1":                 # "0–4 2018–2022" -> "0–4" (calendar years dropped)
            for r in rows:
                r["breakdown_value"] = r["breakdown_value"].split()[0]
        for r in rows:                          # a number glued onto a label = wrong ncols
            if re.search(r"\s\(?\d[\d,]*\.\d+\)?$", r["breakdown_value"]):
                raise ValueError(f"Table {spec.table}: numeric label {r['breakdown_value']!r}")
        recs.extend(rows)
    return recs


def parse(local_path: str):
    pages = _clean_pages(read_pdf_lines(local_path))
    return to_frame(parse_pages(pages), SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"kenya_dhs_2022": parse}
# Retained source + printed national totals, replayed by tests/test_offline.py.
SOURCE_FILE = ("Kenya", "kenya_dhs_2022_main_report_vol1.pdf")
CHECKS = {
    ("stunting", _NUT): 17.6,
    ("wasting", _NUT): 4.9,
    ("underweight", _NUT): 10.1,
    ("exclusive_breastfeeding", _EBF): 59.9,
    ("vaccination_dtp3", _CH1223): 89.2,
    ("vaccination_mcv1", _CH1223): 89.0,
    ("contraceptive_prevalence_modern", _MARRIED): 56.9,
    ("fp_demand_satisfied_modern", _MARRIED): 74.7,
    ("facility_delivery", _BIRTHS_2Y["LIVE BIRTHS"]): 88.1,
    ("skilled_birth_attendance", _BIRTHS_2Y["LIVE BIRTHS"]): 89.3,
    ("anc_4plus_visits", _WOMEN_RECENT["LIVE BIRTHS"]): 66.0,
    ("itn_household_ownership", _HH): 54.2,
    ("health_insurance_coverage", _INS): 26.3,
    ("neonatal_mortality_rate", "Births in the 5-year period preceding the survey"): 21.0,
    ("disability_prevalence", _DIS_M): 5.3,
}
