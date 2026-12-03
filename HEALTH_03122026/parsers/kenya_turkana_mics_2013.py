"""Kenya (Turkana County) MICS 2013-14 final report -> tidy health rows (county-level round).

Official name: "Turkana County Multiple Indicator Cluster Survey 2013/14,
Final Report" (MICS5). Carried out in 2013/14 by the Population Studies and Research Institute (PSRI), University of Nairobi, in collaboration with the Kenya National Bureau of Statistics (KNBS),
as part of the global MICS programme, with technical support from UNICEF.
The Kenya National Bureau of Statistics is a named implementing partner, so
the round counts. Source: no KNBS-hosted copy of the report was found
(knbs.or.ke holds only the county statistical abstracts and fact sheets);
the report is read from UNICEF's MICS copy (mics-surveys-prod S3 bucket, via
its Wayback `id_` capture) - the UNICEF MICS FALLBACK; see
sources/kenya_turkana_mics_2013.yaml. Fieldwork November 2013 - early 2014 -> period 2013,
reference_period "2013/14", survey_type "mics".

COUNTY-ONLY ROUND: the survey covers Turkana County only, so every row's
`geography` is "Turkana County" (the "total" rows are county totals, not
national figures); survey "Kenya (Turkana) MICS 2013".

Read with the shared MICS reader (mics_report); pages are normalised first
(_pages). MICS5 prints the Total row first.

Topic notes: "Full" vaccination in CH.2 is, per its footnote, BCG, Polio3,
DPT3, HepB3, Hib3 and Measles (MCV1) -> fully_vaccinated_basic. Any ORS =
CH.7 "Any ORS"; zinc = "Any zinc".

NOT IN THIS ROUND: neonatal mortality and anthropometry (no CM or
nutritional-status tables in this county report); demand satisfied by
MODERN methods (RH.6: any method only); ANC 8+ (not tabulated); low birth
weight (NU.1 prints an ADJUSTED estimate for all last live births); anaemia,
HIV prevalence, maternal mortality, health insurance (not measured).
"""
from __future__ import annotations

import re

from . import mics_report as mr
from .mics_report import Col, TableSpec, to_frame

SURVEY = "Kenya (Turkana) MICS 2013"
REFERENCE_PERIOD = "2013/14"
PERIOD = "2013"
GEOGRAPHY = "Turkana County"

HEADINGS = {
    "mother's age at birth": "mother_age",
    "birth order": "birth_order",
    "sex of newborn": "sex",
    "sex of child": "sex",
    "number of antenatal care visits": "anc_visits",
    "previous birth interval": "birth_interval",
    "sub-county": "sub_county",
    "sub county": "sub_county",
}
WRAPPED: set = set()

_W2 = "Women age 15-49 with a live birth in the last 2 years"
_F = dict(sex="female", age_group="15-49")
_MARRIED = "Currently married women age 15-49"
_DIA = "Children under age 5 with diarrhoea in the last 2 weeks"
_ARI = "Children under age 5 with symptoms of ARI in the last 2 weeks"
_NET = "Children under age 5 who stayed in the household the night before the survey"
_C12 = "Children age 12-23 months"

