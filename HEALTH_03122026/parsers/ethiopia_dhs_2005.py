"""Ethiopia DHS 2005 final report (CSA, with ORC Macro) -> tidy health rows.

Official name: "Ethiopia Demographic and Health Survey 2005" (2005 EDHS,
DHS-5). Implemented by the Population and Housing Census Commission Office
(PHCCO, since merged into the Central Statistical Agency, now the Ethiopian
Statistics Service) under the auspices of the Ministry of Health, published by
the Central Statistical Agency with ORC Macro (MEASURE DHS). Source: the file
on ess.gov.et (Wayback `id_` capture of /wp-content/uploads/2005/10/
dhs_survey_report_2005.pdf; see sources/ethiopia_dhs_2005.yaml). Fieldwork
27 April - 30 August 2005, so period = reference_period = 2005.

GEOGRAPHY: 9 regional states and 2 city administrations, heading "Region"
-> breakdown `region` (11 rows).

POPULATIONS / DEFINITIONS as the tables state them:
* ANC and delivery assistance are tabulated by "Health professional"
  (doctor, nurse/midwife, health officer...): read as anc_skilled_provider /
  skilled_birth_attendance (the report's own column, not derived).
* Anthropometry (Table 11.11) uses the NCHS/CDC/WHO International Reference
  Population, not the 2006 WHO standard: not comparable with 2011 onward.
  The table has no "above +2 SD" column, so no overweight.
* Exclusive breastfeeding (Table 11.2): youngest children under 3 living with
  the mother, kept for the age bands within 0-5 months ("<2", "2-3", "4-5",
  "<4", "<6").

SPECIAL CASES: ANC 4+ visits by residence only (Table 9.2, read by `_anc4`;
the table shares its lines with body text, so the rows are searched, not
anchored); the MMR (673, 0-6 years before the survey, Table 15.2) is read
by `_mmr`, its 95% interval (548-799) from the table's footnote.

NOT IN THIS ROUND:
* demand satisfied by MODERN methods: Table 7.3 prints only "percentage of
  demand satisfied" (any method).
* facility delivery: Table 9.5 prints public / private sector separately with
  no "% in a health facility" column (summing would be derived).
* PNC within 2 days (mother): Table 9.7 prints the timing distribution only;
  newborn PNC not tabulated.
* fully vaccinated (national schedule), ORS+zinc, health insurance, ANC 8+:
  not tabulated.
HIV prevalence IS in this round (Tables 14.3 by age, 14.4 by socioeconomic
characteristics); ITN ownership and use (Tables 12.1, 12.2).

Column positions were read off each printed header and checked against a
data row; indices are 0-based among the row's numeric columns.
"""
from __future__ import annotations

import re

from .dhs_report import Col, TableSpec, _group_lines, parse_table, read_pdf_lines, to_frame

SURVEY = "Ethiopia DHS 2005"
REFERENCE_PERIOD = "2005"
PERIOD = "2005"

HEADINGS = {
    "birth interval in months": "birth_interval",
    "birth size": "size_at_birth",
    "children ever born": "children_ever_born",
    "number of children ever born": "children_ever_born",
    "employment (last 12 months)": "employment",
    "type of diarrhoea": "diarrhoea_type",
    "size of child at birth": "size_at_birth",
    "mother's status": "mother_interview_status",
    "altitude": "altitude",
}
WRAPPED = {"benishangul-", "not interviewed", "not interviewed,", "normal (bmi 18.5-",
           "overweight/obese", "thin (bmi", "secondary and"}

_CMW = "Currently married women age 15-49"
_WOMEN_5Y = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_BIRTHS_5Y = "Live births in the 5 years preceding the survey"
_LBW = "Live births in the 5 years preceding the survey with a reported birth weight"
_CH1223 = "Children age 12-23 months"
_ARI = "Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey"
_DIAR = "Children under age 5 with diarrhoea in the 2 weeks preceding the survey"
_NUT = "Children under age 5 (de facto, measured)"
_EBF = "Youngest children under age 3 living with their mother"
_AN_CH = "Children age 6-59 months tested for anaemia"
_AN_W = "Women age 15-49 tested for anaemia"
_HH = "Households"
_ITN_CH = "Children under age 5 who stayed in the household the night before the survey"
_NMR10 = "Births in the 10-year period preceding the survey"
_HIV_W = "Women age 15-49 tested for HIV"
_HIV_M = "Men age 15-49 tested for HIV"
_HIV_T = "Women and men age 15-49 tested for HIV"
_MMR_POP = "Live births in the 7 years preceding the survey"

