"""Tanzania DHS 2004-05 final report (NBS, with ORC Macro) -> tidy health rows.

Official name: "Tanzania Demographic and Health Survey 2004-05" (2004-05 TDHS,
DHS-4), implemented by the National Bureau of Statistics (NBS) in
collaboration with the Office of the Chief Government Statistician (OCGS)
Zanzibar and the Ministry of Health; ORC Macro (MEASURE DHS+) technical
assistance. Source: the report as served by OCGS Zanzibar, the co-implementing
statistics office (ocgs.go.tz/php/ReportOCGS/2004-05 TDHS.pdf, via its Wayback
`id_` capture of 2018-11-26; byte-identical in size to the published FR173).
NBS's own site holds the report only as separate chapter files
(nbs.go.tz/DHS/Chapter*.pdf, 2006). See sources/tanzania_dhs_2004.yaml.
Fieldwork October 2004 - February 2005 -> period 2004, reference_period
"2004/05".

Breakdowns as printed (as in tanzania_dhs_2009): residence; Mainland/Zanzibar
(Mainland, its "Total urban" / "Dar es Salaam" / "Other urban" / "Total rural"
sub-rows, Zanzibar, Unguja, Pemba -> `mainland_zanzibar`); 7 Mainland zones
-> `zone`; 26 regions (21 Mainland + 5 Zanzibar) -> `region`; education,
wealth, age, ...

DHS-4 layout, handled by the specs:
* Tables 9.1 (ANC provider), 9.5 (place of delivery) and 9.6 (assistance at
  delivery) print distributions only, with no "skilled" / "health facility"
  column: those topics are not emitted (never derived); birth weight (9.7)
  is a share of ALL births (most not weighed): not emitted;
* ANC 4+ (Table 9.2) is printed by Mainland urban / rural / total, Zanzibar
  and Total: read by `_anc4` from the "4+" and "Number of women" rows;
* the mother's postnatal check (Table 9.8, "0-2 days after delivery") is for
  the last birth in the 5 years that occurred OUTSIDE a health facility;
* breastfeeding (Table 11.2): the "<6" months row is the national exclusive
  breastfeeding figure (-> total), the "<2", "2-3", "4-5" rows the age
  breakdown;
* anthropometry (Table 11.11) uses the NCHS/CDC/WHO reference (DHS-4), no
  weight-for-height > +2 SD column (no overweight); mean Z-scores printed in
  parentheses are not read;
* MMR 578 per 100,000 live births for the 10 years before the survey (Table
  14.3), 95% CI 466-690 from the chapter text.

NOT IN THIS ROUND: ANC from a skilled provider, skilled birth attendance,
facility delivery, low birth weight (see above); demand satisfied by modern
methods (Table 7.3: any method only); ARI care sought (Table 9.15 is for
children with ARI AND/OR fever); zinc / ORS+zinc (no column); HIV prevalence
(no testing; the 2003-04 THIS is a separate survey); newborn PNC; ANC 8+;
fully vaccinated by national schedule; health insurance.
"""
from __future__ import annotations

import collections
import re

from .dhs_report import Col, TableSpec, parse_table, to_frame

SURVEY = "Tanzania DHS 2004"
REFERENCE_PERIOD = "2004/05"
PERIOD = "2004"

HEADINGS = {
    "mainland/zanzibar": "mainland_zanzibar",
    "mainland/ zanzibar": "mainland_zanzibar",
    "zone": "zone",
    "age in years": "age",
    "birth size": "size_at_birth",
    "type of diarrhoea": "diarrhoea_type",
    "mother's age at birth": "mother_age",
    "mother's status": "mother_interview_status",
    "pregnancy/breastfeeding status": "maternity_status",
}
WRAPPED = {"kaskazini", "southern", "south west", "primary", "religious/", "average or",
           "dar es", "not interviewed, and", "not interviewed, but", "normal (bmi",
           "overweight/obese", "zanzibar", "does not smoke",
           "mother not interviewed", "mother not interviewed and", "mother not interviewed but"}

_F = dict(sex="female", age_group="15-49")
_CMW = "Currently married women age 15-49"
_W5 = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_PNC = ("Women age 15-49 with a non-institutional live birth in the 5 years preceding the survey "
        "(most recent non-institutional birth)")
