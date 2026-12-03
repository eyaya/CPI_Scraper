"""Ghana DHS 2008 final report (GSS, GHS, with ICF Macro) -> tidy health rows.

Official name: "Ghana Demographic and Health Survey 2008" (2008 GDHS, DHS-5).
SOURCE IS THE DHS PROGRAM (ICF) COPY, FR221 - a fallback: no copy of the 2008
report on GSS's own domain (statsghana.gov.gh, www2.statsghana.gov.gh) is held
by the Internet Archive (CDX search of /docfiles/, /gssmain/fileUpload/ and
every URL containing "DHS", Nov 2026), and GSS's current catalogue links no
file. See sources/ghana_dhs_2008.yaml. Fieldwork early September - late
November 2008, so period = 2008, reference_period = "2008".

TEXT EXTRACTION: like the 2014 report, the wide tables are drawn as rotated
text on portrait pages, so this module reads the pages itself (`_read_pages`,
same method as ghana_dhs_2014) and feeds the lines to dhs_report.parse_table.

Windows: ANC (most recent birth) and delivery tables cover the FIVE years
preceding the survey; mortality by background is for the 10-year period.

Module-level adjustments (applied in `parse`, all printed figures):
* Table 9.2 (ANC visits) is printed by residence only, as columns: read
  directly (`_anc_4plus`), giving Urban / Rural / Total rows.
* Table 11.3 (breastfeeding by age): the "0-5" row is the national
  exclusive-breastfeeding figure (-> total); age rows under 6 months kept as
  the age breakdown, older age rows dropped.
* Table 8.3: the "Birth size" rows are 5-year rates (footnote 3); flagged.
* Table 9.6 prints its "Mother's age / at birth" heading over two lines; the
  page reader rejoins them ("Mother's age" alone is a known heading).

NOT IN THIS ROUND: HIV prevalence (the 2008 GDHS did no HIV testing; the
2003 and 2014 rounds did); maternal mortality ratio (no maternal mortality
chapter; the 2007 Ghana Maternal Health Survey covered it); postnatal check
within 2 days for mother (Table 9.7 prints timing categories for births in
5 years but no "within two days" column) and for newborn (not tabulated);
care sought for ARI (Table 10.5 prints prevalence only); ORS+zinc combined;
ANC 8+ visits; fully vaccinated by national schedule (Table 10.3 prints "all
basic" only); demand satisfied by MODERN methods (Table 7.3 prints demand
satisfied by any method only); health insurance "any coverage" (Tables
3.8.x print scheme types and "No health insurance" only - not derived).
"""
from __future__ import annotations

import re

from .dhs_report import Col, TableSpec, parse_table, to_frame

SURVEY = "Ghana DHS 2008"
REFERENCE_PERIOD = "2008"
PERIOD = "2008"

HEADINGS = {
    "age in months": "age",
    "age (in years)": "age",
    "birth size": "size_at_birth",
    "sex of child": "sex",
    "type of diarrhoea": "diarrhoea_type",
}
WRAPPED = {"not interviewed, and not", "overweight/obese"}

_WOMEN_5Y = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_BIRTHS_5Y = "Live births in the 5 years preceding the survey"

