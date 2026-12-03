"""Eritrea DHS 2002 final report (NSEO, with ORC Macro) -> tidy health rows.

Official name: "Eritrea Demographic and Health Survey 2002" (2002 EDHS), DHS-4.
Implemented by the National Statistics and Evaluation Office (NSEO, now the
National Statistics Office) with ORC Macro (MEASURE DHS+). Fieldwork late
March - early July 2002 -> period 2002, reference_period "2002".

SOURCE -- DHS PROGRAM FALLBACK: no Eritrean government host resolves (every
.gov.er name is NXDOMAIN) and the Internet Archive holds no capture of an
NSO/NSEO domain, so the DHS Program copy (FR137) is used; see
sources/eritrea_dhs_2002.yaml.

Geography: the six zobas -> breakdown `region`. Residence is printed as
Total urban / Asmara / Other towns / Rural.

DHS-4 conventions (populations written as the tables state them): ANC and
delivery tables print the PROVIDER / PLACE distribution only, with no
"skilled" or "health facility" summary column -- so skilled ANC, skilled
birth attendance and facility delivery are NOT emitted (never summed);
birth weight (Table 9.7) is a distribution of ALL births in the 5 years
including those not weighed, so "less than 2.5 kg" is a share of all births
(its own population); the postnatal table covers only NON-INSTITUTIONAL most
recent births; breastfeeding is for youngest children under three (<2, 2-3,
4-5 month rows kept, the "<6" row is the national figure).

Module-level workarounds (no engine change):
* horizontal rules printed as runs of dashes are dropped;
* Table 9.19 is set inside the right-hand text column: on that page only the
  words at or right of the table title are read (_clip_pages, as Zambia 2001);
* Table 9.2 (ANC visits) is transposed by residence: its "4+" and "Number of
  women" rows are read directly (_anc4);
* Table 8.3's "Birth size" rows are 5-year rates in a 10-year table: dropped;
* Table 10.11 repeats Table 10.10's Total row: kept once (10.10).

NOT IN THIS ROUND: skilled ANC, skilled birth attendance and facility
delivery (no summary column, see above); demand satisfied by modern methods
(Table 7.3 prints demand satisfied by any method only); ITN household
ownership (Table 2.11 is ANY net); overweight (no +2 SD column); zinc, ORS +
zinc; newborn postnatal check; anaemia and HIV (no biomarker testing); maternal
mortality (not estimated in this report); health insurance; ANC 8+.
"""
from __future__ import annotations

import re

from .dhs_report import HEADINGS as _BASE_HEADINGS
from .dhs_report import Col, TableSpec, _group_lines, _norm_heading, parse_table, read_pdf_lines, to_frame

SURVEY = "Eritrea DHS 2002"
PERIOD = "2002"
REFERENCE_PERIOD = "2002"

HEADINGS = {
    "zoba": "region",
    "age at birth": "mother_age",
    "mother's age at birth": "mother_age",
    "child's sex": "sex",
    "child's age in months": "age",
    "previous birth interval": "birth_interval",
    "birth size": "size_at_birth",
    "size at birth": "size_at_birth",
    "wealth index": "wealth_quintile",
    "number of living children": "living_children",
    "mother's education": "education",
    "mother's nutritional status": "mother_nutritional_status",
    "mother's interview status": "mother_interview_status",
    "mother's status": "mother_interview_status",
}
WRAPPED = {"mother not in the", "mother not interviewed: mother not in the", "number of", "secondary"}

_CMW = "Currently married women age 15-49"
_WOMEN_LB5 = "Women with a live birth in the 5 years preceding the survey (most recent birth)"
_LBW = "Live births in the 5 years preceding the survey (all births, including those not weighed)"
_PNC = ("Women with a non-institutional live birth in the 5 years preceding the survey "
        "(most recent non-institutional birth)")
_V = "Children age 12-23 months"
_ARI = "Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey"
_DIA = "Children under age 5 with diarrhoea in the 2 weeks preceding the survey"
_ANTH = "Children under age 5 (de facto, measured)"
_EBF = "Youngest children age 0-5 months living with their mother"
_ITNC = "Children under age 5"
_MORT10 = "Births in the 10-year period preceding the survey"
_MORT = dict(unit="per_1000_live_births")
_PY = "based on 250-499 unweighted cases"
_W = dict(sex="female", age_group="15-49")

