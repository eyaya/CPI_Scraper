"""Sierra Leone MICS 2017 final report (Stats SL) -> tidy health rows.

Official name: "Sierra Leone Multiple Indicator Cluster Survey 2017, Survey
Findings Report" (MICS6). Carried out by Statistics Sierra Leone (Stats SL)
with technical support from UNICEF, as part of the Global MICS Programme;
funded by the Government of Sierra Leone, UNICEF, UNFPA, WHO, WFP and the EU.
Source: Stats SL's own file (statistics.sl/images/StatisticsSL/Documents/
Publications/2017/sierra_leone_mics6_2017_report.pdf, via its Wayback `id_`
capture; see sources/sierra_leone_mics_2017.yaml). Fieldwork May - August
2017 -> period 2017, reference_period "2017", survey_type "mics".

Geography: the 4 regions printed under "Region" (East, North, South, West;
the pre-2017 provinces) -> breakdown `region`; the 14 districts -> breakdown
`district`, as in the Sierra Leone DHS modules.

Read with the shared MICS reader (mics_report), after a light page
normalisation in this module (_pages: "(*)" cells read as "*"; row labels
wrapped downwards or upwards rejoined by the case of the continuation line).
Column positions were read off each printed header and checked against the
Total row.

Denominators: this round tabulates maternal and newborn care for women with
a live birth in the last FIVE years (last birth), not two; the populations
say so. "Full" vaccination (TC.1.2) is MICS TC.11 as per the Sierra Leone
schedule (BCG, Polio3, DPT3, HepB3, Hib3, MCV1; DPT/HepB/Hib are one
pentavalent dose) -> fully_vaccinated_basic. TC.1.2 prints only card
availability for children 24-35 months (no coverage). Low birth weight is
the crude share of weighed last births recorded below 2,500 g (TM.7.1).
CS.2 and CS.3 print the same national 5-year neonatal rate; it is kept once
(CS.2).

NOT IN THIS ROUND: anaemia, HIV prevalence and maternal mortality (no
biomarker, HIV-testing or sisterhood module); fully_vaccinated_national (no
24-35-month coverage).
"""
from __future__ import annotations

import re

from .mics_report import Col, TableSpec, parse_table, read_mics_pages, to_frame

SURVEY = "Sierra Leone MICS 2017"
REFERENCE_PERIOD = "2017"
PERIOD = "2017"
SURVEY_TYPE = "mics"
LANG, SPREADS, SPLIT = "en", False, None

HEADINGS = {
    "health insurance": "health_insurance",
    "mother's health insurance": "health_insurance",
    "district": "district",
    "sex of newborn": "sex",
    "number of antenatal care visits": "anc_visits",
    "school attendance": "school_attendance",
}
CAPS_HEADINGS: dict = {}
MISSING_HEADINGS: dict = {}
WRAPPED: set = set()
END_PATTERNS = [r"^\d{1,3}$"]   # the page number printed below a table

_W5 = "Women age 15-49 with a live birth in the last 5 years"
_NB5 = "Last live births in the last 5 years"
_LBW = "Last live births in the last 5 years with a reported birth weight"
_F = dict(sex="female", age_group="15-49")
_MARRIED = "Currently married women age 15-49"
_U5 = "Children under age 5"
_MORT = "Births in the 5-year period preceding the survey"
_DIA = "Children under age 5 with diarrhoea in the last 2 weeks"
_ARI = "Children under age 5 with symptoms of ARI in the last 2 weeks"
_NET = "Children under age 5 who stayed in the household the night before the survey"

