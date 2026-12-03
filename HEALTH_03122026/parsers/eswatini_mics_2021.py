"""Eswatini MICS 2021-22 survey findings report (CSO) -> tidy health rows.

Official name: "Eswatini Multiple Indicator Cluster Survey 2021-2022, Survey
Findings Report" (MICS6). Carried out in 2021-2022 by the Central
Statistical Office (CSO) as part of the Global MICS Programme, with technical
support from UNICEF. Source: NO copy on CSO's own sites (swazistats.org.sz
and gov.sz hold only the 2021-22 statistical snapshot); the report is read
from UNICEF's MICS copy ("..._updated_English.pdf", mics-surveys-prod S3
bucket via its Wayback `id_` capture) - the UNICEF MICS FALLBACK; see
sources/eswatini_mics_2021.yaml. Fieldwork September 2021 - March 2022 ->
period 2021, reference_period "2021/22", survey_type "mics".

Geography: the 4 regions (Hhohho, Manzini, Shiselweni, Lubombo) -> breakdown
`region`.

Read with the shared MICS reader (mics_report); pages are normalised first
(_pages: "(Continued)" titles, "(*)" cells, footnote letters on headings).

Topics: CPR any / modern (TM.3.1), demand satisfied modern (TM.3.3), ANC
skilled / 4+ / 8+ (TM.4.1, TM.4.2), facility delivery (TM.6.1), SBA
(TM.6.2), crude low birth weight among last births with a recorded or
recalled weight (TM.7.1), PNC newborn / mother (TM.8.2, TM.8.7), NMR 5-year
(CS.2, CS.3; national kept once), DTP3 / MCV1 / basic (TC.1.2, 12-23
months), ORS / zinc / ORS+zinc (TC.3.3), EBF (TC.7.3), stunting / wasting /
overweight / underweight (TC.8.1).

NOT IN THIS ROUND: ARI care-seeking, ITN ownership / use, health insurance,
maternal mortality (no such tables in this round: no TC.5, TC.6.1-6.7,
EQ.2 or TM.9 tables); full national schedule (TC.1.2 prints the 12-23
months block only); anaemia, HIV prevalence (not measured).
"""
from __future__ import annotations

import re

from . import mics_report as mr
from .mics_report import Col, TableSpec, to_frame

SURVEY = "Eswatini MICS 2021"
REFERENCE_PERIOD = "2021/22"
PERIOD = "2021"

HEADINGS = {
    "sex of newborn": "sex",
    "number of antenatal care visits": "anc_visits",
    "school attendance": "school_attendance",
    "age at most recent live birth": "mother_age",
    "birth order of most recent live birth": "birth_order",
    "functional difficulties (age 18- 49 years)": "functional_difficulty",
    "country of delivery": "country_of_delivery",
}
WRAPPED = {"pre-primary"}

_W2 = "Women age 15-49 with a live birth in the last 2 years"
_F = dict(sex="female", age_group="15-49")
_MARRIED = "Currently married women age 15-49"
_U5 = "Children under age 5"
_LBW = "Last live births in the last 2 years with a recorded or recalled birth weight"
_MORT = "Births in the 5-year period preceding the survey"
_DIA = "Children under age 5 with diarrhoea in the last 2 weeks"
_C12 = "Children age 12-23 months"