SPECS = [
    # Any, Any modern, F.ster, Pill, IUD, Inj, M.condom, Foam/jelly, Any trad, LAM,
    # Periodic abstinence, Withdrawal, Not using, Total, N women
    TableSpec("5.11", "Current use of contraception by background", 15,
              [Col(0, "contraceptive_prevalence_any", 14), Col(1, "contraceptive_prevalence_modern", 14)],
              population=_CMW, **_W),
    # NN, PNN, 1q0, 4q1, 5q0 by 5-year period ("0-4 1997-2001" is the label)
    TableSpec("8.1", "Early childhood mortality rates", 5,
              [Col(0, "neonatal_mortality_rate", **_MORT)],
              population="Births in the 5-year period indicated", header_end=r"^the survey\b",
              default_breakdown=("years_preceding_survey", "Years preceding the survey")),
    TableSpec("8.2", "Early childhood mortality rates by socioeconomic", 5,
              [Col(0, "neonatal_mortality_rate", **_MORT)], population=_MORT10, paren_flag=_PY),
    TableSpec("8.3", "Early childhood mortality rates by demographic", 5,
              [Col(0, "neonatal_mortality_rate", **_MORT)], population=_MORT10, paren_flag=_PY),
    # C-section | weight: not weighed, <2.5, 2.5+, DK, Total | size: v.small, smaller,
    # average+, DK, Total | N births
    TableSpec("9.7", "Delivery characteristics", 12, [Col(2, "low_birth_weight", 11)],
              population=_LBW),
    # Within 2 days, 3-6 days, 7-41 days, DK, No PNC, Total, N women
    TableSpec("9.8", "Postnatal care by background", 7, [Col(0, "postnatal_check_mother_2days", 6)],
              population=_PNC, **_W),
    # BCG, DPT1-3, Polio0-3, Measles, All, None, % with card, N
    TableSpec("9.12", "Vaccinations by background characteristics", 13,
              [Col(3, "vaccination_dtp3", 12), Col(8, "vaccination_mcv1", 12),
               Col(9, "fully_vaccinated_basic", 12)],
              population=_V, age_group="12-23 months"),
    # % ARI, N children, % treatment sought from facility/provider, N with ARI
    TableSpec("9.13", "Prevalence and treatment of symptoms of acute", 4,
              [Col(2, "ari_care_sought", 3)], population=_ARI, age_group="0-59 months"),
    # Taken to provider, ORS, RHF, ORS or RHF, Incr. fluids, ORS/RHF/incr., Pill/syrup,
    # Injection, IV, Home remedy, Missing, No treatment, N with diarrhoea
    TableSpec("9.17", "Diarrhea treatment", 13, [Col(1, "diarrhoea_ors", 12)],
              population=_DIA, age_group="0-59 months"),
    # Any net, ITN, N children
    TableSpec("9.19", "Use of mosquito nets by children", 3,
              [Col(1, "itn_use_children", 2)], population=_ITNC, age_group="0-59 months"),
    # Not bf, Exclusive, +water, +water-based, +other milk, +complementary, Total, N,
    # % bottle, N
    TableSpec("10.2", "Breastfeeding status by child", 10, [Col(1, "exclusive_breastfeeding", 7)],
              population=_EBF, age_group="0-5 months", header_end=r"^Age in months\b",
              default_breakdown=("age", "Age in months")),
    # HAZ: <-3, <-2, mean | WHZ: <-3, <-2, mean | WAZ: <-3, <-2, mean | N
    TableSpec("10.10", "Nutritional status of children by child", 10,
              [Col(1, "stunting", 9), Col(4, "wasting", 9), Col(7, "underweight", 9)],
              population=_ANTH, age_group="0-59 months"),
    TableSpec("10.11", "Nutritional status of children by mother", 10,
              [Col(1, "stunting", 9), Col(4, "wasting", 9), Col(7, "underweight", 9)],
              population=_ANTH, age_group="0-59 months"),
]

_CLIP = ("Table 9.19 Use of mosquito nets by",)
_EBF_AGES = {"<2", "2-3", "4-5"}
_RULE = re.compile(r"^[\s–—_\-�]+$")


def _clip_pages(local_path: str, pages: list[list[str]]) -> list[list[str]]:
    """Re-read pages whose table sits in the right-hand text column: keep only
    the words at or right of the table title."""
    import pymupdf
    pymupdf.TOOLS.mupdf_display_errors(False)
    with pymupdf.open(local_path) as doc:
        for pi, p in enumerate(doc):
            text = p.get_text()
            if "...." in text:
                continue
            for title in _CLIP:
                if title not in " ".join(text.split()):
                    continue
                key = title.split()[:3]
                ws = p.get_text("words")
                hit = [w for i, w in enumerate(ws[:-2])
                       if [w[4], ws[i + 1][4], ws[i + 2][4]] == key]
                if not hit:
                    continue
                tx, ty = hit[0][0], hit[0][1]
                pages[pi] = _group_lines([w for w in ws if w[0] >= tx - 8 and w[1] >= ty - 2])
    return pages


