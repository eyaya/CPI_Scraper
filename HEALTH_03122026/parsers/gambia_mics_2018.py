"""The Gambia MICS 2018 final report (GBoS) -> tidy health rows.

Official name: "The Gambia Multiple Indicator Cluster Survey 2018, Survey
Findings Report" (MICS6). Carried out by The Gambia Bureau of Statistics
(GBoS) with technical support from UNICEF, as part of the Global MICS
Programme. Source: GBoS's own file (gbosdata.org/downloads-file/
227-the-mics-6-survey-findings-report; see sources/gambia_mics_2018.yaml).
Fieldwork January - April 2018 -> period 2018, reference_period "2018",
survey_type "mics".

Geography: the 8 Local Government Areas (LGA: Banjul, Kanifing, Brikama,
Mansakonko, Kerewan, Kuntaur, Janjanbureh, Basse) -> breakdown `region`, as in
the Gambia DHS modules.

Read with the shared MICS reader (mics_report), after a light page
pre-processing in this module (_pages): row labels wrapped downwards or
upwards (not centred, as the reader expects) are rejoined by the case of the
continuation line; a suppressed cell printed "(*)" is read as "*"; the
all-capitals heading "LGA" is spelt out (the engine would take it for a
section title); the running page footer ends a table. Column positions were read
off each printed header and checked against the Total row (comments give the
header order; indices are 0-based among the numeric columns). TC.1.2 is one
wide table holding both age groups (12-23 months: DTP3 = DTP-HepB-Hib 3,
MCV1 = Measles-Rubella 1, full basic; 24-35 months: basic antigens and all
antigens = national schedule): it is read twice, once per population. CS.2
and CS.3 print the same national 5-year neonatal rate; it is kept once
(CS.2). TC.8.1 prints the "+2 SD" cell of the Male and Female rows on its own
line; FIXES puts it back in its row (no figure changed).

NOT IN THIS ROUND: low birth weight (TM.7.1 prints only the percentage of
infants weighed at birth); anaemia, HIV prevalence and maternal mortality
(no biomarker, HIV-testing or sisterhood module).
"""
from __future__ import annotations

import re

from .mics_report import Col, TableSpec, parse_table, read_mics_pages, to_frame

SURVEY = "Gambia MICS 2018"
REFERENCE_PERIOD = "2018"
PERIOD = "2018"

HEADINGS = {
    "local government area": "region",
    "sex of newborn": "sex",
    "number of antenatal care visits": "anc_visits",
    "school attendance": "school_attendance",
}
# a label wrapped onto the row line whose next word is capitalised ("Other Ethnic" / "Groups 78.0 ...")
WRAPPED = {"other ethnic"}
# running footer of every page: "Thrive – Reproductive and Maternal Health | page 101"
END_PATTERNS = [r".*\|\s*page\s+\d+\s*$"]

_W2 = "Women age 15-49 with a live birth in the last 2 years"
_F = dict(sex="female", age_group="15-49")
_MARRIED = "Currently married women age 15-49"
_U5 = "Children under age 5"
_MORT = "Births in the 5-year period preceding the survey"
_DIA = "Children under age 5 with diarrhoea in the last 2 weeks"
_ARI = "Children under age 5 with symptoms of ARI in the last 2 weeks"
_NET = "Children under age 5 who stayed in the household the night before the survey"

