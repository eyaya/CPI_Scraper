"""Malawi MICS 2013-14 final report (NSO) -> tidy health rows.

Official name: "Malawi MDG Endline Survey 2014, Main Report" (MES 2014),
the Malawi round of MICS5 ("Monitoring the situation of children and
women"). Carried out in 2013-14 by the National Statistical Office (NSO) as
part of the global MICS programme, with technical support from UNICEF;
financial support from UNICEF, JHU-WHO, UNDP, UN Women, UNFPA, USAID, the
Norwegian MFA, Save the Children Malawi and the Government of Malawi.
Source: NSO's own file (nsomalawi.mw .../demography/MDG Endline/MES 2014
Report.pdf, via its Wayback `id_` capture; see
sources/malawi_mics_2013.yaml). Fieldwork December 2013 - April 2014 ->
period 2013, reference_period "2013/14", survey_type "mics".

Geography: the 3 regions (Northern, Central, Southern) -> breakdown
`region`; the Appendix district tables (28 districts) -> breakdown
`district` (see DISTRICT_SPECS).

Read with the shared MICS reader (mics_report); MICS5 prints the Total row
first. Pages are normalised before the reader sees them (_pages: "(*)"
cells, a footnote letter after a group heading, "(continued)" titles).

Topic notes: "Full" vaccination in CH.2 is, per its footnote, BCG, Polio3,
DPT-HepB-Hib3, Measles (MCV1), PCV and ROTA "as per the vaccination schedule
in Malawi" -> fully_vaccinated_national. Any ORS = "fluid from packet"
(CH.7). Children under ITN from CH.18. Mortality rates are for the five-year
period (CM.2 by socioeconomic, CM.3 by demographic characteristics; the
national rate is kept once, from CM.2). The maternal mortality ratio is the
single national figure of RH.20 (direct sisterhood estimate for the 7 years
preceding the survey, no confidence interval printed).

NOT IN THIS ROUND: demand satisfied by MODERN methods (RH.6 prints demand
satisfied by any method only); ANC 8+ (not tabulated); low birth weight
(NU.1 prints an ADJUSTED estimate for all last live births, not the share of
weighed births below 2,500 g); fully_vaccinated_basic (no basic-antigen
column); anaemia, HIV prevalence, health insurance (not measured).
"""
from __future__ import annotations

import re

from . import mics_report as mr
from .mics_report import Col, TableSpec, to_frame

SURVEY = "Malawi MICS 2013"
REFERENCE_PERIOD = "2013/14"
PERIOD = "2013"

HEADINGS = {
    "mother's age at birth": "mother_age",
    "birth order": "birth_order",
    "sex of newborn": "sex",
    "number of anc visits": "anc_visits",
    "number of antenatal care visits": "anc_visits",
    "sex of child": "sex",
    "previous birth interval": "birth_interval",
    "new wealth index": "wealth_index_urban_rural",
}
WRAPPED = {"lilongwe", "blantyre", "zomba", "mzuzu"}

