"""Uganda DHS 2011 final report (UBOS, with ICF International) -> tidy health rows.

Source: "Uganda Demographic and Health Survey 2011" main report, UBOS's own
file (ubos.org/wp-content/uploads/publications/03_20182011_UDHS_MAIN_REPORT.pdf;
see sources/uganda_dhs_2011.yaml). Official short name "UDHS 2011".
Fieldwork June - December 2011, so period = reference_period = 2011.

Geography: 10 regions as printed (Kampala, Central 1, Central 2, East
Central, Eastern, Karamoja, North, West Nile, Western, Southwest) -> `region`.
No finer geography is printed.

NOT IN THIS ROUND: HIV prevalence (the 2011 UDHS did not test for HIV; the
separate 2011 Uganda AIDS Indicator Survey did and is out of scope here);
health insurance coverage (Tables 3.8.1/3.8.2 print coverage by type and
"None" only - no "any coverage" column, and nothing is derived); ORS+zinc
(Table 10.8 has no combined column); fully vaccinated by national schedule
(only "all basic" printed). ANC 4+ visits is printed by residence only
(Table 9.2, as rows) and is read with a small residence-only reader.

PAGE TEXT: this report prints its wide tables on pages whose text is ROTATED
in the content stream (no /Rotate flag), and puts small tables beside running
prose. `_pages` therefore (a) turns rotated-text pages upright before grouping
words into lines and (b) for the tables in `_CLIP`, drops the words to the
left of the table title (the prose column). Everything else is the shared
engine (`parse_table`).

Column positions below were read off each table's printed header and checked
against a row (comment shows the header order). Indices are 0-based among the
row's numeric columns.
"""
from __future__ import annotations

import collections
import re

from .dhs_report import Col, TableSpec, page_lines, parse_table, to_frame

SURVEY = "Uganda DHS 2011"
REFERENCE_PERIOD = "2011"
PERIOD = "2011"

HEADINGS = {
    "number of living children": "living_children",
    "number of children ever born": "children_ever_born",
    "mother's age at birth": "mother_age",
    "mother's interview status": "mother_interview_status",
    "mother's nutritional status": "mother_nutritional_status",
    "birth size": "size_at_birth",
    "type of diarrhoea": "diarrhoea_type",
    "age (in months)": "age",
}
WRAPPED = {
    "normal -bmi 18.5-", "overweight/ obese -", "not interviewed", "smokes cigarettes/",
}

_WOMEN_5Y = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_WOMEN_2Y = "Women age 15-49 with a live birth in the 2 years preceding the survey (most recent birth)"
_BIRTHS_5Y = "Live births in the 5 years preceding the survey"

