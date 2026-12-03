"""Zimbabwe MICS 2019 survey findings report (ZIMSTAT) -> tidy health rows.

Official name: "Zimbabwe Multiple Indicator Cluster Survey 2019, Survey
Findings Report" (MICS6, November 2019). Carried out by the Zimbabwe National
Statistics Agency (ZIMSTAT) as part of the Global MICS Programme, with
technical support from UNICEF; government funding with financial support from
UNICEF, the European Union, DFID, the Embassy of Sweden and UNFPA.
Source: ZIMSTAT's own file (zimstat.co.zw/wp-content/uploads/publications/
Social/Health/MICS2019/MICS-2019.pdf, via its Wayback `id_` capture; see
sources/zimbabwe_mics_2019.yaml). Fieldwork January - April 2019 -> period
2019, reference_period "2019", survey_type "mics".

Geography: the 10 provinces -> breakdown `region` (labels as printed, e.g.
"Mash* Central").

Read with the shared MICS reader (mics_report). The report separates
thousands with a space ("2 372"); pages are read with the reader's
word-spacing based thousands joining (lang="fr"; the report prints no
decimal commas) and normalised (_pages: "(Continued)" titles, "(*)" cells,
footnote letters on headings). TC.1.2 prints the 12-23 and 24-35 months
blocks side by side on one row (27 columns); it is read twice, once per age
group.

Topics: ANC skilled / 4+ / 8+ (TM.4.1, TM.4.2), facility delivery (TM.6.1),
SBA (TM.6.2), crude low birth weight among last births with a recorded or
recalled weight (TM.7.1), PNC newborn / mother (TM.8.2, TM.8.7), maternal
mortality ratio (TM.9.3, national, 7 years preceding the survey), neonatal
mortality 5-year (CS.2, CS.3; national kept once), DTP3 / MCV1 / basic
(12-23 months) and basic / all antigens (24-35 months) (TC.1.2), ORS / zinc
/ ORS+zinc (TC.3.3), ITN households (TC.6.1), children under ITN (TC.6.7),
EBF (TC.7.3), stunting / wasting / overweight / underweight (TC.8.1),
health insurance (EQ.2.x).

NOT IN THIS ROUND: contraception and demand for family planning (no
contraception module in this round), ARI care-seeking (no TC.5 table),
anaemia and HIV prevalence (not measured).
"""
from __future__ import annotations

import re

from . import mics_report as mr
from .mics_report import Col, TableSpec, to_frame

SURVEY = "Zimbabwe MICS 2019"
REFERENCE_PERIOD = "2019"
PERIOD = "2019"

HEADINGS = {
    "sex of newborn": "sex",
    "number of antenatal care visits": "anc_visits",
    "school attendance": "school_attendance",
    "age at most recent live birth": "mother_age",
    "birth order of most recent live birth": "birth_order",
    "province": "region",
}
WRAPPED: set = set()

_W2 = "Women age 15-49 with a live birth in the last 2 years"
_F = dict(sex="female", age_group="15-49")
_U5 = "Children under age 5"
_LBW = "Last live births in the last 2 years with a recorded or recalled birth weight"
_MORT = "Births in the 5-year period preceding the survey"
_MMR = "Live births in the 7 years preceding the survey"
_DIA = "Children under age 5 with diarrhoea in the last 2 weeks"
_NET = "Children under age 5 who stayed in the household the night before the survey"
_C12, _C24 = "Children age 12-23 months", "Children age 24-35 months"

