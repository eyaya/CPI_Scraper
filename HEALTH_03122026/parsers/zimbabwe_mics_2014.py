"""Zimbabwe MICS 2014 final report (ZIMSTAT) -> tidy health rows.

Official name: "Zimbabwe Multiple Indicator Cluster Survey 2014, Final
Report" (MICS5). Carried out in 2014 by the Zimbabwe National Statistics
Agency (ZIMSTAT) as part of the Global MICS Programme, with technical support
from UNICEF; financial support from the Government of Zimbabwe, UNICEF and
development partners. Source: ZIMSTAT's own file (zimstat.co.zw/dmdocuments/
Health/MICS2014/MICS_REPORT_Final_2014.pdf, via its Wayback `id_` capture;
see sources/zimbabwe_mics_2014.yaml). Fieldwork February - April 2014 ->
period 2014, reference_period "2014", survey_type "mics".

Geography: the 10 provinces -> breakdown `region` (labels as printed, e.g.
"Mash Central" or "Mashonaland Central" depending on the table).

Read with the shared MICS reader (mics_report). Thousands are separated by a
space ("3 902"); pages are read with the reader's word-spacing based
thousands joining (lang="fr"; no decimal commas occur) and normalised
(_pages).

Topic notes: "Full" vaccination in CH.2 is, per its footnote, BCG, Polio3,
Penta3 and Measles (MCV1) -> fully_vaccinated_basic; DTP3 = Pentavalent 3.
Any ORS = "fluid from packet" (CH.7). Mortality rates are for the five-year
period (CM.2 / CM.3; national kept once). The maternal mortality ratio is the
single national figure of RH.20A (direct estimate, 7 years preceding the
survey).

NOT IN THIS ROUND: demand satisfied by MODERN methods (RH.6: any method
only); ANC 8+ (not tabulated); low birth weight (NU.1 prints an ADJUSTED
estimate for all last live births); fully_vaccinated_national; anaemia, HIV
prevalence, health insurance (not measured).
"""
from __future__ import annotations

import re

from . import mics_report as mr
from .mics_report import Col, TableSpec, to_frame

SURVEY = "Zimbabwe MICS 2014"
REFERENCE_PERIOD = "2014"
PERIOD = "2014"

HEADINGS = {
    "mother's age at birth": "mother_age",
    "birth order": "birth_order",
    "sex of newborn": "sex",
    "sex of child": "sex",
    "number of antenatal care visits": "anc_visits",
    "previous birth interval": "birth_interval",
    "province": "region",
}
WRAPPED = {"mashonaland", "matabeleland", "mash", "mat"}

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
    # BCG, Polio1-3, Penta1-3, Measles (MCV1), Full [a], None, card seen, N
    TableSpec("CH.2", "Vaccinations by background characteristics", 12,
              [Col(6, "vaccination_dtp3", 11), Col(7, "vaccination_mcv1", 11),
               Col(8, "fully_vaccinated_basic", 11)], population=_C12, age_group="12-23 months"),
    # ORS packet, SSS, ORS or SSS, Zinc tablet, syrup, any zinc, ORS and zinc, N
    TableSpec("CH.7", "Oral rehydration solutions, recommended homemade fluids, and zinc", 8,
              [Col(0, "diarrhoea_ors", 7), Col(5, "diarrhoea_zinc", 7), Col(6, "diarrhoea_ors_zinc", 7)],
              population=_DIA, age_group="0-59 months"),
    # Sought: Public, Private, Mission, VHW/CHW, Other, A health facility or provider, No advice;
    # % antibiotics, N | antibiotic source x6, N
    TableSpec("CH.10", "Care-seeking for and antibiotic treatment of symptoms of acute respiratory "
              "infection (ARI)", 16,
              [Col(5, "ari_care_sought", 8)], population=_ARI, age_group="0-59 months"),
    # % with any net, ITN, LLIN | 1 net per 2 persons: any, ITN, LLIN | IRS, ITN and/or IRS,
    # ITN per 2 and/or IRS, N households
    TableSpec("CH.14", "Household availability of insecticide treated nets", 10,
              [Col(1, "itn_household_ownership", 9)], population="Households"),
    # % spent last night, N | any net, ITN, LLIN, ITN or IRS, N | in hh with ITN: ITN, N
    TableSpec("CH.18", "Children sleeping under mosquito nets", 9,
              [Col(3, "itn_use_children", 6)], population=_NET, age_group="0-59 months"),
    # Not using, 14 methods, Any modern, Any traditional, Any, N
    TableSpec("RH.5", "Use of contraception", 19,
              [Col(17, "contraceptive_prevalence_any", 18),
               Col(15, "contraceptive_prevalence_modern", 18)], population=_MARRIED, **_F),
    # Doctor, Nurse/midwife, TBA, VHW, Other/missing, No ANC, Total, % skilled, N
    TableSpec("RH.7", "Antenatal care coverage", 9,
              [Col(7, "anc_skilled_provider", 8)], population=_W2, **_F),
    # No ANC, 1, 2, 3, 4+, Missing, Total | timing x7; N women, median, N with ANC
    TableSpec("RH.8", "Number of antenatal care visits", 17,
              [Col(4, "anc_4plus_visits", 14)], population=_W2, **_F),
    # 7 attendant columns, Total, % skilled, C-section (before, after, total), N
    TableSpec("RH.10", "Assistance during delivery", 13,
              [Col(8, "skilled_birth_attendance", 12)], population=_W2, **_F),
    # Public, Private, Mission, On way, Home, Other, Missing, Total, % health facility, N
    TableSpec("RH.11", "Place of delivery", 10,
              [Col(8, "facility_delivery", 9)], population=_W2, **_F),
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
_PROVINCES = {"Manicaland", "Mashonaland Central", "Mashonaland East", "Mashonaland West",
              "Matabeleland North", "Matabeleland South", "Midlands", "Masvingo", "Harare", "Bulawayo",
              "Mash Central", "Mash East", "Mash West", "Mat North", "Mat South"}
