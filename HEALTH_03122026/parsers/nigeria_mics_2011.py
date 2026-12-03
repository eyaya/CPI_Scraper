"""Nigeria MICS 2011 final report (NBS) -> tidy health rows.

Official name: "Nigeria Multiple Indicator Cluster Survey 2011, Main Report"
(MICS4). Carried out by the National Bureau of Statistics (NBS); financial and
technical support from UNICEF, UNFPA and the Government of Nigeria through
NBS. Source: NBS's own file (nigerianstat.gov.ng/download/145,
"Multiple_Indicators_Cluster_Survey_4_Report.pdf"; see
sources/nigeria_mics_2011.yaml). Fieldwork February - March 2011 -> period
2011, reference_period "2011", survey_type "mics".

Geography: the 6 geopolitical zones -> breakdown `zone`; the 36 states + FCT
("State") -> breakdown `region`, as in the Nigeria DHS modules.

MICS4 layout: the Total row is printed LAST. Read with the shared MICS reader
after a light page normalisation in this module (_pages / _page_hook):
"(continued)" titles rewritten to the reader's continuation form; minus
signs printed as "-" + soft hyphen + hyphen (U+00AD, U+2010) read as "-";
"(*)" cells read as "*"; wrapped row labels rejoined; a block reprinted on a
continuation page is kept once (_dedupe_totals checks the figures agree).

Topic notes: "All" (CH.2) is the MICS4 full-immunisation measure (BCG,
Polio 3, DPT 3, measles) -> fully_vaccinated_basic; CH.2 ("currently
vaccinated", N = 4,881) prints lower figures than CH.1's crude coverage
(N = 4,986) - both as printed. ORS is CH.4 "fluid from ORS packet or
pre-packaged ORS fluid"; zinc is the CH.6 "Pill or syrup: Zinc" column. ARI
care sought is MICS4's "children with suspected pneumonia taken to an
appropriate provider" (CH.7), under its own population.

NOT IN THIS ROUND: neonatal mortality (CM.2 prints only INDIRECT infant and
under-five rates); demand satisfied by modern methods (RH.5 prints only
demand satisfied by any method); post-natal checks, ANC 8+, ORS+zinc and
health insurance (not tabulated); anaemia, HIV prevalence and maternal
mortality (not measured).
"""
from __future__ import annotations

import re

from .mics_report import Col, TableSpec, parse_table, read_mics_pages, to_frame

SURVEY = "Nigeria MICS 2011"
REFERENCE_PERIOD = "2011"
PERIOD = "2011"
SURVEY_TYPE = "mics"
LANG, SPREADS, SPLIT = "en", False, None

HEADINGS = {
    "geo-political zone": "zone",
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
END_PATTERNS = [r"^MICS Nigeria, 2011",   # running page footer "MICS Nigeria, 2011; Main Report Page 54"
                r"^\(\s?\*?\s?\)\s?:",    # footnote "( ): Figures are based on ..."
                r"^\(†\)\s",              # footnote "(†) The result did not pass reliability test"
                r"^[a-e]\s+[A-Z][a-z]"]   # lower-case footnote letters: "a Health checks by ..."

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
    # % had diarrhoea, N children | ORS, salt-sugar solution, coconut/rice water, any RHF,
    # ORS or RHF, N with diarrhoea
    TableSpec("CH.4", "Oral rehydration solutions", 8, [Col(2, "diarrhoea_ors", 7)],
              population=_DIA, age_group="0-59 months"),
    # ORS or increased fluids, ORT, ORT with continued feeding | pill/syrup: antibiotic,
    # antimotility, zinc, other, unknown | injection: antibiotic, non-antibiotic, unknown |
    # intravenous, home remedy, other, not given any, N with diarrhoea
    TableSpec("CH.6", "Oral rehydration therapy with continued feeding", 16,
              [Col(5, "diarrhoea_zinc", 15)], population=_DIA, age_group="0-59 months"),
    # % suspected pneumonia, N | 15 sources | any appropriate provider | % antibiotics, N
    TableSpec("CH.7", "Care seeking for suspected pneumonia", 20,
              [Col(17, "ari_care_sought", 19)], population=_PNEU, age_group="0-59 months"),
    # % any net, % LLIN, % ITN, N households
    TableSpec("CH.11", "Household availability of insecticide treated nets", 4,
              [Col(2, "itn_household_ownership", 3)], population="Households"),
    # % stayed in hh, N children | % any net, % ITN, N stayed | in hh with ITN: % ITN, N
    TableSpec("CH.12", "Children sleeping under mosquito nets", 7,
              [Col(3, "itn_use_children", 4)], population=_NET, age_group="0-59 months"),
    # Not using, F.ster, M.ster, IUD, Inj, Impl, Pill, M.condom, F.condom, Diaphragm/foam/jelly,
    # LAM, Periodic abst., Withdrawal, Other, Any modern, Any traditional, Any, N
    TableSpec("RH.4", "Use of contraception", 18,
              [Col(16, "contraceptive_prevalence_any", 17),
               Col(14, "contraceptive_prevalence_modern", 17)],
              population=_MARRIED, **_F),
    # Doctor, Nurse/midwife, Auxiliary midwife, TBA, CHW, Other, No ANC, Total, % skilled, N
    TableSpec("RH.6", "Antenatal care coverage", 10, [Col(8, "anc_skilled_provider", 9)],
              population=_W2, **_F),
    # No ANC, 1, 2, 3, 4+, Missing/DK, Total, N women
    TableSpec("RH.7", "Number of antenatal care visits", 8, [Col(4, "anc_4plus_visits", 7)],
              population=_W2, **_F),
    # Doctor, Nurse/midwife, Auxiliary midwife, TBA, CHW, Relative/friend, Other,
    # No attendant, Total, % skilled, % C-section, N
    TableSpec("RH.9", "Assistance during delivery", 12, [Col(9, "skilled_birth_attendance", 11)],
              population=_W2, **_F),
    # Public, Private, Home, Other, Missing/DK, Total, % in facility, N women
    TableSpec("RH.10", "Place of delivery", 8, [Col(6, "facility_delivery", 7)],
              population=_W2, **_F),
]