SPECS = [
    # Any, Any modern, F.ster, Pill, IUD, Inj, Impl, M.condom, F.condom, Diaphragm, Foam/jelly,
    # Any trad, Rhythm, Withdrawal, Folk, Not using, Total, N
    TableSpec("5.5", "Current use of contraception by background", 18,
              [Col(0, "contraceptive_prevalence_any", 17),
               Col(1, "contraceptive_prevalence_modern", 17)],
              population="Currently married women age 15-49", sex="female", age_group="15-49"),
    # NN, PNN, 1q0, 4q1, 5q0 (no CI printed)
    TableSpec("8.1", "Early childhood mortality rates", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 5-year period indicated", header_end=r"^the survey\b",
              default_breakdown=("years_preceding_survey", "Years preceding the survey")),
    TableSpec("8.2", "Early childhood mortality rates by socio-economic", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 10-year period preceding the survey",
              paren_flag="based on 250-499 unweighted exposed persons"),
    TableSpec("8.3", "Early childhood mortality rates by demographic", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 10-year period preceding the survey",
              paren_flag="based on 250-499 unweighted exposed persons"),
    # Doctor, Nurse/midwife, Aux. midwife, CHO, TBA trained, TBA untrained, Other, No one,
    # Missing, Total, % skilled, N women
    TableSpec("9.1", "Antenatal care", 12, [Col(10, "anc_skilled_provider", 11)],
              population=_WOMEN_5Y, sex="female", age_group="15-49"),
    # Public, Private, Home, Other, Missing, Total, % in facility, N births
    TableSpec("9.5", "Place of delivery", 8, [Col(6, "facility_delivery", 7)], population=_BIRTHS_5Y),
    # Doctor, Nurse/midwife, Aux. midwife, CHO, TBA trained, TBA untrained, Relative/other,
    # No one, DK/missing, Total, % skilled, % C-section, N births
    TableSpec("9.6", "Assistance during delivery", 13,
              [Col(10, "skilled_birth_attendance", 12)], population=_BIRTHS_5Y),
    # Births with reported weight: <2.5kg, 2.5+, Total, N | % with reported weight |
    # size: very small, smaller, average+, DK, Total, N births
    TableSpec("10.1", "Child", 11, [Col(0, "low_birth_weight", 3)],
              population="Live births in the 5 years preceding the survey with a reported birth weight"),
    # BCG, DPT1-3, Polio0-3, Measles, YF, all basic, none, % card seen, N
    TableSpec("10.3", "Vaccinations by background characteristics", 14,
              [Col(3, "vaccination_dtp3", 13), Col(8, "vaccination_mcv1", 13),
               Col(10, "fully_vaccinated_basic", 13)],
              population="Children age 12-23 months", age_group="12-23 months",
              header_end=r"^BCG 1 2 3\b"),
    # Sought care, ORS, RHF, ORS or RHF, Increased fluids, ORT or increased, Antibiotic,
    # Antimotility, Zinc, Home remedy, Missing, No treatment, N with diarrhoea
    TableSpec("10.8", "Diarrhoea treatment", 13,
              [Col(1, "diarrhoea_ors", 12), Col(8, "diarrhoea_zinc", 12)],
              population="Children under age 5 with diarrhoea in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # HAZ: <-3, <-2, mean | WHZ: <-3, <-2, >+2, mean | WAZ: <-3, <-2, >+2, mean | N
    TableSpec("11.1", "Nutritional status of children", 12,
              [Col(1, "stunting", 11), Col(4, "wasting", 11), Col(5, "overweight", 11),
               Col(8, "underweight", 11)],
              population="Children under age 5 (de facto, measured)", age_group="0-59 months"),
    # Not bf, Exclusive, +water, +non-milk liquids, +other milk, +complementary, Total,
    # % currently bf, N youngest under three, % bottle, N all under three
    TableSpec("11.3", "Breastfeeding status by age", 11, [Col(1, "exclusive_breastfeeding", 8)],
              population="Youngest children age 0-5 months living with their mother",
              header_end=r"^months feeding\b", default_breakdown=("age", "Age in months")),
    # Mild, moderate, severe, any, N
    TableSpec("11.7", "Prevalence of anaemia in children", 5, [Col(3, "anaemia_children", 4)],
              population="Children age 6-59 months tested for anaemia", age_group="6-59 months"),
    TableSpec("11.11", "Prevalence of anaemia in women", 5, [Col(3, "anaemia_women", 4)],
              population="Women age 15-49 tested for anaemia", sex="female", age_group="15-49"),
    # Any net: %1+, %2+, avg | ever-treated: %1+, %2+, avg | ITN: %1+, %2+, avg | N hh
    TableSpec("12.1", "Ownership of mosquito nets", 10,
              [Col(6, "itn_household_ownership", 9)], population="Households"),
    # any net, ever-treated, ITN, N | in hh with ITN: ITN, N
    TableSpec("12.2", "Use of mosquito nets by children", 6, [Col(2, "itn_use_children", 3)],
              population="Children under age 5 who stayed in the household the night before the survey",
              age_group="0-59 months"),
]


# ------------------------------------------------------------ page reading
def _xform(d, b):
    """Character box -> (x0, y0, x1, y1) in the text's own reading frame."""
    x0, y0, x1, y1 = b
    if d == (1, 0):
        return x0, y0, x1, y1
    if d == (0, -1):                       # text runs bottom-to-top
        return -y1, x0, -y0, x1
    if d == (0, 1):                        # text runs top-to-bottom
        return y0, -x1, y1, -x0
    return None


def _page_lines(page, tol: float = 2.5) -> list[str]:
    lines = [(tuple(round(v) for v in l["dir"]), l)
             for b in page.get_text("rawdict")["blocks"] for l in b.get("lines", [])]
    if not lines:
        return []
    counts: dict = {}
    for d, _ in lines:
        counts[d] = counts.get(d, 0) + 1
    dom = max(counts, key=counts.get)      # the page's text direction
    words = []
    for d, l in lines:
        if d != dom or _xform(d, (0, 0, 0, 0)) is None:
            continue                       # e.g. the upright running footer on a rotated page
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
        pages = [_page_lines(p) for p in doc]
    # Table 9.6 wraps its heading "Mother's age / at birth" over two lines and
    # "Mother's age" alone is itself a known heading: rejoin before parsing.
    for p in pages:
        for i in range(len(p) - 1, 0, -1):
            if p[i] == "at birth" and p[i - 1] in ("Mother’s age", "Mother's age"):
                p[i - 1:i + 1] = [p[i - 1] + " at birth"]
    return pages


# ------------------------------------------------------------ special tables
def _anc_4plus(pages) -> list[dict]:
    """Table 9.2: number of ANC visits printed with Urban / Rural / Total columns."""
    for pi in range(len(pages) - 1, -1, -1):
        p = pages[pi]
        if any(l.startswith("Table 9.2 Number of antenatal care visits") for l in p) \
                and sum("...." in l for l in p) < 3:
            i = next(i for i, l in enumerate(p) if l.startswith("Number of ANC visits"))
            m = next(re.match(r"^4\+ ([\d.]+) ([\d.]+) ([\d.]+)$", l) for l in p[i:i + 8]
                     if l.startswith("4+ "))
            n = next(re.match(r"^Number of women ([\d,]+) ([\d,]+) ([\d,]+)$", l) for l in p
                     if l.startswith("Number of women "))
            out = []
            for k, (slug, lab, val) in enumerate([("residence", "Residence", "Urban"),
                                                   ("residence", "Residence", "Rural"),
                                                   ("total", "Total", "Total")]):
                out.append({
                    "topic": "anc_4plus_visits", "population": _WOMEN_5Y, "sex": "female",
                    "age_group": "15-49", "breakdown": slug, "breakdown_label": lab,
                    "breakdown_value": val, "geography": "Total country",
                    "value": float(m.group(k + 1)), "unit": "percent", "ci_low": None,
                    "ci_high": None, "base_n": float(n.group(k + 1).replace(",", "")),
                    "flag": "", "table_ref": "Table 9.2", "series_code": "T9.2:4+",
                })
            return out
    raise ValueError("Table 9.2 'Number of antenatal care visits' not found")


def _adjust(recs: list[dict]) -> list[dict]:
    out = []
    for r in recs:
        bv = r["breakdown_value"]
        if r["table_ref"] == "Table 11.3":
            if bv == "0-5":
                r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total",
                         age_group="0-5 months")
            elif bv not in ("<2", "2-3", "4-5", "0-3"):
                continue
        if r["table_ref"] == "Table 8.3" and r["breakdown"] == "size_at_birth":
            r["flag"] = (r["flag"] + "; " if r["flag"] else "") + "rate for the 5-year period preceding the survey"
        out.append(r)
    return out


