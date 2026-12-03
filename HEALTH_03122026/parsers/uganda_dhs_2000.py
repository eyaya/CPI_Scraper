"""Uganda DHS 2000-01 final report (UBOS, with ORC Macro) -> tidy health rows.

Official name: "Uganda Demographic and Health Survey 2000-2001" (2000-2001
UDHS, DHS-4), implemented by the Uganda Bureau of Statistics (UBOS) with the
Ministry of Health; ORC Macro (MEASURE DHS+) technical assistance. Source:
UBOS's own file (ubos.org/wp-content/uploads/publications/03_2018Uganda_DHS_
2000-01_Final_Report.pdf, live Nov 2026; earlier at ubos.org/onlinefiles/
uploads/ubos/pdf documents/Uganda DHS 2000-01 Final Report.pdf). See
sources/uganda_dhs_2000.yaml. Fieldwork September 2000 - March 2001 ->
period 2000, reference_period "2000/01". The survey excluded 4 districts of
the North (Kitgum, Gulu, Pader) and Bundibugyo for insecurity.

Geography: the 4 regions (Central, Eastern, Northern, Western) -> `region`.
(Table 5.5 prints "Northen": kept as printed.)

DHS-4 layout, handled by the specs:
* pages are read in the text's own orientation (`_page_lines`), so the
  rotated wide tables (5.5, 9.19) read upright;
* ANC 4+ (Table 9.2) is printed for the nation only: `_anc4` reads the "4+"
  row and the table's "Total <number of women>" row;
* the mother's postnatal check (Table 9.9) is for the most recent
  NON-INSTITUTIONAL birth in the 5 years ("within 2 days of delivery");
* breastfeeding (Table 10.2): the "<6" months row is the national exclusive
  breastfeeding figure (-> total) and the "<2", "2-3", "4-5" rows are the
  age breakdown;
* anthropometry (Table 10.10) uses the NCHS/CDC/WHO reference (DHS-4), no
  weight-for-height > +2 SD column (no overweight); children of interviewed
  mothers by background, plus the "children with noninterviewed mothers" and
  "all children" lines;
* MMR 505 per 100,000 live births for the 10 years before the survey, printed
  in the chapter text beside Table 12.3 (the table prints rates only); no CI.

NOT IN THIS ROUND: ANC from a skilled provider and skilled birth attendance
(Tables 9.1 / 9.7 print distributions only, no skilled column; never
derived); low birth weight (Table 9.8 prints it as a share of all births, most
not weighed); demand satisfied by modern methods (Table 7.3: any method only);
ARI care sought (Table 9.14 is for children with ARI AND/OR fever); ITN
ownership and use (Table 9.23 prints any mosquito net only; insecticide
treatment only for nets used by children, Table 9.24); anaemia (Tables
10.12-10.13 print the severe / moderate / mild / not anaemic distribution
with no "any anaemia" column; never derived); HIV prevalence (no testing in
the 2000-01 UDHS); zinc, ORS+zinc, newborn PNC, ANC 8+, fully vaccinated by
national schedule, health insurance (not tabulated).
"""
from __future__ import annotations

import re

from .dhs_report import Col, TableSpec, parse_table, to_frame

SURVEY = "Uganda DHS 2000"
REFERENCE_PERIOD = "2000/01"
PERIOD = "2000"

HEADINGS = {
    "child's age": "age",
    "child's age (in months)": "age",
    "sex of child": "sex",
    "birth interval in months": "birth_interval",
    "mother's education": "education",
    "children with noninterviewed mothers": "mother_interview_status",
    "number of living children": "living_children",
    "dish/crehp districts": "project_districts",
    "dish districts": "project_districts",
    "wealth index quintile": "wealth_quintile",
    "previous birth interval (years)": "birth_interval",
    "birth size": "size_at_birth",
    "number of antenatal care visits": "anc_visits",
    "children of non- interviewed mothers": "mother_interview_status",
}
WRAPPED = {"secondary", "mother not interviewed", "don't know/", "ii masaka, rakai,", "ii masaka, rakai, and",
           "ii masaka, rakai and", "iii luwero, masindi, and", "iii luwero, masindi and",
           "crehp (kisoro, kabale,", "i mbarara and", "iii luwero, masindi",
           "children of", "mother not living in", "mother living in"}

