"""Nigeria MICS 2021 final report (NBS) -> tidy health rows.

Official name: "Multiple Indicator Cluster Survey 2021, Survey Findings
Report" (MICS6; run together with the National Immunization Coverage Survey,
MICS/NICS). Carried out by the National Bureau of Statistics (NBS) - Survey
Management Team led by NBS's Demography and Household Statistics Department -
with the National Primary Health Care Development Agency (NPHCDA), as part of
the Global MICS Programme; technical support from UNICEF; funded by the
Government, UNICEF, Gavi and the Bill & Melinda Gates Foundation.

Source: the UNICEF MICS copy (FALLBACK). NBS serves the report itself
(nigerianstat.gov.ng/download/1241209, "2021 Nigeria Multiple Indicator
Cluster Survey.pdf", 391 MB), but that file is a scan of the printed book
with an ABBYY FineReader OCR text layer: rows are missing from its text
(e.g. the Urban/Rural rows of TM.3.1) and cells are misread ("n" for "na",
"b_", "condor"). Reading it would mean relying on OCR, which the project
rules out, so the born-digital UNICEF copy of the same report is read (see
sources/nigeria_mics_2021.yaml). Fieldwork September - December 2021 ->
period 2021, reference_period "2021", survey_type "mics".

Geography: the 6 geopolitical zones ("Geopolitical zone") -> breakdown
`zone`; the 36 states + FCT ("State", alphabetical; Borno covers 7 LGAs) ->
breakdown `region`, as in the Nigeria DHS modules.

Read with the shared MICS reader (mics_report) after a light page
normalisation in this module (_pages): "(Continued)" titles rewritten to the
reader's continuation form; "(*)" cells read as "*"; wrapped row labels
rejoined; the running footer "P a g e | n" ends a table. TC.1.2 prints three
parts under the same title (12-23 months coverage; 12-23 months records and
N; 24-35 months): _page_hook gives the second and third parts their own ids
(TC.1.2b, TC.1.2c) so that each is read with its own spec. The 12-23-month
coverage part has no N column (no base_n).

Topic notes: "Basic antigens" (BCG, OPV3, DTP3, Measles 1) ->
fully_vaccinated_basic; "All 1YL antigens" (12-23 months: BCG, OPV3, IPV,
DTP3, HepB3, Hib3, PCV3, YF, MenA, Measles 1, per the national schedule) and
"All antigens" (24-35 months) -> fully_vaccinated_national. CS.2 and CS.3
print the same national 5-year neonatal rate; it is kept once (CS.2).

NOT IN THIS ROUND: stunting / wasting / overweight / underweight (the
anthropometry module was dropped from MICS 2021); ITN ownership and use (no
mosquito-net tables); low birth weight (TM.7.1 prints only infants weighed);
anaemia, HIV prevalence and maternal mortality (not measured).
"""
from __future__ import annotations

import re

from .mics_report import Col, TableSpec, parse_table, read_mics_pages, to_frame

SURVEY = "Nigeria MICS 2021"
REFERENCE_PERIOD = "2021"
PERIOD = "2021"
SURVEY_TYPE = "mics"
LANG, SPREADS, SPLIT = "en", False, None

HEADINGS = {
    "states": "region",
    "geopolitical zone": "zone",
    "state": "region",
    "sex of newborn": "sex",
    "number of antenatal care visits": "anc_visits",
    "school attendance": "school_attendance",
    "age at most recent live birth": "mother_age",
}
CAPS_HEADINGS: dict = {}
MISSING_HEADINGS: dict = {}
WRAPPED: set = set()
END_PATTERNS = [r"^P a g e\s*\|",     # running page footer "P a g e | 108"
                r"^\(\s?\*?\s?\)\s?:"]  # footnote "( ): Figures are based on ..."

_W2 = "Women age 15-49 with a live birth in the last 2 years"
_F = dict(sex="female", age_group="15-49")
_MARRIED = "Currently married women age 15-49"
_U5 = "Children under age 5"
_MORT = "Births in the 5-year period preceding the survey"
_DIA = "Children under age 5 with diarrhoea in the last 2 weeks"
_ARI = "Children under age 5 with symptoms of ARI in the last 2 weeks"