_CH1223 = "Children age 12-23 months"
_DIAR = "Children under age 5 with diarrhoea in the 2 weeks preceding the survey"
_EBF = "Youngest children age 0-5 months living with their mother"
_EBF_ALL = "Youngest children under age 3 living with their mother"
_NUT = "Children under age 5 (de facto, measured)"
_AN_C = "Children age 6-59 months tested for anaemia"
_AN_W = "Women age 15-49 tested for anaemia"
_HH = "Households"
_ITN_CH = "Children under age 5 who stayed in the household the night before the survey"
_MMR_POP = "Live births in the 10 years preceding the survey"
_NMR = [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")]
_EXPO = "based on 250-499 unweighted months of exposure"

SPECS = [
    # Any, any modern, F.ster, pill, IUD, inj, implants, condom, LAM, any trad, periodic,
    # withdrawal, folk, not using, Total, N
    TableSpec("5.5", "Current use of contraception by background", 16,
              [Col(0, "contraceptive_prevalence_any", 15),
               Col(1, "contraceptive_prevalence_modern", 15)], population=_CMW, **_F),
    # NN, PNN, 1q0, 4q1, 5q0
    TableSpec("8.1", "Early childhood mortality rates", 5, _NMR,
              population="Births in the 5-year period indicated", header_end=r"^the survey\b",
              default_breakdown=("years_preceding_survey", "Years preceding the survey")),
    TableSpec("8.2", "Early childhood mortality rates by background", 5, _NMR,
              population="Births in the 10-year period preceding the survey", paren_flag=_EXPO),
    TableSpec("8.3", "Early childhood mortality rates by demographic", 5, _NMR,
              population="Births in the 10-year period preceding the survey", paren_flag=_EXPO),
    # 0-2 days, 3-6 days, 7-41 days, DK, none, Total, N women
    TableSpec("9.8", "Postnatal care by background", 7,
              [Col(0, "postnatal_check_mother_2days", 6)], population=_PNC, **_F),
    # BCG, DPT-HB 1-3, polio 0-3, measles, all, none, % card, N
    TableSpec("9.13", "Vaccinations by background", 13,
              [Col(3, "vaccination_dtp3", 12), Col(8, "vaccination_mcv1", 12),
               Col(9, "fully_vaccinated_basic", 12)], population=_CH1223, age_group="12-23 months"),
    # % provider, ORS, RHF, ORS or RHF, incr., ORS/RHF/incr., pill/syrup, injection, IV,
    # home remedy, none, N
    TableSpec("9.19", "Diarrhoea treatment", 12, [Col(1, "diarrhoea_ors", 11)],
              population=_DIAR, age_group="0-59 months"),
    # any: %>=1, %>1, avg | ever-treated: x3 | ITN: %>=1, %>1, avg | N households
    TableSpec("10.1", "Household possession of mosquito nets", 10,
              [Col(6, "itn_household_ownership", 9)], population=_HH),
    # % any net, % ever-treated, % ITN, N children
    TableSpec("10.2", "Use of mosquito nets by children", 4, [Col(2, "itn_use_children", 3)],
              population=_ITN_CH, age_group="0-59 months"),
    # Not bf, excl., +water, +water-based, +other milk, +compl., Total, N, % bottle, N
    TableSpec("11.2", "Breastfeeding status by age", 10, [Col(1, "exclusive_breastfeeding", 7)],
              population=_EBF_ALL, header_end=r"^months\b",
              default_breakdown=("age", "Age in months")),
    # Any, mild, moderate, severe, N
    TableSpec("11.9", "Prevalence of anaemia in children", 5, [Col(0, "anaemia_children", 4)],
              population=_AN_C, age_group="6-59 months"),
    TableSpec("11.10", "Prevalence of anaemia in women", 5, [Col(0, "anaemia_women", 4)],
              population=_AN_W, **_F),
    # HAZ <-3, <-2, mean | WHZ <-3, <-2, mean | WAZ <-3, <-2, mean | N   (NCHS reference)
    TableSpec("11.11", "Nutritional status of children", 10,
              [Col(1, "stunting", 9), Col(4, "wasting", 9), Col(7, "underweight", 9)],
              population=_NUT, age_group="0-59 months"),
]

_CLIP: tuple = ()

# ------------------------------------------------------------ page reading
def _words(page):
    """(x0, y0, x1, y1, text, dir) per word, built from character boxes."""
    out = []
    for b in page.get_text("rawdict")["blocks"]:
        for ln in b.get("lines", []):
            d = (round(ln["dir"][0]), round(ln["dir"][1]))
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
    """Lines in the page's dominant text direction (rotated tables read
    upright); on a horizontal page holding a table listed in _CLIP, only the
    table's column (right of and below its title) is kept."""
    ws = _words(page)
    dirs = collections.Counter(w[5] for w in ws)
    d = dirs.most_common(1)[0][0] if dirs else (1, 0)
    if d == (1, 0):
        hw = [w for w in ws if w[5] == (1, 0)]
        lines = _group(hw)
        for tid in _CLIP:
            rx = re.compile(rf"(?:^|\s)Table {re.escape(tid)}(?:\s+[A-Z]|$)")
            if any(rx.search(l) for l in lines):
                pairs = [hw[k] for k in range(len(hw) - 1)
                         if hw[k][4] == "Table" and hw[k + 1][4] == tid
                         and abs(hw[k][1] - hw[k + 1][1]) < 2]
                if pairs:
                    t = max(pairs, key=lambda w: (round(w[0]), -w[1]))
                    lines = _group([w for w in hw if w[0] >= t[0] - 1.0 and w[1] >= t[1] - 1.0])
        return lines
    H, W = page.rect.height, page.rect.width
    ws = [w for w in ws if w[5] == d]
    if d == (0, -1):                        # text runs bottom-to-top
        ws = [(H - w[3], w[0], H - w[1], w[2], w[4]) for w in ws]
    elif d == (0, 1):                       # text runs top-to-bottom
        ws = [(w[1], W - w[2], w[3], W - w[0], w[4]) for w in ws]
    else:
        return _group([w for w in ws if w[5] == (1, 0)])
    return _group(ws)


_STOP = {"the", "of", "and", "in", "to", "is", "a", "that", "for", "with", "are", "was", "by",
         "than", "as", "were", "who", "have", "has", "this", "from"}


def _prose(s: str) -> bool:
    """A running-text line: 9+ words, 4+ distinct stop words, no trailing figures."""
    w = s.split()
    return (len(w) >= 9 and not s.startswith("Table ")
            and len({t.lower().strip(",.;:()") for t in w} & _STOP) >= 4
            and not re.search(r"\d\s+[\d.,()*]+$", s))


def _prep(lines: list[str]) -> list[str]:
    """Rule lines, lone footnote digits and margin bars dropped; "(Continued)"
    and "Table x.y, continued:" normalised; a "(in months)" line joined to its
    heading; "Total includes ...", abbreviation legends ("ORS = ..."),
    numbered all-caps section headings and running text end a table."""
    new: list[str] = []
    foot = False
    for s in lines:
        s = s.strip().replace("–", "-").replace("’", "'")
        if re.fullmatch(r"\d", s):
            foot = True                       # a footnote's marker printed on its own line
            continue
        if not s or re.fullmatch(r"[_\-—�│|•\s]+", s):
            continue
        if foot and re.match(r"[A-Z][a-z]", s) and not re.search(r"\d\s+[\d.,()*]+$", s):
            s = "Note: " + s
        foot = False
        if re.search(r"\d$", s):
            s = re.sub(r"(?<=[\d)*] )-(?= )", "na", s)   # "-" = not applicable, in a data row
        s = re.sub(r"^(Table \d+(?:\.\d+)+):", r"\1", s)
        s = re.sub(r"\s+\)", ")", s)
        if re.fullmatch(r"\(?Continued\W*\)?", s, re.I):
            s = "Continued..."
        s = re.sub(r"^(Table \d+(?:\.\d+)+),? [Cc]ontinued:?", r"\1 Continued", s)
        if re.fullmatch(r"\([a-z ]+\)", s) and new and not re.search(r"\d", new[-1]):
            new[-1] += " " + s
            continue
        if (re.match(r"^\d+\.\d+(\.\d+)? [A-Z][A-Z ,]{3,}$", s) or s.startswith("Total includes ")
                or re.match(r"^[A-Z][A-Za-z]{1,5} = \S", s) or _prose(s)):
            s = "Note: " + s
        if (re.match(r"^\d+\.\d+(?: [\d.,()*na]+)+$", s) and new
                and not re.search(r"\d", new[-1]) and len(new[-1].split()) <= 4
                and not new[-1].startswith(("Note", "Table"))):
            new[-1] += " " + s            # figures printed a line below their label
            continue
        new.append(s)
    return new


def _pages(path: str) -> list[list[str]]:
    import pymupdf
    pymupdf.TOOLS.mupdf_display_errors(False)
    with pymupdf.open(path) as doc:
        return [_prep(_page_text(p)) for p in doc]


# ------------------------------------------------------------ helpers
def _rec(topic, population, value, table, code, slug="total", label="Total", bval="Total",
         unit="percent", lo=None, hi=None, base=None, sex="female", age="15-49") -> dict:
    return {"topic": topic, "population": population, "sex": sex, "age_group": age,
            "breakdown": slug, "breakdown_label": label, "breakdown_value": bval,
            "geography": "Total country", "value": value, "unit": unit, "ci_low": lo,
            "ci_high": hi, "base_n": base, "flag": "", "table_ref": f"Table {table}",
            "series_code": f"T{table}:{code}"}


def _table_page(pages, table: str, title: str) -> list[str]:
    rx = re.compile(rf"(?:^|\s)Table {re.escape(table)}\s+{re.escape(title)}")
    hits = [p for p in pages if sum(("...." in l or ". . . ." in l) for l in p) < 3
            and any(rx.search(l) for l in p)]
    if not hits:
        raise ValueError(f"Table {table} '{title}' not found")
    p = hits[-1]
    return p[next(k for k, l in enumerate(p) if rx.search(l)):]

def _anc4(pages) -> list[dict]:
    """Table 9.2, printed by residence: columns Mainland urban, Mainland rural,
    Mainland total, Zanzibar, Total; the "4+" row is ANC 4+ visits."""
    lines = _table_page(pages, "9.2", "Number of antenatal care visits")
    n = [float(x.replace(",", "")) for x in
         next(l for l in lines if l.startswith("Number of women ")).split()[-5:]]
    v = next(l for l in lines if re.match(r"^4\+(?:\s+\d+\.\d){5}$", l)).split()[1:]
    names = ["Mainland urban", "Mainland rural", "Mainland", "Zanzibar", "Total"]
    return [_rec("anc_4plus_visits", _W5, float(x), "9.2", f"c{i}",
                 "total" if nm == "Total" else "mainland_zanzibar",
                 "Total" if nm == "Total" else "Mainland/Zanzibar", nm, base=b)
            for i, (x, b, nm) in enumerate(zip(v, n, names))]


def _mmr(pages) -> list[dict]:
    """Table 14.3 'Maternal mortality ratio2 578'; CI from the chapter text."""
    val = ci = None
    for l in _table_page(pages, "14.3", "Maternal mortality"):
        m = re.match(r"^Maternal mortality ratio\d?\s+(\d+)\w?$", l)
        if m and val is None:
            val = float(m.group(1))
    for p in pages:
        for l in p:
            m = re.search(r"confidence interval for the 2004-05 rate of \d+ is (\d+)-(\d+)", l)
            if m:
                ci = (float(m.group(1)), float(m.group(2)))
    if val is None or ci is None:
        raise ValueError(f"Table 14.3: MMR not found ({val}, {ci})")
    return [_rec("maternal_mortality_ratio", _MMR_POP, val, "14.3", "MMR",
                 unit="per_100000_live_births", lo=ci[0], hi=ci[1])]


_EBF_AGES = {"<2", "2-3", "4-5"}


def _fix(spec, rows):
    out = []
    for r in rows:
        v = r["breakdown_value"]
        if v == "Dar Es Salaam":
            r["breakdown_value"] = v = "Dar es Salaam"
            if r["breakdown"] == "region":
                r["geography"] = v
        if spec.table == "8.1":
            r["breakdown_value"] = v.split()[0]
        if spec.table == "11.2":
            if v == "<6":
                r.update(population=_EBF, breakdown="total", breakdown_label="Total",
                         breakdown_value="Total", age_group="0-5 months")
            elif v not in _EBF_AGES:
                continue
        out.append(r)
    return out


def parse(local_path: str):
    pages = _pages(local_path)
    recs = []
    for spec in SPECS:
        recs.extend(_fix(spec, parse_table(pages, spec, HEADINGS, WRAPPED)))
    recs += _anc4(pages) + _mmr(pages)
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"tanzania_dhs_2004": parse}
SOURCE_FILE = ("Tanzania", "tanzania_dhs_2004_05_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_any", _CMW): 26.4,
    ("contraceptive_prevalence_modern", _CMW): 20.0,
    ("anc_4plus_visits", _W5): 61.5,
    ("vaccination_dtp3", _CH1223): 85.9,
    ("fully_vaccinated_basic", _CH1223): 71.1,
    ("diarrhoea_ors", _DIAR): 53.9,
    ("exclusive_breastfeeding", _EBF): 41.3,
    ("stunting", _NUT): 37.7,
    ("anaemia_children", _AN_C): 71.8,
    ("anaemia_women", _AN_W): 48.4,
    ("itn_household_ownership", _HH): 22.6,
    ("itn_use_children", _ITN_CH): 16.0,
    ("postnatal_check_mother_2days", _PNC): 13.4,
    ("wasting", _NUT): 3.0,
    ("underweight", _NUT): 21.8,
    ("maternal_mortality_ratio", _MMR_POP): 578.0,
}
