"""Eswatini (Swaziland) MICS 2014 final report (CSO) -> tidy health rows.

Official name: "Swaziland Multiple Indicator Cluster Survey 2014, Final
Report" (MICS5). Carried out in 2014 by the Central Statistical Office (CSO)
as part of the Global MICS Programme, with technical support from UNICEF.
Source: CSO's own file (swazistats.org.sz/images/reports/Multiple Indicator
Cluster Survey 2014.pdf, via its Wayback `id_` capture; see
sources/eswatini_mics_2014.yaml). Fieldwork July - October 2014 -> period
2014, reference_period "2014", survey_type "mics".

Geography: the 4 regions (Hhohho, Manzini, Shiselweni, Lubombo) -> breakdown
`region`.

Read with the shared MICS reader (mics_report); pages are normalised first
(_pages: "(continued)" titles, "(*)" cells, footnote letters after group
headings, "-.9" / "( 7.9)" typography).

Topic notes: "Full" vaccination in CH.2 is, per its footnote, BCG, Polio3,
DPT3, HepB3, Hib3 and Measles (MCV1) -> fully_vaccinated_basic; DTP3 = the
DPT/HepB/Hib 3 column. Any ORS = CH.7 "Any ORS" (packet or pre-packaged
fluid). Mortality rates are for the five-year period (CM.2 / CM.3; national
kept once).

NOT IN THIS ROUND: demand satisfied by MODERN methods (RH.6: any method
only); ANC 8+ (not tabulated); low birth weight (NU.1 prints an ADJUSTED
estimate for all last live births); ITN ownership / use (no ITN tables in
this round); maternal mortality (no sisterhood table); anaemia, HIV
prevalence, health insurance (not measured).
"""
from __future__ import annotations

import re

from . import mics_report as mr
from .mics_report import Col, TableSpec, to_frame

SURVEY = "Eswatini MICS 2014"
REFERENCE_PERIOD = "2014"
PERIOD = "2014"

HEADINGS = {
    "mother's age at birth": "mother_age",
    "birth order": "birth_order",
    "sex of newborn": "sex",
    "sex of child": "sex",
    "number of antenatal care visits": "anc_visits",
    "previous birth interval": "birth_interval",
}
WRAPPED: set = set()

_W2 = "Women age 15-49 with a live birth in the last 2 years"
_F = dict(sex="female", age_group="15-49")
_MARRIED = "Currently married women age 15-49"
_U5 = "Children under age 5"
_MORT = "Births in the 5-year period preceding the survey"
_DIA = "Children under age 5 with diarrhoea in the last 2 weeks"
_ARI = "Children under age 5 with symptoms of ARI in the last 2 weeks"
_C12 = "Children age 12-23 months"