SPECS = [
    # No method, F.ster, M.ster, IUD, Inj, Impl, Pill, M.condom, F.condom, Diaphragm/foam/jelly,
    # LAM, Periodic abst., Withdrawal, Other, Missing, Any modern, Any traditional, Any, N
    TableSpec("TM.3.1", "Use of contraception (currently married/in union)", 19,
              [Col(17, "contraceptive_prevalence_any", 18),
               Col(15, "contraceptive_prevalence_modern", 18)],
              population=_MARRIED, **_F),
    # Unmet (spacing, limiting, total), Met (x3), Demand (x3), N women, % satisfied any,
    # % satisfied modern, N with need
    TableSpec("TM.3.3", "Need and demand for family planning (currently married/in union)", 13,
              [Col(11, "fp_demand_satisfied_modern", 12)],
              population=_MARRIED, **_F),
    # Doctor, Nurse/midwife, Other qualified, TBA, CHW, Other, No ANC, Total, % skilled, N
    TableSpec("TM.4.1", "Antenatal care coverage", 10,
              [Col(8, "anc_skilled_provider", 9)], population=_W2, **_F),
    # Visits: None, 1-3, 4+, 8+, DK/missing; months at first: No ANC, <4, 4-5, 6-7, 8+,
    # DK/missing, Total; N women, median months, N with ANC
    TableSpec("TM.4.2", "Number of antenatal care visits", 15,
              [Col(2, "anc_4plus_visits", 12), Col(3, "anc_8plus_visits", 12)],
              population=_W2, **_F),
    # Public, Private, Home, Other, Missing, Total, % in health facility, N women
    TableSpec("TM.6.1", "Place of delivery", 8,
              [Col(6, "facility_delivery", 7)], population=_W2, **_F),
    # Doctor, Nurse/midwife, Other qualified, TBA, CHW, Relative/friend, Other, No attendant,
    # Total, % skilled, C-section (before onset, after onset, total), N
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
    # 12-23m: BCG, Polio at birth, OPV1-3, IPV, OPV3 & IPV2, HepB at birth, DTP-HepB-Hib 1-3,
    # PCV 1-3, Measles 1, Yellow fever, MenA, Basic antigens, All 1YL antigens, None (no N)
    TableSpec("TC.1.2", "Vaccinations by background characteristics", 20,
              [Col(10, "vaccination_dtp3"), Col(14, "vaccination_mcv1"),
               Col(17, "fully_vaccinated_basic"), Col(18, "fully_vaccinated_national")],
              population="Children age 12-23 months", age_group="12-23 months"),
    # 24-35m: Measles 2, Basic antigens, All antigens, None, records, records seen, N
    TableSpec("TC.1.2c", "Vaccinations by background characteristics, 24-35 months", 7,
              [Col(1, "fully_vaccinated_basic", 6), Col(2, "fully_vaccinated_national", 6)],
              population="Children age 24-35 months", age_group="24-35 months"),
    # ORS: fluid from packet, pre-packaged fluid, any ORS | zinc, ORS and zinc, N
    TableSpec("TC.3.3", "Oral rehydration solutions", 6,
              [Col(2, "diarrhoea_ors", 5), Col(3, "diarrhoea_zinc", 5), Col(4, "diarrhoea_ors_zinc", 5)],
              population=_DIA, age_group="0-59 months"),
    # Sought from: Public, Private, CHW, Other, A health facility or provider, No advice;
    # % given antibiotics, N with ARI | antibiotic source: Public, Private, CHW, Other,
    # A health facility or provider, N given antibiotics
    TableSpec("TC.5.1", "Care-seeking for and antibiotic treatment", 14,
              [Col(4, "ari_care_sought", 7)], population=_ARI, age_group="0-59 months"),
    # 0-5m: % exclusive, % predominant, N | 12-15m: % bf, N | 20-23m: % bf, N
    TableSpec("TC.7.3", "Breastfeeding status", 7,
              [Col(0, "exclusive_breastfeeding", 2)],
              population="Living children age 0-5 months", age_group="0-5 months"),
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
    TableSpec("EQ.2.3", "Health insurance coverage (children under", 8,
              [Col(0, "health_insurance_coverage", 1)], population=_U5, age_group="0-59 months"),
]

# Misprinted rows as extracted -> as meant (typography only; no figure is changed).
FIXES = {
    "CS.2": {
        # the wealth-quintile labels are printed BELOW their rows of figures
        "36 39 74 64 133": "Poorest 36 39 74 64 133", "Poorest": None,
        "42 34 76 64 136": "Second 42 34 76 64 136", "Second": None,
        "33 28 61 39 98": "Middle 33 28 61 39 98", "Middle": None,
        "28 21 49 25 73": "Fourth 28 21 49 25 73", "Fourth": None,
        "30 11 41 6 47": "Richest 30 11 41 6 47", "Richest": None,
    },
}


def _post(recs: list[dict]) -> list[dict]:
    # CS.2 and CS.3 both print the same national 5-year rate: keep it once (from CS.2)
    return [r for r in recs if not (r["table_ref"] == "Table CS.3" and r["breakdown"] == "total")]


