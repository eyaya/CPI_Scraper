"""Uganda DHS 2006 final report (UBOS, with Macro International) -> tidy health rows.

Official name: "Uganda Demographic and Health Survey 2006" (2006 UDHS, DHS-5),
implemented by the Uganda Bureau of Statistics (UBOS) with the Ministry of
Health; Macro International (MEASURE DHS) technical assistance. Source: UBOS's
own file (ubos.org/onlinefiles/uploads/ubos/pdf documents/Uganda DHS 2006
Final  Report.pdf, via its Wayback `id_` capture of 2013-12-06; see
sources/uganda_dhs_2006.yaml). Fieldwork May - October 2006 -> period 2006,
reference_period "2006".

Geography: the 9 regions (Central 1, Central 2, Kampala, East Central,
Eastern, North, West Nile, Western, Southwest) -> `region`; the two "North
sub-regions" rows (IDP, Karamoja; overlapping groupings) -> `special_area`.

Layout handled here (the shared engine is unchanged): pages are read in the
text's own orientation, so rotated wide tables read upright; Table 10.2 (ANC
visits by residence, set beside running text) is clipped to its column and
read by `_anc4` from the "4+" and "Number of women" rows; breastfeeding
(Table 12.3): the "0-5" months row is the national exclusive breastfeeding
figure (-> total), the "0-1", "2-3", "4-5" and "0-3" rows the age breakdown;
MMR 435 per 100,000 live births for the 10 years before the survey (Table
17.4), CI 345-524 from the chapter text.

NOT IN THIS ROUND: postnatal check within 2 days (Table 10.9 prints the
timing distribution only, no summary column; never summed); newborn PNC;
demand satisfied by modern methods (Table 8.3: any method only); overweight
(Table 12.1 has no weight-for-height > +2 SD column); ORS+zinc; fully
vaccinated by national schedule; HIV prevalence (no testing in the 2006
UDHS; the 2004-05 sero-behavioural survey was run by the Ministry of
Health); health insurance (not tabulated).
"""
from __future__ import annotations

import collections
import re

from .dhs_report import Col, TableSpec, parse_table, to_frame

SURVEY = "Uganda DHS 2006"
REFERENCE_PERIOD = "2006"
PERIOD = "2006"

HEADINGS = {
    "north sub- regions": "special_area",
    "north sub-regions": "special_area",
    "mother's status": "mother_interview_status",
    "birth interval in months": "birth_interval",
    "size at birth": "size_at_birth",
    "type of diarrhoea": "diarrhoea_type",
    "birth size": "size_at_birth",
    "children ever born": "children_ever_born",
    "mother's age at birth": "mother_age",
}
WRAPPED = {"not interviewed but in", "not interviewed, and not", "overweight/obese",
           "normal (bmi 18.5-", "thin (bmi"}

_F = dict(sex="female", age_group="15-49")
_CMW = "Currently married women age 15-49"
_W5 = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_B5 = "Live births in the 5 years preceding the survey"
_LBW = "Live births in the 5 years preceding the survey with a reported birth weight"
_CH1223 = "Children age 12-23 months"
_ARI = "Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey"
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
    # Any, any modern, F.ster, M.ster, pill, IUD, inj, implants, M.condom, any trad, rhythm,
    # withdrawal, folk, not using, Total, N
    TableSpec("6.4", "Current use of contraception by background", 16,
              [Col(0, "contraceptive_prevalence_any", 15),
               Col(1, "contraceptive_prevalence_modern", 15)], population=_CMW, **_F),
    # NN, PNN, 1q0, 4q1, 5q0 ("1-5 [2001-2005]")
    TableSpec("9.1", "Early childhood mortality rates", 5, _NMR,
              population="Births in the 5-year period indicated", header_end=r"^the survey\b",
              default_breakdown=("years_preceding_survey", "Years preceding the survey")),
    TableSpec("9.2", "Early childhood mortality rates by socio-economic", 5, _NMR,
              population="Births in the 10-year period preceding the survey", paren_flag=_EXPO),
    TableSpec("9.3", "Early childhood mortality rates by demographic", 5, _NMR,
              population="Births in the 10-year period preceding the survey", paren_flag=_EXPO),
    # Doctor, Nurse/midwife, Med.assistant/CO, Nursing aide, TBA, Other, No one, Total,
    # % skilled, N women
    TableSpec("10.1", "Antenatal care", 10, [Col(8, "anc_skilled_provider", 9)],
              population=_W5, **_F),
    # Public, Private, Home, Other, Missing, Total, % facility, N births
    TableSpec("10.6", "Place of childbirth", 8, [Col(6, "facility_delivery", 7)], population=_B5),
    # Doctor, Nurse/midwife, MA/CO, Nursing aide, TBA, Relative, No one, Total, % skilled,
    # % C-section, N births
    TableSpec("10.8", "Assistance during childbirth", 11, [Col(8, "skilled_birth_attendance", 10)],
              population=_B5),
    # <2.5 kg, 2.5+, Total, N with weight | % with reported weight | size: very small, smaller,
    # average+, DK, Total, N births
    TableSpec("11.1", "Child's weight and size at birth", 11, [Col(0, "low_birth_weight", 3)],
              population=_LBW),
    # BCG, DPT1-3, polio 0-3, measles, all basic, none, % card, N
    TableSpec("11.3", "Vaccinations by background", 13,
              [Col(3, "vaccination_dtp3", 12), Col(8, "vaccination_mcv1", 12),
               Col(9, "fully_vaccinated_basic", 12)], population=_CH1223, age_group="12-23 months"),
    # % ARI, N children, % provider, % antibiotics, N with ARI
    TableSpec("11.5", "Prevalence and treatment of symptoms of ARI", 5,
              [Col(2, "ari_care_sought", 4)], population=_ARI, age_group="0-59 months"),
    # % provider, ORS, RHF, ORS or RHF, incr., ORT or incr., antibiotic, antimotility, zinc,
    # IV, home remedy, missing, no treatment, N
    TableSpec("11.8", "Diarrhoea treatment", 14,
              [Col(1, "diarrhoea_ors", 13), Col(8, "diarrhoea_zinc", 13)],
              population=_DIAR, age_group="0-59 months"),
    # HAZ <-3, <-2, mean | WHZ <-3, <-2, mean | WAZ <-3, <-2, mean | N
    TableSpec("12.1", "Nutritional status of children", 10,
              [Col(1, "stunting", 9), Col(4, "wasting", 9), Col(7, "underweight", 9)],
              population=_NUT, age_group="0-59 months"),
    # Not bf, excl., +water, +non-milk, +other milk, +compl., Total, % currently bf, N youngest,
    # % bottle, N
    TableSpec("12.3", "Breastfeeding status by age", 11, [Col(1, "exclusive_breastfeeding", 8)],
              population=_EBF_ALL, header_end=r"^months\b",
              default_breakdown=("age", "Age in months")),
    # Mild, moderate, severe, any, N
    TableSpec("12.7", "Prevalence of anaemia in children", 5, [Col(3, "anaemia_children", 4)],
              population=_AN_C, age_group="6-59 months"),
    TableSpec("12.12.1", "Prevalence of anaemia in women", 5, [Col(3, "anaemia_women", 4)],
              population=_AN_W, **_F),
    # any net: %>=1, %>1, avg | ever-treated: x3 | ITN: %>=1, %>1, avg | N households
    TableSpec("13.1", "Ownership of mosquito nets", 10, [Col(6, "itn_household_ownership", 9)],
              population=_HH),
    # % any net, % ever-treated, % ITN, N children
    TableSpec("13.5", "Use of mosquito nets by children", 4, [Col(2, "itn_use_children", 3)],
              population=_ITN_CH, age_group="0-59 months"),
]

