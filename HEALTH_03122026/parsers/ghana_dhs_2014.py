"""Ghana DHS 2014 final report (GSS, GHS, with ICF) -> tidy health rows.

Official name: "Ghana Demographic and Health Survey 2014" (2014 GDHS, DHS-6).
Source: GSS's own file, statsghana.gov.gh/gssmain/fileUpload/pressrelease/
"2014 GDHS  Report.pdf", via its Wayback `id_` capture of 2019-07-11 (see
sources/ghana_dhs_2014.yaml). Fieldwork early September - mid-December 2014, so
period = 2014, reference_period = "2014".

TEXT EXTRACTION: GSS's PDF draws its wide tables as ROTATED TEXT on portrait
pages (text direction bottom-to-top, page /Rotate 0), unlike the 2022 report
(/Rotate 270). dhs_report.read_pdf_lines then yields one column per "line", so
this module reads the pages itself (`_read_pages`: PyMuPDF rawdict characters,
coordinates turned into the text's own reading frame) and feeds those lines to
the shared dhs_report.parse_table. Everything else is the shared engine.

Window differences vs 2022: ANC, delivery and birth-weight tables cover births
in the FIVE years preceding the survey; postnatal checks cover the most recent
birth in the two years. Mortality by background is for the 10-year period.

Module-level adjustments (all applied in `parse`, all printed figures):
* Table 9.2 (ANC visits) is printed by residence only, as columns: read
  directly (`_anc_4plus`), giving Urban / Rural / Total rows.
* Table 11.3 (breastfeeding by age) has no background rows: the "0-5" row is
  the national exclusive-breastfeeding figure (-> breakdown total), age rows
  under 6 months are kept as the age breakdown, older age rows dropped.
* HIV tables print "Total 15-49" (-> total), then "50-59" and "Total 15-59"
  for men only (dropped: population is age 15-49); the national row is
  taken from Table 14.4 only (14.3 and 14.5 reprint it). "<0.1" cells are emitted
  as 0.0 flagged "printed as <0.1".
* Table 8.3: the "Birth size" rows are rates for the 5-year period (table
  footnote 3) though the table is the 10-year table; flagged accordingly.

NOT IN THIS ROUND: maternal mortality ratio (no maternal mortality chapter;
see the 2017 Ghana Maternal Health Survey, ghana_gmhs_2017); care sought for
ARI (Table 10.5 prints prevalence only); ORS+zinc combined (Table 10.8 prints
ORS and zinc separately); ANC 8+ visits (not tabulated); health insurance
"any coverage" (Tables 15.10.x print scheme types and "None" only - not
derived here).
"""
from __future__ import annotations

import re

from .dhs_report import Col, TableSpec, parse_table, to_frame

SURVEY = "Ghana DHS 2014"
REFERENCE_PERIOD = "2014"
PERIOD = "2014"

HEADINGS = {
    "age (in months)": "age",
    "birth size": "size_at_birth",
    "type of diarrhoea": "diarrhoea_type",
    "ethnic group": "ethnicity",
    "religion": "religion",
    "employment (last 12 months)": "employment",
    "type of union": "union_type",
    "times slept away from home in past 12 months": "times_away",
    "time away in past 12 months": "time_away",
    "currently pregnant": "pregnancy_status",
    "anc for last birth in the past 3 years": "anc_last_birth",
    "male circumcision": "circumcision",
}
WRAPPED = {"middle/jss/", "overweight/ obese", "anc provided by other than the"}

_WOMEN_5Y = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_BIRTHS_5Y = "Live births in the 5 years preceding the survey"
_HIV = [("Women age 15-49 tested for HIV", "female", 0, 1),
        ("Men age 15-49 tested for HIV", "male", 2, 3),
        ("Women and men age 15-49 tested for HIV", "total", 4, 5)]
_LT01 = "-0.1"          # sentinel for "<0.1" (no printed percentage is negative)

