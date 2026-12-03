"""The Gambia MICS 2005-06 final report (GBoS) -> tidy health rows.

Official name: "The Gambia Multiple Indicator Cluster Survey 2005/2006
Report" (MICS3). Carried out by the Gambia Bureau of Statistics (GBoS) in
collaboration with the Department of State for Basic and Secondary
Education, the Department of State for Health and Social Welfare, the
Women's Bureau, the National Nutrition Agency, the Department of Community
Development, the Department of Water Resources and the Department of Social
Welfare; financial and technical support from UNICEF and the World Bank
(HARRP). Source: GBoS's own file (gbosdata.org/downloads-file/
225-the-gambia-multiple-indicator-cluster-survey-3; see
sources/gambia_mics_2005.yaml). Fieldwork December 2005 - March 2006 ->
period 2005, reference_period "2005/06", survey_type "mics".

Geography: the 8 Local Government Areas (LGA) -> breakdown `region`, as in
the Gambia DHS modules.

MICS3 layout: the Total row is printed LAST. Read with the shared MICS reader
after a light page normalisation in this module (_pages): the all-capitals
heading "LGA" is spelt out (the engine would take it for a section title);
"(*)" cells read as "*"; row labels wrapped downwards or upwards are rejoined
by the case of the continuation line.

Topic notes: "All" (CH.2) is MICS indicator 31, full immunisation (BCG, DPT3,
Polio 3, measles) -> fully_vaccinated_basic; HepB and yellow fever are in the
separate CH.2c. ORS is CH.4 "fluid from ORS packet". ARI care sought is
"children with suspected pneumonia taken to an appropriate provider" (CH.6,
MICS indicator 23). RH.5 prints both skilled attendance and delivery in a
health facility.

NOT IN THIS ROUND: contraception and demand for family planning (the report
has no RH.1/RH.2 tables); neonatal mortality (CM.1 prints only INDIRECT infant
and under-five rates); ANC 4+ / 8+ visits, zinc, ORS+zinc, post-natal checks,
health insurance (not tabulated); low birth weight (NU.8 prints an ADJUSTED
estimate for all births); anaemia, HIV prevalence and maternal mortality
(not measured).
"""
from __future__ import annotations

import re

from .mics_report import Col, TableSpec, parse_table, read_mics_pages, to_frame

SURVEY = "Gambia MICS 2005"
REFERENCE_PERIOD = "2005/06"
PERIOD = "2005"
SURVEY_TYPE = "mics"
LANG, SPREADS, SPLIT = "en", False, None

HEADINGS = {
    "ethnicity": "ethnicity",
    "ethnic group of head of household": "ethnicity",
    "local government area": "region",
    "wealth index quintiles": "wealth_quintile",
}
CAPS_HEADINGS = {"LGA": "Local Government Area"}
MISSING_HEADINGS: dict = {}
WRAPPED: set = set()
END_PATTERNS = [r"^\d+\s+•\s+The Gambia Multiple Indicator"]   # running page header/footer

_W2 = "Women age 15-49 with a live birth in the last 2 years"
_F = dict(sex="female", age_group="15-49")
_U5 = "Children under age 5"
_DIA = "Children under age 5 with diarrhoea in the last 2 weeks"
_PNEU = "Children under age 5 with suspected pneumonia in the last 2 weeks"
_NET = "Children under age 5 who stayed in the household the night before the survey"

