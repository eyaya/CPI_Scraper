"""Eritrea Population and Health Survey 2010 final report (NSO, with Fafo) -> tidy health rows.

Official name: "Eritrea Population and Health Survey 2010" (EPHS2010),
carried out by the National Statistics Office (NSO) of Eritrea with
technical assistance from Fafo AIS (Oslo) and the Kenya Medical Research
Institute; funded by NORAD, UNICEF, UNFPA, UNDP, WHO and the Ministry of
Health. Report dated August 2013 (citation: "National Statistics Office (NSO)
[Eritrea] and Fafo AIS. 2013"). DHS-style questionnaire and tables, a
follow-up to the 2002 EDHS. Fieldwork January - July 2010 -> period 2010,
reference_period "2010". survey_type "dhs" (a DHS-model population and
health survey).

SOURCE -- FAFO COPY (fallback): no Eritrean government host resolves (every
.gov.er name is NXDOMAIN, no Wayback capture), so the report is read from
the copy posted by Fafo, the NSO's named technical partner and co-publisher
(fafo.no/images/pub/2013/EPHS2010.pdf); see sources/eritrea_ephs_2010.yaml.

Geography: the six zobas -> breakdown `region`; residence printed as Total
urban / Asmara / Other Town / Rural.

Module-level handling (shared engine unchanged):
* pages are read in the text's own orientation (gambia_dhs_2013's reader):
  Tables 10-8 and 11-1 are printed sideways;
* the second page of Tables 10-8 and 11-1 carries no title or "continued"
  line: a continuation title and header marker are inserted (_prep);
* table ids are printed with a hyphen ("Table 9-1") and kept so;
* labels broken at a hyphen ("Gash-" / "Barka") are rejoined;
* sub-rows printed with a leading ".." ("..Asmara") lose the dots;
* Table 8-3's "Birth size" rows are 5-year rates in a 10-year table: dropped;
* Table 9-2 (ANC visits) is transposed by residence: its "4+" and "Number of
  women" rows are read directly (_anc4);
* Table 11-3 is by age only: rows 0-1, 2-3, 4-5 kept, the "0-5" row is the
  national exclusive breastfeeding figure;
* HIV: Table 14-4 (by age) gives the 15-49 totals ("Total 15-49" read as
  Total; the men-only 50-59 and "Total men 15-59" rows are outside the 15-49
  population and dropped); its age row printed "25-39" between 30-34 and
  40-44 is a misprint for 35-39: label kept as printed, age_group 35-39.
  Table 14-5 repeats the totals (not re-emitted); its "-" cell is not
  applicable;
* MMR is the one-line statement in Table 17-2 (0-4 years before the survey).

NOT IN THIS ROUND: demand satisfied by modern methods (Table 7-4 prints
demand satisfied by any method only); postnatal check within 2 days (Table
9-7 prints <4 h, 4-23 h, 1-2 days separately, no summary -- never summed);
newborn postnatal check (not tabulated); ITN household ownership (Table 12-1
is ANY net); zinc, ORS+zinc; anaemia (not tested); health insurance; ANC 8+;
Table 14-6 (HIV by demographic characteristics, rounded to one decimal,
repeats the totals; not read).
"""
from __future__ import annotations

import re

from .dhs_report import HEADINGS as _BASE_HEADINGS
from .dhs_report import Col, TableSpec, _norm_heading, parse_table, to_frame
from .gambia_dhs_2013 import _read_pages

SURVEY = "Eritrea EPHS 2010"
PERIOD = "2010"
REFERENCE_PERIOD = "2010"

HEADINGS = {
    "zoba": "region",
    "mother's age at birth": "mother_age",
    "child's sex": "sex",
    "age (in months)": "age",
    "type of diarrhea": "diarrhoea_type",
    "birth interval in months": "birth_interval",
    "previous birth interval": "birth_interval",
    "birth size": "size_at_birth",
    "size at birth": "size_at_birth",
    "wealth quintile": "wealth_quintile",
    "mother's education": "education",
    "mother's nutritional status": "mother_nutritional_status",
    "mother's interview status": "mother_interview_status",
    "employment (last 12 months )": "employment",
    "employment (last 12 months)": "employment",
}
WRAPPED = {"debubawi", "semenawi", "other", "secondary or", "secondary", "mother's", "type of", "no"}