def parse(local_path: str):
    pages = _read_pages(local_path)
    recs: list[dict] = []
    for spec in SPECS:
        recs.extend(parse_table(pages, spec, HEADINGS, WRAPPED))
    recs.extend(_anc_4plus(pages))
    return to_frame(_adjust(recs), SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"ghana_dhs_2008": parse}
# Retained source + printed national totals, replayed by tests/test_offline.py.
SOURCE_FILE = ("Ghana", "ghana_dhs_2008_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_any", "Currently married women age 15-49"): 23.5,
    ("contraceptive_prevalence_modern", "Currently married women age 15-49"): 16.6,
    ("anc_skilled_provider", _WOMEN_5Y): 95.4,
    ("anc_4plus_visits", _WOMEN_5Y): 78.2,
    ("skilled_birth_attendance", _BIRTHS_5Y): 58.7,
    ("facility_delivery", _BIRTHS_5Y): 57.1,
    ("vaccination_dtp3", "Children age 12-23 months"): 88.8,
    ("fully_vaccinated_basic", "Children age 12-23 months"): 79.0,
    ("stunting", "Children under age 5 (de facto, measured)"): 28.0,
    ("wasting", "Children under age 5 (de facto, measured)"): 8.5,
    ("exclusive_breastfeeding", "Youngest children age 0-5 months living with their mother"): 62.8,
    ("anaemia_children", "Children age 6-59 months tested for anaemia"): 77.9,
    ("anaemia_women", "Women age 15-49 tested for anaemia"): 58.7,
    ("itn_household_ownership", "Households"): 41.7,
    ("itn_use_children", "Children under age 5 who stayed in the household the night before the survey"): 38.7,
}