SPECS = [
    # Doctor, Nurse/midwife, TBA, Religious birth attendant, Other, No ANC, Total, % skilled, N
    TableSpec("TM.4.1", "Antenatal care coverage", 9,
              [Col(7, "anc_skilled_provider", 8)], population=_W2, **_F),
    # Visits: none, 1-3, 4+, 8+, DK; months at first: no ANC, <4, 4-5, 6-7, 8+, DK, Total;
    # N women, median, N with ANC
    TableSpec("TM.4.2", "Number of antenatal care visits", 15,
              [Col(2, "anc_4plus_visits", 12), Col(3, "anc_8plus_visits", 12)], population=_W2, **_F),
    # Public, Private, Mission, Home, Other, Missing/DK, Total, % health facility, N
    TableSpec("TM.6.1", "Place of delivery", 9, [Col(7, "facility_delivery", 8)], population=_W2, **_F),
    # 8 attendant columns, Total, % skilled, C-section (before, after, total), N
    TableSpec("TM.6.2", "Assistance during delivery", 14,
              [Col(9, "skilled_birth_attendance", 13)], population=_W2, **_F),
    # Weighed: card, recall, total, N | below 2,500 g: card, recall, total, N with weight
    TableSpec("TM.7.1", "Infants weighed at birth", 8, [Col(6, "low_birth_weight", 7)], population=_LBW),
    # Check in facility/home, PNC: same day, 1, 2, 3-6 days, after 1 week, none, DK, Total,
    # % PNC check (2 days), N
    TableSpec("TM.8.2", "Post-natal health checks for newborns", 11,
              [Col(9, "postnatal_check_newborn_2days", 10)], population="Last live births in the last 2 years"),
    TableSpec("TM.8.7", "Post-natal health checks for mothers", 11,
              [Col(9, "postnatal_check_mother_2days", 10)], population=_W2, **_F),
    # NN, PNN, IMR, CMR, U5MR (five-year period)
    TableSpec("CS.2", "Early childhood mortality rates by socioeconomic", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")], population=_MORT),
    TableSpec("CS.3", "Early childhood mortality rates by demographic", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")], population=_MORT),
    # 12-23m: BCG, OPV1-3, DTP1-3, PCV1-3, Rota1-2, MR1, Basic, None, cards, seen, N |
    # 24-35m: MR2, DTP booster, OPV booster, Basic, All antigens, None, cards, seen, N
    TableSpec("TC.1.2", "Vaccinations by background characteristics", 27,
              [Col(6, "vaccination_dtp3", 17), Col(12, "vaccination_mcv1", 17),
               Col(13, "fully_vaccinated_basic", 17)], population=_C12, age_group="12-23 months"),
    TableSpec("TC.1.2", "Vaccinations by background characteristics", 27,
              [Col(21, "fully_vaccinated_basic", 26), Col(22, "fully_vaccinated_national", 26)],
              population=_C24, age_group="24-35 months"),
    # ORS packet, SSS, ORS or SSS, zinc, ORS and zinc, N
    TableSpec("TC.3.3", "Oral rehydration solutions", 6,
              [Col(0, "diarrhoea_ors", 5), Col(3, "diarrhoea_zinc", 5), Col(4, "diarrhoea_ors_zinc", 5)],
              population=_DIA, age_group="0-59 months"),
    # % any net, % ITN, avg any, avg ITN, % 1 net/2 any, ITN, N
    TableSpec("TC.6.1", "Household possession of mosquito nets", 7,
              [Col(1, "itn_household_ownership", 6)], population="Households"),
    # % stayed, N | any net, ITN, N | in hh with ITN: ITN, N
    TableSpec("TC.6.7", "Use of mosquito nets by children", 7,
              [Col(3, "itn_use_children", 4)], population=_NET, age_group="0-59 months"),
    # 0-5m: exclusive, predominant, N | 12-23m: bf, N | 20-23m: bf, N
    TableSpec("TC.7.3", "Breastfeeding status", 7, [Col(0, "exclusive_breastfeeding", 2)],
              population="Living children age 0-5 months", age_group="0-5 months"),
    # WAZ <-2, <-3, mean, N | HAZ <-2, <-3, mean, N | WHZ <-2, <-3, >+2, >+3, mean, N
    TableSpec("TC.8.1", "Nutritional status of children", 14,
              [Col(0, "underweight", 3), Col(4, "stunting", 7), Col(8, "wasting", 13),
               Col(10, "overweight", 13)], population=_U5, age_group="0-59 months"),
    # % any insurance, N | type among insured, N insured
    TableSpec("EQ.2.1W", "Health insurance coverage (women)", 8,
              [Col(0, "health_insurance_coverage", 1)], population="Women age 15-49", **_F),
    TableSpec("EQ.2.1M", "Health insurance coverage (men)", 8,
              [Col(0, "health_insurance_coverage", 1)], population="Men age 15-49", sex="male",
              age_group="15-49"),
    TableSpec("EQ.2.2", "Health insurance coverage (children age 5-17", 7,
              [Col(0, "health_insurance_coverage", 1)], population="Children age 5-17", age_group="5-17"),
    TableSpec("EQ.2.3", "Health insurance coverage (children under age 5)", 7,
              [Col(0, "health_insurance_coverage", 1)], population=_U5, age_group="0-59 months"),
]

# Misprinted / split rows as extracted -> as meant (typography only, no figure changed).
FIXES = {
    "TC.6.1": {   # "Mashonaland Central" printed around its numbers, its N (999) on a line of its own
        "Mashonaland 54.8 45.8 1.8 1.5 26.1 21.0": "Mashonaland Central 54.8 45.8 1.8 1.5 26.1 21.0 999",
        "999": None,
        "Central": None,
    },
}

_CONT = re.compile(r"^(Table\s+[A-Z]{2}\.[\dA-Z.]+:.*?)\s*\((?:continued|cont[’'.]?d)\)\s*$", re.I)
_HEAD_LETTER = re.compile(r"^([A-Za-z][A-Za-z’'/ ()0-9-]*[a-z)])\s?(?:[A-H](?:,[A-H])*|\*)$")  # "Education C", "Religion of household head*"
_NOTE_CHAR = re.compile(r"^(?:[A-Z]|\d{1,2})\s+\S.*characteristic", re.I)  # a footnote naming "background characteristic"
END_PATTERNS = [r"^\S.*\|\s*PAGE\s+\d+$", r"^PAGE\s+\d+\s*\|"]   # running footer "... | PAGE 112"
_HMAP = {**mr.HEADINGS, **mr.MICS_HEADINGS, **HEADINGS}


def _pages(path: str) -> list[list[str]]:
    """Report pages normalised for the reader: thousands joined, the
    "(Continued)" title suffix removed, "(*)" read as a suppressed "*" cell,
    a footnote letter after a group heading dropped ("Education C"), a
    footnote that names a "background characteristic" kept from being taken
    for the header line. No figure is changed."""
    out = []
    for lines in mr.read_mics_pages(path, lang="fr"):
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
        out.append(new)
    return out


def _mmr(pages: list[list[str]]) -> list[dict]:
    """The single national maternal mortality ratio printed under Table TM.9.3."""
    pi, li = mr.find_table(pages, TableSpec("TM.9.3", "Maternal mortality", 1, []))[0]
    for s in pages[pi][li:]:
        m = re.match(r"^Maternal mortality ratio\s?[\d,.]*[A-Z]?\s+(\d{2,4})$", s)
        if m:
            return [{"topic": "maternal_mortality_ratio", "population": _MMR, "sex": "female",
                     "age_group": "15-49", "breakdown": "total", "breakdown_label": "Total",
                     "breakdown_value": "Total", "geography": "Total country",
                     "value": float(m.group(1)), "unit": "per_100000_live_births",
                     "ci_low": None, "ci_high": None, "base_n": None, "flag": "",
                     "table_ref": "Table TM.9.3", "series_code": "TTM.9.3:mmr"}]
    raise ValueError("Table TM.9.3: maternal mortality ratio row not found")


def parse(local_path: str):
    pages = _pages(local_path)
    recs = []
    for spec in SPECS:
        recs.extend(mr.parse_table(pages, spec, HEADINGS, WRAPPED, FIXES.get(spec.table), END_PATTERNS))
    # CS.2 and CS.3 both print the same national 5-year rate: keep it once (from CS.2)
    recs = [r for r in recs if not (r["table_ref"] == "Table CS.3" and r["breakdown"] == "total")]
    recs.extend(_mmr(pages))
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD, survey_type="mics")


PARSERS = {"zimbabwe_mics_2019": parse}
SOURCE_FILE = ("Zimbabwe", "zimbabwe_mics_2019_final_report.pdf")
CHECKS = {
    ("anc_skilled_provider", _W2): 93.3,
    ("anc_4plus_visits", _W2): 71.5,
    ("anc_8plus_visits", _W2): 10.2,
    ("facility_delivery", _W2): 85.5,
    ("skilled_birth_attendance", _W2): 86.0,
    ("low_birth_weight", _LBW): 8.7,
    ("postnatal_check_newborn_2days", "Last live births in the last 2 years"): 90.9,
    ("postnatal_check_mother_2days", _W2): 82.1,
    ("maternal_mortality_ratio", _MMR): 462.0,
    ("neonatal_mortality_rate", _MORT): 31.0,
    ("vaccination_dtp3", _C12): 91.0,
    ("vaccination_mcv1", _C12): 87.9,
    ("fully_vaccinated_basic", _C12): 84.5,
    ("fully_vaccinated_basic", _C24): 85.9,
    ("fully_vaccinated_national", _C24): 50.7,
    ("diarrhoea_ors", _DIA): 32.8,
    ("diarrhoea_zinc", _DIA): 22.5,
    ("diarrhoea_ors_zinc", _DIA): 16.5,
    ("itn_household_ownership", "Households"): 36.8,
    ("itn_use_children", _NET): 14.9,
    ("exclusive_breastfeeding", "Living children age 0-5 months"): 41.9,
    ("underweight", _U5): 9.7,
    ("stunting", _U5): 23.5,
    ("wasting", _U5): 2.9,
    ("overweight", _U5): 2.5,
    ("health_insurance_coverage", "Women age 15-49"): 9.5,
    ("health_insurance_coverage", "Men age 15-49"): 8.4,
    ("health_insurance_coverage", "Children age 5-17"): 5.6,
    ("health_insurance_coverage", _U5): 6.2,
}