_CMW = "Currently married women age 15-49"
_WOMEN_LB5 = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_LB5 = "Live births in the 5 years preceding the survey"
_LBW = "Live births in the 5 years preceding the survey with a reported birth weight"
_V = "Children age 12-23 months"
_ARI = "Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey"
_DIA = "Children under age 5 with diarrhoea in the 2 weeks preceding the survey"
_ANTH = "Children under age 5 (de facto, measured)"
_EBF = "Youngest children age 0-5 months living with their mother"
_ITNC = "Children under age 5"
_MORT10 = "Births in the 10-year period preceding the survey"
_MMR_POP = "Live births in the 0-4 years preceding the survey"
HIV_W = "Women age 15-49 tested for HIV"
HIV_M = "Men age 15-49 tested for HIV"
HIV_T = "Women and men age 15-49 tested for HIV"
_MORT = dict(unit="per_1000_live_births")
_W = dict(sex="female", age_group="15-49")
_BG = r"^(background|demographic)?\s*characteristics?\b(?!\s*,)"


def _hiv(table, title, cols, **kw):
    """cols: ((value, base) for women, men, total)."""
    return [TableSpec(table, title, 6, [Col(v, "hiv_prevalence", b)], population=pop, sex=sex,
                      age_group="15-49", **kw)
            for (v, b), sex, pop in zip(cols, ("female", "male", "total"), (HIV_W, HIV_M, HIV_T))]


SPECS = [
    # Any, Any modern, F.ster, Pill, IUD, Inj, Impl, M.condom, LAM, Any trad, Rhythm,
    # Withdrawal, Not using, Total, N
    TableSpec("5-7", "Current use of contraception by background", 15,
              [Col(0, "contraceptive_prevalence_any", 14), Col(1, "contraceptive_prevalence_modern", 14)],
              population=_CMW, **_W),
    # NN, PNN, 1q0, 4q1, 5q0 ("0-4 2005-2009" is the label)
    TableSpec("8-1", "Early childhood mortality rates", 5,
              [Col(0, "neonatal_mortality_rate", **_MORT)],
              population="Births in the 5-year period indicated", header_end=r"^the survey\b",
              default_breakdown=("years_preceding_survey", "Years preceding the survey")),
    TableSpec("8-2", "Early childhood mortality rates by socio", 5,
              [Col(0, "neonatal_mortality_rate", **_MORT)], population=_MORT10, header_end=_BG,
              paren_flag="based on 250-499 unweighted cases"),
    TableSpec("8-3", "Early childhood mortality rates by demographic", 5,
              [Col(0, "neonatal_mortality_rate", **_MORT)], population=_MORT10, header_end=_BG,
              paren_flag="based on 250-499 unweighted cases"),
    # Doctor, Nurse/midwife, Assoc. nurse/midwife, CHW, TBA, Other, No one, Missing, Total,
    # % skilled, N women
    TableSpec("9-1", "Antenatal care", 11, [Col(9, "anc_skilled_provider", 10)],
              population=_WOMEN_LB5, header_end=_BG, **_W),
    # Public, Private, Home, Other, Missing, Total, % facility, N births
    TableSpec("9-5", "Place of delivery", 8, [Col(6, "facility_delivery", 7)], population=_LB5,
              header_end=_BG),
    # Doctor, Nurse/midwife, Aux., TBA, Relative, No one, DK, Total, % skilled, % CS, N births
    TableSpec("9-6", "Assistance during delivery", 11, [Col(8, "skilled_birth_attendance", 10)],
              population=_LB5, header_end=_BG),
    # weight: <2.5, 2.5+, Total, N reported | % reported | size: v.small, smaller, avg+, DK,
    # Total, N births
    TableSpec("10-1", "Child", 11, [Col(0, "low_birth_weight", 3)], population=_LBW,
              header_end=r"^a?characteristic\b"),
    # BCG, DPT1-3, Polio0-3, Measles, All basic, None, % card, N
    TableSpec("10-3", "Vaccinations by background characteristics", 13,
              [Col(3, "vaccination_dtp3", 12), Col(8, "vaccination_mcv1", 12),
               Col(9, "fully_vaccinated_basic", 12)],
              population=_V, age_group="12-23 months", header_end=_BG),
    # % ARI, N, % sought, N with ARI
    TableSpec("10-5", "Prevalence and treatment of symptoms of ARI", 4,
              [Col(2, "ari_care_sought", 3)], population=_ARI, age_group="0-59 months", header_end=_BG),
    # sought, ORS, RHF, ORS or RHF, incr., ORT or incr., homemade, pill/syrup, injection,
    # herbal, other, no treatment, N
    TableSpec("10-8", "Diarrhea Treatment", 13, [Col(1, "diarrhoea_ors", 12)],
              population=_DIA, age_group="0-59 months", header_end=_BG),
    # HAZ <-3, <-2, mean | WHZ <-3, <-2, >+2, mean | WAZ <-3, <-2, >+2, mean | N
    TableSpec("11-1", "Nutritional status of children", 12,
              [Col(1, "stunting", 11), Col(4, "wasting", 11), Col(5, "overweight", 11),
               Col(8, "underweight", 11)],
              population=_ANTH, age_group="0-59 months", header_end=_BG),
    # Not bf, Excl., water, nonmilk, other milk, compl., Total, % bf, N youngest, % bottle, N
    TableSpec("11-3", "Breastfeeding status by child", 11, [Col(1, "exclusive_breastfeeding", 8)],
              population=_EBF, age_group="0-5 months", header_end=r"^months\b",
              default_breakdown=("age", "Age in months")),
    # any net, ever-treated net, ITN, N
    TableSpec("12-2", "Use of mosquito nets by children", 4, [Col(2, "itn_use_children", 3)],
              population=_ITNC, age_group="0-59 months", header_end=_BG),
    # Female: N, % | Male: N, % | Total: N, %
    *_hiv("14-4", "HIV prevalence by age and sex", ((1, 0), (3, 2), (5, 4)),
          header_end=r"^Age Number\b", default_breakdown=("age", "Age")),
    # Women: %, N | Men: %, N | Total: %, N
    *_hiv("14-5", "HIV prevalence by socioeconomic", ((0, 1), (2, 3), (4, 5)), header_end=_BG),
]