SPECS = [
    # Any, Any modern, F.ster, Pill, IUD, Inj, Impl, M.condom, F.condom, Diaphragm, Foam/jelly,
    # LAM, Other modern, Any trad, Rhythm, Withdrawal, Other, Not using, Total, N
    TableSpec("7.4.1", "Current use of contraception by background", 20,
              [Col(0, "contraceptive_prevalence_any", 19),
               Col(1, "contraceptive_prevalence_modern", 19)],
              population="Currently married women age 15-49", sex="female", age_group="15-49"),
    # Unmet (spacing, limiting, total), Met (x3), Demand (x3), % satisfied, % satisfied modern, N
    TableSpec("7.10", "Need and demand for family planning among currently married", 12,
              [Col(10, "fp_demand_satisfied_modern", 11)],
              population="Currently married women age 15-49", sex="female", age_group="15-49"),
    # NN, PNN, 1q0, 4q1, 5q0 (no CI printed)
    TableSpec("8.1", "Early childhood mortality rates", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 5-year period indicated", header_end=r"^the survey\b",
              default_breakdown=("years_preceding_survey", "Years preceding the survey")),
    TableSpec("8.2", "Early childhood mortality rates by socioeconomic", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 10-year period preceding the survey",
              paren_flag="based on 250-499 unweighted exposed persons"),
    TableSpec("8.3", "Early childhood mortality rates by demographic", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 10-year period preceding the survey",
              paren_flag="based on 250-499 unweighted exposed persons"),
    # Doctor, Nurse/midwife, CHO/nurse, TBA, No one, Total, % skilled, N women
    TableSpec("9.1", "Antenatal care", 8, [Col(6, "anc_skilled_provider", 7)],
              population=_WOMEN_5Y, sex="female", age_group="15-49"),
    # Public, Private, Home, Other, Total, % in facility, N births
    TableSpec("9.5", "Place of delivery", 7, [Col(5, "facility_delivery", 6)], population=_BIRTHS_5Y),
    # Doctor, Nurse/midwife, CHO/nurse, TBA, Relative/other, No one, Total, % skilled, % C-section, N
    TableSpec("9.6", "Assistance during delivery", 10,
              [Col(7, "skilled_birth_attendance", 9)], population=_BIRTHS_5Y),
    # <4h, 4-23h, 1-2d, 3-6d, 7-41d, DK, No PNC, Total, % in 2 days, N women
    TableSpec("9.7", "Timing of first postnatal checkup for the mother", 10,
              [Col(8, "postnatal_check_mother_2days", 9)],
              population="Women age 15-49 with a live birth in the 2 years preceding the survey (most recent birth)",
              sex="female", age_group="15-49"),
    # <1h, 1-3h, 4-23h, 1-2d, 3-6d, No PNC, Total, % in 2 days, N births
    TableSpec("9.9", "Timing of first postnatal checkup for the newborn", 9,
              [Col(7, "postnatal_check_newborn_2days", 8)],
              population="Most recent live births in the 2 years preceding the survey"),
    # Very small, Smaller, Average+, DK, Total, % reported weight, N births, % <2.5kg, N with weight
    TableSpec("10.1", "Child", 9, [Col(7, "low_birth_weight", 8)],
              population="Live births in the 5 years preceding the survey with a reported birth weight"),
    # BCG, Penta1-3, Polio0-3, Measles, Pneumo1-3, Rota1-2, YF, all age-appropriate, all basic,
    # none, % ever card, % card seen, N
    TableSpec("10.3.1", "Vaccinations by background characteristics: Children 12-23", 21,
              [Col(3, "vaccination_dtp3", 20), Col(8, "vaccination_mcv1", 20),
               Col(16, "fully_vaccinated_basic", 20), Col(15, "fully_vaccinated_national", 20)],
              population="Children age 12-23 months", age_group="12-23 months"),
    # Sought care, ORS, Homemade, ORS or homemade, Increased fluids, ORT or increased, Antibiotic,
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
    # Not bf, Exclusive, +water, +non-milk liquids, +other milk, +complementary, Total,
    # % currently bf, N youngest living with mother, % bottle, N under two
    TableSpec("11.3", "Breastfeeding status by age", 11, [Col(1, "exclusive_breastfeeding", 8)],
              population="Youngest children age 0-5 months living with their mother",
              header_end=r"^\(in months\)", default_breakdown=("age", "Age in months")),
    # Any, mild, moderate, severe, N
    TableSpec("11.7", "Prevalence of anaemia in children", 5, [Col(0, "anaemia_children", 4)],
              population="Children age 6-59 months tested for anaemia", age_group="6-59 months"),
    TableSpec("11.11", "Prevalence of anaemia in women", 5, [Col(0, "anaemia_women", 4)],
              population="Women age 15-49 tested for anaemia", sex="female", age_group="15-49"),
    # % any net, ITN, LLIN; avg any, ITN, LLIN; N hh; per 2 persons any, ITN, LLIN; N hh
    TableSpec("12.1", "Household possession of mosquito nets", 11,
              [Col(1, "itn_household_ownership", 6)], population="Households"),
    # any net, ITN, LLIN, ITN or IRS, N | in hh with ITN: ITN, N
    TableSpec("12.5", "Use of mosquito nets by children", 7, [Col(1, "itn_use_children", 4)],
              population="Children under age 5 who stayed in the household the night before the survey",
              age_group="0-59 months"),
]
# Women % HIV+, N | Men % HIV+, N | Total % HIV+, N  (one spec per sex, same table)
for _t, _title, _kw in [("14.3", "HIV prevalence by age",
                         dict(header_end=r"^Age HIV positive", default_breakdown=("age", "Age"))),
                        ("14.4", "HIV prevalence by socio-economic", {}),
                        ("14.5", "HIV prevalence by demographic", {})]:
    for _pop, _sex, _c, _b in _HIV:
        SPECS.append(TableSpec(_t, _title, 6, [Col(_c, "hiv_prevalence", _b)], population=_pop,
                               sex=_sex, age_group="15-49", **_kw))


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
    return [[re.sub(r"(?<!\S)<0\.1(?!\S)", _LT01, l) for l in p] for p in pages]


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
        if r["value"] == float(_LT01):
            r["value"], r["flag"] = 0.0, "printed as <0.1"
        if r["breakdown_value"] == "Middle/JSS/ JHS":      # wrapped over two lines in 10.8
            r["breakdown_value"] = "Middle/JSS/JHS"
        bv = r["breakdown_value"]
        if r["topic"] == "hiv_prevalence":
            if bv in ("50-59", "Total 15-59"):
                continue
            if bv == "Total 15-49":
                if r["table_ref"] != "Table 14.4":
                    continue               # same national figure reprinted in 14.3 / 14.5
                r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total",
                         geography="Total country", age_group="15-49")
        if r["table_ref"] == "Table 11.3":
            if bv == "0-5":
                r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total",
                         age_group="0-5 months")
            elif bv not in ("0-1", "2-3", "4-5", "0-3"):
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