SPECS = [
    # 0-5m: exclusive, predominant, N | 12-15m: bf, N | 20-23m: bf, N
    TableSpec("NU.4", "Breastfeeding", 7, [Col(0, "exclusive_breastfeeding", 2)],
              population="Living children age 0-5 months", age_group="0-5 months"),
    # BCG, Polio0-3, DPT1-3, HepB0-3, Hib1-3, Measles (MCV1), Full [a], None, card seen, N
    TableSpec("CH.2", "Vaccinations by background characteristics", 20,
              [Col(7, "vaccination_dtp3", 19), Col(15, "vaccination_mcv1", 19),
               Col(16, "fully_vaccinated_basic", 19)], population=_C12, age_group="12-23 months"),
    # ORS packet, pre-packaged, any ORS | 5 homemade fluids, ORS or RHF | zinc tablet, syrup,
    # any zinc | ORS and zinc | N
    TableSpec("CH.7", "Oral rehydration solutions, recommended homemade fluids, and zinc", 14,
              [Col(2, "diarrhoea_ors", 13), Col(11, "diarrhoea_zinc", 13), Col(12, "diarrhoea_ors_zinc", 13)],
              population=_DIA, age_group="0-59 months"),
    # Public, Private, CHW, Other, A health facility or provider, No advice, % antibiotics, N
    TableSpec("CH.10", "Care-seeking for and antibiotic treatment of symptoms of acute respiratory "
              "infection (ARI)", 8,
              [Col(4, "ari_care_sought", 7)], population=_ARI, age_group="0-59 months"),
    # % with any net, ITN, LLIN | 1 net per 2 persons: any, ITN, LLIN | IRS, ITN and/or IRS,
    # ITN per 2 and/or IRS, N households
    TableSpec("CH.14", "Household availability of insecticide treated nets and protection by a vector "
              "control method", 10,
              [Col(1, "itn_household_ownership", 9)], population="Households"),
    # % spent last night, N | any net, ITN, LLIN, ITN or IRS, N | in hh with ITN: ITN, N
    TableSpec("CH.18", "Children sleeping under mosquito nets", 9,
              [Col(3, "itn_use_children", 6)], population=_NET, age_group="0-59 months"),
    # Not using, 14 methods, Any modern, Any traditional, Any, N
    TableSpec("RH.5", "Use of contraception", 19,
              [Col(17, "contraceptive_prevalence_any", 18),
               Col(15, "contraceptive_prevalence_modern", 18)], population=_MARRIED, **_F),
    # Doctor, Nurse/midwife, Clinical officer, TBA, CHW, Other, No ANC, Total, % skilled, N
    TableSpec("RH.7", "Antenatal care coverage", 9,
              [Col(7, "anc_skilled_provider", 8)], population=_W2, **_F),
    # No ANC, 1, 2, 3, 4+, Missing, Total | timing x7; N women, median, N with ANC
    TableSpec("RH.8", "Number of antenatal care visits and timing of first visit", 17,
              [Col(4, "anc_4plus_visits", 14)], population=_W2, **_F),
    # 8 attendant columns, Total, % skilled, C-section (before, after, total), N
    TableSpec("RH.10", "Assistance during delivery and caesarean section", 14,
              [Col(9, "skilled_birth_attendance", 13)], population=_W2, **_F),
    # Public, Private, Home, Other, Missing, Total, % health facility, N
    TableSpec("RH.11", "Place of delivery", 8,
              [Col(6, "facility_delivery", 7)], population=_W2, **_F),
    # Check in facility/home, PNC: same day, 1, 2, 3-6 days, after 1 week, none, Total,
    # % PNC check (2 days), N
    TableSpec("RH.13", "Post-natal health checks for newborns", 10,
              [Col(8, "postnatal_check_newborn_2days", 9)],
              population="Last live births in the last 2 years"),
    # same, with a Missing column before Total
    TableSpec("RH.14", "Post-natal health checks for mothers", 11,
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


_pages_plain = _pages
_RUNNING_HEADER = re.compile(r"^Turkana County MICS 2013/14$")


def _pages(path: str) -> list[list[str]]:
    """As _pages_plain, plus: a table continued on the next page WITHOUT its
    title (only the running header "Turkana County MICS 2013/14" above the
    rows) gets the reader's untitled-continuation line "Table <id>
    (cont'd)" - only when the last table title on the previous page is one of SPECS
    and the new page starts with a known group heading."""
    pages = _pages_plain(path)
    ids = {s.table for s in SPECS}
    for k in range(1, len(pages)):
        titles = [re.match(r"^Table (\S+)(?::| \(cont'd\))", l) for l in pages[k - 1]]
        titles = [t for t in titles if t]
        prev = titles[-1] if titles else None      # the last table printed on the previous page
        body = [l for l in pages[k] if l.strip() and not _RUNNING_HEADER.match(l.strip())]
        if (prev and prev.group(1) in ids and body and not body[0].startswith("Table")
                and mr._norm_heading(body[0]) in _HMAP):
            pages[k] = [f"Table {prev.group(1)} (cont'd)"] + pages[k]
    return pages


def parse_county(local_path: str):
    """parse(), with every row's geography set to the county (county-only round)."""
    df = parse(local_path)
    df["geography"] = GEOGRAPHY
    return df


PARSERS = {"kenya_turkana_mics_2013": parse_county}
SOURCE_FILE = ("Kenya", "kenya_turkana_mics_2013_final_report.pdf")
CHECKS = {
    ("exclusive_breastfeeding", "Living children age 0-5 months"): 68.5,
    ("vaccination_dtp3", _C12): 93.5,
    ("vaccination_mcv1", _C12): 92.5,
    ("fully_vaccinated_basic", _C12): 78.8,
    ("diarrhoea_ors", _DIA): 52.4,
    ("diarrhoea_zinc", _DIA): 50.2,
    ("diarrhoea_ors_zinc", _DIA): 27.3,
    ("ari_care_sought", _ARI): 77.8,
    ("itn_household_ownership", "Households"): 36.6,
    ("itn_use_children", _NET): 24.7,
    ("contraceptive_prevalence_any", _MARRIED): 14.1,
    ("contraceptive_prevalence_modern", _MARRIED): 13.3,
    ("anc_skilled_provider", _W2): 93.6,
    ("anc_4plus_visits", _W2): 44.0,
    ("skilled_birth_attendance", _W2): 35.1,
    ("facility_delivery", _W2): 34.8,
    ("postnatal_check_newborn_2days", "Last live births in the last 2 years"): 37.1,
    ("postnatal_check_mother_2days", _W2): 37.1,
}