_EBF_AGES = {"0-1", "2-3", "4-5"}
# second pages printed with no title: (first line of the page, table id)
_UNTITLED = {"Zoba": "10-8", "Mother’s nutritional status": "11-1"}


def _prep(pages: list[list[str]]) -> list[list[str]]:
    out = []
    prev_tid = None
    for lines in pages:
        toc = sum("...." in l for l in lines) >= 3
        new, tid = [], None
        if lines and lines[0] in _UNTITLED and prev_tid == _UNTITLED[lines[0]]:
            tid = prev_tid
            new = [f"Table {tid} (Continued)", "Background characteristic"]
        hy = ""
        for s in lines:
            s = s.strip()
            if not s:
                continue
            if re.fullmatch(r"[A-Z][a-z]+-", s):
                hy = s                    # hyphen-broken label: "Gash-" / "Barka ..."
                continue
            s, hy = hy + s, ""
            if s in ("at birth", "birth") and new and new[-1] in ("Mother’s age", "Mother’s age at"):
                new[-1] = "Mother’s age at birth"     # heading printed over two lines
                continue
            if not toc and (m := re.match(r"^Table (\d+-\d+)\s", s)):
                tid = m.group(1)
            s = re.sub(r"^\.\.(?=\S)", "", s)
            m = re.match(r"^(\D*[A-Za-z)])\s?(\d)$", s)
            if m and _norm_heading(m.group(1)) in {**_BASE_HEADINGS, **HEADINGS}:
                s = m.group(1)            # heading with a footnote marker ("Mother’s education6")
            s = re.sub(r"^(First birth)\d ", r"\1 ", s)
            if tid == "11-3":
                age = s.split(" ", 1)[0]
                if re.fullmatch(r"\d+-\d+", age) and len(s.split()) == 12:
                    if age == "0-5":
                        s = "Total " + s.split(" ", 1)[1]
                    elif age not in _EBF_AGES:
                        continue
            if tid == "8-3" and re.match(r"^(Birth size\d?$|Small/very small |Average or larger |DK/Missing )", s):
                continue                  # 5-year rates (footnote 3) in a 10-year table
            if tid in ("14-4", "14-5"):
                if re.match(r"^(50-59|Total men 15-59|na na na$)", s):
                    continue
                if tid == "14-5" and s.startswith("Total 15-49 "):
                    s = "Note: (totals as in Table 14-4)"
                else:
                    s = re.sub(r"^Total 15-49 ", "Total ", s)
                s = re.sub(r" - ", " na ", s)
            new.append(s)
        if new and tid:
            prev_tid = tid
        out.append(new)
    return out


