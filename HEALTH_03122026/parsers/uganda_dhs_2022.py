"""Uganda DHS 2022 final report (UBOS) -> tidy health rows.

Source: "Uganda Demographic and Health Survey 2022" main report, UBOS's own
file (ubos.org/wp-content/uploads/publications/UDHS-2022-Report.pdf; see
sources/uganda.yaml). Official short name "UDHS 2022" (UDHS-7). UBOS produced
this report itself: ICF stopped providing technical assistance during the
survey (report ch. 1), so there is no DHS Program edition. Fieldwork June -
December 2022, so period = reference_period = 2022.

Geography: the report prints 15 units (Kampala, Buganda, Busoga, Bukedi,
Elgon, Teso, Karamoja, Lango, Acholi, West Nile, Bunyoro, Tooro/Toro, Ankole,
Kigezi; headed "Region", "Sub-region" or "Sub-regions" from table to table).
They are the only geography printed, so all go to `region`. The national row
is printed as "Total" in some tables and "Uganda" in others; both -> total.

NOT IN THIS ROUND: anaemia (no haemoglobin testing), HIV prevalence (no HIV
testing; UPHIA tests instead), health insurance (reported by residence in a
figure only), ORS / zinc (chapter 10 prints only care-seeking for diarrhoea),
household ITN ownership (Table 12.1 prints an "ITN" column of 99.5-100% next to
"any net" of 65-91% and 6.8 ITNs vs 2.5 nets per household - not a usable
ITN-ownership figure), exclusive breastfeeding (Tables 11.6/11.7: status
columns do not add to 100 and "EBF under 6 months" is printed as 94 - not
usable), postnatal/ANC indicators only in the windows the tables state.
ANC 4+ visits is printed by residence only (Table 9.2, as rows).

AS PRINTED: Table 9.1 (ANC) and the LBW column of 10.1 state "live birth(s) in
the 3 years preceding the survey"; those populations are kept as stated.
`_ERRATA` repairs three typesetting slips that would otherwise stop the
engine (a missing "100" Total cell, a wrong heading line, "5.725" for 5,725);
each is listed with its table. No published percentage is altered.

PAGE TEXT: most tables are typeset with ROTATED text (no /Rotate flag), so
`_pages` turns those pages upright before grouping words into lines; the
shared engine (`parse_table`) does the rest.

Column positions below were read off each table's printed header and checked
against a row (comment shows the header order). Indices are 0-based among the
row's numeric columns.
"""
from __future__ import annotations

import collections
import re

from .dhs_report import Col, TableSpec, page_lines, parse_table, to_frame

SURVEY = "Uganda DHS 2022"
REFERENCE_PERIOD = "2022"
PERIOD = "2022"

HEADINGS = {
    "birth size": "size_at_birth",
    "sub-region": "region",
    "sub-regions": "region",
    "subregion": "region",
    "number of living children": "living_children",
    "mother's age at birth": "mother_age",
    "educational level": "education",
    "education level": "education",
    "wealth-quintile": "wealth_quintile",
    "socioeconomic characteristic": "socioeconomic",
}
WRAPPED: set = set()

_WOMEN_3Y = "Women age 15-49 with a live birth in the 3 years preceding the survey (most recent birth)"
_WOMEN_2Y = "Women age 15-49 with a live birth in the 2 years preceding the survey (most recent birth)"
_BIRTHS_2Y = "Live births in the 2 years preceding the survey"