SPECS = [
    # No method, 13 methods, Any modern, Any traditional, Any, % source health facility,
    # % partner aware, N
    TableSpec("TM.3.1", "Use of contraception (currently married/in union)", 20,
              [Col(16, "contraceptive_prevalence_any", 19),
               Col(14, "contraceptive_prevalence_modern", 19)], population=_MARRIED, **_F),
    # Unmet (sp, lim, tot), Met (x3), Demand (x3), N, % satisfied any, % satisfied modern, N need
    TableSpec("TM.3.3", "Need and demand for family planning (currently married/in union)", 13,
              [Col(11, "fp_demand_satisfied_modern", 12)], population=_MARRIED, **_F),
    # Doctor, Nurse/midwife, Other/missing, No ANC, Total, % skilled, N
    TableSpec("TM.4.1", "Antenatal care coverage", 7,
              [Col(5, "anc_skilled_provider", 6)], population=_W2, **_F),
    # Visits: none, 1-3, 4+, 8+, DK; months at first: no ANC, <4, 4-5, 6-7, 8+, DK, Total;
    # N women, median, N with ANC
    TableSpec("TM.4.2", "Number of antenatal care visits", 15,
              [Col(2, "anc_4plus_visits", 12), Col(3, "anc_8plus_visits", 12)], population=_W2, **_F),
    # Public, Private, Mission/other facility, Home, Other, DK, Total, % health facility, N
    TableSpec("TM.6.1", "Place of delivery", 9, [Col(7, "facility_delivery", 8)], population=_W2, **_F),
    # 7 attendant columns, Total, % skilled, C-section (before, after, total), N
    TableSpec("TM.6.2", "Assistance during delivery", 13,
              [Col(8, "skilled_birth_attendance", 12)], population=_W2, **_F),
    # Weighed: card, recall, total, N | below 2,500 g: card, recall, total, N with weight
    TableSpec("TM.7.1", "Infants weighed at birth", 8, [Col(6, "low_birth_weight", 7)], population=_LBW),
    # Check in facility/home, PNC: same day, 1, 2, 3-6 days, after 1 week, none, DK, Total,
    # % PNC check (2 days), N
    TableSpec("TM.8.2", "Post-natal health checks for newborns", 11,
              [Col(9, "postnatal_check_newborn_2days", 10)], population="Last live births in the last 2 years"),
    # Check in facility/home, PNC: same day, 1, 2, 3-6 days, after 1 week, none, Total,
    # % PNC check (2 days), % informed of danger symptoms, N
    TableSpec("TM.8.7", "Post-natal health checks for mothers", 11,
              [Col(8, "postnatal_check_mother_2days", 10)], population=_W2, **_F),
    # NN, PNN, IMR, CMR, U5MR (five-year period)
    TableSpec("CS.2", "Early childhood mortality rates by socioeconomic", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")], population=_MORT),
    TableSpec("CS.3", "Early childhood mortality rates by demographic", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")], population=_MORT),
    # BCG, OPV0-3, IPV, IPV2, DTP1-3, PCV1-3, Rota1-2, MR1, Basic, None, cards, seen, N
    TableSpec("TC.1.2", "Vaccinations by background characteristics", 21,
              [Col(9, "vaccination_dtp3", 20), Col(15, "vaccination_mcv1", 20),
               Col(16, "fully_vaccinated_basic", 20)], population=_C12, age_group="12-23 months"),
    # ORS packet, pre-packaged, any ORS, SSS, ORS or SSS, zinc, ORS and zinc, N
    TableSpec("TC.3.3", "Oral rehydration solutions", 8,
              [Col(2, "diarrhoea_ors", 7), Col(5, "diarrhoea_zinc", 7), Col(6, "diarrhoea_ors_zinc", 7)],
              population=_DIA, age_group="0-59 months"),
    # 0-5m: exclusive, predominant, mixed milk, N | 12-23m: bf, N | 12-15m: bf, N | 20-23m: bf, N
    TableSpec("TC.7.3", "Breastfeeding status", 10, [Col(0, "exclusive_breastfeeding", 3)],
              population="Living children age 0-5 months", age_group="0-5 months"),
    # WAZ <-2, <-3, mean, N | HAZ <-2, <-3, mean, N | WHZ <-2, <-3, >+2, >+3, mean, N
    TableSpec("TC.8.1", "Nutritional status of children", 14,
              [Col(0, "underweight", 3), Col(4, "stunting", 7), Col(8, "wasting", 13),
               Col(10, "overweight", 13)], population=_U5, age_group="0-59 months"),
]

# Misprinted lines as extracted -> as meant (typography only; no figure changed)
FIXES = {
    "TC.3.3": {"Wealth index quintile 0": "Wealth index quintile"},
    "TM.3.1": {   # the functional-difficulty labels are wrapped DOWN over two more lines
        "Has 46.3 1.8 0.0 1.7 15.4 9.7 12.7 10.4 0.0 0.0 0.0 0.0 1.5 0.5 51.7 1.9 53.7 98.5 38.0 136":
            "Has functional difficulty 46.3 1.8 0.0 1.7 15.4 9.7 12.7 10.4 0.0 0.0 0.0 0.0 1.5 0.5 51.7 1.9 "
            "53.7 98.5 38.0 136",
        "functional": None,
        "Has no 42.0 2.9 0.3 1.9 10.3 10.6 19.0 11.9 0.4 0.1 0.0 0.0 0.3 0.2 57.4 0.6 58.0 95.6 41.6 1,404":
            "Has no functional difficulty 42.0 2.9 0.3 1.9 10.3 10.6 19.0 11.9 0.4 0.1 0.0 0.0 0.3 0.2 57.4 "
            "0.6 58.0 95.6 41.6 1,404",
        "difficulty": None,
    },
}

_CONT = re.compile(r"^(Table\s+[A-Z]{2}\.[\dA-Z.]+:.*?)\s*\((?:continued|cont[’'.]?d)\)\s*$", re.I)
_HEAD_LETTER = re.compile(r"^([A-Za-z][A-Za-z’'/ ()0-9-]*[a-z)])\s?(?:[A-H](?:,[A-H])*|\*)$")  # "Education C"
# a footnote naming a "background characteristic" ("A The category ...", "BThe categories ...")
_NOTE_CHAR = re.compile(r"^(?:[A-Z]|\d{1,2})\s?(?!ackground)\S.{40,}characteristic", re.I)
END_PATTERNS = [r"^\S.*\|\s*page\s+\d+$", r"^page\s+\d+\s*\|"]   # running footer "Thrive - ... | page 113"
_HMAP = {**mr.HEADINGS, **mr.MICS_HEADINGS, **HEADINGS}


def _pages(path: str) -> list[list[str]]:
    """Report pages normalised for the reader: the "(Continued)" title suffix
    removed, "(*)" read as a suppressed "*" cell, a decimal comma inside a
    bracketed figure read as a point ("(18,8)" -> "(18.8)", a few rows of
    TM.6.1 / TM.6.2), a footnote letter after a
    group heading dropped ("Education C"), a footnote that names a
    "background characteristic" kept from being taken for the header line.
    No figure is changed."""
    out = []
    for lines in mr.read_mics_pages(path):
        new = []
        for l in lines:
            if l.startswith("Table"):
                l = _CONT.sub(lambda m: m.group(1), l)
            l = l.replace("(*)", "*")
            l = re.sub(r"\((\d{1,3}),(\d)\)", r"(\1.\2)", l)   # a decimal comma in brackets: "(18,8)"
            m = _HEAD_LETTER.match(l)
            if m and mr._norm_heading(m.group(1)) in _HMAP:
                l = m.group(1)
            if re.fullmatch(r"[A-H]", l.strip()):
                continue                       # a footnote letter printed on its own line
            if _NOTE_CHAR.match(l):
                l = re.sub(r"characteristic", "variable", l, flags=re.I)
            new.append(l)
        out.append(new)
    return out


def parse(local_path: str):
    pages = _pages(local_path)
    recs = []
    for spec in SPECS:
        recs.extend(mr.parse_table(pages, spec, HEADINGS, WRAPPED, FIXES.get(spec.table), END_PATTERNS))
    # CS.2 and CS.3 both print the same national 5-year rate: keep it once (from CS.2)
    recs = [r for r in recs if not (r["table_ref"] == "Table CS.3" and r["breakdown"] == "total")]
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD, survey_type="mics")


PARSERS = {"eswatini_mics_2021": parse}
SOURCE_FILE = ("Eswatini", "eswatini_mics_2021_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_any", _MARRIED): 57.7,
    ("contraceptive_prevalence_modern", _MARRIED): 57.0,
    ("fp_demand_satisfied_modern", _MARRIED): 73.0,
    ("anc_skilled_provider", _W2): 98.6,
    ("anc_4plus_visits", _W2): 73.5,
    ("anc_8plus_visits", _W2): 5.0,
    ("facility_delivery", _W2): 92.7,
    ("skilled_birth_attendance", _W2): 93.4,
    ("low_birth_weight", _LBW): 9.3,
    ("postnatal_check_newborn_2days", "Last live births in the last 2 years"): 90.3,
    ("postnatal_check_mother_2days", _W2): 79.8,
    ("neonatal_mortality_rate", _MORT): 21.0,
    ("vaccination_dtp3", _C12): 87.9,
    ("vaccination_mcv1", _C12): 89.6,
    ("fully_vaccinated_basic", _C12): 77.0,
    ("diarrhoea_ors", _DIA): 67.9,
    ("diarrhoea_zinc", _DIA): 30.9,
    ("diarrhoea_ors_zinc", _DIA): 27.1,
    ("exclusive_breastfeeding", "Living children age 0-5 months"): 54.3,
    ("underweight", _U5): 5.0,
    ("stunting", _U5): 20.0,
    ("wasting", _U5): 1.8,
    ("overweight", _U5): 9.8,
}