SPECS = [
    # WAZ <-2, <-3 | HAZ <-2, <-3 | WHZ <-2, <-3, >+2 | N children
    TableSpec("NU.1", "Child malnourishment", 8,
              [Col(0, "underweight", 7), Col(2, "stunting", 7), Col(4, "wasting", 7),
               Col(6, "overweight", 7)],
              population=_U5, age_group="0-59 months"),
    # 0-3m: % exclusive, N | 0-5m: % exclusive, N | 6-9m: % bm + solid, N | 12-15m: % bf, N |
    # 20-23m: % bf, N
    TableSpec("NU.3", "Breastfeeding", 10, [Col(2, "exclusive_breastfeeding", 3)],
              population="Living children age 0-5 months", age_group="0-5 months"),
    # BCG, DPT1-3, Polio 0-3, Measles, All, None, % with card, N
    TableSpec("CH.2", "Vaccinations by background characteristics", 13,
              [Col(3, "vaccination_dtp3", 12), Col(8, "vaccination_mcv1", 12),
               Col(9, "fully_vaccinated_basic", 12)],
              population="Children age 12-23 months", age_group="12-23 months"),
    # % had diarrhoea, N children | ORS packet, recommended homemade fluid, pre-packaged ORS
    # fluid, no treatment, ORT use rate, N with diarrhoea
    TableSpec("CH.4", "Oral rehydration treatment", 8, [Col(2, "diarrhoea_ors", 7)],
              population=_DIA, age_group="0-59 months"),
    # % ARI, N | govt hospital, govt health centre, govt health post, village health worker,
    # mobile/outreach, other public, private hospital/clinic, private physician, pharmacy,
    # mobile clinic, other private medical, relative/friend, shop, traditional practitioner,
    # any appropriate provider, N with suspected pneumonia
    TableSpec("CH.6", "Care seeking for suspected pneumonia", 18,
              [Col(16, "ari_care_sought", 17)], population=_PNEU, age_group="0-59 months"),
    # % with any net, % with ITN, N households
    TableSpec("CH.10", "Availability of insecticide treated nets", 3,
              [Col(1, "itn_household_ownership", 2)], population="Households"),
    # any bednet, ITN, untreated, don't know if treated, don't know if slept under,
    # did not sleep under, N children (the header misprints "Number of women ...")
    TableSpec("CH.11", "Children sleeping under bednets", 7, [Col(1, "itn_use_children", 6)],
              population=_NET, age_group="0-59 months"),
    # Doctor, Nurse/midwife, Auxiliary midwife, TBA, Other, No ANC, Total, % skilled, N women
    TableSpec("RH.3", "Antenatal care provider", 9, [Col(7, "anc_skilled_provider", 8)],
              population=_W2, **_F),
    # Doctor, Nurse/midwife, Auxiliary midwife, TBA, CHW, Relative/friend, Other/missing,
    # No attendant, Total, % skilled, % in health facility, N women
    TableSpec("RH.5", "Assistance during delivery", 12,
              [Col(9, "skilled_birth_attendance", 11), Col(10, "facility_delivery", 11)],
              population=_W2, **_F),
]

# Misprinted rows as extracted -> as meant (typography only; no figure is changed).
FIXES = {
    "CH.6": {
        # Fula: the N cell prints the row label again ("... 72.0 Fula"): N read as not applicable
        "Fula 4.3 1494 3.1 58.2 2.9 1.7 .0 .0 4.7 2.8 19.0 .0 1.6 1.5 .0 .0 72.0 Fula":
            "Fula 4.3 1494 3.1 58.2 2.9 1.7 .0 .0 4.7 2.8 19.0 .0 1.6 1.5 .0 .0 72.0 na",
    },
    "CH.2": {
        # Banjul: a stray "729" (the Female row's N) printed in the BCG cell, which then
        # holds no BCG figure; read as not applicable (BCG is not an output topic)
        "Banjul 729 100.0 97.6 95.2 95.3 100.0 92.9 88.1 90.7 78.6 .0 86.0 53":
            "Banjul na 100.0 97.6 95.2 95.3 100.0 92.9 88.1 90.7 78.6 .0 86.0 53",
    },
}


def _post(recs: list[dict]) -> list[dict]:
    return recs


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


PARSERS = {"gambia_mics_2005": parse}
SOURCE_FILE = ("Gambia", "gambia_mics_2005_final_report.pdf")
CHECKS = {
    ("underweight", _U5): 20.3,
    ("stunting", _U5): 22.4,
    ("wasting", _U5): 6.4,
    ("overweight", _U5): 2.3,
    ("exclusive_breastfeeding", "Living children age 0-5 months"): 40.8,
    ("vaccination_dtp3", "Children age 12-23 months"): 86.8,
    ("vaccination_mcv1", "Children age 12-23 months"): 92.4,
    ("fully_vaccinated_basic", "Children age 12-23 months"): 74.5,
    ("diarrhoea_ors", _DIA): 38.7,
    ("ari_care_sought", _PNEU): 68.9,
    ("itn_household_ownership", "Households"): 49.5,
    ("itn_use_children", _NET): 49.0,
    ("anc_skilled_provider", _W2): 97.8,
    ("skilled_birth_attendance", _W2): 56.8,
    ("facility_delivery", _W2): 54.5,
}