_W2 = "Women age 15-49 with a live birth in the last 2 years"
_F = dict(sex="female", age_group="15-49")
_MARRIED = "Currently married women age 15-49"
_U5 = "Children under age 5"
_MORT = "Births in the 5-year period preceding the survey"
_MMR = "Live births in the 7 years preceding the survey"
_DIA = "Children under age 5 with diarrhoea in the last 2 weeks"
_ARI = "Children under age 5 with symptoms of ARI in the last 2 weeks"
_NET = "Children under age 5 who stayed in the household the night before the survey"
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
    # BCG, Polio at birth, Polio1-3, DPT-HepB-Hib1-3, PCV1-3, ROTA1-2, Measles (MCV1), Full [a],
    # None, card seen, N
    TableSpec("CH.2", "Vaccinations by background characteristics", 18,
              [Col(7, "vaccination_dtp3", 17), Col(13, "vaccination_mcv1", 17),
               Col(14, "fully_vaccinated_national", 17)],
              population=_C12, age_group="12-23 months"),
    # ORS (fluid from packet), Zinc tablet, syrup, any zinc, ORS and zinc, N
    TableSpec("CH.7", "Oral rehydration solutions and zinc", 6,
              [Col(0, "diarrhoea_ors", 5), Col(3, "diarrhoea_zinc", 5), Col(4, "diarrhoea_ors_zinc", 5)],
              population=_DIA, age_group="0-59 months"),
    # Sought: Public, Private, CHAM/Mission, CHW, Other, A health facility or provider, No advice;
    # % antibiotics, N | antibiotic source x6, N
    TableSpec("CH.10", "Care-seeking for and antibiotic treatment of symptoms of acute respiratory infection (ARI)", 16,
              [Col(5, "ari_care_sought", 8)], population=_ARI, age_group="0-59 months"),
    # % with any net, ITN, LLIN | 1 net per 2 persons: any, ITN, LLIN | IRS, ITN and/or IRS,
    # ITN per 2 and/or IRS, N households
    TableSpec("CH.14", "Household availability of insecticide treated nets and protection by a vector control method", 10,
              [Col(1, "itn_household_ownership", 9)], population="Households"),
    # % spent last night, N | any net, ITN, LLIN, ITN or IRS, N | in hh with ITN: ITN, N
    TableSpec("CH.18", "Children sleeping under mosquito nets", 9,
              [Col(3, "itn_use_children", 6)], population=_NET, age_group="0-59 months"),
    # Not using, F.ster, M.ster, IUD, Inj, Implant, Pill, M.condom, F.condom, Diaphragm, LAM,
    # Periodic abst., Withdrawal, Other, Any modern, Any traditional, Any, N
    TableSpec("RH.5", "Use of contraception", 18,
              [Col(16, "contraceptive_prevalence_any", 17),
               Col(14, "contraceptive_prevalence_modern", 17)], population=_MARRIED, **_F),
    # Doctor, Nurse/midwife, Clinical officer, ..., No ANC, Total, % skilled, N
    TableSpec("RH.7", "Antenatal care coverage", 11,
              [Col(9, "anc_skilled_provider", 10)], population=_W2, **_F),
    # No ANC, 1, 2, 3, 4+, Missing, Total | timing: none, 1st trimester, 4-5, 6-7, 8+, DK, Total;
    # N women, median, N with ANC
    TableSpec("RH.8", "Number of antenatal care visits and timing of first visit", 17,
              [Col(4, "anc_4plus_visits", 14)], population=_W2, **_F),
    # 9 attendant columns, Total, % skilled, C-section (decided before, after, total), N
    TableSpec("RH.10", "Assistance during delivery and caesarian section", 15,
              [Col(10, "skilled_birth_attendance", 14)], population=_W2, **_F),
    # Public, Private, CHAM, Home, Other, Missing, Total, % health facility, N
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