SPECS = [
    # No method, F.ster, M.ster, IUD, Inj, Impl, Pill, M.condom, F.condom, Diaphragm/foam/jelly,
    # Periodic abst., Withdrawal, Other, Missing, Any modern, Any traditional, Any method, N
    TableSpec("TM.3.1", "Use of contraception (currently married/in union)", 18,
              [Col(16, "contraceptive_prevalence_any", 17),
               Col(14, "contraceptive_prevalence_modern", 17)],
              population=_MARRIED, **_F),
    # Unmet (spacing, limiting, total), Met (spacing, limiting, total), Demand (spacing,
    # limiting, total), currently using (any, modern), N women, % demand satisfied (any,
    # modern), N with need
    TableSpec("TM.3.3", "Need for contraception (currently married/in union)", 15,
              [Col(13, "fp_demand_satisfied_modern", 14)],
              population=_MARRIED, **_F),
    # Doctor, Nurse/midwife, MCH Aide, TBA, CHW, Other, No ANC, Total, % skilled, N women
    TableSpec("TM.4.1", "Antenatal care coverage", 10,
              [Col(8, "anc_skilled_provider", 9)], population=_W5, **_F),
    # Visits: None, 1-3, 4+, 8+, DK/missing; months at first: No ANC, <4, 4-5, 6-7, 8+,
    # DK/missing, Total; N women, median months, N with ANC
    TableSpec("TM.4.2", "Number of antenatal care visits", 15,
              [Col(2, "anc_4plus_visits", 12), Col(3, "anc_8plus_visits", 12)],
              population=_W5, **_F),
    # Public, Private, Home, Other, Total, % in health facility, N women
    TableSpec("TM.6.1", "Place of delivery", 7,
              [Col(5, "facility_delivery", 6)], population=_W5, **_F),
    # Doctor, Nurse/midwife, MCH Aide, TBA, CHW, No attendant, Total, % skilled,
    # C-section (before onset, after onset, total), N women
    TableSpec("TM.6.2", "Assistance during delivery", 12,
              [Col(7, "skilled_birth_attendance", 11)], population=_W5, **_F),
    # Weighed: card, recall, total, N | below 2,500 g: card, recall, total, N with weight
    TableSpec("TM.7.1", "Infants weighed at birth", 8,
              [Col(6, "low_birth_weight", 7)], population=_LBW),
    # Check in facility/home, PNC visit: same day, 1 day, 2 days, 3-6 days, after 1st week,
    # no PNC, missing/DK, Total, % post-natal health check, N last live births
    TableSpec("TM.8.2", "Post-natal health checks for newborns", 11,
              [Col(9, "postnatal_check_newborn_2days", 10)], population=_NB5),
    TableSpec("TM.8.7", "Post-natal health checks for mothers", 11,
              [Col(9, "postnatal_check_mother_2days", 10)], population=_W5, **_F),
    # NN, PNN, IMR, CMR, U5MR (five-year period)
    TableSpec("CS.2", "Early childhood mortality rates by socioeconomic", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")], population=_MORT),
    TableSpec("CS.3", "Early childhood mortality rates by demographic", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")], population=_MORT),
    # 12-23m: BCG, Polio at birth, OPV1-3, Penta 1-3, PCV 1-3, Rota 1-2, Measles (MCV1),
    # Yellow fever, Full [A], None, cards, cards seen, N | 24-35m: cards, cards seen, N
    TableSpec("TC.1.2", "Vaccinations by background characteristics", 23,
              [Col(7, "vaccination_dtp3", 19), Col(13, "vaccination_mcv1", 19),
               Col(15, "fully_vaccinated_basic", 19)],
              population="Children age 12-23 months", age_group="12-23 months"),
    # ORS: fluid from packet, pre-packaged fluid, any ORS | RHF, ORS or RHF, zinc,
    # ORS and zinc, N with diarrhoea
    TableSpec("TC.3.3", "Oral rehydration solutions", 8,
              [Col(2, "diarrhoea_ors", 7), Col(5, "diarrhoea_zinc", 7), Col(6, "diarrhoea_ors_zinc", 7)],
              population=_DIA, age_group="0-59 months"),
    # Sought from: Public, Private, CHW, Other, A health facility or provider, No advice;
    # % given antibiotics, N with ARI | antibiotic source: Public, Private, CHW, Other,
    # A health facility or provider, N given antibiotics
    TableSpec("TC.5.1", "Care-seeking for and antibiotic treatment", 14,
              [Col(4, "ari_care_sought", 7)], population=_ARI, age_group="0-59 months"),
    # % any net, % ITN, avg any, avg ITN, % net per 2 persons any, ITN, N households
    TableSpec("TC.6.1", "Household possession of mosquito nets", 7,
              [Col(1, "itn_household_ownership", 6)], population="Households"),
    # % spent last night in hh, N children | % any net, % ITN, % ITN or IRS, N | in hh with
    # ITN: % ITN, N
    TableSpec("TC.6.7", "Use of mosquito nets by children", 8,
              [Col(3, "itn_use_children", 5)], population=_NET, age_group="0-59 months"),
    # 0-5m: % exclusive, % predominant, N | 12-15m: % bf, N | 20-23m: % bf, N
    TableSpec("TC.7.3", "Breastfeeding status", 7,
              [Col(0, "exclusive_breastfeeding", 2)],
              population="Living children age 0-5 months", age_group="0-5 months"),
    # WAZ: <-2, <-3, mean, N | HAZ: <-2, <-3, mean, N | WHZ: <-2, <-3, >+2, >+3, mean, N
    TableSpec("TC.8.1", "Nutritional status of children", 14,
              [Col(0, "underweight", 3), Col(4, "stunting", 7), Col(8, "wasting", 13),
               Col(10, "overweight", 13)],
              population=_U5, age_group="0-59 months"),
    # % any health insurance, N | among insured: community-based, employer, social security,
    # private commercial, other, N insured
    TableSpec("EQ.2.1W", "Health insurance coverage (women)", 8,
              [Col(0, "health_insurance_coverage", 1)], population="Women age 15-49", **_F),
    TableSpec("EQ.2.1M", "Health insurance coverage (men)", 8,
              [Col(0, "health_insurance_coverage", 1)], population="Men age 15-49",
              sex="male", age_group="15-49"),
    TableSpec("EQ.2.2", "Health insurance coverage (children age 5-17", 8,
              [Col(0, "health_insurance_coverage", 1)], population="Children age 5-17",
              age_group="5-17"),
    TableSpec("EQ.2.3", "Health insurance coverage (children under age 5)", 8,
              [Col(0, "health_insurance_coverage", 1)], population=_U5, age_group="0-59 months"),
]

# Misprinted rows as extracted -> as meant (typography only; no figure is changed).
FIXES = {
    "EQ.2.1M": {
        # the six not-applicable cells of this row are printed as a single "-"
        "Has functional difficulty 0.0 65 -": "Has functional difficulty 0.0 65 na na na na na na",
    },
    "TM.7.1": {
        # Mother's education block: the low-birth-weight half of the rows is printed one row too
        # high (the "Pre-primary or none" row has none; "Primary" shows 2,680 weighed births out
        # of 1,149 births). Which figures belong to which row cannot be told for certain, so the
        # low-birth-weight cells of these four rows are read as not applicable; the
        # weighed-at-birth half is kept.
        "Pre-primary or none 50.0 8.0 71.9 4,617": "Pre-primary or none 50.0 8.0 71.9 4,617 na na na na",
        "Primary 47.6 8.8 75.3 1,149 2.4 0.7 3.1 2,680": "Primary 47.6 8.8 75.3 1,149 na na na na",
        "Junior Secondary 48.9 13.3 77.1 1,360 1.7 1.0 2.7 648": "Junior Secondary 48.9 13.3 77.1 1,360 na na na na",
        "Senior Secondary or Higher 43.7 21.6 81.7 1,255 2.6 1.0 3.6 845":
            "Senior Secondary or Higher 43.7 21.6 81.7 1,255 na na na na",
    },
    "TM.3.3": {
        # the Total row's "Unmet need: Total" cell (26.3) is printed on its own line below the row
        "Total 17.5 8.8 15.3 7.2 22.5 32.8 16.0 48.9 22.5 21.2 10,561 46.1 43.4 5,161":
            "Total 17.5 8.8 26.3 15.3 7.2 22.5 32.8 16.0 48.9 22.5 21.2 10,561 46.1 43.4 5,161",
        "26.3": None,
    },
}


def _post(recs: list[dict]) -> list[dict]:
    # CS.2 and CS.3 both print the same national 5-year rate: keep it once (from CS.2)
    return [r for r in recs if not (r["table_ref"] == "Table CS.3" and r["breakdown"] == "total")]


def _page_hook(lines: list[str]) -> list[str]:
    return lines


# ---------------------------------------------------------------- page normalisation
# Applied to the reader's page lines before the tables are located (the shared
# reader is not changed); see the module docstring for what each step is for.
_CELL = r"(?:\(?-?[\d,]*\.?\d+\)?|\(?\*\)?|na|-)"
_ROW = re.compile(rf"^(?P<label>.*?)\s*(?<![\w-])(?:{_CELL}\s+){{1,}}{_CELL}$")
_CONT = re.compile(r"^((?:Table|Tableau|Tabela|Quadro)\s+[A-Z]{1,3}\.\s?\d+[A-Za-z]?)\s*:.*"
                   r"(?:\(\s*(?:cont|suite|continua)[^)]*\)?|\($)\s*$", re.I)


def _is_frag(s: str) -> bool:
    """A short label-only line (a piece of a wrapped row label)."""
    s = s.strip()
    return (bool(s) and len(s) <= 30 and not _ROW.match(s)
            and not re.match(r"(?:Table|Tableau|Tabela|Quadro|Percent|Number)\b", s))


def _join_wrapped_labels(lines: list[str]) -> list[str]:
    """Rejoin row labels wrapped DOWNWARDS ("Pre-primary or 44.3 ..." /
    "none") or UPWARDS ("Has no" / "functional" / "difficulty 83.0 ..."); the
    shared reader expects labels centred on their numbers. (1) a short
    label-only line starting in lower case directly below a LABELLED row ends
    that row's label (a numbers-only row is a centred label, left to the
    reader); (2) a short label-only line directly above a row whose label
    starts in lower case begins that label (repeated upwards). Group headings
    start with a capital, so they are never absorbed."""
    out = list(lines)
    i = 1
    while i < len(out):                       # (1) downwards
        m = _ROW.match(out[i - 1])
        b = out[i].strip()
        if m and m.group("label") and _is_frag(b) and b[:1].islower():
            lab = m.group("label")
            out[i - 1:i + 1] = [f"{lab} {b} {out[i - 1].strip()[len(lab):].strip()}"]
            continue
        i += 1
    i = len(out) - 1
    while i > 0:                              # (2) upwards
        m = _ROW.match(out[i])
        if m and m.group("label")[:1].islower() and _is_frag(out[i - 1]):
            out[i - 1:i + 1] = [f"{out[i - 1].strip()} {out[i].strip()}"]
        i -= 1
    return out


def _line(l: str) -> str:
    s = l.strip()
    if s in CAPS_HEADINGS:                    # all-capitals heading the engine would take for a section
        return CAPS_HEADINGS[s]
    m = _CONT.match(s)
    if m:                                     # "Table NU.1: ... (cont.)" -> the reader's continuation form
        return f"{m.group(1)} (cont'd)"
    l = re.sub(r"(?<=[\s(])-\.(\d)", r"-0.\g<1>", l)   # "-.5", "(-.6)": a negative mean z-score
    return re.sub(r"(?<!\S)\(\*\)(?=\s|$)", "*", l)     # "(*)": a suppressed cell


def _pages(local_path: str) -> list[list[str]]:
    """Report pages, normalised as described in the module docstring."""
    pages, used = [], []
    for pg in read_mics_pages(local_path, lang=LANG, spreads=SPREADS, split=SPLIT):
        out = []
        for l in pg:
            if l.strip() in MISSING_HEADINGS:
                out.append(MISSING_HEADINGS[l.strip()])
                used.append(l.strip())
            out.append(_line(l))
        pages.append(_join_wrapped_labels(_page_hook(out)))
    if sorted(used) != sorted(MISSING_HEADINGS):
        raise ValueError(f"MISSING_HEADINGS not used exactly once: {used}")
    return pages


def parse(local_path: str):
    pages = _pages(local_path)
    recs = []
    for spec in SPECS:
        recs.extend(parse_table(pages, spec, HEADINGS, WRAPPED, FIXES.get(spec.table), END_PATTERNS))
    return to_frame(_post(recs), SURVEY, PERIOD, REFERENCE_PERIOD, survey_type=SURVEY_TYPE)


PARSERS = {"sierra_leone_mics_2017": parse}
SOURCE_FILE = ("Sierra_Leone", "sierra_leone_mics_2017_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_any", _MARRIED): 22.5,
    ("contraceptive_prevalence_modern", _MARRIED): 21.2,
    ("fp_demand_satisfied_modern", _MARRIED): 43.4,
    ("anc_skilled_provider", _W5): 97.4,
    ("anc_4plus_visits", _W5): 77.5,
    ("anc_8plus_visits", _W5): 25.1,
    ("facility_delivery", _W5): 76.7,
    ("skilled_birth_attendance", _W5): 81.6,
    ("low_birth_weight", _LBW): 3.4,
    ("postnatal_check_newborn_2days", _NB5): 91.9,
    ("postnatal_check_mother_2days", _W5): 90.4,
    ("neonatal_mortality_rate", _MORT): 20.0,
    ("vaccination_dtp3", "Children age 12-23 months"): 84.9,
    ("vaccination_mcv1", "Children age 12-23 months"): 80.7,
    ("fully_vaccinated_basic", "Children age 12-23 months"): 69.4,
    ("diarrhoea_ors", _DIA): 77.7,
    ("diarrhoea_zinc", _DIA): 50.0,
    ("diarrhoea_ors_zinc", _DIA): 42.7,
    ("ari_care_sought", _ARI): 73.8,
    ("itn_household_ownership", "Households"): 70.6,
    ("itn_use_children", _NET): 59.5,
    ("exclusive_breastfeeding", "Living children age 0-5 months"): 52.2,
    ("underweight", _U5): 11.7,
    ("stunting", _U5): 26.4,
    ("wasting", _U5): 5.1,
    ("overweight", _U5): 4.3,
    ("health_insurance_coverage", "Women age 15-49"): 2.4,
    ("health_insurance_coverage", "Men age 15-49"): 2.1,
    ("health_insurance_coverage", "Children age 5-17"): 1.8,
    ("health_insurance_coverage", _U5): 3.9,
}