SPECS = [
    # Any, Any modern, F.ster, M.ster, Pill, IUD, Inj, Impl, M.condom, F.condom, EC, SDM, LAM,
    # Other modern, Any trad, Rhythm, Withdrawal, Other, Not using, Total, N
    TableSpec("7. 4", "Current use of contraception according to background", 21,
              [Col(0, "contraceptive_prevalence_any", 20),
               Col(1, "contraceptive_prevalence_modern", 20)],
              population="Currently married women age 15-49", sex="female", age_group="15-49",
              header_end=r"^characteristics\b"),
    # (Table 7.11, printed "Table 7. 1") Unmet (spacing, limiting, total), Met (x3),
    # Demand (x3), N, % satisfied, % satisfied modern
    TableSpec("7. 1", "Need and demand for family planning among currently married", 12,
              [Col(11, "fp_demand_satisfied_modern", 9)],
              population="Currently married women age 15-49", sex="female", age_group="15-49",
              header_end=r"^spacing\b"),
    # NN, PNN, 1q0, 4q1, 5q0 (no CI printed)
    TableSpec("8. 1", "Early childhood mortality rates", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 5-year period indicated", header_end=r"^mortality \(NN\)",
              default_breakdown=("years_preceding_survey", "Years preceding the survey")),
    TableSpec("8. 2", "Early childhood mortality rates according to socioeconomic", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 10-year period preceding the survey",
              header_end=r"^socioeconomic characteristic\b"),
    TableSpec("8. 3", "Early childhood mortality rates according to demographic", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 10-year period preceding the survey",
              paren_flag="based on 250-499 children"),
    # Doctor, Nurse/midwife, Med.asst/nursing aide, TBA/other/relative, No ANC, Total,
    # % skilled, N women
    TableSpec("9. 1", "Antenatal Care", 8,
              [Col(6, "anc_skilled_provider", 7)],
              population=_WOMEN_3Y, sex="female", age_group="15-49", header_end=r"^Doctor Nurse"),
    # Public, Private, Home, Other, Total, % in facility, N births
    TableSpec("9. 5", "Place of delivery", 7,
              [Col(5, "facility_delivery", 6)], population=_BIRTHS_2Y),
    # Doctor, Nurse/midwife, Med.asst/CO, TBA, Relative/other, No one, Total, % skilled, N births
    TableSpec("9. 6", "Assistance during delivery", 9,
              [Col(7, "skilled_birth_attendance", 8)], population=_BIRTHS_2Y),
    # <4h, 4-23h, 1-2d, 3-6d, 7-41d, DK, No PNC, Total, % PNC in 2 days, N women
    TableSpec("9. 8", "Timing of first postnatal check for the mother", 10,
              [Col(8, "postnatal_check_mother_2days", 9)],
              population=_WOMEN_2Y, sex="female", age_group="15-49"),
    # <1h, 1-3h, 4-23h, 1-2d, 3-6d, DK, No PNC, Total, % PNC in 2 days, N births
    TableSpec("9. 10", "Timing of first postnatal check for the newborn", 10,
              [Col(8, "postnatal_check_newborn_2days", 9)],
              population="Most recent live births in the 2 years preceding the survey"),
    # Size: very small, smaller, average+, DK, Total; % with reported weight, N births;
    # % < 2.5 kg, N births with reported weight
    TableSpec("10. 1", "Child", 9,
              [Col(7, "low_birth_weight", 8)],
              population="Live births in the 3 years preceding the survey with a reported birth weight",
              header_end=r"^weight1$"),
    # BCG, DPT-HepB-Hib 1-3, Polio 0-3, PCV 1-3, Rota 1-3, Measles 1, all basic,
    # all age-appropriate, none, N (12-23m) | Measles 2, all age-appropriate, N (24-35m)
    TableSpec("10.3", "Vaccinations by background characteristics", 22,
              [Col(3, "vaccination_dtp3", 18), Col(14, "vaccination_mcv1", 18),
               Col(15, "fully_vaccinated_basic", 18), Col(16, "fully_vaccinated_national", 18)],
              population="Children age 12-23 months", age_group="12-23 months",
              header_end=r"^ations3$"),
    # % ARI symptoms, N children, % care sought, % same/next day, N with ARI
    TableSpec("10. 5", "Prevalence and treatment of symptoms of ARI", 5,
              [Col(2, "ari_care_sought", 4)],
              population="Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey",
              age_group="0-59 months", header_end=r"^or provider2$"),
    # HAZ: <-2, <-3, mean, N | WHZ: <-2, <-3, >+2, mean, N | WAZ: <-2, <-3, mean, N
    TableSpec("11. 1", "Nutritional status of children age 0-59", 13,
              [Col(0, "stunting", 3), Col(4, "wasting", 8), Col(6, "overweight", 8),
               Col(9, "underweight", 12)],
              population="Children under age 5 (de facto, measured)", age_group="0-59 months",
              header_end=r"^\(SD\) children$"),
    # % any net, % ITN, | in hh with ITN: % ITN  (no "Number" columns printed)
    TableSpec("12. 6", "Use of mosquito nets by children", 3,
              [Col(1, "itn_use_children")],
              population="Children under age 5 who stayed in the household the night before the survey",
              age_group="0-59 months"),
]