SPECS = [
    # No method, F.ster, M.ster, IUD, Inj, Impl, Pill, M.condom, Diaphragm/foam/jelly,
    # Periodic abst., Withdrawal, Other, Any modern, Any traditional, Any method, N women
    TableSpec("TM.3.1", "Use of contraception (currently married/in union)", 16,
              [Col(14, "contraceptive_prevalence_any", 15),
               Col(12, "contraceptive_prevalence_modern", 15)],
              population=_MARRIED, **_F),
    # Unmet (spacing, limiting, total), Met (x3), Demand (x3), N women, % satisfied any,
    # % satisfied modern, N with need
    TableSpec("TM.3.3", "Need for contraception (currently married/in union)", 13,
              [Col(11, "fp_demand_satisfied_modern", 12)],
              population=_MARRIED, **_F),
    # Doctor, Nurse/midwife, Auxiliary nurse, Community birth companion, CHW, No ANC,
    # Total, % skilled (1+), N women
    TableSpec("TM.4.1", "Antenatal care coverage", 9,
              [Col(7, "anc_skilled_provider", 8)], population=_W2, **_F),
    # Visits: None, 1-3, 4+, 8+, DK/missing; months at first: No ANC, <4, 4-5, 6-7, 8+,
    # DK/missing, Total; N women, median months, N with ANC
    TableSpec("TM.4.2", "Number of antenatal care visits", 15,
              [Col(2, "anc_4plus_visits", 12), Col(3, "anc_8plus_visits", 12)],
              population=_W2, **_F),
    # Public, Private, Other medical, Home, Other, Total, % in health facility, N women
    TableSpec("TM.6.1", "Place of delivery", 8,
              [Col(6, "facility_delivery", 7)], population=_W2, **_F),
    # Doctor, Nurse/midwife, Auxiliary nurse, Community birth companion, CHW, Relative/friend,
    # Other, No attendant, Total, % skilled, C-section (before onset, after onset, total), N
    TableSpec("TM.6.2", "Assistance during delivery", 14,
              [Col(9, "skilled_birth_attendance", 13)], population=_W2, **_F),
    # Check in facility/home, PNC visit: same day, 1 day, 2 days, 3-6 days, after 1st week,
    # no PNC, DK/missing, Total, % post-natal health check, N last live births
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
    # 12-23m: BCG, Polio at birth, OPV1-4, OPV3+IPV, HepB at birth, DTP-HepB-Hib 1-3, PCV1-3,
    # Rota1-3, Measles-Rubella 1, Full (basic antigens), cards, cards seen, N |
    # 24-35m: Measles-Rubella 2, Yellow fever, Full (basic antigens), All antigens (national
    # schedule), cards, cards seen, N  (29 columns)
    TableSpec("TC.1.2", "Vaccinations by background characteristics", 29,
              [Col(10, "vaccination_dtp3", 21), Col(17, "vaccination_mcv1", 21),
               Col(18, "fully_vaccinated_basic", 21)],
              population="Children age 12-23 months", age_group="12-23 months"),
    TableSpec("TC.1.2", "Vaccinations by background characteristics", 29,
              [Col(24, "fully_vaccinated_basic", 28), Col(25, "fully_vaccinated_national", 28)],
              population="Children age 24-35 months", age_group="24-35 months"),
    # ORS: fluid from packet, pre-packaged fluid, any ORS | sugar-salt solution, ORS or
    # homemade fluid, zinc, ORS and zinc, N with diarrhoea
    TableSpec("TC.3.3", "Oral rehydration solutions", 8,
              [Col(2, "diarrhoea_ors", 7), Col(5, "diarrhoea_zinc", 7), Col(6, "diarrhoea_ors_zinc", 7)],
              population=_DIA, age_group="0-59 months"),
    # Sought from: Public, Private, CHW, Other medical, Other, A health facility or provider,
    # No advice; % given antibiotics, N with ARI | antibiotic source: Public, Private, CHW,
    # Other medical, Other, A health facility or provider, N given antibiotics
    TableSpec("TC.5.1", "Care-seeking for and antibiotic treatment", 16,
              [Col(5, "ari_care_sought", 8)], population=_ARI, age_group="0-59 months"),
    # % any net, % ITN, avg any, avg ITN, % net per 2 persons any, ITN, N households
    TableSpec("TC.6.1", "Household possession of mosquito nets", 7,
              [Col(1, "itn_household_ownership", 6)], population="Households"),
    # % spent last night in hh, N children | % any net, % ITN, N | in hh with ITN: % ITN, N
    TableSpec("TC.6.7", "Use of mosquito nets by children", 7,
              [Col(3, "itn_use_children", 4)], population=_NET, age_group="0-59 months"),
    # 0-5m: % exclusive, % predominant, N | 12-15m: % bf, N | 20-23m: % bf, N
    TableSpec("TC.7.3", "Breastfeeding status", 7,
              [Col(0, "exclusive_breastfeeding", 2)],
              population="Living children age 0-5 months", age_group="0-5 months"),
    # WAZ: <-2, <-3, mean, N | HAZ: <-2, <-3, mean, N | WHZ: <-2, <-3, >+2, >+3, mean, N
    TableSpec("TC.8.1", "Nutritional status of children", 14,
              [Col(0, "underweight", 3), Col(4, "stunting", 7), Col(8, "wasting", 13),
               Col(10, "overweight", 13)],
              population=_U5, age_group="0-59 months"),
    # % any health insurance, N | among insured: employer, private commercial, other, N insured
    TableSpec("EQ.2.1W", "Health insurance coverage (women)", 6,
              [Col(0, "health_insurance_coverage", 1)], population="Women age 15-49", **_F),
    TableSpec("EQ.2.1M", "Health insurance coverage (men)", 6,
              [Col(0, "health_insurance_coverage", 1)], population="Men age 15-49",
              sex="male", age_group="15-49"),
    TableSpec("EQ.2.2", "Health insurance coverage (children age 5-17", 6,
              [Col(0, "health_insurance_coverage", 1)], population="Children age 5-17",
              age_group="5-17"),
    TableSpec("EQ.2.3", "Health insurance coverage (children under age 5)", 6,
              [Col(0, "health_insurance_coverage", 1)], population=_U5, age_group="0-59 months"),
]