_CLIP = ("10.2",)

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
    """Table 10.2: ANC visits as ROWS by residence (Urban, Rural, Total)."""
    lines = _table_page(pages, "10.2", "Number of antenatal care visits")
    n = [float(x.replace(",", "")) for x in
         next(l for l in lines if l.startswith("Number of women ")).split()[-3:]]
    for l in lines:
        m = re.match(r"^4\+(?: visits)?\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)$", l)
        if m:
            cols = [("residence", "Residence", "Urban"), ("residence", "Residence", "Rural"),
                    ("total", "Total", "Total")]
            return [_rec("anc_4plus_visits", _W5, float(m.group(k + 1)), "10.2", f"c{k}",
                         slug, lab, val, base=n[k]) for k, (slug, lab, val) in enumerate(cols)]
    raise ValueError("Table 10.2 '4+' row not found")


def _mmr(pages) -> list[dict]:
    """Table 17.4 'Maternal mortality ratio 435a'; CI from the chapter text."""
    val = ci = None
    for l in _table_page(pages, "17.4", "Maternal mortality"):
        m = re.match(r"^Maternal mortality ratio (\d+)\w?$", l)
        if m and val is None:
            val = float(m.group(1))
    for p in pages:
        for l in p:
            m = re.search(r"maternal mortality ratio varies from (\d+) to (\d+)", l)
            if m:
                ci = (float(m.group(1)), float(m.group(2)))
    if val is None or ci is None:
        raise ValueError(f"Table 17.4: MMR not found ({val}, {ci})")
    return [_rec("maternal_mortality_ratio", _MMR_POP, val, "17.4", "MMR",
                 unit="per_100000_live_births", lo=ci[0], hi=ci[1])]


_EBF_AGES = {"0-1", "2-3", "4-5", "0-3"}


def _fix(spec, rows):
    out = []
    for r in rows:
        v = r["breakdown_value"]
        if spec.table == "9.1":
            r["breakdown_value"] = v.split()[0]
        if spec.table == "12.3":
            if v == "0-5":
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


PARSERS = {"uganda_dhs_2006": parse}
SOURCE_FILE = ("Uganda", "uganda_dhs_2006_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_any", _CMW): 23.7,
    ("contraceptive_prevalence_modern", _CMW): 17.9,
    ("anc_skilled_provider", _W5): 93.5,
    ("facility_delivery", _B5): 41.1,
    ("skilled_birth_attendance", _B5): 42.1,
    ("low_birth_weight", _LBW): 10.9,
    ("vaccination_dtp3", _CH1223): 63.9,
    ("vaccination_mcv1", _CH1223): 68.1,
    ("fully_vaccinated_basic", _CH1223): 46.2,
    ("ari_care_sought", _ARI): 73.3,
    ("diarrhoea_ors", _DIAR): 39.6,
    ("diarrhoea_zinc", _DIAR): 0.9,
    ("stunting", _NUT): 38.1,
    ("wasting", _NUT): 6.1,
    ("underweight", _NUT): 15.9,
    ("exclusive_breastfeeding", _EBF): 60.1,
    ("anaemia_children", _AN_C): 72.6,
    ("anaemia_women", _AN_W): 49.0,
    ("itn_household_ownership", _HH): 15.9,
    ("itn_use_children", _ITN_CH): 9.7,
    ("maternal_mortality_ratio", _MMR_POP): 435.0,
}