_F = dict(sex="female", age_group="15-49")
_NMR = [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")]
_HDR_S = r"^characteristics?\b"


def _hiv(table, title, **kw):
    """Women / Men / Total (% positive, N) = three populations."""
    return [TableSpec(table, title, 6, [Col(i, "hiv_prevalence", i + 1)], population=pop,
                      sex=sex, age_group="15-49", **kw)
            for i, pop, sex in ((0, _HIV_W, "female"), (2, _HIV_M, "male"), (4, _HIV_T, "total"))]


SPECS = [
    # Any, Any modern, F.ster, Pill, IUD, Inj, Implants, M.condom, LAM, Any trad, Rhythm,
    # Withdrawal, Not using, Total, N
    TableSpec("5.5", "Current use of contraception by background", 15,
              [Col(0, "contraceptive_prevalence_any", 14),
               Col(1, "contraceptive_prevalence_modern", 14)], population=_CMW, **_F),
    # NN, PNN, 1q0, 4q1, 5q0 by 5-year period
    TableSpec("8.1", "Early childhood mortality rates", 5, _NMR,
              population="Births in the 5-year period indicated", header_end=r"^the survey\b",
              default_breakdown=("years_preceding_survey", "Years preceding the survey")),
    TableSpec("8.2", "Early childhood mortality rates by socioeconomic", 5, _NMR, population=_NMR10),
    TableSpec("8.3", "Early childhood mortality rates by demographic", 5, _NMR, population=_NMR10),
    # Health professional, Trained TBA, TBA/other, No one, Missing, Total, N women
    TableSpec("9.1", "Antenatal care", 7, [Col(0, "anc_skilled_provider", 6)],
              population=_WOMEN_5Y, **_F),
    # Health professional, TBA, Relative/other, No one, DK, Total, % C-section, N births
    TableSpec("9.6", "Assistance during delivery", 8, [Col(0, "skilled_birth_attendance", 7)],
              population=_BIRTHS_5Y),
    # <2.5 kg, 2.5+, Total, N with weight | size: v.small, smaller, avg+, DK, Total, N births
    TableSpec("10.1", "Child's size at birth", 10, [Col(0, "low_birth_weight", 3)],
              population=_LBW, header_end=_HDR_S),
    # BCG, DPT1-3, Polio0-3, Measles, All basic, None, % card, N
    TableSpec("10.3", "Vaccinations by background characteristics", 13,
              [Col(3, "vaccination_dtp3", 12), Col(8, "vaccination_mcv1", 12),
               Col(9, "fully_vaccinated_basic", 12)], population=_CH1223, age_group="12-23 months"),
    # % ARI, N | % care sought, % antibiotics, N with ARI
    TableSpec("10.5", "Prevalence and treatment of symptoms of ARI", 5,
              [Col(2, "ari_care_sought", 4)], population=_ARI, age_group="0-59 months"),
    # taken to provider, ORS, RHF, either, incr., any ORT, antibiotic, antimotility, zinc,
    # home remedy, missing, no treatment, N
    TableSpec("10.8", "Diarrhoea treatment", 13,
              [Col(1, "diarrhoea_ors", 12), Col(8, "diarrhoea_zinc", 12)],
              population=_DIAR, age_group="0-59 months"),
    # Not bf, Excl, +water, +non-milk, +milk, +compl., Total, N youngest, % bottle, N all
    TableSpec("11.2", "Breastfeeding status by age", 10, [Col(1, "exclusive_breastfeeding", 7)],
              population=_EBF, header_end=r"^months\b", default_breakdown=("age", "Age in months")),
    # Any, mild, moderate, severe, N
    TableSpec("11.9", "Prevalence of anaemia in children", 5, [Col(0, "anaemia_children", 4)],
              population=_AN_CH, age_group="6-59 months"),
    TableSpec("11.10", "Prevalence of anaemia in women", 5, [Col(0, "anaemia_women", 4)],
              population=_AN_W, **_F),
    # HAZ <-3, <-2, mean | WHZ <-3, <-2, mean | WAZ <-3, <-2, mean | N  (means printed "(1.8)")
    TableSpec("11.11", "Nutritional status of children", 10,
              [Col(1, "stunting", 9), Col(4, "wasting", 9), Col(7, "underweight", 9)],
              population=_NUT, age_group="0-59 months"),
    # Any net: %>=1, %>1, avg | ever-treated x3 | ITN: %>=1, %>1, avg | N households
    TableSpec("12.1", "Household possession of mosquito nets", 10,
              [Col(6, "itn_household_ownership", 9)], population=_HH, header_end=_HDR_S),
    # % any net, % ever-treated, % ITN, N children
    TableSpec("12.2", "Use of mosquito nets by children", 4, [Col(2, "itn_use_children", 3)],
              population=_ITN_CH, age_group="0-59 months"),
    *_hiv("14.3", "HIV prevalence by age", header_end=r"^Age\b", default_breakdown=("age", "Age")),
    *_hiv("14.4", "HIV prevalence by socioeconomic"),
]


def _rotated_lines(page):
    """Lines of a page whose table is set as ROTATED TEXT on an upright page
    (no /Rotate): PyMuPDF returns such words in page order, one column per
    line. Words of the dominant vertical direction are turned back into
    reading order; the horizontal running header/page number is dropped.
    None if the page is mostly horizontal text."""
    d = page.get_text("dict")
    dirs = {}
    for b in d["blocks"]:
        for li, l in enumerate(b.get("lines", [])):
            dirs[(b["number"], li)] = tuple(round(x) for x in l["dir"])
    up = sum(v == (0, -1) for v in dirs.values())
    dn = sum(v == (0, 1) for v in dirs.values())
    if max(up, dn) <= sum(v == (1, 0) for v in dirs.values()):
        return None
    want = (0, -1) if up >= dn else (0, 1)
    ws = []
    for w in page.get_text("words"):
        if dirs.get((w[5], w[6])) != want:
            continue
        if want == (0, -1):          # text runs bottom-to-top
            ws.append((-w[3], w[0], -w[1], w[2], w[4]))
        else:                        # text runs top-to-bottom
            ws.append((w[1], -w[2], w[3], -w[0], w[4]))
    return _group_lines(ws)


_NOTE_STARTS = ("An asterisk indicates", "Figures in parentheses are based", "ORS = ", "RHF = ",
                "na = ")


def _pages(path: str) -> list[list[str]]:
    """Engine page lines, with report-specific repairs:
    * pages printed as rotated text are re-read in reading order;
    * a footnote marker printed on its own line ("1" / "Computed as ...") is
      joined to its text, so the engine sees a footnote and ends the table;
    * un-prefixed notes become "Note: ..."; "(Continued...)" loses its parenthesis."""
    import pymupdf
    pymupdf.TOOLS.mupdf_display_errors(False)
    pages = read_pdf_lines(path)
    with pymupdf.open(path) as doc:
        for i, p in enumerate(doc):
            if p.rotation == 0:
                r = _rotated_lines(p)
                if r is not None:
                    pages[i] = r
    out = []
    for lines in pages:
        keep: list[str] = []
        for l in lines:
            s = l.strip()
            if keep and re.fullmatch(r"\d", keep[-1]) and re.match(r"[A-Z][a-z]", s):
                keep[-1] = f"{keep[-1]} {s}"
                continue
            if s.startswith(_NOTE_STARTS):
                s = "Note: " + s
            elif s.startswith("(Continued"):
                s = s[1:]
            keep.append(s)
        out.append(keep)
    return out


def _rec(topic, pop, slug, lab, val, v, unit="percent", base=None, lo=None, hi=None,
         table="", code="", **kw):
    r = {"topic": topic, "population": pop, "sex": "female", "age_group": "15-49",
         "breakdown": slug, "breakdown_label": lab, "breakdown_value": val,
         "geography": "Total country", "value": v, "unit": unit, "ci_low": lo, "ci_high": hi,
         "base_n": base, "flag": "", "table_ref": table, "series_code": code}
    r.update(kw)
    return r


def _anc4(pages) -> list[dict]:
    """Table 9.2 prints ANC visits as ROWS by residence (Urban, Rural, Total); the
    table is set beside body text, so its rows are found by search."""
    rx = re.compile(r"^Table 9\.2\s+Number of antenatal care visits")
    for lines in pages:
        if sum("...." in l for l in lines) >= 3 or not any(rx.match(l) for l in lines):
            continue
        i = next(k for k, l in enumerate(lines) if rx.match(l))
        n = v = None
        for l in lines[i:]:
            m = re.search(r"Number of women\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)$", l)
            if m and n is None:
                n = [float(x.replace(",", "")) for x in m.groups()]
            m = re.search(r"(?:^|\s)4\+\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)$", l)
            if m and v is None:
                v = [float(x) for x in m.groups()]
        if n and v:
            return [_rec("anc_4plus_visits", _WOMEN_5Y, slug, lab, val, v[k], base=n[k],
                         table="Table 9.2", code=f"T9.2:c{k}")
                    for k, (slug, lab, val) in enumerate([("residence", "Residence", "Urban"),
                                                          ("residence", "Residence", "Rural"),
                                                          ("total", "Total", "Total")])]
    raise ValueError("Table 9.2 '4+' row not found")


def _mmr(pages) -> dict:
    """Table 15.2: 'Maternal mortality ratio (MMR)2 673' (0-6 years before the
    survey); 95% interval from the footnote ('The true MMR for 2005 ranges from 548
    and 799')."""
    val = ci = None
    for lines in pages:
        if not any(l.startswith("Table 15.2 Direct estimates of maternal mortality") for l in lines):
            continue
        text = " ".join(lines)
        m = re.search(r"Maternal mortality ratio \(MMR\)\d?\s+(\d+)", text)
        if m:
            val = float(m.group(1))
        m = re.search(r"true MMR for 2005 ranges from (\d+)\s+(?:and|to)\s+(\d+)", text)
        if m:
            ci = (float(m.group(1)), float(m.group(2)))
    if val is None or ci is None:
        raise ValueError(f"Table 15.2 MMR not found ({val}, {ci})")
    return _rec("maternal_mortality_ratio", _MMR_POP, "total", "Total", "Total", val,
                unit="per_100000_live_births", lo=ci[0], hi=ci[1], table="Table 15.2",
                code="T15.2:mmr")


_EBF_BANDS = {"<2", "2-3", "4-5", "<4", "<6"}


def parse(local_path: str):
    pages = [[re.sub(r"^Total age 15-49 ", "Total ", l) for l in p] for p in _pages(local_path)]
    recs = []
    for spec in SPECS:
        rows = parse_table(pages, spec, HEADINGS, WRAPPED)
        if spec.table == "8.3":              # birth-size rows are 5-year rates (footnote)
            rows = [r for r in rows if r["breakdown"] != "size_at_birth"]
        if spec.table == "11.2":             # EBF is an under-6-month indicator
            rows = [r for r in rows if r["breakdown_value"] in _EBF_BANDS]
        if spec.table in ("14.3", "14.4"):   # men 50-59 / 15-59 are other populations
            rows = [r for r in rows
                    if r["breakdown_value"] not in ("50-54", "55-59", "Total age 15-59")]
        if spec.table == "14.3":             # national Total kept from 14.4
            rows = [r for r in rows if r["breakdown"] != "total"]
        recs.extend(rows)
    for r in recs:                           # "Benishangul-" wrapped above "Gumuz"
        if r["breakdown_value"] == "Benishangul- Gumuz":
            r["breakdown_value"] = "Benishangul-Gumuz"
            if r["breakdown"] == "region":
                r["geography"] = "Benishangul-Gumuz"
    recs += _anc4(pages) + [_mmr(pages)]
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"ethiopia_dhs_2005": parse}
SOURCE_FILE = ("Ethiopia", "ethiopia_dhs_2005_final_report.pdf")
CHECKS = {
    ("anc_skilled_provider", _WOMEN_5Y): 27.6,
    ("anc_4plus_visits", _WOMEN_5Y): 12.2,
    ("contraceptive_prevalence_any", _CMW): 14.7,
    ("contraceptive_prevalence_modern", _CMW): 13.9,
    ("skilled_birth_attendance", _BIRTHS_5Y): 5.7,
    ("vaccination_dtp3", _CH1223): 31.9,
    ("vaccination_mcv1", _CH1223): 34.9,
    ("fully_vaccinated_basic", _CH1223): 20.4,
    ("anaemia_children", _AN_CH): 53.5,
    ("anaemia_women", _AN_W): 26.6,
    ("itn_household_ownership", _HH): 3.4,
    ("stunting", _NUT): 46.5,
    ("wasting", _NUT): 10.5,
    ("underweight", _NUT): 38.4,
    ("hiv_prevalence", _HIV_W): 1.9,
    ("hiv_prevalence", _HIV_M): 0.9,
    ("hiv_prevalence", _HIV_T): 1.4,
    ("maternal_mortality_ratio", _MMR_POP): 673.0,
}
