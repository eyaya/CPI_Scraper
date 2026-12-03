"""South Sudan Household Health Survey 2010 final report (NBS / MoH) -> tidy health rows.

Official name: "South Sudan Household Health Survey 2010, Final Report"
(SHHS 2, published August 2013; "Monitoring the situation of children and
women in South Sudan"). Carried out in 2010 by the National Bureau of
Statistics (NBS) and the Ministry of Health, with financial and technical
support from UNICEF and partners; "largely based on the methodology of the
UNICEF supported Multiple Indicator Cluster Survey (MICS)" (UNICEF lists it
as South Sudan MICS4 2010) -> survey_type "mics", labelled by its own
acronym. Source: NBS's own file (nbs.gov.ss/wp-content/uploads/2024/07/
South-Sudan-2010-MICS_English.pdf, via its Wayback `id_` capture; see
sources/south_sudan_shhs_2010.yaml). Fieldwork late March - end of June
2010 -> period 2010, reference_period "2010".

Geography: the 10 states -> breakdown `region`.

Read with the shared MICS reader (mics_report); MICS4 prints the Total row
LAST. Pages are normalised first (_pages); NU.1 prints negative mean
z-scores with a space after the minus sign ("- 0.9"), joined here.

Topic notes: "All" vaccinations (CH.2) is the MICS4 full-immunisation
measure (BCG, Polio 3, DPT 3, measles) -> fully_vaccinated_basic. Any ORS =
"ORS (fluid from ORS packet, ORADEX)" (CH.4); zinc = "Pill or syrup: Zinc"
(CH.6). Mortality rates are for the five-year period (CM.2 / CM.3; national
kept once).

NOT IN THIS ROUND: ARI care-seeking (CH.7 has no extractable table text),
ITN ownership (CH.10 prints long-lasting nets only, not all ITNs) and use;
ORS+zinc, demand satisfied by modern methods, ANC 8+, PNC checks (not
tabulated); low birth weight (no weighed-births table); anaemia, HIV
prevalence, maternal mortality, health insurance (not measured).
"""
from __future__ import annotations

import re

from . import mics_report as mr
from .mics_report import Col, TableSpec, to_frame

SURVEY = "South Sudan SHHS 2010"
REFERENCE_PERIOD = "2010"
PERIOD = "2010"

HEADINGS = {
    "state": "region",
    "age-group": "age",
    "age group": "age",
    "mother's age at birth": "mother_age",
    "sex of child": "sex",
    "wealth index quintiles": "wealth_quintile",
    "residence": "residence",
    "mothers age at birth": "mother_age",
    "percent of women who had:": "anc_visits",
}
WRAPPED = {"adult"}

_W2 = "Women age 15-49 with a live birth in the last 2 years"
_F = dict(sex="female", age_group="15-49")
_MARRIED = "Currently married women age 15-49"
_U5 = "Children under age 5"
_MORT = "Births in the 5-year period preceding the survey"
_DIA = "Children under age 5 with diarrhoea in the last 2 weeks"
_C12 = "Children age 12-23 months"

