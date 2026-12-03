"""Liberia MIS 2016 final report (NMCP with LISGIS, and ICF) -> tidy health rows.

Official name: "Liberia Malaria Indicator Survey 2016" (2016 LMIS), carried
out by the National Malaria Control Program (NMCP) of the Ministry of Health
in collaboration with the Liberia Institute of Statistics and Geo-Information
Services (LISGIS); ICF (The DHS Program) technical assistance. Source:
LISGIS's own file (lisgis.gov.lr/admin_area/surveys/pdf/
20240625689780mi2016MIS27.pdf, via its Wayback `id_` capture; see
sources/liberia_mis_2016.yaml). Data collection 22 September - 26 November
2016 -> period 2016, reference_period "2016"; survey_type "mis".

Geography: the 6 statistical regions (Greater Monrovia, North Western, South
Central, South Eastern A/B, North Central; groups of counties) -> breakdown
`zone`, as in the Liberia DHS modules.

In-scope topics: contraceptive prevalence among ALL women 15-49 (Table 2.11;
this MIS does not tabulate currently married women, so the population is
"Women age 15-49"); ANC from a skilled provider (3.1) and 4+ ANC visits by
residence (3.2, read by `_visits`), most recent birth in the 5 years;
facility delivery of the most recent birth (3.3, a women-based denominator,
not births); postnatal check for the mother within 2 days (3.5, most recent
birth in the 2 years); ITN household ownership (4.1); children under an ITN (4.13);
DTP3 (DPT-HepB-Hib 3), MCV1, all basic and all age-appropriate vaccinations
among children 12-23 months (6.2).

NOT IN THIS ROUND: anaemia (Table 5.7 prints haemoglobin <8.0 g/dl only);
skilled birth attendance (no delivery-assistance table in this MIS);
everything outside the MIS questionnaire.
"""
from __future__ import annotations

import re

from .dhs_report import Col, TableSpec, parse_table, to_frame

SURVEY = "Liberia MIS 2016"
REFERENCE_PERIOD = "2016"
PERIOD = "2016"

HEADINGS = {
    "region": "zone",
    "region (continued)": "zone",
    "age (in months)": "age",
    "age in months": "age",
    "child's sex": "sex",
    "sex of child": "sex",
}
WRAPPED = {"south eastern", "south", "north", "secondary or", "secondary and"}

_HH = "Households"
_CH = "Children under age 5 who stayed in the household the night before the survey"
_W5 = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_W2 = "Women age 15-49 with a live birth in the 2 years preceding the survey (most recent birth)"
_F = dict(sex="female", age_group="15-49")

SPECS = [
    # Any, any modern, F.steril, IUD, inj, impl, pill, M.condom, EC, SDM, LAM, other modern,
    # any trad, rhythm, withdrawal, other trad, not using, Total, N women
    TableSpec("2.11", "Current use of contraception by background", 19,
              [Col(0, "contraceptive_prevalence_any", 18),
               Col(1, "contraceptive_prevalence_modern", 18)],
              population="Women age 15-49", **_F),
    # Doctor, nurse/midwife, PA, TBA, CHW/outreach, other/missing, no ANC, Total, % skilled, N
    TableSpec("3.1", "Antenatal care", 10, [Col(8, "anc_skilled_provider", 9)],
              population=_W5, **_F),
    # Public, private, home, other, Total, % facility, N
    TableSpec("3.3", "Place of delivery", 7, [Col(5, "facility_delivery", 6)],
              population=_W5, **_F),
    # <4h, 4-23h, 1-2d, 3-6d, 7-41d, DK, no PNC, Total, % in 2 days, N women
    TableSpec("3.5", "Timing of first postnatal check for the mother", 10,
              [Col(8, "postnatal_check_mother_2days", 9)], population=_W2, **_F),
    # % any, ITN, LLIN; avg any, ITN, LLIN; N hh; per 2 persons any, ITN, LLIN; N hh
    TableSpec("4.1", "Household possession of mosquito nets", 11,
              [Col(1, "itn_household_ownership", 6)], population=_HH),
    # % any, ITN, LLIN, ITN or IRS, N | in hh with ITN: % ITN, N
    TableSpec("4.13", "Use of mosquito nets by children", 7, [Col(1, "itn_use_children", 4)],
              population=_CH, age_group="0-59 months"),
    # BCG, DPT-HepB-Hib 1-3, polio 0-3, PCV 1-3, rota 1-3, measles, yellow fever, all basic,
    # all age-appropriate, none, N (12-23 m) | all age-appropriate, N (24-35 m)
    TableSpec("6.2", "Vaccinations by background characteristics", 22,
              [Col(3, "vaccination_dtp3", 19), Col(14, "vaccination_mcv1", 19),
               Col(16, "fully_vaccinated_basic", 19), Col(17, "fully_vaccinated_national", 19)],
              population="Children age 12-23 months", age_group="12-23 months"),
]
VISITS = [("3.2", "4+", "anc_4plus_visits", _W5)]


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


