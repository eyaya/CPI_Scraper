"""Malawi MICS 2019-20 survey findings report (NSO) -> tidy health rows.

Official name: "Malawi Multiple Indicator Cluster Survey 2019-20, Survey
Findings Report" (MICS6). Conducted by the National Statistical Office (NSO)
of Malawi as part of the Global MICS Programme, with technical support from
UNICEF. Source: NSO's own file (cms.nsomalawi.mw/api/download/78/...; see
sources/malawi_mics_2019.yaml). Fieldwork 2019-20 -> period 2019,
reference_period "2019/20", survey_type "mics".

Geography: the 3 regions (North, Central, South) -> breakdown `region`.

Read with the shared MICS reader (mics_report). This report prints
"(Continued)" after the title on continuation pages; the module strips it
before locating tables (_pages), so a table's pages form one run. TC.1.2 is
split by rows AND columns: the 12-23 months part (3 pages) is read; the 24-35
months part (MR2, full national schedule) prints each row label on its own
line above the numbers and, in the ethnicity block, out of step with them, so
it cannot be read safely and is not emitted (its pages are renamed so they do
not join the 12-23 months run).

Topics: CPR any/modern (TM.3.1), demand satisfied modern (TM.3.3), ANC
skilled / 4+ / 8+ (TM.4.1, TM.4.2), facility delivery (TM.6.1), skilled
attendance (TM.6.2), crude low birth weight among last births with a
recorded or recalled weight (TM.7.1), post-natal checks newborn / mother
(TM.8.2, TM.8.7), neonatal mortality 5-year (CS.2, CS.3; national kept
once), DTP3, MCV1, basic (TC.1.2, 12-23 months), ORS / zinc / ORS+zinc
(TC.3.3), ARI care sought (TC.5.1), ITN households (TC.6.1), children under
ITN (TC.6.7), exclusive breastfeeding (TC.7.3), stunting / wasting /
overweight / underweight (TC.8.1).

NOT IN THIS ROUND: anaemia, HIV prevalence, maternal mortality (no
biomarker, HIV-testing or sisterhood module); fully_vaccinated_national
(24-35 months part not readable, see above); health insurance coverage
(EQ.2.1W/M, EQ.2.2, EQ.2.3: about 1% are insured, so almost every
breakdown prints a run of suppressed "(*)" cells centred across rows, and
the "Number insured" cell and some row labels are printed on their own line,
out of step with the row's figures - the rows cannot be reassembled safely).
"""
from __future__ import annotations

import re

from . import mics_report as mr
from .mics_report import Col, TableSpec, to_frame

SURVEY = "Malawi MICS 2019"
REFERENCE_PERIOD = "2019/20"
PERIOD = "2019"

HEADINGS = {
    "sex of newborn": "sex",
    "number of antenatal care visits": "anc_visits",
    "school attendance": "school_attendance",
    "age at most recent live birth": "mother_age",
    "birth order of most recent live birth": "birth_order",
    "functional difficulties (age 18- 49 years)": "functional_difficulty",
}
WRAPPED = {"pre-primary or"}

_W2 = "Women age 15-49 with a live birth in the last 2 years"
_F = dict(sex="female", age_group="15-49")
_MARRIED = "Currently married women age 15-49"
_U5 = "Children under age 5"
_LBW = "Last live births in the last 2 years with a recorded or recalled birth weight"
_MORT = "Births in the 5-year period preceding the survey"
_DIA = "Children under age 5 with diarrhoea in the last 2 weeks"
_ARI = "Children under age 5 with symptoms of ARI in the last 2 weeks"
_NET = "Children under age 5 who stayed in the household the night before the survey"

