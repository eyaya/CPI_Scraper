"""Ethiopia DHS 2011 final report (CSA, with ICF International) -> tidy health rows.

Official name: "Ethiopia Demographic and Health Survey 2011" (2011 EDHS,
DHS-6). Implemented by the Central Statistical Agency (CSA, now the Ethiopian
Statistics Service) under the auspices of the Ministry of Health, with
technical assistance from ICF International (MEASURE DHS); HIV testing by the
Ethiopian Health and Nutrition Research Institute (EHNRI). Source: the file
on ess.gov.et (Wayback `id_` capture of /wp-content/uploads/2026/07/
2011-ethiopia-dhs-final-report.pdf; see sources/ethiopia_dhs_2011.yaml).
Fieldwork 27 December 2010 - 3 June 2011, so period = 2010 and
reference_period = "2010/11" (the survey's own name says 2011).

GEOGRAPHY: 9 regional states and 2 city administrations, heading "Region"
-> breakdown `region` (11 rows).

ROTATED TABLES: Tables 7.3 and 11.1 (and others) are printed as rotated text
on upright pages; `_pages` re-reads such pages in reading order (see
`_rotated_lines`). Footnote markers printed on their own line are joined to
their text so tables end where the report's notes begin.

SPECIAL CASES: ANC 4+ visits is printed by residence only (Table 9.2, visits
as rows), read by `_anc4`; the MMR is read from Table 15.3 by `_mmr`.

NOT IN THIS ROUND:
* PNC for the newborn within 2 days: not tabulated.
* diarrhoea zinc / ORS+zinc: Table 10.8 has no zinc column.
* fully vaccinated (national schedule): only "all basic vaccinations".
* ITN ownership / use: no malaria chapter in the 2011 EDHS.
* health insurance: not asked; ANC 8+ (DHS-8 only).
HIV prevalence IS in this round (Tables 13.3 by age, 13.4 by socioeconomic
characteristics; women, men and total 15-49 as three populations). MMR 676
(CI 541-810) for the 7 years before the survey (Table 15.3).

Column positions were read off each printed header and checked against a
data row; indices are 0-based among the row's numeric columns.
"""
from __future__ import annotations

import re

from .dhs_report import Col, TableSpec, _group_lines, parse_table, read_pdf_lines, to_frame

SURVEY = "Ethiopia DHS 2011"
REFERENCE_PERIOD = "2010/11"
PERIOD = "2010"

HEADINGS = {
    "birth interval in months": "birth_interval",
    "birth size": "size_at_birth",
    "number of children ever born": "children_ever_born",
    "employment (last 12 months)": "employment",
    "mother's nutritional status": "mother_nutritional_status",
    "type of diarrhoea": "diarrhoea_type",
}
WRAPPED = {"benishangul-", "not interviewed", "not interviewed,", "normal (bmi 18.5-", "overweight/obese", "thin (bmi"}

_CMW = "Currently married women age 15-49"
_WOMEN_5Y = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_WOMEN_2Y = "Women age 15-49 with a live birth in the 2 years preceding the survey (most recent birth)"
_BIRTHS_5Y = "Live births in the 5 years preceding the survey"
_LBW = "Live births in the 5 years preceding the survey with a reported birth weight"
_CH1223 = "Children age 12-23 months"
_ARI = "Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey"
_DIAR = "Children under age 5 with diarrhoea in the 2 weeks preceding the survey"
_NUT = "Children under age 5 (de facto, measured)"
_EBF = "Youngest children under age 2 living with their mother"
_AN_CH = "Children age 6-59 months tested for anaemia"
_AN_W = "Women age 15-49 tested for anaemia"
_NMR10 = "Births in the 10-year period preceding the survey"
_HIV_W = "Women age 15-49 tested for HIV"
_HIV_M = "Men age 15-49 tested for HIV"
_HIV_T = "Women and men age 15-49 tested for HIV"
_MMR_POP = "Live births in the 7 years preceding the survey"

