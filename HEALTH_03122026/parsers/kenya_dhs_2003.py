"""Kenya DHS 2003 final report (CBS, MOH, with ORC Macro) -> tidy health rows.

Official name: "Kenya Demographic and Health Survey 2003" (2003 KDHS, DHS-4),
implemented by the Central Bureau of Statistics (CBS, now the Kenya National
Bureau of Statistics, KNBS) with the Ministry of Health and the Kenya Medical
Research Institute (KEMRI, HIV testing); ORC Macro (MEASURE DHS+) technical
assistance. Source: KNBS's own file (knbs.or.ke/wp-content/uploads/2023/09/
Kenya-Demographic-Health-Survey-2003-Full-Report.pdf; the same report was on
knbs.or.ke/downloads/pdf/KDHS2003FulReport.pdf in 2010). See
sources/kenya_dhs_2003.yaml. Fieldwork 18 April - 15 September 2003 ->
period 2003, reference_period "2003".

Geography: the 8 provinces (heading "Province") -> breakdown `region`.

DHS-4 layout, handled by the specs:
* Tables 9.1 (ANC provider), 9.6 (place of delivery) and 9.7 (assistance at
  delivery) print the distributions only, with no "skilled provider" or
  "health facility" column: those topics are not emitted (never derived);
* birth weight (Table 9.8) is a share of ALL births (most not weighed): not
  emitted;
* ANC 4+ (Table 9.3) is printed by residence only, as rows: read by
  `_anc4` from the "4+" and "Number of women" rows;
* the mother's postnatal check (Table 9.9) is for the most recent
  NON-INSTITUTIONAL birth in the 5 years ("within 2 days of delivery");
* breastfeeding (Table 10.2): the "<6" months row is the national exclusive
  breastfeeding figure (-> total, population youngest children age 0-5
  months) and the "<2", "2-3", "4-5" rows are kept as the age breakdown;
* anthropometry (Table 10.7) uses the NCHS/CDC/WHO reference (DHS-4), no
  weight-for-height > +2 SD column (no overweight); mean Z-scores in
  parentheses are not read;
* Table 11.2 (children under ITN) is set beside running text: the page is
  clipped to the table's column;
* HIV (Tables 13.3 by age, 13.4 socioeconomic incl. province, 13.5
  sociodemographic): women / men / total as three populations; men's 50-54
  and "Total age 15-54" rows (another population) are dropped; the national
  Total is kept once, from 13.4;
* MMR from Table 14.3 ("ratio ... 414", 10 years before the survey) with the
  95% interval printed in the chapter text (328 to 501).

NOT IN THIS ROUND: ANC from a skilled provider, skilled birth attendance,
facility delivery (see above); low birth weight (see above); demand satisfied
by modern methods (Table 7.3 prints any method only); ARI care sought (Table
9.13 is for children with ARI AND/OR fever, another population); zinc and
ORS+zinc (no column); anaemia (no haemoglobin testing in the 2003 KDHS);
overweight; newborn PNC; health insurance; ANC 8+; fully vaccinated by
national schedule (Table 9.12 prints "All" basic only).
"""
from __future__ import annotations

import collections
import re

from .dhs_report import Col, TableSpec, page_lines, parse_table, to_frame

SURVEY = "Kenya DHS 2003"
REFERENCE_PERIOD = "2003"
PERIOD = "2003"