SPECS = [
    # No method, F.ster, M.ster, IUD, Inj, Impl, Pill, M.condom, F.condom, Diaphragm, LAM,
    # Periodic abst., Withdrawal, Other, Missing, Any modern, Any traditional, Any, N
    TableSpec("TM.3.1", "Use of contraception (currently married/in union)", 19,
              [Col(17, "contraceptive_prevalence_any", 18),
               Col(15, "contraceptive_prevalence_modern", 18)],
              population=_MARRIED, **_F),
    # Unmet (sp, lim, tot), Met (x3), Demand (x3), N, % satisfied any, % satisfied modern, N need
    TableSpec("TM.3.3", "Need and demand for family planning (currently married/in union)", 13,
              [Col(11, "fp_demand_satisfied_modern", 12)], population=_MARRIED, **_F),
    # Doctor, Nurse/midwife, TBA, CHW, Other/missing, No ANC, Total, % skilled, N
    TableSpec("TM.4.1", "Antenatal care coverage", 9,
              [Col(7, "anc_skilled_provider", 8)], population=_W2, **_F),
    # Visits: none, 1-3, 4+, 8+, DK; months at first: no ANC, <4, 4-5, 6-7, 8+, DK, Total;
    # N women, median, N with ANC
    TableSpec("TM.4.2", "Number of antenatal care visits", 15,
              [Col(2, "anc_4plus_visits", 12), Col(3, "anc_8plus_visits", 12)],
              population=_W2, **_F),
    # Public, Private, CHAM/Mission, Home, Other, DK, Total, % health facility, N
    TableSpec("TM.6.1", "Place of delivery", 9,
              [Col(7, "facility_delivery", 8)], population=_W2, **_F),
    # 8 attendant columns, Total, % skilled, C-section (before, after, total), N
    TableSpec("TM.6.2", "Assistance during delivery", 14,
              [Col(9, "skilled_birth_attendance", 13)], population=_W2, **_F),
    # Weighed: card, recall, total, N | below 2,500 g: card, recall, total, N with weight
    TableSpec("TM.7.1", "Infants weighed at birth", 8,
              [Col(6, "low_birth_weight", 7)], population=_LBW),
    # Check in facility/home, PNC: same day, 1, 2, 3-6 days, after 1 week, none, DK, Total,
    # % PNC check (2 days), N
    TableSpec("TM.8.2", "Post-natal health checks for newborns", 11,
              [Col(9, "postnatal_check_newborn_2days", 10)],
              population="Last live births in the last 2 years"),
    TableSpec("TM.8.7", "Post-natal health checks for mothers", 11,
              [Col(9, "postnatal_check_mother_2days", 10)], population=_W2, **_F),
    # NN, PNN, IMR, CMR, U5MR (five-year period)
    TableSpec("CS.2", "Early childhood mortality rates by socioeconomic", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")], population=_MORT),
    TableSpec("CS.3", "Early childhood mortality rates by demographic", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")], population=_MORT),
    # BCG, OPV0-3, IPV, DTP1-3, PCV1-3, Rota1-2, MR1, Basic, None, records, records seen, N
    TableSpec("TC.1.2", "Vaccinations by background characteristics", 20,
              [Col(8, "vaccination_dtp3", 19), Col(14, "vaccination_mcv1", 19),
               Col(15, "fully_vaccinated_basic", 19)],
              population="Children age 12-23 months", age_group="12-23 months"),
    # ORS packet, pre-packaged fluid, any ORS, zinc, ORS and zinc, N
    TableSpec("TC.3.3", "Oral rehydration solutions", 6,
              [Col(2, "diarrhoea_ors", 5), Col(3, "diarrhoea_zinc", 5), Col(4, "diarrhoea_ors_zinc", 5)],
              population=_DIA, age_group="0-59 months"),
    # Sought: Public, Private, CHAM/Mission, CHW, Other, A health facility or provider, No advice;
    # % antibiotics, N | antibiotic source x6, N
    TableSpec("TC.5.1", "Care-seeking for and antibiotic treatment", 16,
              [Col(5, "ari_care_sought", 8)], population=_ARI, age_group="0-59 months"),
    # % any net, % ITN, avg any, avg ITN, % 1 net/2 persons any, ITN, N
    TableSpec("TC.6.1", "Household possession of mosquito nets", 7,
              [Col(1, "itn_household_ownership", 6)], population="Households"),
    # % stayed, N | any net, ITN, N | in hh with ITN: ITN, N
    TableSpec("TC.6.7", "Use of mosquito nets by children", 7,
              [Col(3, "itn_use_children", 4)], population=_NET, age_group="0-59 months"),
    # 0-5m: exclusive, predominant, N | 12-15m: bf, N | 20-23m: bf, N
    TableSpec("TC.7.3", "Breastfeeding status", 7,
              [Col(0, "exclusive_breastfeeding", 2)],
              population="Living children age 0-5 months", age_group="0-5 months"),
    # WAZ <-2, <-3, mean, N | HAZ <-2, <-3, mean, N | WHZ <-2, <-3, >+2, >+3, mean, N
    TableSpec("TC.8.1", "Nutritional status of children", 14,
              [Col(0, "underweight", 3), Col(4, "stunting", 7), Col(8, "wasting", 13),
               Col(10, "overweight", 13)], population=_U5, age_group="0-59 months"),
]

FIXES: dict = {}

_CONT = re.compile(r"^(Table\s+[A-Z]{2}\.[\dA-Z.]+:.*?)\s*\((?:continued|cont[’'.]?d)\)\s*$", re.I)
_HEAD_LETTER = re.compile(r"^([A-Za-z][A-Za-z’'/ ()0-9-]*[a-z)])\s?[A-H](?:,[A-H])*$")  # "Education C", "Mother’s educationB,D"
_NOTE_CHAR = re.compile(r"^(?:[A-Z]|\d{1,2})\s+\S.*characteristic", re.I)  # a footnote naming "background characteristic"
# running footer "94 | Multiple Indicator Cluster Survey 2019-20" / "... 2019-20 | 95"
END_PATTERNS = [r"^\d{1,4}\s*\|\s*Multiple Indicator", r"^Multiple Indicator Cluster Survey.*\|\s*\d{1,4}$"]


_HMAP = {**mr.HEADINGS, **mr.MICS_HEADINGS, **HEADINGS}


def _pages(path: str) -> list[list[str]]:
    """Report pages normalised for the reader: the "(Continued)" title suffix
    removed (a table's pages then form one run), "(*)" read as a suppressed
    "*" cell, a footnote letter after a group heading dropped ("Education C"),
    a footnote that names a "background characteristic" kept from being taken
    for the header line, and the 24-35 months part of TC.1.2 renamed out of
    the way. No figure is changed."""
    out = []
    for lines in mr.read_mics_pages(path):
        new = []
        for l in lines:
            if l.startswith("Table"):
                l = _CONT.sub(lambda m: m.group(1), l)
            l = l.replace("(*)", "*")
            m = _HEAD_LETTER.match(l)
            if m and mr._norm_heading(m.group(1)) in _HMAP:
                l = m.group(1)
            if re.fullmatch(r"[A-H]", l.strip()):
                continue                       # a footnote letter printed on its own line
            if _NOTE_CHAR.match(l):
                l = re.sub(r"characteristic", "variable", l, flags=re.I)
            new.append(l)
        lines = new
        if (any(l.startswith("Table TC.1.2:") for l in lines[:3])
                and any("children age 24-35 months who received" in l for l in lines[:8])):
            lines = [("Table TC.1.2X: Vaccinations, 24-35 months (not read)"
                      if l.startswith("Table TC.1.2:") else l) for l in lines]
        out.append(lines)
    return out


def parse(local_path: str):
    pages = _pages(local_path)
    recs = []
    for spec in SPECS:
        recs.extend(mr.parse_table(pages, spec, HEADINGS, WRAPPED, FIXES.get(spec.table), END_PATTERNS))
    # CS.2 and CS.3 both print the same national 5-year rate: keep it once (from CS.2)
    recs = [r for r in recs if not (r["table_ref"] == "Table CS.3" and r["breakdown"] == "total")]
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD, survey_type="mics")


PARSERS = {"malawi_mics_2019": parse}
SOURCE_FILE = ("Malawi", "malawi_mics_2019_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_any", _MARRIED): 65.6,
    ("contraceptive_prevalence_modern", _MARRIED): 64.7,
    ("fp_demand_satisfied_modern", _MARRIED): 79.9,
    ("anc_skilled_provider", _W2): 96.8,
    ("anc_4plus_visits", _W2): 50.5,
    ("anc_8plus_visits", _W2): 1.0,
    ("facility_delivery", _W2): 96.7,
    ("skilled_birth_attendance", _W2): 96.4,
    ("low_birth_weight", _LBW): 13.9,
    ("postnatal_check_newborn_2days", "Last live births in the last 2 years"): 88.4,
    ("postnatal_check_mother_2days", _W2): 83.7,
    ("neonatal_mortality_rate", _MORT): 26.0,
    ("vaccination_dtp3", "Children age 12-23 months"): 90.3,
    ("vaccination_mcv1", "Children age 12-23 months"): 87.9,
    ("fully_vaccinated_basic", "Children age 12-23 months"): 72.6,
    ("diarrhoea_ors", _DIA): 51.4,
    ("diarrhoea_zinc", _DIA): 29.2,
    ("diarrhoea_ors_zinc", _DIA): 22.0,
    ("ari_care_sought", _ARI): 70.4,
    ("itn_household_ownership", "Households"): 74.1,
    ("itn_use_children", _NET): 67.9,
    ("exclusive_breastfeeding", "Living children age 0-5 months"): 64.1,
    ("underweight", _U5): 12.8,
    ("stunting", _U5): 35.5,
    ("wasting", _U5): 2.6,
    ("overweight", _U5): 4.4,
}
