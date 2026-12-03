"""Zambia DHS 2001-02 final report (CSO, with the Central Board of Health and ORC Macro) -> tidy health rows.

Official name: "Zambia Demographic and Health Survey 2001-2002" (2001-2002 ZDHS),
DHS-4. Carried out by the Central Statistical Office (CSO, now the Zambia
Statistics Agency) in partnership with the Central Board of Health; ORC Macro
(MEASURE DHS+) gave financial and technical assistance. Fieldwork November 2001
- May 2002 -> period 2001, reference_period "2001/02".

Source: ZamStats' own file (zamstats.gov.zm/wp-content/uploads/2023/12/
2001-02-ZDHS-Report.pdf); see sources/zambia_dhs_2001.yaml.

DHS-4 conventions (populations written as the tables state them): ANC covers
women with a live birth in the 5 years preceding the survey (most recent birth),
and "skilled" means a medically trained provider (doctor, clinical officer,
nurse/midwife), printed as its own column; delivery tables cover all live births
in the 5 years; the postnatal table covers only NON-INSTITUTIONAL most recent
births; birth weight (Table 9.7) is a distribution of ALL births in the 5 years
including those not weighed, so the "less than 2.5 kg" figure is a share of all
births (its own population); breastfeeding is for youngest children under three
(the <2, 2-3, 4-5 month rows are kept, the "<6" row is the Total); Table 11.12
has no weight-for-height above +2 SD column (no overweight).

Module-level workarounds (no engine change):
* Tables 9.2, 10.1 and 10.2 are set inside the right-hand text column: on those
  pages only the words at or right of the table title, down to the first
  full-width text line, are read (_clip_pages).
* Headings printed with a spaced footnote marker ("Antenatal care visits 2")
  lose the marker (they would read as a page footer / unknown label).
* Horizontal rules printed as runs of dashes are dropped; "Mother's age" /
  "at birth" printed on two lines are joined.
* Table 9.2 (ANC visits) is transposed, by residence only: the "4+" and
  "Number of women" rows are read directly (_anc4).
* Table 14.11 (HIV) prints men 50-54 / 55-59 rows and "Total 15-59" (men only):
  those are dropped and "Total 15-49" is the Total.
* Table 15.4's maternal mortality ratio (7 years before the survey; no CI
  printed) is read from its "Maternal mortality ratio" line (_mmr).
* Child mortality by background (8.3, 8.5) is for the 10-year period, no Total.

NOT IN THIS ROUND: demand satisfied by modern methods (Table 7.3 prints only
total demand satisfied); overweight (no +2 SD column); zinc, ORS+zinc (not
asked); newborn postnatal check (not tabulated); anaemia (no haemoglobin
testing); health insurance (not asked); ANC 8+; national-schedule vaccination.
"""
from __future__ import annotations

import re

from .dhs_report import HEADINGS as _BASE_HEADINGS
from .dhs_report import Col, TableSpec, _group_lines, _norm_heading, parse_table, read_pdf_lines, to_frame

SURVEY = "Zambia DHS 2001"
PERIOD = "2001"
REFERENCE_PERIOD = "2001/02"

HEADINGS = {
    "province": "region",
    "religion": "religion",
    "age at birth": "mother_age",
    "birth size": "size_at_birth",
    "mother's status": "mother_interview_status",
    "size at birth": "size_at_birth",
}
WRAPPED = {"number of", "secondary", "mother not-interviewed"}

_CMW = "Currently married women age 15-49"
_LB5 = "Live births in the 5 years preceding the survey"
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
HIV_W = "Women age 15-49 tested for HIV"
HIV_M = "Men age 15-49 tested for HIV"
HIV_T = "Women and men age 15-49 tested for HIV"
MMR_POP = "Live births in the 7 years preceding the survey"
_MORT = dict(unit="per_1000_live_births")
_PY = "based on 250-499 exposed persons"

