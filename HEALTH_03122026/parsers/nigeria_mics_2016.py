"""Nigeria MICS 2016-17 final report (NBS) -> tidy health rows.

Official name: "Multiple Indicator Cluster Survey 2016-17 (MICS5), Survey
Findings Report". Carried out by the National Bureau of Statistics (NBS) in
collaboration with the National Primary Health Care Development Agency
(NPHCDA) and the National Agency for the Control of AIDS (NACA), as part of
the global MICS programme; technical support from UNICEF; financial support
from WHO, the World Bank, Saving One Million Lives, the Bill & Melinda Gates
Foundation, UNFPA and UNICEF. Source: NBS's own file
(nigerianstat.gov.ng/download/630, "MICS- 2016-17 National.pdf"; see
sources/nigeria_mics_2016.yaml). Fieldwork September 2016 - January 2017 ->
period 2016, reference_period "2016/17", survey_type "mics".

Geography: the 6 geopolitical zones ("Geopolitical zone") -> breakdown
`zone`; the 36 states + FCT ("State") -> breakdown `region`, as in the
Nigeria DHS modules.

Read with the shared MICS reader (mics_report) after a light page
normalisation in this module (_pages): "(continued)" titles rewritten to the
reader's continuation form; "(*)" cells read as "*"; wrapped row labels
rejoined; the running footer "P a g e | n" ends a table.

Topic notes: ARI care sought is CH.10 "advice or treatment sought from a
health facility or provider". CM.2 and CM.3 print the same national 5-year
neonatal rate; it is kept once (CM.2).

NOT IN THIS ROUND: vaccination coverage (the report has no CH.2 by background
characteristics: coverage was published by the National Immunization
Coverage Survey run alongside); demand satisfied by modern methods (RH.6
prints only demand satisfied by any method); ANC 8+ (not tabulated); low
birth weight (NU.1 prints an ADJUSTED estimate for all last-born children,
not the share of weighed births below 2,500 g); health insurance (not
tabulated); anaemia, HIV prevalence and maternal mortality (not measured).
"""
from __future__ import annotations

import re

from .mics_report import Col, TableSpec, parse_table, read_mics_pages, to_frame

SURVEY = "Nigeria MICS 2016"
REFERENCE_PERIOD = "2016/17"
PERIOD = "2016"
SURVEY_TYPE = "mics"
LANG, SPREADS, SPLIT = "en", False, None

HEADINGS = {
    "mother's age at birth (years)": "mother_age",
    "states": "region",
    "sex of child": "sex",
    "previous birth intervalb": "birth_interval",
    "age (years)": "age",
    "wealth indix quintile": "wealth_quintile",
    "geopolitical zone": "zone",
    "state": "region",
    "residence": "residence",
    "age (months)": "age",
    "mother's education*": "education",
    "mother’s education*": "education",
    "sex of newborn": "sex",
    "number of antenatal care visits": "anc_visits",
}
CAPS_HEADINGS: dict = {}
MISSING_HEADINGS: dict = {}
WRAPPED: set = set()
END_PATTERNS = [r"^P a g e\s*\|",       # running page footer "P a g e | 33"
                r"^\(\s?\*?\s?\)\s?:",    # footnote "( ): Figures are based on ..."
                r"^\(†\)\s",              # footnote "(†) The result did not pass reliability test"
                r"^[a-e]\s+[A-Z][a-z]"]   # lower-case footnote letters: "a Health checks by ..."

_W2 = "Women age 15-49 with a live birth in the last 2 years"
_F = dict(sex="female", age_group="15-49")
_MARRIED = "Currently married women age 15-49"
_U5 = "Children under age 5"
_MORT = "Births in the 5-year period preceding the survey"
_DIA = "Children under age 5 with diarrhoea in the last 2 weeks"
_ARI = "Children under age 5 with symptoms of ARI in the last 2 weeks"
_NET = "Children under age 5 who stayed in the household the night before the survey"