_F = dict(sex="female", age_group="15-49")
_NMR = [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")]


def _hiv(table, title, **kw):
    """Women / Men / Total (% positive, weighted N, unweighted N) = three populations."""
    return [TableSpec(table, title, 9, [Col(i, "hiv_prevalence", i + 1)], population=pop,
                      sex=sex, age_group="15-49", **kw)
            for i, pop, sex in ((0, _HIV_W, "female"), (3, _HIV_M, "male"), (6, _HIV_T, "total"))]


SPECS = [
    # (printed rotated) Any, Any modern, F.ster, Pill, IUD, Inj, Implants, M.condom, Any trad,
    # Rhythm, Withdrawal, Other, Not using, Total, wN, uN
    TableSpec("7.3", "Current use of contraception by background", 16,
              [Col(0, "contraceptive_prevalence_any", 14),
               Col(1, "contraceptive_prevalence_modern", 14)], population=_CMW, **_F),
    # Unmet (sp, lim, tot), Met (x3), Demand (x3), % satisfied, % satisfied modern, wN, uN
    TableSpec("7.7", "Need and demand for family planning among currently married", 13,
              [Col(10, "fp_demand_satisfied_modern", 11)], population=_CMW, **_F),
    # NN, PNN, 1q0, 4q1, 5q0 by 5-year period
    TableSpec("8.1", "Early childhood mortality rates", 5, _NMR,
              population="Births in the 5-year period indicated",
              header_end=r"^Years preceding the survey\b",
              default_breakdown=("years_preceding_survey", "Years preceding the survey")),
    TableSpec("8.2", "Early childhood mortality rates by socioeconomic", 5, _NMR, population=_NMR10),
    TableSpec("8.3", "Early childhood mortality rates, by demographic", 5, _NMR, population=_NMR10),
    # Doctor, Nurse/midwife, Other HW, HEW, TBA, VCHW, Missing, No ANC, Total, % skilled, wN, uN
    TableSpec("9.1", "Antenatal care", 12, [Col(9, "anc_skilled_provider", 10)],
              population=_WOMEN_5Y, **_F),
    # Public, Private, Home, Other, Missing, Total, % facility, wN, uN
    TableSpec("9.6", "Place of delivery", 9, [Col(6, "facility_delivery", 7)], population=_BIRTHS_5Y),
    # Doctor, Nurse/midwife, HEW, TBA, VCHW, Relative/other, No one, Missing, Total, % skilled,
    # % C-section, wN, uN
    TableSpec("9.7", "Assistance during delivery", 13, [Col(9, "skilled_birth_attendance", 11)],
              population=_BIRTHS_5Y),
    # <4h, 4-23h, 1-2d, 3-6d, 7-41d, DK, No PNC, Total, % in 2 days, wN, uN
    TableSpec("9.9", "Timing of first postnatal checkup for the mother", 11,
              [Col(8, "postnatal_check_mother_2days", 9)], population=_WOMEN_2Y, **_F),
    # % reported weight | <2.5, 2.5+, Total, wN, uN | size: v.small, smaller, avg+, DK, Total, wN, uN
    TableSpec("10.1", "Child's weight and size at birth", 13, [Col(1, "low_birth_weight", 4)],
              population=_LBW),
    # BCG, DPT1-3, Polio0-3, Measles, All basic, None, % card, wN, uN
    TableSpec("10.3", "Vaccinations by background characteristics", 14,
              [Col(3, "vaccination_dtp3", 12), Col(8, "vaccination_mcv1", 12),
               Col(9, "fully_vaccinated_basic", 12)], population=_CH1223, age_group="12-23 months"),
    # % ARI, wN, uN | % care sought, % antibiotics, wN, uN
    TableSpec("10.5", "Prevalence and treatment of symptoms of ARI", 7,
              [Col(3, "ari_care_sought", 5)], population=_ARI, age_group="0-59 months"),
    # care sought, ORS, RHF, either, incr., ORT or incr., antibiotic, antimotility, home, missing,
    # no treatment, wN, uN
    TableSpec("10.8", "Diarrhoea treatment", 13, [Col(1, "diarrhoea_ors", 11)],
              population=_DIAR, age_group="0-59 months"),
    # (printed rotated) HAZ <-3, <-2, mean | WHZ <-3, <-2, >+2, mean | WAZ <-3, <-2, >+2, mean |
    # wN, uN
    TableSpec("11.1", "Nutritional status of children", 13,
              [Col(1, "stunting", 11), Col(4, "wasting", 11), Col(5, "overweight", 11),
               Col(8, "underweight", 11)], population=_NUT, age_group="0-59 months"),
    # Not bf, Excl, +water, +non-milk, +milk, +compl., Total, % bf, wN, uN, % bottle, wN, uN
    TableSpec("11.3", "Breastfeeding status by age", 13, [Col(1, "exclusive_breastfeeding", 8)],
              population=_EBF, header_end=r"^months\b", default_breakdown=("age", "Age in months")),
    # Any, mild, moderate, severe, wN, uN
    TableSpec("11.7", "Prevalence of anaemia in children", 6, [Col(0, "anaemia_children", 4)],
              population=_AN_CH, age_group="6-59 months"),
    TableSpec("11.11.1", "Prevalence of anaemia in women", 6, [Col(0, "anaemia_women", 4)],
              population=_AN_W, **_F),
    *_hiv("13.3", "HIV prevalence by age", header_end=r"^Age\b", default_breakdown=("age", "Age")),
    *_hiv("13.4", "HIV prevalence by socioeconomic"),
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
    * un-prefixed notes ("An asterisk indicates ...") become "Note: ..." and the
      page-foot "(Continued...)" loses its parenthesis."""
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


def _anc4(pages) -> list[dict]:
    """Table 9.2 prints ANC visits as ROWS by residence (Urban, Rural, Total)."""
    rx = re.compile(r"^Table 9\.2\s+Number of antenatal care visits")
    for lines in pages:
        if sum("...." in l for l in lines) >= 3 or not any(rx.match(l) for l in lines):
            continue
        i = next(k for k, l in enumerate(lines) if rx.match(l))
        nrow = next(l for l in lines[i:] if re.match(r"^(Weighted )?[Nn]umber of women ", l))
        n = [float(x.replace(",", "")) for x in nrow.split()[-3:]]
        for l in lines[i:]:
            m = re.match(r"^4\+\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)$", l)
            if m:
                return [{"topic": "anc_4plus_visits", "population": _WOMEN_5Y, "sex": "female",
                         "age_group": "15-49", "breakdown": slug, "breakdown_label": lab,
                         "breakdown_value": val, "geography": "Total country",
                         "value": float(m.group(k + 1)), "unit": "percent", "ci_low": None,
                         "ci_high": None, "base_n": n[k], "flag": "", "table_ref": "Table 9.2",
                         "series_code": f"T9.2:c{k}"}
                        for k, (slug, lab, val) in enumerate([("residence", "Residence", "Urban"),
                                                              ("residence", "Residence", "Rural"),
                                                              ("total", "Total", "Total")])]
    raise ValueError("Table 9.2 '4+' row not found")


def _mmr(pages) -> dict:
    """Table 15.3: 'Maternal mortality ratio (MMR)3' then '676 CI: (541, 810)' (the
    first such pair; the 2005 and 2000 EDHS re-estimates follow it)."""
    for lines in pages:
        if not any(l.startswith("Table 15.3 Maternal mortality") for l in lines):
            continue
        for k, l in enumerate(lines):
            if l.startswith("Maternal mortality ratio (MMR)"):
                m = re.match(r"^(\d+)\s+CI:\s*\((\d+),\s*([\d,]+)\)", lines[k + 1])
                if m:
                    v, lo, hi = (float(x.replace(",", "")) for x in m.groups())
                    return {"topic": "maternal_mortality_ratio", "population": _MMR_POP,
                            "sex": "female", "age_group": "15-49", "breakdown": "total",
                            "breakdown_label": "Total", "breakdown_value": "Total",
                            "geography": "Total country", "value": v,
                            "unit": "per_100000_live_births", "ci_low": lo, "ci_high": hi,
                            "base_n": None, "flag": "", "table_ref": "Table 15.3",
                            "series_code": "T15.3:mmr"}
    raise ValueError("Table 15.3 MMR not found")


_EBF_BANDS = {"0-1", "2-3", "4-5", "0-3", "0-5"}


def parse(local_path: str):
    pages = [[re.sub(r"^Total 15-49 ", "Total ", l) for l in p] for p in _pages(local_path)]
    recs = []
    for spec in SPECS:
        rows = parse_table(pages, spec, HEADINGS, WRAPPED)
        if spec.table == "8.3":              # birth-size rows are 5-year rates (footnote)
            rows = [r for r in rows if r["breakdown"] != "size_at_birth"]
        if spec.table == "11.3":             # EBF is an under-6-month indicator
            rows = [r for r in rows if r["breakdown_value"] in _EBF_BANDS]
        if spec.table in ("13.3", "13.4"):   # men 50-59 / 15-59 are other populations
            rows = [r for r in rows if r["breakdown_value"] not in ("50-59", "Total 15-59")]
        if spec.table == "13.3":             # national Total kept from 13.4
            rows = [r for r in rows if r["breakdown"] != "total"]
        recs.extend(rows)
    for r in recs:                           # "Benishangul-" wrapped above "Gumuz"
        if r["breakdown_value"] == "Benishangul- Gumuz":
            r["breakdown_value"] = "Benishangul-Gumuz"
            if r["breakdown"] == "region":
                r["geography"] = "Benishangul-Gumuz"
    recs += _anc4(pages) + [_mmr(pages)]
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"ethiopia_dhs_2011": parse}
SOURCE_FILE = ("Ethiopia", "ethiopia_dhs_2011_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_any", _CMW): 28.6,
    ("contraceptive_prevalence_modern", _CMW): 27.3,
    ("anc_skilled_provider", _WOMEN_5Y): 33.9,
    ("anc_4plus_visits", _WOMEN_5Y): 19.1,
    ("fp_demand_satisfied_modern", _CMW): 50.7,
    ("facility_delivery", _BIRTHS_5Y): 9.9,
    ("skilled_birth_attendance", _BIRTHS_5Y): 10.0,
    ("vaccination_dtp3", _CH1223): 36.5,
    ("vaccination_mcv1", _CH1223): 55.7,
    ("fully_vaccinated_basic", _CH1223): 24.3,
    ("anaemia_children", _AN_CH): 44.2,
    ("anaemia_women", _AN_W): 16.6,
    ("stunting", _NUT): 44.4,
    ("wasting", _NUT): 9.7,
    ("underweight", _NUT): 28.7,
    ("hiv_prevalence", _HIV_W): 1.9,
    ("hiv_prevalence", _HIV_M): 1.0,
    ("hiv_prevalence", _HIV_T): 1.5,
    ("maternal_mortality_ratio", _MMR_POP): 676.0,
}