# Appendix district tables ("...: Districts"): 28 districts, slug `district`. No group
# headings: every row is a district (default breakdown), with the three region rows and the
# national Total interleaved; those repeat the main tables and are dropped (_district),
# except in CM.2-by-district, whose rates are for the TEN-year period (a different
# population): there the Total is kept and the region rows become `region` rows.
# Tables split by COLUMNS print their second part as "...: Districts - continued" with its
# own Total row; tables split by ROWS print "- continued" without one (joined in _pages).
_D = dict(default_breakdown=("district", "District"))
_MORT10 = "Births in the 10-year period preceding the survey"
DISTRICT_SPECS = [
    TableSpec("CM.2", "Early childhood mortality rates by district", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")], population=_MORT10, **_D),
    TableSpec("NU.2", "Nutritional status of children: Districts", 13,
              [Col(0, "underweight", 3), Col(4, "stunting", 7), Col(8, "wasting", 12),
               Col(10, "overweight", 12)], population=_U5, age_group="0-59 months", **_D),
    TableSpec("NU.4", "Breastfeeding: Districts", 7, [Col(0, "exclusive_breastfeeding", 2)],
              population="Living children age 0-5 months", age_group="0-5 months", **_D),
    TableSpec("CH.2", "Vaccinations: Districts", 18,
              [Col(7, "vaccination_dtp3", 17), Col(13, "vaccination_mcv1", 17),
               Col(14, "fully_vaccinated_national", 17)], population=_C12, age_group="12-23 months", **_D),
    TableSpec("CH.7", "Oral rehydration solutions and zinc: Districts", 6,
              [Col(0, "diarrhoea_ors", 5), Col(3, "diarrhoea_zinc", 5), Col(4, "diarrhoea_ors_zinc", 5)],
              population=_DIA, age_group="0-59 months", **_D),
    TableSpec("CH.10", "Care-seeking for and antibiotic treatment of symptoms of acute respiratory "
              "infection (ARI): Districts", 16,
              [Col(5, "ari_care_sought", 8)], population=_ARI, age_group="0-59 months", **_D),
    TableSpec("CH.14", "Household availability of insecticide treated nets and protection by a vector "
              "control method: Districts", 10,
              [Col(1, "itn_household_ownership", 9)], population="Households", **_D),
    TableSpec("CH.18", "Children sleeping under mosquito nets: Districts", 9,
              [Col(3, "itn_use_children", 6)], population=_NET, age_group="0-59 months", **_D),
    # part 2: Diaphragm?, LAM, Periodic, Withdrawal, Other.. , Any modern, Any trad., Any, N
    TableSpec("RH.5", "Use of contraception: Districts - continued", 10,
              [Col(8, "contraceptive_prevalence_any", 9),
               Col(6, "contraceptive_prevalence_modern", 9)], population=_MARRIED, **_F, **_D),
    TableSpec("RH.7", "Antenatal care coverage: Districts", 11,
              [Col(9, "anc_skilled_provider", 10)], population=_W2, **_F, **_D),
    # part 1 (no Number column): No ANC, 1, 2, 3, 4+, Missing, Total
    TableSpec("RH.8", "Number of antenatal care visits and timing of first visit: Districts", 7,
              [Col(4, "anc_4plus_visits")], population=_W2, **_F, **_D),
    # part 2: % skilled, C-section (before, after, total), N
    TableSpec("RH.10", "Assistance during delivery and caesarian section: Districts - continued", 5,
              [Col(0, "skilled_birth_attendance", 4)], population=_W2, **_F, **_D),
    TableSpec("RH.11", "Place of delivery: Districts", 9,
              [Col(7, "facility_delivery", 8)], population=_W2, **_F, **_D),
    TableSpec("RH.13", "Post-natal health checks for newborns: Districts", 11,
              [Col(9, "postnatal_check_newborn_2days", 10)],
              population="Last live births in the last 2 years", **_D),
    TableSpec("RH.15", "Post-natal health checks for mothers: Districts", 11,
              [Col(9, "postnatal_check_mother_2days", 10)], population=_W2, **_F, **_D),
]
_REGIONS = {"Northern", "Central", "Southern"}
# CM.2 by district: Mzuzu City and Zomba City print only suppressed cells, split off their
# labels; the rows carry no figure and are dropped
DISTRICT_FIXES = {"CM.2": {"* * * *": None, "Mzuzu City *": None, "* * * * *": None, "Zomba city": None}}


def _district(recs: list[dict], spec: TableSpec) -> list[dict]:
    out = []
    for r in recs:
        if r["breakdown"] == "district" and r["breakdown_value"] in _REGIONS:
            if spec.population != _MORT10:
                continue
            r = {**r, "breakdown": "region", "breakdown_label": "Region", "geography": r["breakdown_value"]}
        elif r["breakdown"] == "total" and spec.population != _MORT10:
            continue
        out.append(r)
    return out

FIXES: dict = {}

_CONT = re.compile(r"^(Table\s+[A-Z]{2}\.[\dA-Z.]+:.*?)\s*\((?:continued|cont[’'.]?d)\)\s*$", re.I)
_HEAD_LETTER = re.compile(r"^([A-Za-z][A-Za-z’'/ ()0-9-]*[a-z)])\s?[a-hA-H](?:,\s?[a-hA-H])*$")
_NOTE_CHAR = re.compile(r"^(?:[A-Za-z]|\d{1,2})\s+\S.*characteristic", re.I)
END_PATTERNS = [r"^\d{1,4}\s*\|\s*.*Survey", r"^.*MDG Endline Survey.*\|\s*\d{1,4}$",
                r"^[a-h]\s+[A-Z]"]   # MICS5 footnotes "a Includes: ...", "b ..."
_HMAP = {**mr.HEADINGS, **mr.MICS_HEADINGS, **HEADINGS}


def _pages(path: str) -> list[list[str]]:
    """Report pages normalised for the reader: a "(continued)" title suffix
    removed, "(*)" read as a suppressed "*" cell, a footnote letter after a
    group heading dropped ("Mother's educationa"), a footnote naming a
    "background characteristic" kept from being taken for the header line.
    No figure is changed."""
    out = []
    for lines in mr.read_mics_pages(path):
        if (lines and any(l.startswith("Table") and l.endswith(" - continued") for l in lines[:3])
                and not any(l.startswith("Total ") for l in lines)):
            lines = [l[:-len(" - continued")] if l.startswith("Table") and l.endswith(" - continued") else l
                     for l in lines]                 # a table split by ROWS: join its pages
        new = []
        for l in lines:
            if l.startswith("Table"):
                l = _CONT.sub(lambda m: m.group(1), l)
            l = l.replace("(*)", "*")
            l = re.sub(r"(?<=\s)-\.(?=\d)", "-0.", l)                     # "-.9" -> "-0.9"
            l = re.sub(r"\(\s+(?=[\d.])", "(", l)                       # "( 7.9)" -> "(7.9)"
            l = re.sub(r"(?<=\d)\s+\)", ")", l)                          # "(73.4 )" -> "(73.4)"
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


def _mmr(pages: list[list[str]]) -> list[dict]:
    """The single national maternal mortality ratio printed under Table RH.20."""
    start = mr.find_table(pages, TableSpec("RH.20", "Maternal mortality", 1, []))[0]
    for s in pages[start[0]][start[1]:]:
        m = re.match(r"^Maternal mortality ratio\s?\d?,?\s?[a-z]?\s+(\d{2,4})$", s)
        if m:
            return [{"topic": "maternal_mortality_ratio", "population": _MMR, "sex": "female",
                     "age_group": "15-49", "breakdown": "total", "breakdown_label": "Total",
                     "breakdown_value": "Total", "geography": "Total country",
                     "value": float(m.group(1)), "unit": "per_100000_live_births",
                     "ci_low": None, "ci_high": None, "base_n": None, "flag": "",
                     "table_ref": "Table RH.20", "series_code": "TRH.20:mmr"}]
    raise ValueError("Table RH.20: maternal mortality ratio row not found")


def parse(local_path: str):
    pages = _pages(local_path)
    recs = []
    for spec in SPECS:
        recs.extend(mr.parse_table(pages, spec, HEADINGS, WRAPPED, FIXES.get(spec.table), END_PATTERNS))
    # CM.2 and CM.3 both print the same national rate: keep it once (from CM.2)
    recs = [r for r in recs if not (r["table_ref"] == "Table CM.3" and r["breakdown"] == "total")]
    for spec in DISTRICT_SPECS:
        recs.extend(_district(mr.parse_table(pages, spec, HEADINGS, WRAPPED, DISTRICT_FIXES.get(spec.table),
                                                END_PATTERNS), spec))
    recs.extend(_mmr(pages))
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD, survey_type="mics")


