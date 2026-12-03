"""Ethiopia DHS 2000 final report (CSA, with ORC Macro) -> tidy health rows.

Official name: "Ethiopia Demographic and Health Survey 2000" (DHS-4).
Implemented by the Central Statistical Authority (CSA, now the Ethiopian
Statistics Service) under the aegis of the Ministry of Health, with technical
assistance from ORC Macro (MEASURE DHS+). Source: the file on ess.gov.et
(Wayback `id_` capture of /wp-content/uploads/2026/07/dhs_survey_report_2000.pdf;
see sources/ethiopia_dhs_2000.yaml). Main fieldwork February - May 2000
(callbacks to mid-June), so period = reference_period = 2000.

GEOGRAPHY: 9 regional states and 2 city administrations, heading "Region"
-> breakdown `region` (11 rows).

POPULATIONS / DEFINITIONS as the tables state them:
* ANC and delivery assistance are tabulated by "Health professional":
  read as anc_skilled_provider / skilled_birth_attendance (the report's own
  column, not derived). Place of delivery prints "Health facility" directly.
* Anthropometry (Table 11.11) uses the NCHS/CDC/WHO International Reference
  Population (not the 2006 WHO standard); no "above +2 SD" column, so no
  overweight. Its "Children of interviewed / non-interviewed mothers" rows
  are re-labelled breakdown `mother_interview_status`.
* Exclusive breastfeeding (Table 11.2): living children under 3, kept for the
  age bands within 0-5 months ("<2", "2-3", "4-5", "<4").
* NMR printed with one decimal (Tables 8.1-8.3).

SPECIAL CASES: tables set beside body text (10.17 ARI) are read from the
words right of the table's title (`_CROP`); ANC 4+ (Table 10.2, a single
total column) is read by `_anc4`; MMR 871 for the 7 years (0-6) before the
survey from Table 9.2 (no interval printed) by `_mmr`. Underscore rules
printed as text lines are dropped.

NOT IN THIS ROUND:
* demand satisfied by MODERN methods: Table 7.5 prints only "percentage of
  demand satisfied" (any method).
* PNC within 2 days: Table 10.9 prints "within 2 days" only for mothers who
  delivered outside a facility; newborn PNC not tabulated.
* low birth weight: no birth-weight table (size at birth only).
* ITN: Table 2.8 prints any bednet and "% impregnated" among households with
  a net, not ITN ownership; no net use by children.
* diarrhoea zinc / ORS+zinc, fully vaccinated (national), anaemia (no
  haemoglobin testing), HIV prevalence (no testing), health insurance.

Column positions were read off each printed header and checked against a
data row; indices are 0-based among the row's numeric columns.
"""
from __future__ import annotations

import re

from .dhs_report import Col, TableSpec, _group_lines, parse_table, read_pdf_lines, to_frame

SURVEY = "Ethiopia DHS 2000"
REFERENCE_PERIOD = "2000"
PERIOD = "2000"

HEADINGS = {
    "sex of child": "sex",
    "child's age": "age",
    "child's age in months": "age",
    "birth interval in months": "birth_interval",
    "children of non- interviewed mothers": "mother_interview_status",
    "mother's age at birth": "mother_age",
    "no. of living children": "living_children",
    "number of reasons to justify wife beating": "wife_beating_reasons",
    "medical maternity care": "maternity_care",
    "birth size": "size_at_birth",
    "eucation": "education",          # sic, Table 10.1
}
WRAPPED = {"benishangul-", "children of", "mother living in", "mother not living in",
           "secondary and", "no antenatal or", "either antenatal or", "both antenatal and"}

_CMW = "Currently married women age 15-49"
_WOMEN_5Y = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_BIRTHS_5Y = "Live births in the 5 years preceding the survey"
_CH1223 = "Children age 12-23 months"
_ARI = "Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey"
_DIAR = "Children under age 5 with diarrhoea in the 2 weeks preceding the survey"
_NUT = "Children under age 5 (de facto, measured)"
_EBF = "Living children under age 3"
_NMR10 = "Births in the 10-year period preceding the survey"
_MMR_POP = "Live births in the 7 years preceding the survey"