# Typesetting slips that stop the engine, repaired line-for-line: {table: {printed: repaired}}.
_ERRATA = {
    # 9.8: the 30-39 row omits its Total cell (100); every other row prints it
    "9. 8": {"30-39 39.3 12.2 4.7 0.8 0.2 5.1 37.7 56.2 1,632":
             "30-39 39.3 12.2 4.7 0.8 0.2 5.1 37.7 100 56.2 1,632"},
    # 9.10: the birth-order 7+ row omits its Total cell (100) likewise
    "9. 10": {"7+ 11.0 25.4 10.8 3.8 0.4 0.2 48.5 51.0 965":
              "7+ 11.0 25.4 10.8 3.8 0.4 0.2 48.5 100 51.0 965"},
    # 10.3: Lango's Measles-2 cell (a column not read here) is printed "23t.0"
    "10.3": {"Lango 98.3 97.8 93.2 84.0 95.1 97.6 91.8 81.5 94.3 93.6 84.8 94.4 90.5 10.1 89.0 70.0 7.5 1.7 191 23t.0 3.6 159":
             "Lango 98.3 97.8 93.2 84.0 95.1 97.6 91.8 81.5 94.3 93.6 84.8 94.4 90.5 10.1 89.0 70.0 7.5 1.7 191 23.0 3.6 159"},
    # 10.5: age labels printed as spreadsheet dates ("06-Nov" = 6-11, "Dec-23" = 12-23), and
    # the "Sex" heading set on the 48-59 row's line
    "10. 5": {"06-Nov 7.8 1,583 83.8 39.6 124": "6-11 7.8 1,583 83.8 39.6 124",
              "Dec-23 9.1 2,842 79.9 37.6 258": "12-23 9.1 2,842 79.9 37.6 258",
              "Sex 48-59 5.6 2,280 81.9 48.6 128": "48-59 5.6 2,280 81.9 48.6 128\nSex"},
    # 7.4: the age block is headed "Number of living" (the next block's heading)
    "7. 4": {"Number of living": "Age"},
    # 9.6: Total number of births printed "5.725" (5,725, as in Table 9.5's 5,727 births)
    "9. 6": {"Total 14.1 72.4 1.9 5.2 4.0 2.4 100 88.4 5.725":
             "Total 14.1 72.4 1.9 5.2 4.0 2.4 100 88.4 5,725"},
}
# region names printed two ways ("Tooro" in most tables, "Toro" in 11.1; "kampala" in 9.8)
_REGION_NAMES = {"Toro": "Tooro"}
_CLIP: tuple = ()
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
    after_total = False
    i = 0
    while i < len(lines):
        l = lines[i]
        # footnote marker printed on its own line above the footnote text
        if (re.fullmatch(r"\d{1,2}", l) and i + 1 < len(lines) and re.match(r"[A-Z][a-z]", lines[i + 1])
                and not re.search(r"\d\s+[\d,.()*-]+\s+[\d,.()*-]+$", lines[i + 1])):
            l = l + " " + lines[i + 1]
            i += 1
        if re.fullmatch(r"Uganda(\s+[\d,.()*-]+)+", l):    # national row printed "Uganda"
            l = "Total" + l[len("Uganda"):]
        if l.startswith("Table "):
            after_total = False
        # a dash cell (no cases) is read like a suppressed cell
        if re.search(r"\d", l) and re.search(r"\s-(\s|$)", l):
            l = re.sub(r"(?<=\s)-(?=\s|$)", "*", l)
        if l.startswith(_NOTE_STARTS) or (after_total and len(l) > 90 and not _ROWEND.search(l)):
            # (after a Total row: a footnote whose number mark was not set)
            l = "Note: " + l
        if re.match(r"Total\s", l) and _ROWEND.search(l):
            after_total = True
        elif l.startswith("(Continued"):
            l = l[1:]
        out.append(l)
        i += 1
    # a two-line label centred on its row ("More than" / <numbers> / "secondary"):
    # put both halves in front of the numbers
    k = 1
    while k < len(out) - 1:
        if (_ALLNUM.fullmatch(out[k]) and not re.search(r"\d", out[k - 1])
                and re.fullmatch(r"[a-z][a-z ]*", out[k + 1])):
            out[k - 1:k + 2] = [f"{out[k - 1]} {out[k + 1]} {out[k]}"]
        # a one-token label set just below its row (birth order "1")
        elif _ALLNUM.fullmatch(out[k]) and re.fullmatch(r"[\w+<>-]{1,4}", out[k + 1]):
            out[k:k + 2] = [f"{out[k + 1]} {out[k]}"]
        k += 1
    return out


_ALLNUM = re.compile(r"[\d,.()*-]+(\s+[\d,.()*-]+)+")
_ROWEND = re.compile(r"\d\s+[\d,.()*-]+$")