def _prep(pages: list[list[str]]) -> list[list[str]]:
    allh = {**_BASE_HEADINGS, **HEADINGS}
    out = []
    for lines in pages:
        toc = sum("...." in l for l in lines) >= 3
        new, tid, sub = [], None, False
        for s in lines:
            if _RULE.match(s) or not s.strip():
                continue
            s = s.replace("�", "").strip()
            if not s:
                continue
            if not toc and re.match(r"^Table \d", s):
                m = re.match(r"^Table ([\d.]*\d)", s)
                tid = m.group(1) if m else None
            m = re.match(r"^(\D*[A-Za-z)])\s?(\d)$", s)
            if m and _norm_heading(m.group(1)) in allh:
                s = m.group(1)            # heading with a footnote marker ("Birth size3")
            if tid == "10.2":
                age = s.split(" ", 1)[0]
                if re.fullmatch(r"<?\d+(-\d+)?", age) and len(s.split()) == 11:
                    if age == "<6":
                        s = "Total " + s.split(" ", 1)[1]
                    elif age not in _EBF_AGES:
                        continue
            if tid == "10.11" and re.match(r"^Total [\d(]", s):
                new.append("Note: (end of table)")   # repeats Table 10.10's Total
                continue
            # 10.10/10.11: footnote markers glued to row labels ("First birth3",
            # "household3"); 10.11's sub-heading "Mother not interviewed 2" is
            # carried into its two rows so they stay distinguishable
            s = re.sub(r"^(First birth|household)\d ", r"\1 ", s)
            # 9.12 prints this survey's total as "Total 2002" and the 1995 EDHS
            # total below it ("Total 1995", another survey: not emitted)
            if tid == "9.12":
                s = re.sub(r"^Total 2002 ", "Total ", s)
            if tid == "10.11" and s == "Mother not interviewed 2":
                sub = True
                continue
            if tid == "10.11" and s.startswith(("Mother in household", "Mother not in the")) and sub:
                s = "Mother not interviewed: " + s
            if not s.startswith(("Mother", "household")):
                sub = sub and s.startswith("household")
            new.append(s)
            # DHS-4 prints Total LAST: it ends the table, even where running
            # text follows with no Note line (Table 9.7)
            if not toc and re.match(r"^Total (?!urban)\S*\s?[\d(]", s):
                new.append("Note: (end of table)")
        out.append(new)
    return out


def _last_page(pages, title):
    hits = [pi for pi, p in enumerate(pages)
            if sum("...." in l for l in p) < 3 and any(title in l for l in p)]
    if not hits:
        raise ValueError(f"{title!r} not found")
    return pages[hits[-1]]


def _rec(topic, population, slug, blabel, bval, value, unit="percent", base=None,
         table="", code="", sex="total", age_group="Total"):
    return {"topic": topic, "population": population, "sex": sex, "age_group": age_group,
            "breakdown": slug, "breakdown_label": blabel, "breakdown_value": bval,
            "geography": "Total country", "value": value, "unit": unit, "ci_low": None,
            "ci_high": None, "base_n": base, "flag": "", "table_ref": f"Table {table}",
            "series_code": code}


def _anc4(pages) -> list[dict]:
    """Table 9.2 is transposed: columns Total urban, Asmara, Other towns, Rural, Total."""
    lines = _last_page(pages, "Table 9.2 Number of antenatal care visits")
    num = r"([\d,]+(?:\.\d+)?)"
    row = rf"{num} {num} {num} {num} {num}"
    four = [m for m in (re.match(rf"^4\+ {row}$", s) for s in lines) if m]
    nw = [m for m in (re.match(rf"^Number of women {row}$", s) for s in lines) if m]
    if len(four) != 1 or len(nw) != 1:
        raise ValueError("Table 9.2: '4+' or 'Number of women' row not found once")
    out = []
    for i, lab in enumerate(("Total urban", "Asmara", "Other towns", "Rural", "Total")):
        slug, bl = ("total", "Total") if lab == "Total" else ("residence", "Residence")
        out.append(_rec("anc_4plus_visits", _WOMEN_LB5, slug, bl, lab, float(four[0].group(i + 1)),
                        base=float(nw[0].group(i + 1).replace(",", "")), table="9.2",
                        code="T9.2:4+", **_W))
    return out


def _fix(r: dict) -> dict | None:
    if r["table_ref"] == "Table 8.3" and r["breakdown"] == "size_at_birth":
        return None               # 5-year rates (footnote 3) in a 10-year table
    return r


def parse(local_path: str):
    pages = _prep(_clip_pages(local_path, read_pdf_lines(local_path)))
    recs: list[dict] = []
    for spec in SPECS:
        recs.extend(r for r in map(_fix, parse_table(pages, spec, HEADINGS, WRAPPED)) if r)
    recs.extend(_anc4(pages))
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"eritrea_dhs_2002": parse}
SOURCE_FILE = ("Eritrea", "eritrea_dhs_2002_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_any", _CMW): 8.0,
    ("contraceptive_prevalence_modern", _CMW): 5.1,
    ("anc_4plus_visits", _WOMEN_LB5): 40.9,
    ("low_birth_weight", _LBW): 2.2,
    ("postnatal_check_mother_2days", _PNC): 1.9,
    ("vaccination_dtp3", _V): 82.8,
    ("vaccination_mcv1", _V): 84.2,
    ("fully_vaccinated_basic", _V): 75.9,
    ("ari_care_sought", _ARI): 43.6,
    ("diarrhoea_ors", _DIA): 44.7,
    ("itn_use_children", _ITNC): 4.2,
    ("exclusive_breastfeeding", _EBF): 52.0,
    ("stunting", _ANTH): 37.6,
    ("wasting", _ANTH): 12.6,
    ("underweight", _ANTH): 39.6,
}