_FIGURES = re.compile(r"^[(\d.*-][\d\s().*-]*$")      # a line of figures only


def _labels_below(lines: list[str]) -> list[str]:
    """Some tables (NU.2, NU.4, NU.5, ...) print each province label on the
    line BELOW its figures; join such a pair into one row ("Manicaland 34.8
    ..."). Only a figures-only line directly followed by an exact province
    name, and not itself preceded by a bare province name (the usual
    label-above layout), is joined."""
    out, i = [], 0
    while i < len(lines):
        l = lines[i]
        if (i + 1 < len(lines) and _FIGURES.match(l) and lines[i + 1].strip() in _PROVINCES
                and not (out and out[-1].strip() in _PROVINCES)):
            out.append(f"{lines[i + 1].strip()} {l}")
            i += 2
            continue
        out.append(l)
        i += 1
    return out


def _pages(path: str) -> list[list[str]]:
    """Report pages normalised for the reader: thousands joined, the
    "(continued)" title suffix removed, soft hyphens dropped from titles,
    "(*)" read as a suppressed "*" cell, "-.9" / "( 7.9)" typography
    repaired, a footnote letter after a group heading dropped, a footnote
    naming a "background characteristic" kept from being taken for the
    header line, a province label printed below its figures joined to them
    (_labels_below). No figure is changed."""
    out = []
    for lines in mr.read_mics_pages(path, lang="fr"):
        new = []
        for l in lines:
            if l.startswith("Table"):
                l = _CONT.sub(lambda m: m.group(1), l.replace("­", "").replace("‐", "-"))
                l = l.replace("--", "-")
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
        out.append(_labels_below(new))
    return out


def _mmr(pages: list[list[str]]) -> list[dict]:
    """The single national maternal mortality ratio printed under Table RH.20A."""
    pi, li = mr.find_table(pages, TableSpec("RH.20A", "Maternal mortality", 1, []))[0]
    for s in pages[pi][li:]:
        m = re.match(r"^Maternal mortality ratio\s?[\d,.]*\s?[a-z]?\s+(\d{2,4})$", s)
        if m:
            return [{"topic": "maternal_mortality_ratio", "population": _MMR, "sex": "female",
                     "age_group": "15-49", "breakdown": "total", "breakdown_label": "Total",
                     "breakdown_value": "Total", "geography": "Total country",
                     "value": float(m.group(1)), "unit": "per_100000_live_births",
                     "ci_low": None, "ci_high": None, "base_n": None, "flag": "",
                     "table_ref": "Table RH.20A", "series_code": "TRH.20A:mmr"}]
    raise ValueError("Table RH.20A: maternal mortality ratio row not found")


def parse(local_path: str):
    pages = _pages(local_path)
    recs = []
    for spec in SPECS:
        recs.extend(mr.parse_table(pages, spec, HEADINGS, WRAPPED, FIXES.get(spec.table), END_PATTERNS))
    # CM.2 and CM.3 both print the same national rate: keep it once (from CM.2)
    recs = [r for r in recs if not (r["table_ref"] == "Table CM.3" and r["breakdown"] == "total")]
    recs.extend(_mmr(pages))
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD, survey_type="mics")


PARSERS = {"zimbabwe_mics_2014": parse}
SOURCE_FILE = ("Zimbabwe", "zimbabwe_mics_2014_final_report.pdf")
CHECKS = {
    ("neonatal_mortality_rate", _MORT): 29.0,
    ("underweight", _U5): 11.2,
    ("stunting", _U5): 27.6,
    ("wasting", _U5): 3.3,
    ("overweight", _U5): 3.6,
    ("exclusive_breastfeeding", "Living children age 0-5 months"): 41.0,
    ("vaccination_dtp3", _C12): 87.3,
    ("vaccination_mcv1", _C12): 87.6,
    ("fully_vaccinated_basic", _C12): 80.3,
    ("diarrhoea_ors", _DIA): 43.4,
    ("diarrhoea_zinc", _DIA): 17.0,
    ("diarrhoea_ors_zinc", _DIA): 13.8,
    ("ari_care_sought", _ARI): 58.6,
    ("itn_household_ownership", "Households"): 40.4,
    ("itn_use_children", _NET): 26.8,
    ("contraceptive_prevalence_any", _MARRIED): 67.0,
    ("contraceptive_prevalence_modern", _MARRIED): 66.5,
    ("anc_skilled_provider", _W2): 93.7,
    ("anc_4plus_visits", _W2): 70.1,
    ("skilled_birth_attendance", _W2): 80.0,
    ("facility_delivery", _W2): 79.6,
    ("postnatal_check_newborn_2days", "Last live births in the last 2 years"): 85.0,
    ("postnatal_check_mother_2days", _W2): 77.3,
    ("maternal_mortality_ratio", _MMR): 614.0,
}
