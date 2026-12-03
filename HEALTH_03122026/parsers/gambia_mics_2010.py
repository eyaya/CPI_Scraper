"""The Gambia MICS 2010 final report (GBoS) -> tidy health rows.

Official name: "The Gambia Multiple Indicator Cluster Survey 2010, Final
Report" (MICS4). Carried out by The Gambia Bureau of Statistics (GBoS) in
collaboration with the Ministry of Basic and Secondary Education, the
Ministry of Health and Social Welfare, the Women's Bureau, the National
Nutrition Agency and other national bodies, as part of the global MICS
programme, with technical and financial support from UNICEF. Source: GBoS's
own file (gbosdata.org/downloads-file/226-the-gambia-multiple-indicator-
cluster-survey-4; see sources/gambia_mics_2010.yaml). Fieldwork April -
August 2010 -> period 2010, reference_period "2010", survey_type "mics".

Geography: the 8 Local Government Areas (LGA) -> breakdown `region`, as in
the Gambia DHS modules.

MICS4 layout: the Total row is printed LAST; a table continued on the next
page repeats its title followed by "(cont.)", which this module rewrites to
the reader's continuation form "Table X (cont'd)" (_pages); a suppressed
cell printed "(*)" is read as "*" and a mean z-score printed "-.5" as -0.5; the all-capitals heading "LGA" is spelt out
(the engine would take it for a section title); row labels wrapped downwards
or upwards are rejoined by the case of the continuation line.

Report quirks: CH.12 prints its ethnic-group rows with no heading (inserted,
MISSING_HEADINGS); a few rows print one cell short or impossible figures and
are repaired or dropped in FIXES (each case explained there).

Topic notes: ARI care sought is MICS4's "children with suspected pneumonia
taken to an appropriate provider" (CH.7), kept under its own population.
"All" (CH.2) is the MICS4 full-immunisation measure (BCG, Polio 3, DPT 3,
measles) -> fully_vaccinated_basic. ORS is CH.4 "fluid from ORS packet or
pre-packaged ORS fluid"; zinc is the CH.6 "Pill or syrup: Zinc" column.

NOT IN THIS ROUND: neonatal mortality (CM.2 prints only INDIRECT infant and
under-five rates); demand satisfied by modern methods (RH.5 prints only
demand satisfied by any method); post-natal health checks, ANC 8+, ORS+zinc
and health insurance (not tabulated); low birth weight (NU.11 prints an
ADJUSTED estimate for all last-born children, not the share of weighed births
below 2,500 g); anaemia, HIV prevalence and maternal mortality (not measured).
"""
from __future__ import annotations

import re

from .mics_report import Col, TableSpec, parse_table, read_mics_pages, to_frame

SURVEY = "Gambia MICS 2010"
REFERENCE_PERIOD = "2010"
PERIOD = "2010"

HEADINGS = {
    "local government area": "region",
    "area of residence": "residence",
    "mother's education": "education",
    "mother’s education": "education",
    "sex of child": "sex",
    "number of antenatal care visits": "anc_visits",
}
# a label wrapped onto the row line whose next word is capitalised
WRAPPED: set = set()
END_PATTERNS: list = []

_W2 = "Women age 15-49 with a live birth in the last 2 years"
_F = dict(sex="female", age_group="15-49")
_MARRIED = "Currently married women age 15-49"
_U5 = "Children under age 5"
_DIA = "Children under age 5 with diarrhoea in the last 2 weeks"
_PNEU = "Children under age 5 with suspected pneumonia in the last 2 weeks"
_NET = "Children under age 5 who stayed in the household the night before the survey"