SPECS = [
    # NMR, PNMR, IMR, CMR, U5MR (five-year period)
    TableSpec("CM.2", "Early childhood mortality rates by socioeconomic", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")], population=_MORT),
    TableSpec("CM.3", "Early childhood mortality rates by demographic", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")], population=_MORT),
    # WAZ <-2, <-3, mean, N | HAZ <-2, <-3, mean, N | WHZ <-2, <-3, >+2, mean, N
    TableSpec("NU.2", "Nutritional status of children", 13,
              [Col(0, "underweight", 3), Col(4, "stunting", 7), Col(8, "wasting", 12),
               Col(10, "overweight", 12)], population=_U5, age_group="0-59 months"),
    # 0-5m: exclusive, predominant, N | 12-15m: bf, N | 20-23m: bf, N
    TableSpec("NU.4", "Breastfeeding", 7, [Col(0, "exclusive_breastfeeding", 2)],
              population="Living children age 0-5 months", age_group="0-5 months"),
    # BCG, Polio at birth, Polio1-4, DPT/HepB/Hib1-3, PCV1-3, Measles, Measles booster, Full [a],
    # None, card seen, N
    TableSpec("CH.2", "Vaccinations by background characteristics", 18,
              [Col(8, "vaccination_dtp3", 17), Col(12, "vaccination_mcv1", 17),
               Col(14, "fully_vaccinated_basic", 17)], population=_C12, age_group="12-23 months"),
    # ORS packet, pre-packaged, any ORS, SSS, ORS or SSS, zinc tablet, syrup, any zinc,
    # ORS and zinc, N
    TableSpec("CH.7", "Oral rehydration solutions, recommended homemade fluids, and zinc", 10,
              [Col(2, "diarrhoea_ors", 9), Col(7, "diarrhoea_zinc", 9), Col(8, "diarrhoea_ors_zinc", 9)],
              population=_DIA, age_group="0-59 months"),
    # Sought: Public, Private, CHW, Other, A health facility or provider, No advice;
    # % antibiotics, N | antibiotic source x5, N
    TableSpec("CH.10", "Care-seeking for and antibiotic treatment of symptoms of acute respiratory "
              "infection (ARI)", 14,
              [Col(4, "ari_care_sought", 7)], population=_ARI, age_group="0-59 months"),
    # Not using, 13 methods, Any modern, Any traditional, Any, N
    TableSpec("RH.5", "Use of contraception", 18,
              [Col(16, "contraceptive_prevalence_any", 17),
               Col(14, "contraceptive_prevalence_modern", 17)], population=_MARRIED, **_F),
    # Doctor, Nurse/midwife, Other/missing, No ANC, Total, % skilled, N
    TableSpec("RH.7", "Antenatal care coverage", 7,
              [Col(5, "anc_skilled_provider", 6)], population=_W2, **_F),
    # No ANC, 1, 2, 3, 4+, Missing, Total | timing x7; N women, median, N with ANC
    TableSpec("RH.8", "Number of antenatal care visits and timing of first visit", 17,
              [Col(4, "anc_4plus_visits", 14)], population=_W2, **_F),
    # 7 attendant columns, Total, % skilled, C-section (before, after, total), N
    TableSpec("RH.10", "Assistance during delivery and caesarean section", 13,
              [Col(8, "skilled_birth_attendance", 12)], population=_W2, **_F),
    # Public, Private, Home, On the way, Other, Missing, Total, % health facility, N
    TableSpec("RH.11", "Place of delivery", 9,
              [Col(7, "facility_delivery", 8)], population=_W2, **_F),
    # Check in facility/home, PNC: same day, 1, 2, 3-6 days, after 1 week, none, missing, Total,
    # % PNC check (2 days), N
    TableSpec("RH.13", "Post-natal health checks for newborns", 11,
              [Col(9, "postnatal_check_newborn_2days", 10)],
              population="Last live births in the last 2 years"),
    TableSpec("RH.15", "Post-natal health checks for mothers", 11,
              [Col(9, "postnatal_check_mother_2days", 10)], population=_W2, **_F),
]

FIXES: dict = {}

_CONT = re.compile(r"^(Table\s+[A-Z]{2}\.[\dA-Z.]+:.*?)\s*\((?:continued|cont[’'.]?d)\)\s*$", re.I)
_HEAD_LETTER = re.compile(r"^([A-Za-z][A-Za-z’'/ ()0-9-]*[a-z)])\s?(?:[a-hA-H](?:,\s?[a-hA-H])*|\*)$")
_NOTE_CHAR = re.compile(r"^(?:[A-Za-z]|\d{1,2})\s+\S.*characteristic", re.I)
END_PATTERNS = [r"^[a-h]\s+[A-Z]",   # MICS5 footnotes "a Includes: ...", "b ..."
                r"^\d{1,3}$"]         # the page number printed under a table
_HMAP = {**mr.HEADINGS, **mr.MICS_HEADINGS, **HEADINGS}


def _pages(path: str) -> list[list[str]]:
    """Report pages normalised for the reader: the "(continued)" title suffix
    removed, "(*)" read as a suppressed "*" cell, "-.9" / "( 7.9)"
    typography repaired, a footnote letter after a group heading dropped, a
    footnote naming a "background characteristic" kept from being taken for
    the header line. No figure is changed."""
    out = []
    for lines in mr.read_mics_pages(path):
        new = []
        for l in lines:
            if l.startswith("Table"):
                l = _CONT.sub(lambda m: m.group(1), l)
            l = l.replace("(*)", "*")
            l = re.sub(r"(?<=\s)-\.(?=\d)", "-0.", l)
            l = re.sub(r"\(\s+(?=[\d.])", "(", l)
            l = re.sub(r"(?<=\d)\s+\)", ")", l)
            if re.fullmatch(r"[a-hA-H]", l.strip()):
                continue                       # a footnote letter printed on its own line
            m = _HEAD_LETTER.match(l)
            if m and mr._norm_heading(m.group(1)) in _HMAP:
                l = m.group(1)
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
    # CM.2 and CM.3 both print the same national rate: keep it once (from CM.2)
    recs = [r for r in recs if not (r["table_ref"] == "Table CM.3" and r["breakdown"] == "total")]
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD, survey_type="mics")


PARSERS = {"eswatini_mics_2014": parse}
SOURCE_FILE = ("Eswatini", "eswatini_mics_2014_final_report.pdf")
CHECKS = {
    ("neonatal_mortality_rate", _MORT): 20.0,
    ("underweight", _U5): 5.8,
    ("stunting", _U5): 25.5,
    ("wasting", _U5): 2.0,
    ("overweight", _U5): 9.0,
    ("exclusive_breastfeeding", "Living children age 0-5 months"): 63.8,
    ("vaccination_dtp3", _C12): 91.6,
    ("vaccination_mcv1", _C12): 91.4,
    ("fully_vaccinated_basic", _C12): 75.0,
    ("diarrhoea_ors", _DIA): 84.0,
    ("diarrhoea_zinc", _DIA): 45.2,
    ("diarrhoea_ors_zinc", _DIA): 42.3,
    ("ari_care_sought", _ARI): 59.6,
    ("contraceptive_prevalence_any", _MARRIED): 66.1,
    ("contraceptive_prevalence_modern", _MARRIED): 65.5,
    ("anc_skilled_provider", _W2): 98.5,
    ("anc_4plus_visits", _W2): 76.1,
    ("skilled_birth_attendance", _W2): 88.3,
    ("facility_delivery", _W2): 87.7,
    ("postnatal_check_newborn_2days", "Last live births in the last 2 years"): 90.4,
    ("postnatal_check_mother_2days", _W2): 87.5,
}