SPECS = [
    # Any, Any modern, F.ster, Pill, IUD, Inj, Impl, M.condom, F.condom, Diaphragm/foam/jelly,
    # Any trad, LAM, Rhythm, Withdrawal, Other, Not using, Total, N women
    TableSpec("5.5", "Current use of contraception by background", 18,
              [Col(0, "contraceptive_prevalence_any", 17), Col(1, "contraceptive_prevalence_modern", 17)],
              population=_CMW, sex="female", age_group="15-49"),
    # NN, PNN, 1q0, 4q1, 5q0 by 5-year period preceding the survey
    TableSpec("8.1", "Early childhood mortality rates", 5,
              [Col(0, "neonatal_mortality_rate", **_MORT)],
              population="Births in the 5-year period indicated", header_end=r"^the survey\b",
              default_breakdown=("years_preceding_survey", "Years preceding the survey")),
    TableSpec("8.3", "Early childhood mortality by background", 5,
              [Col(0, "neonatal_mortality_rate", **_MORT)], population=_MORT10, paren_flag=_PY),
    TableSpec("8.5", "Early childhood mortality by demographic", 5,
              [Col(0, "neonatal_mortality_rate", **_MORT)], population=_MORT10, paren_flag=_PY),
    # Any medically trained, Doctor, Clinical officer, Nurse/midwife, Trad./other, No one,
    # Missing, Total, N women
    TableSpec("9.1", "Antenatal care", 9, [Col(0, "anc_skilled_provider", 8)],
              population=_WOMEN_LB5, sex="female", age_group="15-49"),
    # Any facility, Public, Private, Home, Other, DK/missing, Total, N births
    TableSpec("9.5", "Place of delivery", 8, [Col(0, "facility_delivery", 7)], population=_LB5),
    # Any medically trained, Doctor, CO, Nurse/midwife, TBA, Relative/friend, No one,
    # DK/missing, Total, N births
    TableSpec("9.6", "Assistance during delivery", 10,
              [Col(0, "skilled_birth_attendance", 9)], population=_LB5),
    # C-section | weight: not weighed, <2.5, 2.5+, DK, Total | size: v.small, smaller,
    # average+, DK, Total | N births
    TableSpec("9.7", "Delivery characteristics", 12, [Col(2, "low_birth_weight", 11)],
              population=_LBW),
    # Within 2 days, 3-6 days, 7-41 days, DK, No PNC, Total, N women
    TableSpec("9.8", "Postnatal care", 7, [Col(0, "postnatal_check_mother_2days", 6)],
              population=_PNC, sex="female", age_group="15-49"),
    # BCG, DPT1-3, Polio0-3, Measles, All, None, % with card, N
    TableSpec("9.13", "Vaccinations by background characteristics", 13,
              [Col(3, "vaccination_dtp3", 12), Col(8, "vaccination_mcv1", 12),
               Col(9, "fully_vaccinated_basic", 12)],
              population=_V, age_group="12-23 months"),
    # % ARI, N children, % treatment sought from facility/provider, N with ARI
    TableSpec("9.15", "Prevalence and treatment of symptoms of acute", 4,
              [Col(2, "ari_care_sought", 3)], population=_ARI, age_group="0-59 months"),
    # Taken to facility, ORS, Incr. fluids, ORS or incr., Pill/syrup, Injection, IV,
    # Home remedy, Missing, No treatment, N with diarrhoea
    TableSpec("9.18", "Diarrhoea treatment", 11, [Col(1, "diarrhoea_ors", 10)],
              population=_DIA, age_group="0-59 months"),
    # Insecticide treated, Ever soaked/dipped, Any type, % more than one, N households
    TableSpec("10.1", "Ownership of mosquito nets", 5,
              [Col(0, "itn_household_ownership", 4)], population="Households"),
    # Any net, ITN, N children
    TableSpec("10.2", "Use of mosquito nets by children", 3,
              [Col(1, "itn_use_children", 2)], population=_ITNC, age_group="0-59 months"),
    # Not bf, Exclusive, +water, +water-based, +other milk, +complementary, Total, N,
    # % bottle, N
    TableSpec("11.2", "Breastfeeding status by child", 10, [Col(1, "exclusive_breastfeeding", 7)],
              population=_EBF, age_group="0-5 months", header_end=r"^Age in months\b",
              default_breakdown=("age", "Age in months")),
    # HAZ: <-3, <-2, mean | WHZ: <-3, <-2, mean | WAZ: <-3, <-2, mean | N
    TableSpec("11.12", "Nutritional status of children", 10,
              [Col(1, "stunting", 9), Col(4, "wasting", 9), Col(7, "underweight", 9)],
              population=_ANTH, age_group="0-59 months"),
] + [TableSpec("14.11", "HIV prevalence by background", 6, [Col(i, "hiv_prevalence", i + 1)],
               population=pop, sex=sex, age_group="15-49")
     for i, sex, pop in ((0, "female", HIV_W), (2, "male", HIV_M), (4, "total", HIV_T))]

_CLIP = ("Table 9.2 Number of antenatal", "Table 10.1 Ownership of mosquito",
         "Table 10.2 Use of mosquito nets by")
_EBF_AGES = {"<2", "2-3", "4-5"}
_RULE = re.compile(r"^[\s–—_\-�]+$")


def _clip_pages(local_path: str, pages: list[list[str]]) -> list[list[str]]:
    """Re-read the pages whose table sits in the right-hand text column: keep
    only the words at or right of the table title, above the first full-width
    text line below it."""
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
                # the table ends at the first full-width text line below it: a
                # word bridging the gutter just left of the title's x
                bridge = [w[1] for w in ws if w[1] > ty and w[0] < tx - 1 and w[2] > tx - 6]
                bottom = min(bridge, default=p.rect.height)
                pages[pi] = _group_lines([w for w in ws if w[0] >= tx - 8 and ty - 2 <= w[1] < bottom])
    return pages