# Misprinted rows as extracted -> as meant. Only typography is repaired; no figure is changed.
FIXES = {
    "TC.8.1": {
        # the "+2 SD" cell of the Male / Female rows is printed on its own line above the row
        "1.3": None,
        "1.2": None,
        "Male 15.5 3.2 -1.0 4,930 21.6 5.8 -1.2 4,876 6.8 1.3 0.4 -0.5 4,874":
            "Male 15.5 3.2 -1.0 4,930 21.6 5.8 -1.2 4,876 6.8 1.3 1.3 0.4 -0.5 4,874",
        "Female 12.3 2.3 -0.9 4,849 16.3 3.6 -1.0 4,810 5.6 0.8 0.2 -0.4 4,803":
            "Female 12.3 2.3 -0.9 4,849 16.3 3.6 -1.0 4,810 5.6 0.8 1.2 0.2 -0.4 4,803",
    },
}


_CELL = r"(?:\(?-?[\d,]*\.?\d+\)?|\(?\*\)?|na|-)"
_ROW = re.compile(rf"^(?P<label>.*?)\s*(?<![\w-])(?:{_CELL}\s+){{1,}}{_CELL}$")


def _is_frag(s: str) -> bool:
    """A short label-only line (a piece of a wrapped row label)."""
    s = s.strip()
    return bool(s) and len(s) <= 30 and not _ROW.match(s) and not re.match(r"(?:Table|Percent|Number)\b", s)


def _join_wrapped_labels(lines: list[str]) -> list[str]:
    """This report wraps long row labels both ways, table by table: DOWNWARDS
    ("Pre-primary or 44.3 ..." / "none") and UPWARDS ("Has no" / "functional" /
    "difficulty 83.0 ..."). The shared reader expects labels centred on their
    numbers, so both are rejoined here, using the case of the continuation:
    (1) a short label-only line starting in lower case directly below a
    LABELLED row ends that row's label (a numbers-only row is a centred label,
    left to the reader); (2) a short label-only line directly above a row
    whose label starts in lower case begins that label (repeated upwards).
    Group headings start with a capital, so they are never absorbed."""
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


def _pages(local_path: str) -> list[list[str]]:
    """Report pages, upward-wrapped row labels rejoined, a suppressed cell
    printed "(*)" read as "*" (as the engine reads it), and the all-capitals
    group heading "LGA" (which the DHS engine would take for a SECTION title)
    spelt out."""
    return [_join_wrapped_labels(["Local Government Area" if l.strip() == "LGA"
                               else re.sub(r"(?<=\s)\(\*\)(?=\s|$)", "*", l) for l in pg])
            for pg in read_mics_pages(local_path)]


def parse(local_path: str):
    pages = _pages(local_path)
    recs = []
    for spec in SPECS:
        recs.extend(parse_table(pages, spec, HEADINGS, WRAPPED, FIXES.get(spec.table), END_PATTERNS))
    # CS.2 and CS.3 both print the same national 5-year rate: keep it once (from CS.2)
    recs = [r for r in recs if not (r["table_ref"] == "Table CS.3" and r["breakdown"] == "total")]
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD, survey_type="mics")


PARSERS = {"gambia_mics_2018": parse}
SOURCE_FILE = ("Gambia", "gambia_mics_2018_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_any", _MARRIED): 16.8,
    ("contraceptive_prevalence_modern", _MARRIED): 16.3,
    ("fp_demand_satisfied_modern", _MARRIED): 37.6,
    ("anc_skilled_provider", _W2): 99.0,
    ("anc_4plus_visits", _W2): 75.6,
    ("anc_8plus_visits", _W2): 4.5,
    ("facility_delivery", _W2): 81.5,
    ("skilled_birth_attendance", _W2): 82.7,
    ("postnatal_check_newborn_2days", "Last live births in the last 2 years"): 87.6,
    ("postnatal_check_mother_2days", _W2): 86.7,
    ("neonatal_mortality_rate", _MORT): 31.0,
    ("vaccination_dtp3", "Children age 12-23 months"): 94.1,
    ("vaccination_mcv1", "Children age 12-23 months"): 86.8,
    ("fully_vaccinated_basic", "Children age 12-23 months"): 83.2,
    ("fully_vaccinated_basic", "Children age 24-35 months"): 81.5,
    ("fully_vaccinated_national", "Children age 24-35 months"): 46.2,
    ("diarrhoea_ors", _DIA): 43.9,
    ("diarrhoea_zinc", _DIA): 23.1,
    ("diarrhoea_ors_zinc", _DIA): 14.3,
    ("ari_care_sought", _ARI): 53.2,
    ("itn_household_ownership", "Households"): 81.8,
    ("itn_use_children", _NET): 56.0,
    ("exclusive_breastfeeding", "Living children age 0-5 months"): 55.2,
    ("stunting", _U5): 19.0,
    ("wasting", _U5): 6.2,
    ("overweight", _U5): 1.2,
    ("underweight", _U5): 13.9,
    ("health_insurance_coverage", "Women age 15-49"): 2.4,
    ("health_insurance_coverage", "Men age 15-49"): 3.9,
    ("health_insurance_coverage", "Children age 5-17"): 1.7,
    ("health_insurance_coverage", _U5): 1.6,
}