SPECS = [
    # NMR, PNMR, IMR, CMR, U5MR (five-year period)
    TableSpec("CM.2", "Early childhood mortality rates by background", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")], population=_MORT),
    TableSpec("CM.3", "Early childhood mortality rates by demographic", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")], population=_MORT),
    # WAZ <-2, <-3, mean, N | HAZ <-2, <-3, mean, N | WHZ <-2, <-3, >+2, mean, N
    TableSpec("NU.1", "Nutritional status of children", 13,
              [Col(0, "underweight", 3), Col(4, "stunting", 7), Col(8, "wasting", 12),
               Col(10, "overweight", 12)], population=_U5, age_group="0-59 months"),
    # 0-5m: exclusive, predominant, N | 12-15m: bf, N | 20-23m: bf, N
    TableSpec("NU.3", "Breastfeeding", 7, [Col(0, "exclusive_breastfeeding", 2)],
              population="Living children age 0-5 months", age_group="0-5 months"),
    # BCG, Polio at birth, Polio1-3, DPT1-3, Measles, None, All, card seen, N
    TableSpec("CH.2", "Vaccinations by background characteristics", 13,
              [Col(7, "vaccination_dtp3", 12), Col(8, "vaccination_mcv1", 12),
               Col(10, "fully_vaccinated_basic", 12)], population=_C12, age_group="12-23 months"),
    # % had diarrhoea, N children | ORS, RHF, ORS or RHF, N with diarrhoea
    TableSpec("CH.4", "Oral rehydration solutions and recommended homemade fluids", 6,
              [Col(2, "diarrhoea_ors", 5)], population=_DIA, age_group="0-59 months"),
    # ORS or increased fluids, ORT + continued feeding | pill/syrup: antibiotic, antimalarial,
    # zinc, other, unknown | injection x3, IV, home remedy, other, none, N
    TableSpec("CH.6", "Oral rehydration therapy with continued feeding and other treatments", 16,
              [Col(4, "diarrhoea_zinc", 15)], population=_DIA, age_group="0-59 months"),
    # Not using, 13 methods, Any modern, Any traditional, Any, N
    TableSpec("RH.4", "Use of contraception", 18,
              [Col(16, "contraceptive_prevalence_any", 17),
               Col(14, "contraceptive_prevalence_modern", 17)], population=_MARRIED, **_F),
    # Doctor, Nurse/midwife, Health visitor, Midwife, Other/missing, No ANC, Total, % skilled, N
    TableSpec("RH.6", "Antenatal care provider", 9,
              [Col(7, "anc_skilled_provider", 8)], population=_W2, **_F),
    # None, 1, 2, 3, 4+, Missing, Total, N
    TableSpec("RH.7", "Number of antenatal care visits", 8,
              [Col(4, "anc_4plus_visits", 7)], population=_W2, **_F),
    # 9 attendant columns, Total, % skilled, % C-section, N
    TableSpec("RH.9", "Assistance during delivery", 13,
              [Col(10, "skilled_birth_attendance", 12)], population=_W2, **_F),
    # Public, Private, Home, Other, Missing, Total, % health facility, N
    TableSpec("RH.10", "Place of delivery", 8,
              [Col(6, "facility_delivery", 7)], population=_W2, **_F),
]

FIXES: dict = {}

# "(continued)" / "cont…" after a continuation page's title
_CONT = re.compile(r"^(Table\s+[A-Z]{2}\.[\dA-Z.]+:.*?)\s*(?:\((?:continued|cont[’'.]?d)\)|cont(?:…|\.\.\.))\s*$", re.I)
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
            l = re.sub(r"(?<=\s)- (?=\d\.\d)", "-", l)    # NU.1 mean z-scores "- 0.9"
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
    return _untitled_continuations(out)


def _untitled_continuations(pages: list[list[str]]) -> list[list[str]]:
    """A continuation page printed WITHOUT a title (RH.4 and RH.9 continue on
    the next page with only their rows and the Total) is given the reader's
    untitled-continuation line "Table <id> (cont'd)"."""
    ids = {s.table for s in SPECS}
    for k in range(1, len(pages)):
        prev = next((re.match(r"^Table (\S+): ", l) for l in pages[k - 1][:8]
                     if re.match(r"^Table (\S+): ", l)), None)
        if (prev and prev.group(1) in ids and not any(l.startswith("Table") for l in pages[k][:8])
                and any(re.match(r"^Total [\d(.]", l) for l in pages[k])
                and not any(re.match(r"^Total [\d(.]", l) for l in pages[k - 1])):
            pages[k] = [f"Table {prev.group(1)} (cont'd)"] + pages[k]
    return pages


def parse(local_path: str):
    pages = _pages(local_path)
    recs = []
    for spec in SPECS:
        recs.extend(mr.parse_table(pages, spec, HEADINGS, WRAPPED, FIXES.get(spec.table), END_PATTERNS))
    # CM.2 and CM.3 both print the same national rate: keep it once (from CM.2)
    recs = [r for r in recs if not (r["table_ref"] == "Table CM.3" and r["breakdown"] == "total")]
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD, survey_type="mics")


PARSERS = {"south_sudan_shhs_2010": parse}
SOURCE_FILE = ("South_Sudan", "south_sudan_shhs_2010_final_report.pdf")
CHECKS = {
    ("neonatal_mortality_rate", _MORT): 43.0,
    ("underweight", _U5): 27.6,
    ("stunting", _U5): 31.1,
    ("wasting", _U5): 22.7,
    ("overweight", _U5): 6.0,
    ("exclusive_breastfeeding", "Living children age 0-5 months"): 45.1,
    ("vaccination_dtp3", _C12): 15.1,
    ("vaccination_mcv1", _C12): 26.3,
    ("fully_vaccinated_basic", _C12): 6.3,
    ("diarrhoea_ors", _DIA): 38.6,
    ("diarrhoea_zinc", _DIA): 2.3,
    ("contraceptive_prevalence_any", _MARRIED): 4.0,
    ("contraceptive_prevalence_modern", _MARRIED): 1.2,
    ("anc_skilled_provider", _W2): 40.3,
    ("anc_4plus_visits", _W2): 17.3,
    ("skilled_birth_attendance", _W2): 19.4,
    ("facility_delivery", _W2): 11.5,
}