_TC12 = re.compile(r"^Table TC\.1\.2(?:\s*:|\s+\(cont'd\))")


def _page_hook(lines: list[str]) -> list[str]:
    """TC.1.2 prints three parts under one title; give parts 2 and 3 their own ids
    (decided from the caption / column header printed under the title)."""
    for i, l in enumerate(lines):
        if _TC12.match(l):
            below = " ".join(lines[i + 1:i + 9])
            if "age 24-35 months" in below:
                lines[i] = "Table TC.1.2c: Vaccinations by background characteristics, 24-35 months"
            elif "Vaccination records" in below and "BCG" not in below:
                lines[i] = "Table TC.1.2b: Vaccinations by background characteristics, records"
            break
    return lines


# ---------------------------------------------------------------- page normalisation
# Applied to the reader's page lines before the tables are located (the shared
# reader is not changed); see the module docstring for what each step is for.
_CELL = r"(?:\(?-?[\d,]*\.?\d+\)?|\(?\*\)?|na|-)"
_ROW = re.compile(rf"^(?P<label>.*?)\s*(?<![\w-])(?:{_CELL}\s+){{1,}}{_CELL}$")
_CONT = re.compile(r"^((?:Table|Tableau|Tabela|Quadro)\s+[A-Z]{1,3}\.\s?\d+(?:\.\d+)*[A-Za-z]?)\s*:.*"
                   r"(?:\(\s*(?:cont|suite|continua)[^)]*\)?|\($|[-–—]\s*(?:cont|suite|continua)\w*\.?)\s*$", re.I)


_TITLE = re.compile(r"^((?:Table|Tableau|Tabela|Quadro)\s+[A-Z]{1,3}\.\s?\d+(?:\.\d+)*[A-Za-z]?)\s*:")
_CONT_ALONE = re.compile(r"^\(\s*(?:cont|suite|continua)[^)]*\)$", re.I)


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
        for i in range(len(out) - 1):         # "(Continued)" printed on the line below the title
            m = _TITLE.match(out[i].strip())
            if m and _CONT_ALONE.match(out[i + 1].strip()):
                out[i], out[i + 1] = f"{m.group(1)} (cont'd)", ""
        pages.append(_join_wrapped_labels(_page_hook([l for l in out if l.strip()])))
    if sorted(used) != sorted(MISSING_HEADINGS):
        raise ValueError(f"MISSING_HEADINGS not used exactly once: {used}")
    return pages


def parse(local_path: str):
    pages = _pages(local_path)
    recs = []
    for spec in SPECS:
        recs.extend(parse_table(pages, spec, HEADINGS, WRAPPED, FIXES.get(spec.table), END_PATTERNS))
    return to_frame(_post(recs), SURVEY, PERIOD, REFERENCE_PERIOD, survey_type=SURVEY_TYPE)


PARSERS = {"nigeria_mics_2021": parse}
SOURCE_FILE = ("Nigeria", "nigeria_mics_2021_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_any", _MARRIED): 21.7,
    ("contraceptive_prevalence_modern", _MARRIED): 18.2,
    ("fp_demand_satisfied_modern", _MARRIED): 39.9,
    ("anc_skilled_provider", _W2): 69.6,
    ("anc_4plus_visits", _W2): 60.4,
    ("anc_8plus_visits", _W2): 23.2,
    ("facility_delivery", _W2): 49.0,
    ("skilled_birth_attendance", _W2): 50.7,
    ("postnatal_check_newborn_2days", "Last live births in the last 2 years"): 62.4,
    ("postnatal_check_mother_2days", _W2): 61.4,
    ("neonatal_mortality_rate", _MORT): 34.0,
    ("vaccination_dtp3", "Children age 12-23 months"): 56.6,
    ("vaccination_mcv1", "Children age 12-23 months"): 60.3,
    ("fully_vaccinated_basic", "Children age 12-23 months"): 44.2,
    ("fully_vaccinated_national", "Children age 12-23 months"): 35.6,
    ("fully_vaccinated_basic", "Children age 24-35 months"): 44.0,
    ("fully_vaccinated_national", "Children age 24-35 months"): 20.6,
    ("diarrhoea_ors", _DIA): 45.7,
    ("diarrhoea_zinc", _DIA): 40.3,
    ("diarrhoea_ors_zinc", _DIA): 25.5,
    ("ari_care_sought", _ARI): 39.4,
    ("exclusive_breastfeeding", "Living children age 0-5 months"): 34.4,
    ("health_insurance_coverage", "Women age 15-49"): 2.8,
    ("health_insurance_coverage", "Men age 15-49"): 2.7,
    ("health_insurance_coverage", "Children age 5-17"): 2.9,
    ("health_insurance_coverage", _U5): 2.7,
}