# Misprinted rows as extracted -> as meant (typography only; no figure is changed).
FIXES = {
    "RH.9": {
        # a "Missing/DK" category (mother's age at birth) printed with no figures at all
        "Missing/DK": None,
    },
    "CH.7": {
        # p2: the "Wealth index quintile" heading prints with letters missing ("i il")
        "Wealth index": "Wealth index quintile",
        "i il": None,
        # p2: the geopolitical-zone block prints truncated labels ("North-", "C l", "E",
        # "South-") and a garbled South West row ("(19.4", "(1)1", ") 4"): which row is which
        # zone cannot be told, so the block is dropped (the zones are in the other tables)
        "Geo-political zone": None,
        "North-C l 2.2 3285 6.2 17.7 .4 10.9 6.7 .0 20.3 3.7 14.4 1.7 3.7 2.3 5.1 6.5 .0 65.1 59.8 73": None,
        "North-E 7.9 3843 9.7 4.4 4.9 2.1 1.2 .3 2.2 .3 13.2 .4 8.0 3.9 3.7 .8 1.7 33.5 43.2 304": None,
        "North- 4.0 7501 12.8 6.2 2.7 5.3 1.2 .6 6.3 1.6 5.2 .7 .8 6.1 2.2 9.1 1.7 34.0 35.6 301": None,
        "South- 2.0 2563 9.1 20.6 .0 4.2 .0 .0 12.2 .4 14.1 .0 .0 .8 16.2 5.6 .0 46.5 69.9 52": None,
        "South- 2.6 3483 14.7 6.8 .0 .8 1.1 1.6 13.0 2.9 18.9 2.0 2.1 3.3 12.2 1.5 .8 44.2 59.6 89": None,
        "h (1.6) (4516) (16.9) (6.2) (.0) (.0) (.0) (.0) (19.4 (.0) (5.6) (.0) (1)1 (3.4) (4.6) "
        "(1.5) (.0) (53.8) (45.2) (70)": None,
        "South-": None,
        ") 4": None,
    },
}


_ZONES = {"north-cent": "North-Central", "north-wes": "North-West"}


def _post(recs: list[dict]) -> list[dict]:
    """Zone names: spaces around the hyphen dropped ("North -Central", "South- East") and two
    names cut off by a too-narrow label column completed ("North-Cent", "North-Wes")."""
    for r in recs:
        if r["breakdown"] == "zone":
            v = re.sub(r"\s*-\s*", "-", r["breakdown_value"])
            r["breakdown_value"] = _ZONES.get(v.lower(), v)
    return recs


def _page_hook(lines: list[str]) -> list[str]:
    """Minus signs are printed as "-" + soft hyphen + hyphen: read as "-"; "-.4" as -0.4;
    "( *)" as a suppressed cell."""
    lines = [l.replace("-\u00ad\u2010", "-").replace("\u00ad\u2010", "-") for l in lines]
    lines = [re.sub(r"(?<=[\s(])-\.(\d)", r"-0.\g<1>", l) for l in lines]
    # a cell cut off after its decimal point by a too-narrow column ("10." in CH.7's
    # government-hospital column) cannot be read: not applicable
    lines = [re.sub(r"(?<=\s)\d+\.(?=\s|$)", "na", l) for l in lines]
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
        if m and m.group("label") and _is_frag(b) and (b[:1].islower() or m.group("label").endswith("-")):
            lab = m.group("label")
            sep = "" if lab.endswith("-") else " "     # "North-" + "Central" -> "North-Central"
            out[i - 1:i + 1] = [f"{lab}{sep}{b} {out[i - 1].strip()[len(lab):].strip()}"]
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


PARSERS = {"nigeria_mics_2011": parse}
SOURCE_FILE = ("Nigeria", "nigeria_mics_2011_final_report.pdf")
CHECKS = {
    ("underweight", _U5): 24.2,
    ("stunting", _U5): 35.8,
    ("wasting", _U5): 10.2,
    ("overweight", _U5): 3.0,
    ("exclusive_breastfeeding", "Living children age 0-5 months"): 15.1,
    ("vaccination_dtp3", "Children age 12-23 months"): 37.0,
    ("vaccination_mcv1", "Children age 12-23 months"): 49.6,
    ("fully_vaccinated_basic", "Children age 12-23 months"): 22.9,
    ("diarrhoea_ors", _DIA): 26.0,
    ("diarrhoea_zinc", _DIA): 0.8,
    ("ari_care_sought", _PNEU): 39.7,
    ("itn_household_ownership", "Households"): 40.1,
    ("itn_use_children", _NET): 16.4,
    ("contraceptive_prevalence_any", _MARRIED): 17.5,
    ("contraceptive_prevalence_modern", _MARRIED): 10.5,
    ("anc_skilled_provider", _W2): 66.2,
    ("anc_4plus_visits", _W2): 56.6,
    ("skilled_birth_attendance", _W2): 48.7,
    ("facility_delivery", _W2): 45.1,
}