def _prep(pages: list[list[str]]) -> list[list[str]]:
    out = []
    for lines in pages:
        toc = sum("...." in l for l in lines) >= 3
        new, tid = [], None
        for s in lines:
            if _RULE.match(s):
                continue
            if not toc and re.match(r"^Table \d", s):
                m = re.match(r"^Table ([\d.]*\d)", s)
                tid = m.group(1) if m else None
            m = re.match(r"^(\D*[A-Za-z)]) (\d)$", s)
            if m and _norm_heading(m.group(1)) in {**_BASE_HEADINGS, **HEADINGS}:
                s = m.group(1)            # heading with a spaced footnote marker
            if s == "at birth" and new and new[-1] == "Mother's age":
                new[-1] = "Mother's age at birth"
                continue
            if tid == "14.11":
                if s.startswith("Total 15-49 "):
                    s = "Total " + s[len("Total 15-49 "):]
                elif re.match(r"^(50-54|55-59|Total 15-59) ", s):
                    continue
            if tid == "11.2":
                age = s.split(" ", 1)[0]
                if re.fullmatch(r"<?\d+(-\d+)?", age) and len(s.split()) == 11:
                    if age == "<6":
                        s = "Total " + s.split(" ", 1)[1]
                    elif age not in _EBF_AGES:
                        continue
            new.append(s)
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
    """Table 9.2 is transposed (rows = visit categories, columns = Urban, Rural, Total)."""
    lines = _last_page(pages, "Table 9.2 Number of antenatal care visits")
    num = r"([\d,]+(?:\.\d+)?)"
    four = [m for m in (re.match(rf"^4\+ {num} {num} {num}$", s) for s in lines) if m]
    nw = [m for m in (re.match(rf"^Number of women {num} {num} {num}$", s) for s in lines) if m]
    if len(four) != 1 or len(nw) != 1:
        raise ValueError("Table 9.2: '4+' or 'Number of women' row not found once")
    out = []
    for i, lab in enumerate(("Urban", "Rural", "Total")):
        slug, bl = ("total", "Total") if lab == "Total" else ("residence", "Residence")
        out.append(_rec("anc_4plus_visits", _WOMEN_LB5, slug, bl, lab, float(four[0].group(i + 1)),
                        base=float(nw[0].group(i + 1).replace(",", "")), table="9.2",
                        code="T9.2:4+", sex="female", age_group="15-49"))
    return out


def _mmr(pages) -> list[dict]:
    lines = _last_page(pages, "Table 15.4 Direct estimates of maternal mortality")
    for s in lines:
        m = re.search(r"Maternal mortality ratio\d? (\d+) \d+$", s)
        if m:
            return [_rec("maternal_mortality_ratio", MMR_POP, "total", "Total", "Total",
                         float(m.group(1)), unit="per_100000_live_births", table="15.4",
                         code="T15.4:mmr", sex="female", age_group="15-49")]
    raise ValueError("Table 15.4: MMR row not found")


def parse(local_path: str):
    pages = _prep(_clip_pages(local_path, read_pdf_lines(local_path)))
    recs: list[dict] = []
    for spec in SPECS:
        recs.extend(parse_table(pages, spec, HEADINGS, WRAPPED))
    recs.extend(_anc4(pages))
    recs.extend(_mmr(pages))
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"zambia_dhs_2001": parse}
SOURCE_FILE = ("Zambia", "zambia_dhs_2001_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_any", _CMW): 34.2,
    ("contraceptive_prevalence_modern", _CMW): 22.6,
    ("anc_skilled_provider", _WOMEN_LB5): 93.4,
    ("anc_4plus_visits", _WOMEN_LB5): 71.6,
    ("facility_delivery", _LB5): 43.6,
    ("skilled_birth_attendance", _LB5): 43.4,
    ("vaccination_dtp3", _V): 80.0,
    ("vaccination_mcv1", _V): 84.4,
    ("fully_vaccinated_basic", _V): 70.0,
    ("ari_care_sought", _ARI): 69.1,
    ("diarrhoea_ors", _DIA): 53.2,
    ("stunting", _ANTH): 46.8,
    ("wasting", _ANTH): 5.0,
    ("underweight", _ANTH): 28.1,
    ("exclusive_breastfeeding", _EBF): 40.1,
    ("itn_household_ownership", "Households"): 13.6,
    ("itn_use_children", _ITNC): 6.5,
    ("hiv_prevalence", HIV_W): 17.8,
    ("hiv_prevalence", HIV_M): 12.9,
    ("hiv_prevalence", HIV_T): 15.6,
    ("maternal_mortality_ratio", MMR_POP): 729.0,
}