SPECS = [
    # WAZ <-2, <-3, mean, N | HAZ <-2, <-3, mean, N | WHZ <-2, <-3, >+2, mean, N
    TableSpec("NU.1", "Nutritional status of children", 13,
              [Col(0, "underweight", 3), Col(4, "stunting", 7), Col(8, "wasting", 12),
               Col(10, "overweight", 12)],
              population=_U5, age_group="0-59 months"),
    # 0-5m: % exclusive, % predominant, N | 12-15m: % bf, N | 20-23m: % bf, N
    TableSpec("NU.3", "Breastfeeding", 7, [Col(0, "exclusive_breastfeeding", 2)],
              population="Living children age 0-5 months", age_group="0-5 months"),
    # BCG, Polio at birth, Polio 1-3, DPT 1-3, Measles, HepB at birth, HepB 1-3, Yellow fever,
    # None, All, % card seen, N
    TableSpec("CH.2", "Vaccinations by background characteristics", 18,
              [Col(7, "vaccination_dtp3", 17), Col(8, "vaccination_mcv1", 17),
               Col(15, "fully_vaccinated_basic", 17)],
              population="Children age 12-23 months", age_group="12-23 months"),
    # % had diarrhoea, N children | % received ORS, N with diarrhoea
    TableSpec("CH.4", "Oral rehydration solutions", 4, [Col(2, "diarrhoea_ors", 3)],
              population=_DIA, age_group="0-59 months"),
    # ORS or increased fluids, ORT with continued feeding | pill/syrup: antibiotic,
    # antimotility, zinc, other, unknown | injection: antibiotic, non-antibiotic, unknown |
    # intravenous, home remedy, other, not given any, N with diarrhoea
    TableSpec("CH.6", "Oral rehydration therapy with continued feeding", 15,
              [Col(4, "diarrhoea_zinc", 14)], population=_DIA, age_group="0-59 months"),
    # % suspected pneumonia, N | taken to: govt hospital, govt health centre, govt health
    # post, village health worker, mobile/outreach, other public, private hospital/clinic,
    # private physician, private pharmacy, mobile clinic, other private medical,
    # relative/friend, shop, traditional practitioner, other, any appropriate provider |
    # % received antibiotics, N with suspected pneumonia
    TableSpec("CH.7", "Care seeking for suspected pneumonia", 20,
              [Col(17, "ari_care_sought", 19)], population=_PNEU, age_group="0-59 months"),
    # % any net, % LLIN, % ITN, % ITN or IRS, N households
    TableSpec("CH.11", "Household availability of insecticide treated nets", 5,
              [Col(2, "itn_household_ownership", 4)], population="Households"),
    # % stayed in hh, N children | % any net, % ITN, N stayed | N in hh with ITN
    TableSpec("CH.12", "Children sleeping under mosquito nets", 6,
              [Col(3, "itn_use_children", 4)], population=_NET, age_group="0-59 months"),
    # Not using, Injectables, Pill, LAM, Periodic abstinence, Others, Any modern,
    # Any traditional, Any method, N women
    TableSpec("RH.4", "Use of contraception", 10,
              [Col(8, "contraceptive_prevalence_any", 9),
               Col(6, "contraceptive_prevalence_modern", 9)],
              population=_MARRIED, **_F),
    # Doctor, Nurse/midwife, Auxiliary nurse, TBA, Relative/friend, Other, No ANC, Total,
    # Any skilled, N women
    TableSpec("RH.6", "Antenatal care coverage", 10, [Col(8, "anc_skilled_provider", 9)],
              population=_W2, **_F),
    # No ANC, One, Two, Three, 4+, Missing/DK, Total, N women
    TableSpec("RH.7", "Number of antenatal care visits", 8, [Col(4, "anc_4plus_visits", 7)],
              population=_W2, **_F),
    # Doctor, Nurse/midwife, Auxiliary midwife, TBA, Relative/friend, Other, No attendant,
    # Total, Any skilled, % C-section, N women
    TableSpec("RH.9", "Assistance during delivery", 11, [Col(8, "skilled_birth_attendance", 10)],
              population=_W2, **_F),
    # Public, Private, Home, Other, Missing/DK, Total, % in facility, N women
    TableSpec("RH.10", "Place of delivery", 8, [Col(6, "facility_delivery", 7)],
              population=_W2, **_F),
]

# Misprinted rows as extracted -> as meant (typography only; no figure is changed).
# Misprinted rows as extracted -> as meant (typography only; no figure is changed).
FIXES = {
    "CH.6": {
        # a row of figures printed beside the "Ethnicity of household head" heading with no
        # row label of its own (it belongs to no printed category): the heading is kept
        "Ethnicity of household head 79.1 27.8 4.3 .9 1.3 20.2 .0 .4 .0 .0 1.6 12.3 7.6 342":
            "Ethnicity of household head",
    },
    "RH.9": {
        # these two rows print 10 of the 11 cells, and their "skilled" cell does not match their
        # provider cells (89.5 vs 74; 74 vs 52.1), so which cell is blank cannot be told:
        # the rows are dropped rather than guessed
        "Creole / Aku Marabou 0 89.5 0 0 0 0 10.5 74 3.6 65": None,
        "Manjago 0 74 0 4.7 16 0.8 4.6 52.1 4.8 92": None,
    },
    "RH.10": {
        # the "Total" (100.0) cell of this row is blank in print (62.4 = 52.4 + 10 is the
        # facility share): read as not applicable
        "Missing/DK 52.4 10 37.6 0 0 62.4 94": "Missing/DK 52.4 10 37.6 0 0 na 62.4 94",
    },
    "RH.4": {
        # the Creole/Aku Marabou row prints negative percentages (-9.8, -4.1, -13.9): a
        # misprint that cannot be repaired, so the row (and its two label lines) is dropped
        "Creole/Aku": None,
        "(86.1) (4.6) (0) (0) (4.1) (5.2) (-9.8) (-4.1) (-13.9) 28": None,
        "Marabou": None,
    },
    "RH.6": {
        # the "Total" (100.0) cell of this row is blank in print: read as not applicable
        "Secondary+ 10.4 87.6 0.5 0 0.3 0.1 1.2 98.5 1014":
            "Secondary+ 10.4 87.6 0.5 0 0.3 0.1 1.2 na 98.5 1014",
    },
}