def _pages(path: str) -> list[list[str]]:
    import pymupdf
    pymupdf.TOOLS.mupdf_display_errors(False)
    with pymupdf.open(path) as doc:
        pages = [_fix(_page_text(p)) for p in doc]
    for p in pages:     # a bare page number as the last line of a rotated page
        while p and re.fullmatch(r"\d{1,3}", p[-1]):
            p.pop()
    return pages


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


def _mmr(pages) -> dict:
    """Table 16.4 wraps the MMR's interval over two lines:
        'CI:(135,2' / 'Maternal mortality ratio (MMR)2 189 42)'  ->  189, CI 135-242."""
    text = " ".join(_table_page(pages, "16. 4", "Maternal mortality ratio"))
    m = re.search(r"CI:\s*\((\d+),\s*(\d*)\s+Maternal mortality ratio \(MMR\)\d?\s+(\d+)\s+(\d*)\)", text)
    if not m:
        raise ValueError("Table 16.4 MMR not found")
    lo, hi, v = float(m.group(1)), float(m.group(2) + m.group(4)), float(m.group(3))
    return _rec("maternal_mortality_ratio", "Live births in the 7 years preceding the survey",
                v, "16.4", "mmr", unit="per_100000_live_births", lo=lo, hi=hi)


def _anc4(pages, table: str, title: str, population: str) -> list[dict]:
    """ANC visits printed as ROWS by residence (Urban, Rural, Total): the '4+' row."""
    lines = _table_page(pages, table, title)
    n = [float(x.replace(",", "")) for x in
         next(l for l in lines if l.startswith("Number of women ")).split()[-3:]]
    for l in lines:
        m = re.match(r"^4\+\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)$", l)
        if m:
            cols = [("residence", "Residence", "Urban"), ("residence", "Residence", "Rural"),
                    ("total", "Total", "Total")]
            return [_rec("anc_4plus_visits", population, float(m.group(k + 1)), table.replace(" ", ""),
                         f"c{k}", slug, lab, val, base=n[k]) for k, (slug, lab, val) in enumerate(cols)]
    raise ValueError(f"Table {table} '4+' row not found")


def _apply_errata(pages: list[list[str]]) -> None:
    for tid, fixes in _ERRATA.items():
        rx = re.compile(rf"^Table {re.escape(tid)}(?![\d.])\s+[A-Z]")
        hits = [p for p in pages if sum("...." in l for l in p) < 3 and any(rx.match(l) for l in p)]
        if not hits:
            raise ValueError(f"erratum table {tid} not found")
        p = hits[-1]
        for old, new in fixes.items():
            if old not in p:
                raise ValueError(f"erratum for Table {tid} no longer matches: {old!r}")
            i = p.index(old)
            p[i:i + 1] = new.split("\n")


def parse(local_path: str):
    pages = _pages(local_path)
    _apply_errata(pages)
    recs = [r for spec in SPECS for r in parse_table(pages, spec, HEADINGS, WRAPPED)]
    for r in recs:      # "Table 7. 4" as printed -> "Table 7.4"
        r["table_ref"] = r["table_ref"].replace(". ", ".")
        r["series_code"] = r["series_code"].replace(". ", ".")
        if r["breakdown"] == "region":
            # names as printed in breakdown_value; one spelling per region in geography
            g = r["breakdown_value"]
            r["geography"] = _REGION_NAMES.get(g, g[:1].upper() + g[1:])
    recs += _anc4(pages, "9. 2", "Number of antenatal care visits", _WOMEN_2Y) + [_mmr(pages)]
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"uganda_dhs_2022": parse}
SOURCE_FILE = ("Uganda", "uganda_dhs_2022_final_report.pdf")
CHECKS = {
    ("stunting", "Children under age 5 (de facto, measured)"): 24.4,
    ("wasting", "Children under age 5 (de facto, measured)"): 3.2,
    ("underweight", "Children under age 5 (de facto, measured)"): 9.7,
    ("contraceptive_prevalence_modern", "Currently married women age 15-49"): 38.3,
    ("fp_demand_satisfied_modern", "Currently married women age 15-49"): 57.8,
    ("skilled_birth_attendance", _BIRTHS_2Y): 88.4,
    ("facility_delivery", _BIRTHS_2Y): 86.4,
    ("vaccination_dtp3", "Children age 12-23 months"): 79.4,
    ("fully_vaccinated_basic", "Children age 12-23 months"): 62.5,
    ("ari_care_sought", "Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey"): 83.7,
    ("anc_4plus_visits", _WOMEN_2Y): 67.8,
    ("maternal_mortality_ratio", "Live births in the 7 years preceding the survey"): 189.0,
}