PARSERS = {"malawi_mics_2013": parse}
SOURCE_FILE = ("Malawi", "malawi_mics_2013_final_report.pdf")
CHECKS = {
    ("neonatal_mortality_rate", _MORT): 29.0,
    ("underweight", _U5): 16.7,
    ("stunting", _U5): 42.4,
    ("wasting", _U5): 3.8,
    ("overweight", _U5): 5.1,
    ("exclusive_breastfeeding", "Living children age 0-5 months"): 70.2,
    ("vaccination_dtp3", _C12): 92.6,
    ("vaccination_mcv1", _C12): 92.0,
    ("fully_vaccinated_national", _C12): 54.0,
    ("diarrhoea_ors", _DIA): 63.5,
    ("diarrhoea_zinc", _DIA): 28.4,
    ("diarrhoea_ors_zinc", _DIA): 23.0,
    ("ari_care_sought", _ARI): 68.2,
    ("itn_household_ownership", "Households"): 77.7,
    ("itn_use_children", _NET): 65.5,
    ("contraceptive_prevalence_any", _MARRIED): 58.6,
    ("contraceptive_prevalence_modern", _MARRIED): 57.4,
    ("anc_skilled_provider", _W2): 96.1,
    ("anc_4plus_visits", _W2): 44.7,
    ("skilled_birth_attendance", _W2): 87.4,
    ("facility_delivery", _W2): 88.9,
    ("postnatal_check_newborn_2days", "Last live births in the last 2 years"): 81.6,
    ("postnatal_check_mother_2days", _W2): 75.1,
    ("maternal_mortality_ratio", _MMR): 574.0,
}