_F = dict(sex="female", age_group="15-49")
_NMR = [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")]

SPECS = [
    # Any, Any modern, Pill, IUD, Inj, Condom, F.ster, Implant, Any trad, Periodic abst.,
    # Withdrawal, Other, Not using, Total, N
    TableSpec("5.6.1", "Current use of contraception by background", 15,
              [Col(0, "contraceptive_prevalence_any", 14),
               Col(1, "contraceptive_prevalence_modern", 14)], population=_CMW, **_F),
    # NN, PNN, 1q0, 4q1, 5q0 by 5-year period
    TableSpec("8.1", "Early childhood mortality rates", 5, _NMR,
              population="Births in the 5-year period indicated", header_end=r"^the survey\b",
              default_breakdown=("years_preceding_survey", "Years preceding the survey")),
    TableSpec("8.2", "Early childhood mortality by socioeconomic", 5, _NMR, population=_NMR10),
    TableSpec("8.3", "Early childhood mortality by demographic", 5, _NMR, population=_NMR10),
    # Health professional, Trained TBA, Untrained TBA/other, No one, Missing, Total, N women
    TableSpec("10.1", "Antenatal care", 7, [Col(0, "anc_skilled_provider", 6)],
              population=_WOMEN_5Y, **_F),
    # Health facility, At home, Other, Total, N births
    TableSpec("10.6", "Place of delivery", 5, [Col(0, "facility_delivery", 4)], population=_BIRTHS_5Y),
    # Health professional, Trained TBA, Untrained TBA, Relative/other, No one, Total, N births
    TableSpec("10.7", "Assistance during delivery", 7, [Col(0, "skilled_birth_attendance", 6)],
              population=_BIRTHS_5Y),
    # BCG, DPT1-3, Polio0-3, Measles, All, None, % card, N
    TableSpec("10.14", "Vaccinations by background characteristics", 13,
              [Col(3, "vaccination_dtp3", 12), Col(8, "vaccination_mcv1", 12),
               Col(9, "fully_vaccinated_basic", 12)], population=_CH1223, age_group="12-23 months"),
    # % with ARI symptoms, % taken to facility/provider, N children (all children: the
    # base of the care-sought figure is not printed)
    TableSpec("10.17", "Prevalence and treatment of acute respiratory infection", 3,
              [Col(1, "ari_care_sought")], population=_ARI, age_group="0-59 months"),
    # taken to provider, ORS, RHF, either, increased, ORS/RHF/increased, pill/syrup, injection,
    # home remedy, no treatment, N
    TableSpec("10.23", "Diarrhea treatment", 11, [Col(1, "diarrhoea_ors", 10)],
              population=_DIAR, age_group="0-59 months"),
    # Not bf, Excl, +water, +water-based, +milk, +compl., Total, % bottle, N
    TableSpec("11.2", "Breastfeeding status by child's age", 9,
              [Col(1, "exclusive_breastfeeding", 8)], population=_EBF,
              header_end=r"^in months\b", default_breakdown=("age", "Age in months")),
    # HAZ <-3, <-2, mean | WHZ <-3, <-2, mean | WAZ <-3, <-2, mean | N
    TableSpec("11.11", "Nutritional status of children", 10,
              [Col(1, "stunting", 9), Col(4, "wasting", 9), Col(7, "underweight", 9)],
              population=_NUT, age_group="0-59 months"),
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


# tables printed beside a column of body text: read only the words right of the title
_CROP = {"10.17": "Prevalence and treatment of acute respiratory infection"}


def _crop(doc, pages, table, title):
    rx = re.compile(rf"^Table {re.escape(table)}\s+{re.escape(title)}")
    hits = [i for i, lines in enumerate(pages)
            if sum("...." in l for l in lines) < 3 and any(rx.match(l) for l in lines)]
    if not hits:
        raise ValueError(f"Table {table} not found for cropping")
    i = hits[-1]
    ws = doc[i].get_text("words")
    srt = sorted(ws, key=lambda w: (w[5], w[6], w[7]))
    x0 = next(a[0] for a, b in zip(srt, srt[1:]) if a[4] == "Table" and b[4] == table)
    pages[i] = _group_lines([w for w in ws if w[0] >= x0 - 1])


_NOTE_STARTS = ("An asterisk indicates", "Figures in parentheses are based", "ORS = ", "RHF = ",
                "na = ", "NA = ", "ARI = ")


def _pages(path: str) -> list[list[str]]:
    """Engine page lines, with report-specific repairs: pages set as rotated text
    re-read in reading order (`_rotated_lines`); underscore rules dropped;
    spaced table-of-contents leaders joined so the engine skips those pages;
    side-by-side tables cropped (`_CROP`); a footnote marker on its own line is
    joined to its text; un-prefixed notes become "Note: ..."."""
    import pymupdf
    pymupdf.TOOLS.mupdf_display_errors(False)
    pages = read_pdf_lines(path)
    with pymupdf.open(path) as doc:
        for i, p in enumerate(doc):
            if p.rotation == 0:
                r = _rotated_lines(p)
                if r is not None:
                    pages[i] = r
        for t, title in _CROP.items():
            _crop(doc, pages, t, title)
    out = []
    for lines in pages:
        keep: list[str] = []
        for l in lines:
            s = l.strip()
            if re.fullmatch(r"[_\s]+", s):
                continue
            s = re.sub(r"\s*_{3,}\s*", " ", s).strip()
            s = re.sub(r"(?:\s?\.){4,}", " ....", s)     # TOC leaders ". . . ." -> "...."
            s = re.sub(r"(\d\.\d)[a-z](?=\s|$)", r"\1", s)   # note letter on a value "0.0a"
            if not s:
                continue
            if keep and re.fullmatch(r"\d", keep[-1]) and re.match(r"[A-Z][a-z]", s):
                keep[-1] = f"{keep[-1]} {s}"
                continue
            if s.startswith(_NOTE_STARTS):
                s = "Note: " + s
            keep.append(s)
        out.append(keep)
    return out


def _rec(topic, pop, slug, lab, val, v, unit="percent", base=None, table="", code=""):
    return {"topic": topic, "population": pop, "sex": "female", "age_group": "15-49",
            "breakdown": slug, "breakdown_label": lab, "breakdown_value": val,
            "geography": "Total country", "value": v, "unit": unit, "ci_low": None,
            "ci_high": None, "base_n": base, "flag": "", "table_ref": table, "series_code": code}


def _anc4(pages) -> dict:
    """Table 10.2 prints one 'Percentage of women' column: '4+ 10.4'; base from
    'Number of live births 7,978' (the most recent birth of each woman)."""
    rx = re.compile(r"^Table 10\.2\s+Number of antenatal care")
    for lines in pages:
        if sum("...." in l for l in lines) >= 3 or not any(rx.match(l) for l in lines):
            continue
        v = n = None
        for l in lines:
            m = re.search(r"(?:^|\s)4\+\s+([\d.]+)$", l)
            if m and v is None:
                v = float(m.group(1))
            m = re.search(r"Number of live births\s+([\d,]+)$", l)
            if m and n is None:
                n = float(m.group(1).replace(",", ""))
        if v is not None:
            return _rec("anc_4plus_visits", _WOMEN_5Y, "total", "Total", "Total", v, base=n,
                        table="Table 10.2", code="T10.2:c0")
    raise ValueError("Table 10.2 '4+' row not found")


def _mmr(pages) -> dict:
    """Table 9.2: 'Maternal Mortality Ratio (MMR)2 871' (0-6 years before the survey)."""
    for lines in pages:
        if not any(l.startswith("Table 9.2 Direct estimates of maternal mortality") for l in lines):
            continue
        for l in lines:
            m = re.match(r"^Maternal Mortality Ratio \(MMR\)\d?\s+(\d+)$", l, re.I)
            if m:
                return _rec("maternal_mortality_ratio", _MMR_POP, "total", "Total", "Total",
                            float(m.group(1)), unit="per_100000_live_births",
                            table="Table 9.2", code="T9.2:mmr")
    raise ValueError("Table 9.2 MMR not found")


_EBF_BANDS = {"<2", "2-3", "4-5", "<4"}


def parse(local_path: str):
    pages = _pages(local_path)
    recs = []
    for spec in SPECS:
        rows = parse_table(pages, spec, HEADINGS, WRAPPED)
        if spec.table == "11.2":             # EBF is an under-6-month indicator; "4-5" is
            seen, keep = set(), []           # printed twice (age list and summary block)
            for r in rows:
                if r["breakdown_value"] in _EBF_BANDS and r["breakdown_value"] not in seen:
                    seen.add(r["breakdown_value"])
                    keep.append(r)
            rows = keep
        if spec.table in ("8.2", "8.3"):     # maternity-care / birth-size rows are 5-year rates
            rows = [r for r in rows if r["breakdown"] not in ("maternity_care", "size_at_birth")]
        if spec.table == "8.3":              # national Total kept from 8.2 (printed in both)
            rows = [r for r in rows if r["breakdown"] != "total"]
        if spec.table == "11.11":
            for r in rows:
                if r["breakdown_value"] == "Children of interviewed mothers":
                    r["breakdown"] = "mother_interview_status"
                    r["breakdown_label"] = "Mother's interview status"
        recs.extend(rows)
    for r in recs:                           # "Benishangul-" wrapped above "Gumuz"
        if r["breakdown_value"] == "Benishangul- Gumuz":
            r["breakdown_value"] = "Benishangul-Gumuz"
            if r["breakdown"] == "region":
                r["geography"] = "Benishangul-Gumuz"
    recs += [_anc4(pages), _mmr(pages)]
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"ethiopia_dhs_2000": parse}
SOURCE_FILE = ("Ethiopia", "ethiopia_dhs_2000_final_report.pdf")
CHECKS = {
    ("anc_4plus_visits", _WOMEN_5Y): 10.4,
    ("contraceptive_prevalence_any", _CMW): 8.1,
    ("contraceptive_prevalence_modern", _CMW): 6.3,
    ("anc_skilled_provider", _WOMEN_5Y): 26.7,
    ("facility_delivery", _BIRTHS_5Y): 5.0,
    ("skilled_birth_attendance", _BIRTHS_5Y): 5.6,
    ("vaccination_dtp3", _CH1223): 20.7,
    ("vaccination_mcv1", _CH1223): 26.6,
    ("fully_vaccinated_basic", _CH1223): 14.3,
    ("neonatal_mortality_rate", _NMR10): 58.1,
    ("stunting", _NUT): 51.5,
    ("wasting", _NUT): 10.5,
    ("underweight", _NUT): 47.2,
    ("maternal_mortality_ratio", _MMR_POP): 871.0,
}