HEADINGS = {
    "province": "region",
    "type of union": "union_type",
    "currently pregnant": "maternity_status",
    "numbers of times slept away": "times_away",
    "away for more than one month": "time_away",
    "children of noninterviewed mothers": "mother_interview_status",
    "age at birth": "mother_age",
    "type of diarrhoea": "diarrhoea_type",
    "birth size": "size_at_birth",
    "age in years": "age",
    "socioeconomic characteristic": "socioeconomic",
    "mobility": "mobility",
    "pregnancy status": "maternity_status",
    "times slept away from home in past 12 months": "times_away",
    "away for more than one month in past 12 months": "time_away",
    "number of times slept away from home in past 12 months": "times_away",
    "employment": "employment",
    "religion": "religion",
    "ethnicity": "ethnicity",
}
WRAPPED = {"primary", "number of living", "currently in", "don't know/"}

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
_HH = "Households"
_ITN_CH = "Children under age 5 who stayed in the household the night before the survey"
_HIV_W = "Women age 15-49 tested for HIV"
_HIV_M = "Men age 15-49 tested for HIV"
_HIV_T = "Women and men age 15-49 tested for HIV"
_MMR_POP = "Live births in the 10 years preceding the survey"
_NMR = [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")]
_EXPO = "based on 250-499 unweighted months of exposure"


def _hiv(table, title, **kw):
    """Women / Men / Total columns are three populations: one spec each."""
    return [TableSpec(table, title, 6, [Col(i, "hiv_prevalence", i + 1)], population=pop,
                      sex=sex, age_group="15-49", **kw)
            for i, pop, sex in ((0, _HIV_W, "female"), (2, _HIV_M, "male"), (4, _HIV_T, "total"))]


SPECS = [
    # Any, any modern, F.steril, pill, IUD, inj, implants, M.condom, any trad, periodic,
    # withdrawal, other, not using, Total, N
    TableSpec("5.5", "Current use of contraception by background", 15,
              [Col(0, "contraceptive_prevalence_any", 14),
               Col(1, "contraceptive_prevalence_modern", 14)], population=_CMW, **_F),
    # NN, PNN, 1q0, 4q1, 5q0
    TableSpec("8.1", "Early childhood mortality rates", 5, _NMR,
              population="Births in the 5-year period indicated", header_end=r"^the survey\b",
              default_breakdown=("years_preceding_survey", "Years preceding the survey")),
    TableSpec("8.2", "Early childhood mortality rates by", 5, _NMR,
              population="Births in the 10-year period preceding the survey", paren_flag=_EXPO),
    TableSpec("8.3", "Early childhood mortality rates by demographic", 5, _NMR,
              population="Births in the 10-year period preceding the survey", paren_flag=_EXPO),
    # Within 2 days, 3-6 days, 7-41 days, DK, no PNC, Total, N women
    TableSpec("9.9", "Postnatal care by background", 7,
              [Col(0, "postnatal_check_mother_2days", 6)], population=_PNC, **_F),
    # BCG, DPT-HepB-Hib 1-3, polio 0-3, measles, all, none, % card, N
    TableSpec("9.12", "Vaccinations by background", 13,
              [Col(3, "vaccination_dtp3", 12), Col(8, "vaccination_mcv1", 12),
               Col(9, "fully_vaccinated_basic", 12)], population=_CH1223, age_group="12-23 months"),
    # % to provider, ORS, incr. fluids, ORS or incr., pill/syrup, injection, IV, home, none, N
    TableSpec("9.17", "Diarrhoea treatment", 10, [Col(1, "diarrhoea_ors", 9)],
              population=_DIAR, age_group="0-59 months"),
    # Not bf, excl., +water, +water-based, +other milk, +compl., Total, N, % bottle, N
    TableSpec("10.2", "Breastfeeding status by", 10, [Col(1, "exclusive_breastfeeding", 7)],
              population=_EBF_ALL, header_end=r"^Age in months\b",
              default_breakdown=("age", "Age in months")),
    # HAZ <-3, <-2, mean | WHZ <-3, <-2, mean | WAZ <-3, <-2, mean | N   (NCHS reference)
    TableSpec("10.7", "Nutritional status of children", 10,
              [Col(1, "stunting", 9), Col(4, "wasting", 9), Col(7, "underweight", 9)],
              population=_NUT, age_group="0-59 months"),
    # any net: % >=1, % >1, avg | ITN: % >=1, % >1, avg | N households
    TableSpec("11.1", "Ownership of mosquito nets", 7,
              [Col(3, "itn_household_ownership", 6)], population=_HH),
    # % any net, % ITN, N children
    TableSpec("11.2", "Use of mosquito nets by children", 3,
              [Col(1, "itn_use_children", 2)], population=_ITN_CH, age_group="0-59 months"),
    *_hiv("13.3", "HIV prevalence by age", header_end=r"^Age positive\b",
          default_breakdown=("age", "Age")),
    *_hiv("13.4", "HIV prevalence by selected socioeconomic",
          header_end=r"^characteristic positive\b"),
    *_hiv("13.5", "HIV prevalence by selected sociodemographic",
          header_end=r"^characteristic positive\b"),
]

_CLIP = ("11.2",)     # tables set beside running text: keep the table's column only


# ------------------------------------------------------------ page reading
def _words(page):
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
    lines = page_lines(page)
    for tid in _CLIP:
        rx = re.compile(rf"^Table {re.escape(tid)}\s+[A-Z]")
        if any(rx.match(l) for l in lines):
            ws = [w for w in _words(page) if w[5] == (1, 0)]
            pairs = [ws[k] for k in range(len(ws) - 1)
                     if ws[k][4] == "Table" and ws[k + 1][4] == tid and abs(ws[k][1] - ws[k + 1][1]) < 2]
            if pairs:
                t = max(pairs, key=lambda w: (round(w[0]), -w[1]))
                lines = _group([w for w in ws if w[0] >= t[0] - 1.0 and w[1] >= t[1] - 1.0])
    return lines


def _clean(lines: list[str]) -> list[str]:
    out = []
    for s in lines:
        s = s.strip()
        if not s or re.fullmatch(r"[–—�\- ]+", s):
            continue                              # printed rule lines
        if s.startswith(("Total includes ", "Excluding north")) or re.match(r"^\d \w", s) and not re.search(r"\d$", s):
            s = "Note: " + s
        out.append(s)
    return out


def _pages(path: str) -> list[list[str]]:
    import pymupdf
    pymupdf.TOOLS.mupdf_display_errors(False)
    with pymupdf.open(path) as doc:
        return [_clean(_page_text(p)) for p in doc]


# ------------------------------------------------------------ special tables
def _rec(topic, population, value, table, code, slug="total", label="Total", bval="Total",
         unit="percent", lo=None, hi=None, base=None, sex="female", age="15-49") -> dict:
    return {"topic": topic, "population": population, "sex": sex, "age_group": age,
            "breakdown": slug, "breakdown_label": label, "breakdown_value": bval,
            "geography": "Total country", "value": value, "unit": unit, "ci_low": lo,
            "ci_high": hi, "base_n": base, "flag": "", "table_ref": f"Table {table}",
            "series_code": f"T{table}:{code}"}


def _table_page(pages, table: str, title: str) -> list[str]:
    rx = re.compile(rf"^Table {re.escape(table)}\s+{re.escape(title)}")
    hits = [p for p in pages if sum("...." in l for l in p) < 3 and any(rx.match(l) for l in p)]
    if not hits:
        raise ValueError(f"Table {table} '{title}' not found")
    p = hits[-1]
    return p[next(k for k, l in enumerate(p) if rx.match(l)):]


def _anc4(pages) -> list[dict]:
    """Table 9.3: ANC visits as ROWS by residence (Urban, Rural, Total)."""
    lines = _table_page(pages, "9.3", "Number of antenatal care visits")
    n = [float(x.replace(",", "")) for x in
         next(l for l in lines if l.startswith("Number of women ")).split()[-3:]]
    for l in lines:
        m = re.match(r"^4\+\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)$", l)
        if m:
            cols = [("residence", "Residence", "Urban"), ("residence", "Residence", "Rural"),
                    ("total", "Total", "Total")]
            return [_rec("anc_4plus_visits", _W5, float(m.group(k + 1)), "9.3", f"c{k}",
                         slug, lab, val, base=n[k]) for k, (slug, lab, val) in enumerate(cols)]
    raise ValueError("Table 9.3 '4+' row not found")


def _mmr(pages) -> list[dict]:
    """MMR from Table 14.3 ("ratiob - - 414"), CI from the chapter text."""
    val = ci = None
    for lines in pages:
        if not any(l.startswith("Table 14.3 Maternal mortality") for l in lines):
            continue
        for l in lines:
            m = re.match(r"^Maternal mortality ratio\w?\s+-\s+-\s+(\d+)$", l)
            if m:
                val = float(m.group(1))
    for lines in pages:
        for l in lines:
            m = re.search(r"ratio varies from (\d+) to (\d+)", l)
            if m:
                ci = (float(m.group(1)), float(m.group(2)))
    if val is None or ci is None:
        raise ValueError(f"Table 14.3: MMR not found (value={val}, ci={ci})")
    return [_rec("maternal_mortality_ratio", _MMR_POP, val, "14.3", "MMR",
                 unit="per_100000_live_births", lo=ci[0], hi=ci[1])]


_EBF_AGES = {"<2", "2-3", "4-5"}


def _fix(spec, rows):
    out = []
    for r in rows:
        v = r["breakdown_value"]
        if v == "Children of interviewed mothers":
            r.update(breakdown="mother_interview_status", breakdown_label="Mother's interview status")
        if spec.table == "8.1":
            r["breakdown_value"] = v.split()[0]
        if spec.table == "10.2":
            if v == "<6":
                r.update(population=_EBF, breakdown="total", breakdown_label="Total",
                         breakdown_value="Total", age_group="0-5 months")
            elif v not in _EBF_AGES:
                continue
        if spec.table.startswith("13."):
            if v in ("50-54", "Total age 15-54"):
                continue                          # men 15-54: another population
            if r["breakdown"] == "total" or v == "Total age 15-49":
                if spec.table != "13.4":
                    continue                      # national total kept once, from 13.4
                r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total")
        out.append(r)
    return out


def parse(local_path: str):
    pages = _pages(local_path)
    recs = []
    for spec in SPECS:
        recs.extend(_fix(spec, parse_table(pages, spec, HEADINGS, WRAPPED)))
    recs += _anc4(pages) + _mmr(pages)
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"kenya_dhs_2003": parse}
SOURCE_FILE = ("Kenya", "kenya_dhs_2003_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_any", _CMW): 39.3,
    ("contraceptive_prevalence_modern", _CMW): 31.5,
    ("anc_4plus_visits", _W5): 52.3,
    ("postnatal_check_mother_2days", _PNC): 10.0,
    ("vaccination_dtp3", _CH1223): 72.2,
    ("vaccination_mcv1", _CH1223): 72.5,
    ("fully_vaccinated_basic", _CH1223): 56.8,
    ("diarrhoea_ors", _DIAR): 29.2,
    ("exclusive_breastfeeding", _EBF): 12.7,
    ("stunting", _NUT): 30.3,
    ("wasting", _NUT): 5.6,
    ("underweight", _NUT): 19.9,
    ("itn_household_ownership", _HH): 5.9,
    ("itn_use_children", _ITN_CH): 4.6,
    ("hiv_prevalence", _HIV_W): 8.7,
    ("hiv_prevalence", _HIV_M): 4.6,
    ("hiv_prevalence", _HIV_T): 6.7,
    ("maternal_mortality_ratio", _MMR_POP): 414.0,
}