def _read_pages(path: str) -> list[list[str]]:
    import pymupdf
    pymupdf.TOOLS.mupdf_display_errors(False)
    with pymupdf.open(path) as doc:
        return [_page_lines(p) for p in doc]


def _prep(pages):
    """Numbered all-caps section headings, "Total includes ..." lines and an
    abbreviation legend ("JSS = ...") end a table; a lone footnote digit is
    joined to its text; "nc" / "<0.1" cells are suppressed."""
    out = []
    for p in pages:
        new = []
        i = 0
        while i < len(p):
            s = p[i]
            if re.fullmatch(r"\d", s) and i + 1 < len(p):
                s = s + " " + p[i + 1]
                i += 1
            if re.match(r"^\d+\.\d+(\.\d+)? [A-Z][A-Z ,]{3,}$", s) or s.startswith("Total includes ") \
                    or re.match(r"^[A-Z]{2,5} = [A-Z]", s):     # abbreviation legend
                s = "Note: " + s
            new.append(" ".join("*" if t in ("nc", "<0.1", "(<0.1)") else t for t in s.split()))
            i += 1
        out.append(new)
    return out


def _rec(topic, population, value, breakdown, label, bval, table, col, sex="total",
         age_group="Total", unit="percent", lo=None, hi=None, base=None):
    return {"topic": topic, "population": population, "sex": sex, "age_group": age_group,
            "breakdown": breakdown, "breakdown_label": label, "breakdown_value": bval,
            "geography": "Total country", "value": value, "unit": unit, "ci_low": lo,
            "ci_high": hi, "base_n": base, "flag": "", "table_ref": f"Table {table}",
            "series_code": f"T{table}:{col}"}


def _num(t):
    return float(t.replace(",", ""))


def _visits(pages, table, row, topic, population):
    """A residence-only ANC-visits cross-tab (Urban, Rural, Total columns):
    the figures of row `row` ("4+" / "8+") and the "Number of women" row,
    taken from the END of their lines (the table may share lines with text)."""
    title = f"Table {table} Number of antenatal care visits"
    rr = re.escape(row)
    for lines in reversed(pages):          # the table itself is the last occurrence
        hits = [i for i, l in enumerate(lines) if title in l]
        if hits and sum("...." in l for l in lines) < 3 and not lines[hits[0]].rstrip()[-1:].isdigit():
            sub = lines[hits[0]:]
            vals = next(re.search(rf"(?:^|\s){rr} (\d+\.\d) (\d+\.\d) (\d+\.\d)$", l).groups()
                        for l in sub if re.search(rf"(?:^|\s){rr} \d+\.\d \d+\.\d \d+\.\d$", l))
            n = next(re.search(r"Number of women ([\d,]+) ([\d,]+) ([\d,]+)$", l).groups()
                     for l in sub if re.search(r"Number of women [\d,]+ [\d,]+ [\d,]+$", l))
            out = []
            for v, b, lab in zip(vals, n, ("Urban", "Rural", "Total")):
                tot = lab == "Total"
                out.append(_rec(topic, population, _num(v),
                                "total" if tot else "residence", "Total" if tot else "Residence",
                                lab, table, row, sex="female", age_group="15-49", base=_num(b)))
            return out
    raise ValueError(f"{title} not found")


def parse(local_path: str):
    pages = _prep(_read_pages(local_path))
    recs = []
    for spec in SPECS:
        recs.extend(parse_table(pages, spec, HEADINGS, WRAPPED))
    for args in VISITS:
        recs.extend(_visits(pages, *args))
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD, survey_type="mis")


PARSERS = {"liberia_mis_2016": parse}
SOURCE_FILE = ("Liberia", "liberia_mis_2016_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_any", "Women age 15-49"): 31.0,
    ("contraceptive_prevalence_modern", "Women age 15-49"): 30.7,
    ("anc_skilled_provider", _W5): 97.9,
    ("anc_4plus_visits", _W5): 79.2,
    ("facility_delivery", _W5): 76.2,
    ("postnatal_check_mother_2days", _W2): 77.2,
    ("itn_household_ownership", _HH): 61.5,
    ("itn_use_children", _CH): 43.7,
    ("vaccination_dtp3", "Children age 12-23 months"): 68.0,
    ("vaccination_mcv1", "Children age 12-23 months"): 73.7,
    ("fully_vaccinated_basic", "Children age 12-23 months"): 45.4,
}