_F = dict(sex="female", age_group="15-49")
_CMW = "Currently married women age 15-49"
_W5 = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_PNC = ("Women age 15-49 with a non-institutional live birth in the 5 years preceding the survey "
        "(most recent non-institutional birth)")
_B5 = "Live births in the 5 years preceding the survey"
_CH1223 = "Children age 12-23 months"
_DIAR = "Children under age 5 with diarrhoea in the 2 weeks preceding the survey"
_EBF = "Youngest children age 0-5 months living with their mother"
_EBF_ALL = "Youngest children under age 3 living with their mother"
_NUT = "Children under age 5 (de facto, measured)"
_MMR_POP = "Live births in the 10 years preceding the survey"
_NMR = [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")]
_EXPO = "based on 250-499 unweighted months of exposure"

SPECS = [
    # Any, any modern, pill, IUD, inj, foam, M.condom, F.steril, M.steril, implant, LAM,
    # any trad, periodic, withdrawal, folk, not using, Total, N
    TableSpec("5.5", "Current use of contraception by background", 18,
              [Col(0, "contraceptive_prevalence_any", 17),
               Col(1, "contraceptive_prevalence_modern", 17)], population=_CMW, **_F),
    # NN, PNN, 1q0, 4q1, 5q0
    TableSpec("8.1", "Early childhood mortality rates", 5, _NMR,
              population="Births in the 5-year period indicated", header_end=r"^the survey\b",
              default_breakdown=("years_preceding_survey", "Years preceding the survey")),
    TableSpec("8.2", "Early childhood mortality by socioeconomic", 5, _NMR,
              population="Births in the 10-year period preceding the survey",
              header_end=r"^characteristic\b", paren_flag=_EXPO),
    TableSpec("8.3", "Early childhood mortality by demographic", 5, _NMR,
              population="Births in the 10-year period preceding the survey",
              header_end=r"^characteristic\b", paren_flag=_EXPO),
    # Health facility, home, other, missing, Total, N births
    TableSpec("9.6", "Place of delivery", 6, [Col(0, "facility_delivery", 5)], population=_B5),
    # Within 2 days, 3-7, 8-28, 29-41 days, none, Total, N
    TableSpec("9.9", "Postnatal care by background", 7,
              [Col(0, "postnatal_check_mother_2days", 6)], population=_PNC, **_F),
    # BCG, DPT1-3, polio 0-3, measles, all, none, % card, N
    TableSpec("9.12", "Vaccinations by background", 13,
              [Col(3, "vaccination_dtp3", 12), Col(8, "vaccination_mcv1", 12),
               Col(9, "fully_vaccinated_basic", 12)], population=_CH1223, age_group="12-23 months"),
    # % to provider, ORS, RHF, ORS or RHF, incr. fluids, ORS/RHF/incr., tablet/syrup, injection,
    # IV, home remedy, none, missing, N
    TableSpec("9.19", "Diarrhoea treatment", 13, [Col(1, "diarrhoea_ors", 12)],
              population=_DIAR, age_group="0-59 months"),
    # Not bf, excl., +water, +water-based, +milk, +compl., DK, Total, N, % bottle, N
    TableSpec("10.2", "Breastfeeding status by child", 11, [Col(1, "exclusive_breastfeeding", 8)],
              population=_EBF_ALL, header_end=r"^in months\b",
              default_breakdown=("age", "Age in months")),
    # HAZ <-3, <-2, mean | WHZ <-3, <-2, mean | WAZ <-3, <-2, mean | N   (NCHS reference)
    TableSpec("10.10", "Nutritional status of children", 10,
              [Col(1, "stunting", 9), Col(4, "wasting", 9), Col(7, "underweight", 9)],
              population=_NUT, age_group="0-59 months"),
]


# ------------------------------------------------------------ page reading
def _xform(d, b):
    x0, y0, x1, y1 = b
    if d == (1, 0):
        return x0, y0, x1, y1
    if d == (0, -1):
        return -y1, x0, -y0, x1
    if d == (0, 1):
        return y0, -x1, y1, -x0
    return None


def _page_lines(page, tol: float = 2.5) -> list[str]:
    """Lines in the page's dominant text direction (rotated tables read upright)."""
    lines = [(tuple(round(v) for v in l["dir"]), l)
             for b in page.get_text("rawdict")["blocks"] for l in b.get("lines", [])]
    if not lines:
        return []
    counts: dict = {}
    for d, _ in lines:
        counts[d] = counts.get(d, 0) + 1
    dom = max(counts, key=counts.get)
    words = []
    for d, l in lines:
        if d != dom or _xform(d, (0, 0, 0, 0)) is None:
            continue
        cur: list = []

        def flush():
            if cur:
                bs = [_xform(d, c["bbox"]) for c in cur]
                words.append((min(b[0] for b in bs), min(b[1] for b in bs),
                              max(b[2] for b in bs), max(b[3] for b in bs),
                              "".join(c["c"] for c in cur)))
                cur.clear()
        for s in l["spans"]:
            for c in s["chars"]:
                if c["c"].isspace():
                    flush()
                else:
                    cur.append(c)
        flush()
    words.sort(key=lambda w: ((w[1] + w[3]) / 2, w[0]))
    out: list[list] = []
    ys: list[float] = []
    for w in words:
        yc = (w[1] + w[3]) / 2
        if out and abs(ys[-1] - yc) <= tol:
            out[-1].append(w)
        else:
            out.append([w])
            ys.append(yc)
    return [" ".join(w[4] for w in sorted(l, key=lambda w: w[0])) for l in out]


_STOP = {"the", "of", "and", "in", "to", "is", "a", "that", "for", "with", "are", "was", "by",
         "than", "as", "were", "who", "have", "has", "this", "from"}


def _prose(s: str) -> bool:
    """A running-text line: 9+ words, 4+ of them stop words, no trailing figures."""
    w = s.split()
    return (len(w) >= 9 and not s.startswith("Table ")
            and sum(t.lower().strip(",.;:()") in _STOP for t in w) >= 4
            and not re.search(r"\d\s+[\d.,()]+$", s))


def _prep(pages):
    """Rule lines and lone footnote digits dropped; "Total includes ...",
    numbered all-caps section headings and running-text lines (9+ words, no
    trailing figures) end a table."""
    out = []
    for p in pages:
        new = []
        for s in p:
            s = s.strip()
            if not s or re.fullmatch(r"[_–—\- ]+", s) or re.fullmatch(r"\d", s):
                continue
            if re.fullmatch(r"\([a-z ]+\)", s) and new and not re.search(r"\d", new[-1]):
                new[-1] += " " + s                # "Child's age" / "(in months)"
                continue
            if (re.match(r"^\d+\.\d+(\.\d+)? [A-Z][A-Z ,]{3,}$", s) or s.startswith("Total includes ")
                    or re.match(r"^[A-Z]{2,5} = [A-Z]", s)
                    or _prose(s)):
                s = "Note: " + s                  # running text below a table ends it
            new.append(s)
        out.append(_realign(new))
    return out


_NUMS = re.compile(r"^\d+\.\d+(?: [\d.,()*]+)+$")        # figures only, first one a decimal
_ROW = re.compile(r"^(\D.*?) ((?:[\d.,()*]+ ?)+)$")


def _realign(lines: list[str]) -> list[str]:
    """Figures printed a line below their label (text-layer baseline drift):
    * "<figures>" then "Total" -> "Total <figures>";
    * "No education" / "Primary <f1>" / "Secondary+ <f2>" / "<f3>" -> each
      label gets the next line's figures (Table 9.6)."""
    out = list(lines)
    i = 0
    while i < len(out):
        if _NUMS.match(out[i]):
            if i + 1 < len(out) and out[i + 1] == "Total":
                out[i] = "Total " + out[i]
                del out[i + 1]
            else:
                j = i - 1
                while j >= 0 and _ROW.match(out[j]):
                    j -= 1
                if 0 <= j < i - 1 and not re.search(r"\d", out[j]) and len(out[j].split()) <= 3:
                    labels = [out[j]] + [_ROW.match(out[k]).group(1) for k in range(j + 1, i)]
                    figs = [_ROW.match(out[k]).group(2) for k in range(j + 1, i)] + [out[i]]
                    out[j:i + 1] = [f"{a} {b}" for a, b in zip(labels, figs)]
                    i = j + len(labels) - 1
        i += 1
    return out


def _read_pages(path: str) -> list[list[str]]:
    import pymupdf
    pymupdf.TOOLS.mupdf_display_errors(False)
    with pymupdf.open(path) as doc:
        return _prep([_page_lines(p) for p in doc])


# ------------------------------------------------------------ special tables
def _rec(topic, population, value, table, code, unit="percent", base=None, lo=None, hi=None):
    return {"topic": topic, "population": population, "sex": "female", "age_group": "15-49",
            "breakdown": "total", "breakdown_label": "Total", "breakdown_value": "Total",
            "geography": "Total country", "value": value, "unit": unit, "ci_low": lo,
            "ci_high": hi, "base_n": base, "flag": "", "table_ref": f"Table {table}",
            "series_code": f"T{table}:{code}"}


def _table_page(pages, table: str, title: str) -> list[str]:
    rx = re.compile(rf"^Table {re.escape(table)}\s+{re.escape(title)}")
    hits = [p for p in pages if sum(". . . ." in l or "...." in l for l in p) < 3
            and any(rx.match(l) for l in p)]
    if not hits:
        raise ValueError(f"Table {table} '{title}' not found")
    p = hits[-1]
    return p[next(k for k, l in enumerate(p) if rx.match(l)):]


def _anc4(pages) -> list[dict]:
    """Table 9.2 (national only): the '4+' row and the 'Total <N women>' row."""
    lines = _table_page(pages, "9.2", "Number of antenatal care visits")
    v = n = None
    for l in lines:
        m = re.match(r"^4\+\s+(\d+\.\d)$", l)
        if m and v is None:
            v = float(m.group(1))
        m = re.match(r"^Total\s+(\d{1,3}(?:,\d{3})+|\d{3,})$", l)
        if m and n is None:
            n = float(m.group(1).replace(",", ""))
    if v is None or n is None:
        raise ValueError(f"Table 9.2: 4+ row not found ({v}, {n})")
    return [_rec("anc_4plus_visits", _W5, v, "9.2", "4+", base=n)]


def _mmr(pages) -> list[dict]:
    """'... maternal mortality ratio is estimated to be 505 maternal deaths per
    100,000 live births applicable to the ten-year period' (text beside Table 12.3)."""
    for l in (l for p in pages if any(x.startswith("Table 12.3 Maternal mortality rates") for x in p)
              for l in p):
        m = re.match(r"^mortality ratio is estimated to be (\d+) maternal$", l)
        if m:
            return [_rec("maternal_mortality_ratio", _MMR_POP, float(m.group(1)), "12.3", "MMR",
                         unit="per_100000_live_births")]
    raise ValueError("Table 12.3: MMR text not found")


_EBF_AGES = {"<2", "2-3", "4-5"}


def _fix(spec, rows):
    out = []
    for r in rows:
        v = r["breakdown_value"]
        if spec.table == "8.1":
            r["breakdown_value"] = v.split()[0]
        if v == "Children of interviewed mothers":
            r.update(breakdown="mother_interview_status", breakdown_label="Mother's interview status")
        if spec.table == "10.2":
            if v == "<6":
                r.update(population=_EBF, breakdown="total", breakdown_label="Total",
                         breakdown_value="Total", age_group="0-5 months")
            elif v not in _EBF_AGES:
                continue
        out.append(r)
    return out


def parse(local_path: str):
    pages = _read_pages(local_path)
    recs = []
    for spec in SPECS:
        recs.extend(_fix(spec, parse_table(pages, spec, HEADINGS, WRAPPED)))
    recs += _anc4(pages) + _mmr(pages)
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"uganda_dhs_2000": parse}
SOURCE_FILE = ("Uganda", "uganda_dhs_2000_01_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_any", _CMW): 22.8,
    ("contraceptive_prevalence_modern", _CMW): 18.2,
    ("anc_4plus_visits", _W5): 41.9,
    ("facility_delivery", _B5): 36.6,
    ("postnatal_check_mother_2days", _PNC): 5.8,
    ("vaccination_dtp3", _CH1223): 46.1,
    ("vaccination_mcv1", _CH1223): 56.8,
    ("fully_vaccinated_basic", _CH1223): 36.7,
    ("diarrhoea_ors", _DIAR): 33.5,
    ("exclusive_breastfeeding", _EBF): 63.2,
    ("stunting", _NUT): 39.1,
    ("wasting", _NUT): 4.1,
    ("underweight", _NUT): 22.8,
    ("maternal_mortality_ratio", _MMR_POP): 505.0,
}