_CELL = r"(?:\(?-?[\d,]*\.?\d+\)?|\(?\*\)?|na|-)"
_ROW = re.compile(rf"^(?P<label>.*?)\s*(?<![\w-])(?:{_CELL}\s+){{1,}}{_CELL}$")
_CONT = re.compile(r"^(Table\s+[A-Z]{1,3}\.\s?\d+[A-Za-z]?)\s*:.*(?:\(\s*cont[^)]*\)?|\($)\s*$", re.I)


def _is_frag(s: str) -> bool:
    """A short label-only line (a piece of a wrapped row label)."""
    s = s.strip()
    return bool(s) and len(s) <= 30 and not _ROW.match(s) and not re.match(r"(?:Table|Percent|Number)\b", s)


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
    if l.strip() == "LGA":
        return "Local Government Area"
    m = _CONT.match(l.strip())
    if m:
        return f"{m.group(1)} (cont'd)"
    l = re.sub(r"(?<=[\s(])-\.(\d)", r"-0.\g<1>", l)   # "-.5", "(-.6)": a negative z-score mean
    return re.sub(r"(?<!\S)\(\*\)(?=\s|$)", "*", l)


# Group headings the report omits: {first row of the group as printed: heading to insert above it}.
# Each must be used exactly once.
MISSING_HEADINGS = {
    # CH.12 p2: the ethnic-group rows follow the wealth rows with no heading printed
    "Mandinka 99.7 3426 42.5 34.5 3414 2304": "Ethnicity of household head",
}


def _pages(local_path: str) -> list[list[str]]:
    """Report pages, normalised as described in the module docstring."""
    pages, used = [], []
    for pg in read_mics_pages(local_path):
        out = []
        for l in pg:
            if l.strip() in MISSING_HEADINGS:
                out.append(MISSING_HEADINGS[l.strip()])
                used.append(l.strip())
            out.append(_line(l))
        pages.append(_join_wrapped_labels(out))
    if sorted(used) != sorted(MISSING_HEADINGS):
        raise ValueError(f"MISSING_HEADINGS not used exactly once: {used}")
    return pages


def parse(local_path: str):
    pages = _pages(local_path)
    recs = []
    for spec in SPECS:
        recs.extend(parse_table(pages, spec, HEADINGS, WRAPPED, FIXES.get(spec.table), END_PATTERNS))
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD, survey_type="mics")


PARSERS = {"gambia_mics_2010": parse}
SOURCE_FILE = ("Gambia", "gambia_mics_2010_final_report.pdf")
CHECKS = {
    ("underweight", _U5): 17.4,
    ("stunting", _U5): 23.4,
    ("wasting", _U5): 9.5,
    ("overweight", _U5): 1.9,
    ("exclusive_breastfeeding", "Living children age 0-5 months"): 33.5,
    ("vaccination_dtp3", "Children age 12-23 months"): 93.2,
    ("vaccination_mcv1", "Children age 12-23 months"): 94.9,
    ("fully_vaccinated_basic", "Children age 12-23 months"): 87.4,
    ("diarrhoea_ors", _DIA): 38.9,
    ("diarrhoea_zinc", _DIA): 0.3,
    ("ari_care_sought", _PNEU): 68.8,
    ("itn_household_ownership", "Households"): 50.9,
    ("itn_use_children", _NET): 33.3,
    ("contraceptive_prevalence_any", _MARRIED): 13.3,
    ("contraceptive_prevalence_modern", _MARRIED): 8.5,
    ("anc_skilled_provider", _W2): 98.1,
    ("anc_4plus_visits", _W2): 72.0,
    ("skilled_birth_attendance", _W2): 56.6,
    ("facility_delivery", _W2): 55.7,
}