SPECS = [
    # NN, PNN, IMR, CMR, U5MR (five-year period)
    TableSpec("CM.2", "Early childhood mortality rates by socio", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")], population=_MORT),
    TableSpec("CM.3", "Early childhood mortality rates by demographic", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")], population=_MORT),
    # WAZ <-2, <-3, mean, N | HAZ <-2, <-3, mean, N | WHZ <-2, <-3, >+2, mean, N
    TableSpec("NU.2", "Nutritional status of children", 13,
              [Col(0, "underweight", 3), Col(4, "stunting", 7), Col(8, "wasting", 12),
               Col(10, "overweight", 12)],
              population=_U5, age_group="0-59 months"),
    # 0-5m: % exclusive, % predominant, N | 12-15m: % bf, N | 20-23m: % bf, N
    TableSpec("NU.4", "Breastfeeding", 7, [Col(0, "exclusive_breastfeeding", 2)],
              population="Living children age 0-5 months", age_group="0-5 months"),
    # ORS: fluid from packet, pre-packaged, any ORS | RHF: salt-sugar, rice water, coconut
    # water, any RHF | ORS or RHF | zinc: tablet, syrup, any zinc | ORS and zinc | N
    TableSpec("CH.7", "Oral rehydration solutions", 13,
              [Col(2, "diarrhoea_ors", 12), Col(10, "diarrhoea_zinc", 12), Col(11, "diarrhoea_ors_zinc", 12)],
              population=_DIA, age_group="0-59 months"),
    # Sought from: Public, Private, CHW, Other, A health facility or provider, No advice;
    # % given antibiotics, N with ARI | antibiotic source: Public, Private, CHW, Other,
    # A health facility or provider, N given antibiotics
    TableSpec("CH.10", "Care-seeking for and antibiotic treatment", 14,
              [Col(4, "ari_care_sought", 7)], population=_ARI, age_group="0-59 months"),
    # % any net, % ITN, % LLIN | per 2 persons: any, ITN, LLIN | N households
    TableSpec("CH.14", "Household availability of insecticide treated nets", 7,
              [Col(1, "itn_household_ownership", 6)], population="Households"),
    # % stayed in hh, N children | % any net, % ITN, % LLIN, N stayed | in hh with ITN: % ITN, N
    TableSpec("CH.18", "Children sleeping under mosquito nets", 8,
              [Col(3, "itn_use_children", 5)], population=_NET, age_group="0-59 months"),
    # Not using, F.ster, M.ster, IUD, Inj, Impl, Pill, M.condom, F.condom, Diaphragm/foam/jelly,
    # LAM, Periodic abst., Withdrawal, Other, Any modern, Any traditional, Any, N
    TableSpec("RH.5", "Use of contraception", 18,
              [Col(16, "contraceptive_prevalence_any", 17),
               Col(14, "contraceptive_prevalence_modern", 17)],
              population=_MARRIED, **_F),
    # Doctor, Nurse/midwife, Auxiliary midwife, TBA, CHW, Other, No ANC, Total, % skilled, N
    TableSpec("RH.7", "Antenatal care coverage", 10, [Col(8, "anc_skilled_provider", 9)],
              population=_W2, **_F),
    # No ANC, 1, 2, 3, 4+, DK, Total | first visit: no ANC, 1st trimester, 4-5, 6-7, 8+, DK,
    # Total | N women, median months, N with ANC
    TableSpec("RH.8", "Number of antenatal care visits", 17, [Col(4, "anc_4plus_visits", 14)],
              population=_W2, **_F),
    # Doctor, Nurse/midwife, Auxiliary midwife, TBA, CHW, Relative/friend, Other, No attendant,
    # Total, % skilled, C-section (before onset, after onset, total), N
    TableSpec("RH.10", "Assistance during delivery", 14, [Col(9, "skilled_birth_attendance", 13)],
              population=_W2, **_F),
    # Public, Private, Home, Other, Missing/DK, Total, % in facility, N women
    TableSpec("RH.11", "Place of delivery", 8, [Col(6, "facility_delivery", 7)],
              population=_W2, **_F),
    # Check in facility/home, PNC: same day, 1, 2, 3-6 days, after 1st week, none, DK, Total,
    # % post-natal health check, N
    TableSpec("RH.13", "Post-natal health checks for newborns", 11,
              [Col(9, "postnatal_check_newborn_2days", 10)],
              population="Last live births in the last 2 years"),
    TableSpec("RH.15", "Post-natal health checks for mothers", 11,
              [Col(9, "postnatal_check_mother_2days", 10)], population=_W2, **_F),
]

# Misprinted rows as extracted -> as meant (typography only; no figure is changed).
FIXES = {
    "CH.10": {
        # the fifth suppressed cell of the antibiotic-source block is printed on the next line
        "0-11 15.6 16.6 1 8.0 17.4 12.8 16.6 153 * * * * 25":
            "0-11 15.6 16.6 1 8.0 17.4 12.8 16.6 153 * * * * * 25",
        "*": None,
    },
}


def _post(recs: list[dict]) -> list[dict]:
    # CM.2 and CM.3 both print the same national 5-year rate: keep it once (from CM.2)
    return [r for r in recs if not (r["table_ref"] == "Table CM.3" and r["breakdown"] == "total")]


def _page_hook(lines: list[str]) -> list[str]:
    """CM.2 prints "(†)" ("the result did not pass reliability test") for some state
    rates: read as not applicable, so nothing is emitted for those cells."""
    lines = [re.sub(r"(?<=\s)\(†\)(?=\s|$)", "na", l) for l in lines]
    # "( *)": a suppressed cell printed with a space inside the brackets
    return [re.sub(r"(?<!\S)\(\s+\*\s*\)(?=\s|$)", "*", l) for l in lines]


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


def _dedupe_totals(recs: list[dict]) -> list[dict]:
    """A table that reprints its Total row (or a whole block of rows) on a
    continuation page yields the same figure twice: keep it once, after checking
    that both printings agree (a disagreement raises)."""
    seen, out = {}, []
    for r in recs:
        k = (r["table_ref"], r["topic"], r["population"], r["sex"], r["age_group"],
             r["breakdown"], r["breakdown_value"])
        if k in seen:
            if (seen[k]["value"], seen[k].get("base_n")) != (r["value"], r.get("base_n")):
                raise ValueError(f"{k}: printed twice with different figures")
            continue
        seen[k] = r
        out.append(r)
    return out


def parse(local_path: str):
    pages = _pages(local_path)
    recs = []
    for spec in SPECS:
        recs.extend(parse_table(pages, spec, HEADINGS, WRAPPED, FIXES.get(spec.table), END_PATTERNS))
    return to_frame(_post(_dedupe_totals(recs)), SURVEY, PERIOD, REFERENCE_PERIOD, survey_type=SURVEY_TYPE)


PARSERS = {"nigeria_mics_2016": parse}
SOURCE_FILE = ("Nigeria", "nigeria_mics_2016_final_report.pdf")
CHECKS = {
    ("neonatal_mortality_rate", _MORT): 39.0,
    ("underweight", _U5): 31.5,
    ("stunting", _U5): 43.6,
    ("wasting", _U5): 10.8,
    ("overweight", _U5): 1.5,
    ("exclusive_breastfeeding", "Living children age 0-5 months"): 23.7,
    ("diarrhoea_ors", _DIA): 36.8,
    ("diarrhoea_zinc", _DIA): 33.2,
    ("diarrhoea_ors_zinc", _DIA): 18.5,
    ("ari_care_sought", _ARI): 23.7,
    ("itn_household_ownership", "Households"): 63.3,
    ("itn_use_children", _NET): 49.1,
    ("contraceptive_prevalence_any", _MARRIED): 13.4,
    ("contraceptive_prevalence_modern", _MARRIED): 10.8,
    ("anc_skilled_provider", _W2): 65.8,
    ("anc_4plus_visits", _W2): 49.1,
    ("skilled_birth_attendance", _W2): 43.0,
    ("facility_delivery", _W2): 37.5,
    ("postnatal_check_newborn_2days", "Last live births in the last 2 years"): 37.1,
    ("postnatal_check_mother_2days", _W2): 37.1,
}