def _last_page(pages, title):
    hits = [pi for pi, p in enumerate(pages)
            if sum("...." in l for l in p) < 3 and any(l.startswith(title) for l in p)]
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
    """Table 9-2 is transposed: columns Total urban, Asmara, Other Town, Rural, Total."""
    lines = _last_page(pages, "Table 9-2 Number of antenatal care visits")
    num = r"([\d,]+(?:\.\d+)?)"
    row = rf"{num} {num} {num} {num} {num}"
    four = [m for m in (re.match(rf"^4\+ {row}$", s) for s in lines) if m]
    nw = [m for m in (re.match(rf"^Number of women {row}$", s) for s in lines) if m]
    if len(four) != 1 or len(nw) != 1:
        raise ValueError("Table 9-2: '4+' or 'Number of women' row not found once")
    out = []
    for i, lab in enumerate(("Total urban", "Asmara", "Other Town", "Rural", "Total")):
        slug, bl = ("total", "Total") if lab == "Total" else ("residence", "Residence")
        out.append(_rec("anc_4plus_visits", _WOMEN_LB5, slug, bl, lab, float(four[0].group(i + 1)),
                        base=float(nw[0].group(i + 1).replace(",", "")), table="9-2",
                        code="T9-2:4+", **_W))
    return out


def _mmr(pages) -> list[dict]:
    lines = _last_page(pages, "Table 17-2 Direct estimates of maternal mortality")
    for s in lines:
        m = re.match(r"^Maternal Mortality Ratio (\d+)$", s)
        if m:
            return [_rec("maternal_mortality_ratio", _MMR_POP, "total", "Total", "Total",
                         float(m.group(1)), unit="per_100000_live_births", table="17-2",
                         code="T17-2:mmr", **_W)]
    raise ValueError("Table 17-2: MMR line not found")


def _fix(r: dict) -> dict:
    if r["table_ref"] == "Table 14-4" and r["breakdown_value"] == "25-39":
        r["age_group"] = "35-39"   # misprint between 30-34 and 40-44; label kept as printed
    # a footnote marker left at the end of a wrapped label ("... in the household 4")
    if r["breakdown"] not in ("age", "birth_order", "living_children"):
        r["breakdown_value"] = re.sub(r"(?<=[a-z]) \d$", "", r["breakdown_value"])
    return r


def parse(local_path: str):
    pages = _prep(_read_pages(local_path))
    recs: list[dict] = []
    for spec in SPECS:
        recs.extend(_fix(r) for r in parse_table(pages, spec, HEADINGS, WRAPPED))
    recs.extend(_anc4(pages))
    recs.extend(_mmr(pages))
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"eritrea_ephs_2010": parse}
SOURCE_FILE = ("Eritrea", "eritrea_ephs_2010_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_any", _CMW): 8.4,
    ("contraceptive_prevalence_modern", _CMW): 7.1,
    ("anc_skilled_provider", _WOMEN_LB5): 88.5,
    ("anc_4plus_visits", _WOMEN_LB5): 57.4,
    ("facility_delivery", _LB5): 33.7,
    ("skilled_birth_attendance", _LB5): 34.1,
    ("low_birth_weight", _LBW): 6.9,
    ("vaccination_dtp3", _V): 92.8,
    ("vaccination_mcv1", _V): 91.4,
    ("fully_vaccinated_basic", _V): 83.0,
    ("ari_care_sought", _ARI): 44.8,
    ("diarrhoea_ors", _DIA): 43.4,
    ("stunting", _ANTH): 50.3,
    ("wasting", _ANTH): 15.3,
    ("overweight", _ANTH): 1.9,
    ("underweight", _ANTH): 38.8,
    ("exclusive_breastfeeding", _EBF): 68.7,
    ("itn_use_children", _ITNC): 20.4,
    ("hiv_prevalence", HIV_W): 1.13,
    ("hiv_prevalence", HIV_M): 0.5,
    ("hiv_prevalence", HIV_T): 0.93,
    ("maternal_mortality_ratio", _MMR_POP): 486.0,
}