SPECS = [
    # Any, Any modern, F.ster, M.ster, Pill, IUD, Inj, Impl, M.condom, LAM, Any trad,
    # Rhythm/beads, Withdrawal, Folk, Not using, Total, N
    TableSpec("7.3", "Current use of contraception by background", 17,
              [Col(0, "contraceptive_prevalence_any", 16),
               Col(1, "contraceptive_prevalence_modern", 16)],
              population="Currently married women age 15-49", sex="female", age_group="15-49"),
    # Unmet (spacing, limiting, total), Met (x3), Demand (x3), % satisfied, % satisfied modern, N
    TableSpec("7.11", "Need and demand for family planning among currently married", 12,
              [Col(10, "fp_demand_satisfied_modern", 11)],
              population="Currently married women age 15-49", sex="female", age_group="15-49"),
    # NN, PNN, 1q0, 4q1, 5q0 (no CI printed)
    TableSpec("8.1", "Early childhood mortality rates", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 5-year period indicated", header_end=r"^the survey\b",
              default_breakdown=("years_preceding_survey", "Years preceding the survey")),
    # 8.2 / 8.3: 10-year rates, no Total row printed
    TableSpec("8.2", "Early childhood mortality rates by socioeconomic", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 10-year period preceding the survey"),
    TableSpec("8.3", "Early childhood mortality rates by demographic", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 10-year period preceding the survey",
              paren_flag="based on 250-499 children"),
    # Doctor, Nurse/midwife, Med.asst/CO, TBA, Other, Missing, No ANC, Total, % skilled, N women
    TableSpec("9.1", "Antenatal care", 10,
              [Col(8, "anc_skilled_provider", 9)],
              population=_WOMEN_5Y, sex="female", age_group="15-49"),
    # Public, Private, Home, Other, Missing, Total, % in facility, N births
    TableSpec("9.6", "Place of delivery", 8,
              [Col(6, "facility_delivery", 7)], population=_BIRTHS_5Y),
    # Doctor, Nurse/midwife, Med.asst/CO, Nursing aide, TBA, Relative/other, No one, DK,
    # Total, % skilled, % C-section, N births
    TableSpec("9.7", "Assistance during delivery", 12,
              [Col(9, "skilled_birth_attendance", 11)], population=_BIRTHS_5Y),
    # <4h, 4-23h, 1-2d, 3-6d, 7-41d, DK, No PNC, Total, % PNC in 2 days, N women
    TableSpec("9.8", "Timing of first postnatal checkup", 10,
              [Col(8, "postnatal_check_mother_2days", 9)],
              population=_WOMEN_2Y, sex="female", age_group="15-49"),
    # <1h, 1-3h, 4-23h, 1-2d, 3-6d, DK, No PNC, Total, % PNC in 2 days, N births
    TableSpec("9.10", "Timing of first postnatal checkup for the newborn", 10,
              [Col(8, "postnatal_check_newborn_2days", 9)],
              population="Most recent live births in the 2 years preceding the survey"),
    # % with reported weight; among those: <2.5 kg, 2.5+, Total, N; size: very small, smaller,
    # average+, DK, Total, N births
    TableSpec("10.1", "Child's weight and size at birth", 11,
              [Col(1, "low_birth_weight", 4)],
              population="Live births in the 5 years preceding the survey with a reported birth weight"),
    # BCG, DPT1-3, Polio0-3, Measles, all basic, none, % card seen, N
    TableSpec("10.3", "Vaccinations by background characteristics", 13,
              [Col(3, "vaccination_dtp3", 12), Col(8, "vaccination_mcv1", 12),
               Col(9, "fully_vaccinated_basic", 12)],
              population="Children age 12-23 months", age_group="12-23 months"),
    # % ARI symptoms, N children, % care sought from facility/provider, % antibiotics, N with ARI
    TableSpec("10.5", "Prevalence and treatment of symptoms of ARI", 5,
              [Col(2, "ari_care_sought", 4)],
              population="Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # % care sought, ORS packets, RHF, ORS or RHF, incr. fluids, ORT or incr. fluids, Antibiotic,
    # Antimotility, Zinc, IV, Home remedy, No treatment, N with diarrhoea
    TableSpec("10.8", "Diarrhoea treatment", 13,
              [Col(1, "diarrhoea_ors", 12), Col(8, "diarrhoea_zinc", 12)],
              population="Children under age 5 with diarrhoea in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # HAZ: <-3, <-2, mean | WHZ: <-3, <-2, >+2, mean | WAZ: <-3, <-2, >+2, mean | N
    TableSpec("11.1", "Nutritional status of children", 12,
              [Col(1, "stunting", 11), Col(4, "wasting", 11), Col(5, "overweight", 11),
               Col(8, "underweight", 11)],
              population="Children under age 5 (de facto, measured)", age_group="0-59 months"),
    # Not bf, Exclusive, +water, +non-milk, +other milk, +compl. foods, Total, % currently bf,
    # N youngest, % bottle, N all children
    TableSpec("11.3", "Breastfeeding status by age", 11,
              [Col(1, "exclusive_breastfeeding", 8)],
              population="Youngest children under age 2 living with their mother",
              header_end=r"^months\b", default_breakdown=("age", "Age in months")),
    # Any, mild, moderate, severe, N
    TableSpec("11.7", "Prevalence of anaemia in children", 5,
              [Col(0, "anaemia_children", 4)],
              population="Children age 6-59 months tested for anaemia", age_group="6-59 months"),
    TableSpec("11.11", "Prevalence of anaemia in women", 5,
              [Col(0, "anaemia_women", 4)],
              population="Women age 15-49 tested for anaemia", sex="female", age_group="15-49"),
    # % any net, ITN, LLIN; avg any, ITN, LLIN; N hh; % 1 net/2 persons any, ITN, LLIN; N hh
    TableSpec("12.1", "Household possession of mosquito nets", 11,
              [Col(1, "itn_household_ownership", 6)], population="Households"),
    # % any net, % ITN, % LLIN, % ITN or IRS, N children | in hh with ITN: % ITN, N
    TableSpec("12.5", "Use of mosquito nets by children", 7,
              [Col(1, "itn_use_children", 4)],
              population="Children under age 5 who stayed in the household the night before the survey",
              age_group="0-59 months"),
]

# Tables printed beside running prose: keep only words right of the title.
_CLIP = ("8.1", "8.3", "9.2", "10.5", "15.3")
_NOTE_STARTS = ("An asterisk indicates", "Figures in parentheses are based", "ORS = ", "RHF = ",
                "ORT = ", "SDM = ", "LAM = ", "CI: ")


# ---------------------------------------------------------------- page text
def _words(page):
    """(x0, y0, x1, y1, text, dir) per word, built from character boxes."""
    out = []
    for b in page.get_text("rawdict")["blocks"]:
        for ln in b.get("lines", []):
            d = (round(ln["dir"][0]), round(ln["dir"][1]))
            # words run across span boundaries ("Wood/straw" + superscript "3"),
            # as in PyMuPDF's own word list
            chars = [ch for sp in ln["spans"] for ch in sp["chars"]]
            cur: list = []
            for ch in chars + [None]:
                if ch is None or ch["c"].isspace():
                    if cur:
                        out.append((min(c["bbox"][0] for c in cur), min(c["bbox"][1] for c in cur),
                                    max(c["bbox"][2] for c in cur), max(c["bbox"][3] for c in cur),
                                    "".join(c["c"] for c in cur), d))
                    cur = []
                else:
                    cur.append(ch)
    return out


def _group(ws, tol: float = 2.5) -> list[str]:
    """Same line grouping as the engine's page_lines, on (x0, y0, x1, y1, text) tuples."""
    ws = sorted(ws, key=lambda w: ((w[1] + w[3]) / 2, w[0]))
    lines: list[list] = []
    ys: list[float] = []
    for w in ws:
        yc = (w[1] + w[3]) / 2
        if lines and abs(ys[-1] - yc) <= tol:
            lines[-1].append(w)
        else:
            lines.append([w])
            ys.append(yc)
    return [" ".join(w[4] for w in sorted(l, key=lambda w: w[0])) for l in lines]


def _page_text(page) -> list[str]:
    ws = _words(page)
    dirs = collections.Counter(w[5] for w in ws)
    d = dirs.most_common(1)[0][0] if dirs else (1, 0)
    if d == (1, 0):
        lines = page_lines(page)
        for tid in _CLIP:
            rx = re.compile(rf"^Table {re.escape(tid)}\s+[A-Z]")
            if any(rx.match(l) for l in lines):
                hw = [w for w in ws if w[5] == (1, 0)]
                # "Table <id>" pairs; prose mentions sit in the left column, the
                # title is the right-most one
                pairs = [hw[k] for k in range(len(hw) - 1)
                         if hw[k][4] == "Table" and hw[k + 1][4] == tid
                         and abs(hw[k][1] - hw[k + 1][1]) < 2]
                if pairs:
                    t = max(pairs, key=lambda w: (round(w[0]), -w[1]))
                    lines = _group([w for w in hw if w[0] >= t[0] - 1.0 and w[1] >= t[1] - 1.0])
        return lines
    H, W = page.rect.height, page.rect.width
    ws = [w for w in ws if w[5] == d]       # drops the horizontal page furniture
    if d == (0, -1):                        # text runs bottom-to-top
        ws = [(H - w[3], w[0], H - w[1], w[2], w[4]) for w in ws]
    elif d == (0, 1):                       # text runs top-to-bottom
        ws = [(w[1], W - w[2], w[3], W - w[0], w[4]) for w in ws]
    else:
        return page_lines(page)
    return _group(ws)


def _fix(lines: list[str]) -> list[str]:
    out: list[str] = []
    i = 0
    while i < len(lines):
        l = lines[i]
        # footnote marker printed on its own line above the footnote text
        if (re.fullmatch(r"\d{1,2}", l) and i + 1 < len(lines) and re.match(r"[A-Z][a-z]", lines[i + 1])
                and not re.search(r"\d\s+[\d,.()*-]+\s+[\d,.()*-]+$", lines[i + 1])):
            l = l + " " + lines[i + 1]
            i += 1
        if l.startswith(_NOTE_STARTS):
            l = "Note: " + l
        elif l.startswith("(Continued"):
            l = l[1:]
        out.append(l)
        i += 1
    return out


def _pages(path: str) -> list[list[str]]:
    import pymupdf
    pymupdf.TOOLS.mupdf_display_errors(False)
    with pymupdf.open(path) as doc:
        return [_fix(_page_text(p)) for p in doc]


# ---------------------------------------------------------------- one-off tables
def _table_page(pages, table: str, title: str) -> list[str]:
    rx = re.compile(rf"^Table {re.escape(table)}\s+{re.escape(title)}")
    hits = [p for p in pages if sum("...." in l for l in p) < 3 and any(rx.match(l) for l in p)]
    if not hits:
        raise ValueError(f"Table {table} '{title}' not found")
    p = hits[-1]
    return p[next(k for k, l in enumerate(p) if rx.match(l)):]


def _rec(topic, population, value, table, code, slug="total", label="Total", bval="Total",
         unit="percent", lo=None, hi=None, base=None, sex="female", age="15-49") -> dict:
    return {"topic": topic, "population": population, "sex": sex, "age_group": age,
            "breakdown": slug, "breakdown_label": label, "breakdown_value": bval,
            "geography": "Total country", "value": value, "unit": unit, "ci_low": lo,
            "ci_high": hi, "base_n": base, "flag": "", "table_ref": f"Table {table}",
            "series_code": f"T{table}:{code}"}


def _mmr(pages, table: str, title: str) -> dict:
    """'Maternal mortality ratio (MMR)3 438 CI: (368, 507)' - the first such line is this survey's."""
    for l in _table_page(pages, table, title):
        # (a superscript footnote mark can land at the start of the line)
        m = re.match(r"^(?:\d\s+)?Maternal mortality ratio \(MMR\)\d*\s+(\d+)\s+CI:\s*\((\d+),\s*(\d+)\)", l)
        if m:
            v, lo, hi = map(float, m.groups())
            return _rec("maternal_mortality_ratio", "Live births in the 7 years preceding the survey",
                        v, table, "mmr", unit="per_100000_live_births", lo=lo, hi=hi)
    raise ValueError(f"Table {table} MMR line not found")


def _anc4(pages, table: str, title: str) -> list[dict]:
    """ANC visits printed as ROWS by residence (Urban, Rural, Total): the '4+' row."""
    lines = _table_page(pages, table, title)
    n = [float(x.replace(",", "")) for x in
         next(l for l in lines if l.startswith("Number of women ")).split()[-3:]]
    for l in lines:
        m = re.match(r"^4\+\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)$", l)
        if m:
            cols = [("residence", "Residence", "Urban"), ("residence", "Residence", "Rural"),
                    ("total", "Total", "Total")]
            return [_rec("anc_4plus_visits", _WOMEN_5Y, float(m.group(k + 1)), table, f"c{k}",
                         slug, lab, val, base=n[k]) for k, (slug, lab, val) in enumerate(cols)]
    raise ValueError(f"Table {table} '4+' row not found")


def _ebf_under6(recs: list[dict]) -> list[dict]:
    """The breastfeeding table prints every age band to 23 months; 'exclusively
    breastfed' is the EBF indicator only for bands within 0-5 months."""
    return [r for r in recs if r["topic"] != "exclusive_breastfeeding"
            or int(re.split(r"[-–]", r["breakdown_value"])[-1]) <= 5]


def parse(local_path: str):
    pages = _pages(local_path)
    recs = [r for spec in SPECS for r in parse_table(pages, spec, HEADINGS, WRAPPED)]
    recs = (_ebf_under6(recs) + _anc4(pages, "9.2", "Number of antenatal care visits")
            + [_mmr(pages, "15.3", "Maternal mortality")])
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"uganda_dhs_2011": parse}
SOURCE_FILE = ("Uganda", "uganda_dhs_2011_final_report.pdf")
CHECKS = {
    ("stunting", "Children under age 5 (de facto, measured)"): 33.4,
    ("wasting", "Children under age 5 (de facto, measured)"): 4.7,
    ("underweight", "Children under age 5 (de facto, measured)"): 13.8,
    ("contraceptive_prevalence_modern", "Currently married women age 15-49"): 26.0,
    ("fp_demand_satisfied_modern", "Currently married women age 15-49"): 40.5,
    ("skilled_birth_attendance", _BIRTHS_5Y): 58.0,
    ("facility_delivery", _BIRTHS_5Y): 57.4,
    ("vaccination_dtp3", "Children age 12-23 months"): 71.5,
    ("anaemia_children", "Children age 6-59 months tested for anaemia"): 49.3,
    ("anaemia_women", "Women age 15-49 tested for anaemia"): 23.0,
    ("itn_household_ownership", "Households"): 59.8,
    ("anc_4plus_visits", _WOMEN_5Y): 47.6,
    ("maternal_mortality_ratio", "Live births in the 7 years preceding the survey"): 438.0,
}