PARSERS = {"ghana_dhs_2014": parse}
# Retained source + printed national totals, replayed by tests/test_offline.py.
SOURCE_FILE = ("Ghana", "ghana_dhs_2014_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_modern", "Currently married women age 15-49"): 22.2,
    ("fp_demand_satisfied_modern", "Currently married women age 15-49"): 39.2,
    ("anc_skilled_provider", _WOMEN_5Y): 97.3,
    ("anc_4plus_visits", _WOMEN_5Y): 87.3,
    ("skilled_birth_attendance", _BIRTHS_5Y): 73.7,
    ("facility_delivery", _BIRTHS_5Y): 73.1,
    ("vaccination_dtp3", "Children age 12-23 months"): 88.5,
    ("fully_vaccinated_basic", "Children age 12-23 months"): 77.3,
    ("stunting", "Children under age 5 (de facto, measured)"): 18.8,
    ("wasting", "Children under age 5 (de facto, measured)"): 4.7,
    ("exclusive_breastfeeding", "Youngest children age 0-5 months living with their mother"): 52.3,
    ("anaemia_children", "Children age 6-59 months tested for anaemia"): 65.7,
    ("anaemia_women", "Women age 15-49 tested for anaemia"): 42.4,
    ("itn_household_ownership", "Households"): 68.3,
    ("hiv_prevalence", "Women age 15-49 tested for HIV"): 2.8,
    ("hiv_prevalence", "Men age 15-49 tested for HIV"): 1.1,
    ("hiv_prevalence", "Women and men age 15-49 tested for HIV"): 2.0,
}
