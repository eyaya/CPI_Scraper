"""Zimbabwe DHS 2005-06 final report (CSO, with Macro International) -> tidy health rows.

Official name: "Zimbabwe Demographic and Health Survey 2005-06" (2005-06 ZDHS),
DHS-5. Implemented by the Central Statistical Office (CSO, now the Zimbabwe
National Statistics Agency, ZIMSTAT) from August 2005 to March 2006; Macro
International provided technical assistance through MEASURE DHS. Period 2005,
reference_period "2005/06".

Source: the CSO/ZIMSTAT file on ZIMSTAT's former website
(www.zimstat.co.zw/dmdocuments/Census/ZDHSOLD/ZDHS2006.pdf) via its Wayback
`id_` capture; see sources/zimbabwe_dhs_2005.yaml. Ten provinces -> `region`.

DHS-5 conventions: tables cover live births / women with a birth in the 5
years preceding the survey; the women's tables say "currently married women"
and "women who had a live birth" without an age band, written so here.
Anaemia in women (11.8) is one table for pregnant and non-pregnant women.
The maternal mortality ratio is for the 10 years preceding the survey.

Module-level workarounds (no engine change):
* Tables 9.2 and 12.2 sit in the right-hand column of a page whose left column
  is narrative text: those pages are re-read keeping only the words right of
  the table title (_clip).
* Table 9.2 (ANC visits) is printed transposed, by residence only: the "4+"
  row is read directly (_anc_by_residence).
* Table 15.4 MMR ("Maternal mortality ratio2 555", no CI) is read with a regex.
* Table 11.2 (breastfeeding) is by age in months only, with no Total row: the
  exclusive-breastfeeding column is emitted for every printed age band.

NOT IN THIS ROUND (not printed, and nothing is derived): anc_skilled_provider
(Table 9.1 prints providers but no "skilled provider" total), facility_delivery
(9.5 prints public and private sector separately, no total), skilled birth
attendance (9.6 prints doctor and nurse/midwife separately), postnatal check in
2 days (9.7 has no such column; no newborn table), fp_demand_satisfied_modern
(7.3.1 prints only total demand satisfied), fully_vaccinated_national,
diarrhoea zinc / ORS+zinc, overweight (11.12 has no weight-for-height > +2 SD),
health_insurance_coverage (Table 3.8 has no "any insurance" column),
anc_8plus_visits.
"""
from __future__ import annotations

import re

from .dhs_report import Col, TableSpec, _group_lines, parse_table, read_pdf_lines, to_frame

SURVEY = "Zimbabwe DHS 2005"
PERIOD = "2005"
REFERENCE_PERIOD = "2005/06"

HEADINGS = {
    "province": "region",
    "religion": "religion",
    "children ever born": "children_ever_born",
    "mother's status": "mother_interview_status",
    "birth size": "size_at_birth",
    "type of diarrhoea": "diarrhoea_type",
    "age in years": "age",
    "employment (past 12 months)": "employment",
    "employment (last 12 months)": "employment",
}
WRAPPED = {"mashonaland", "matabeleland", "not interviewed, but", "not interviewed, and not"}

_CMW = "Currently married women"
_WOMEN_5Y = "Women with a live birth in the 5 years preceding the survey (most recent birth)"
_LBW = "Live births in the 5 years preceding the survey with a reported birth weight"
_MORT10 = "Births in the 10-year period preceding the survey"
_ANTH = "Children under age 5 (de facto, measured)"
_ANC = "Children age 6-59 months tested for anaemia"
_ANW = "Women age 15-49 tested for anaemia"
_V = "Children age 12-23 months"
_HIV = {"female": "Women age 15-49 tested for HIV", "male": "Men age 15-49 tested for HIV",
        "total": "Women and men age 15-49 tested for HIV"}
_MORT = dict(unit="per_1000_live_births")
_PY = "based on 250-499 unweighted person-years"
_W = dict(sex="female", age_group="15-49")

SPECS = [
    # Any, Any modern, F.ster, M.ster, Pill, IUD, Inj, Implants, M.condom, F.condom, LAM,
    # Any trad, Periodic abstinence, Withdrawal, Folk, Not using, Total, N women
    TableSpec("5.7.1", "Current use of contraception by background characteristics: women", 18,
              [Col(0, "contraceptive_prevalence_any", 17),
               Col(1, "contraceptive_prevalence_modern", 17)], population=_CMW, **_W),
    # NN, PNN, 1q0, 4q1, 5q0 (5-year periods)
    TableSpec("8.1", "Early childhood mortality rates", 5,
              [Col(0, "neonatal_mortality_rate", **_MORT)],
              population="Births in the 5-year period indicated",
              header_end=r"^the survey \(NN\)",
              default_breakdown=("years_preceding_survey", "Years preceding the survey")),
    TableSpec("8.3", "Early childhood mortality rates by socioeconomic", 5,
              [Col(0, "neonatal_mortality_rate", **_MORT)], population=_MORT10, paren_flag=_PY),
    TableSpec("8.4", "Early childhood mortality rates by demographic", 5,
              [Col(0, "neonatal_mortality_rate", **_MORT)], population=_MORT10, paren_flag=_PY),
    # Birth weight: <2.5 kg, 2.5+, DK, Total, N with weight | % reported | size: v.small,
    # smaller, average+, DK, Total, N births
    TableSpec("10.1", "Child's weight and size at birth", 12,
              [Col(0, "low_birth_weight", 4)], population=_LBW),
    # BCG, DPT1-3, Polio1-3, Measles, all basic, none, % card seen, N
    TableSpec("10.3", "Vaccinations by background characteristics", 12,
              [Col(3, "vaccination_dtp3", 11), Col(7, "vaccination_mcv1", 11),
               Col(8, "fully_vaccinated_basic", 11)], population=_V, age_group="12-23 months"),
    # % ARI, N children, % sought from facility/provider, % antibiotics, N with ARI
    TableSpec("10.5", "Prevalence and treatment of symptoms of acute respiratory", 5,
              [Col(2, "ari_care_sought", 4)],
              population="Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # Taken to provider, ORS, RHF, ORS or RHF, Increased fluids, Any ORT, Antibiotic, IV,
    # Home remedy, Missing, No treatment, N with diarrhoea
    TableSpec("10.8", "Diarrhoea treatment", 12, [Col(1, "diarrhoea_ors", 11)],
              population="Children under age 5 with diarrhoea in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # Not bf, Exclusive, +water, +non-milk, +other milk, +complementary, Total, N youngest
    # under 3 with mother, % bottle, N
    TableSpec("11.2", "Breastfeeding status by age", 10,
              [Col(1, "exclusive_breastfeeding", 7)],
              population="Youngest children under age 3 living with their mother",
              header_end=r"^months feeding",
              default_breakdown=("age", "Age in months")),
    # Mild, moderate, severe, any, N
    TableSpec("11.7", "Prevalence of anaemia in children", 5, [Col(3, "anaemia_children", 4)],
              population=_ANC, age_group="6-59 months"),
    TableSpec("11.8", "Prevalence of anaemia in women", 5, [Col(3, "anaemia_women", 4)],
              population=_ANW, **_W),
    # HAZ: <-3, <-2 | WHZ: <-3, <-2 | WAZ: <-3, <-2 | N
    TableSpec("11.12", "Nutritional status of children", 7,
              [Col(1, "stunting", 6), Col(3, "wasting", 6), Col(5, "underweight", 6)],
              population=_ANTH, age_group="0-59 months"),
    # Any (>=1, >1, avg), Ever-treated (>=1, >1, avg), ITN (>=1, >1, avg), N households
    TableSpec("12.1", "Ownership of mosquito nets", 10,
              [Col(6, "itn_household_ownership", 9)], population="Households"),
    # % any net, % ever-treated, % ITN, N children
    TableSpec("12.2", "Use of mosquito nets by children", 4, [Col(2, "itn_use_children", 3)],
              population="Children under age 5 who stayed in the household the night before the survey",
              age_group="0-59 months"),
] + [
    # Women: %, N | Men: %, N | Total: %, N
    TableSpec("14.4", "HIV prevalence by socioeconomic", 6, [Col(i, "hiv_prevalence", i + 1)],
              population=_HIV[sex], sex=sex, age_group="15-49")
    for i, sex in ((0, "female"), (2, "male"), (4, "total"))
]

_CLIP = {"9.2": "Number of antenatal care visits", "12.2": "Use of mosquito nets by children"}
_MMR_POP = "Live births in the 10 years preceding the survey"


def _clip(path: str, pages: list[list[str]]) -> list[list[str]]:
    """Keep only the words right of the table title on two-column pages."""
    import pymupdf
    pymupdf.TOOLS.mupdf_display_errors(False)
    with pymupdf.open(path) as doc:
        for tid, title in _CLIP.items():
            pis = [pi for pi, lines in enumerate(pages) if sum("...." in l for l in lines) < 3
                   and any(f"Table {tid} {title}" in l for l in lines)]
            if not pis:
                raise ValueError(f"Table {tid}: page not found")
            pi = pis[-1]
            ws = doc[pi].get_text("words")
            first = title.split()[0]
            x0 = next(w[0] for k, w in enumerate(ws[:-2])
                      if w[4] == "Table" and ws[k + 1][4] == tid and ws[k + 2][4] == first)
            pages[pi] = _group_lines([w for w in ws if w[0] >= x0 - 1])
    return pages


def _prep(pages: list[list[str]]) -> list[list[str]]:
    out = []
    for lines in pages:
        new = []
        for s in lines:
            # a footnote marker printed on its own line above the footnote text
            if new and re.fullmatch(r"\d", new[-1]) and re.match(r"^[A-Z][a-z]", s):
                s = new.pop() + " " + s
            new.append(s)
        out.append(new)
    return out


def _last_page(pages, title):
    hits = [pi for pi, p in enumerate(pages)
            if sum("...." in l for l in p) < 3 and any(l.startswith(title) for l in p)]
    if not hits:
        raise ValueError(f"{title!r} not found")
    return pages[hits[-1]]


def _rec(topic, population, slug, blabel, bval, value, unit="percent", lo=None, hi=None,
         base=None, table="", code="", sex="total", age_group="Total"):
    return {"topic": topic, "population": population, "sex": sex, "age_group": age_group,
            "breakdown": slug, "breakdown_label": blabel, "breakdown_value": bval,
            "geography": "Total country", "value": value, "unit": unit, "ci_low": lo,
            "ci_high": hi, "base_n": base, "flag": "", "table_ref": f"Table {table}",
            "series_code": code}


def _anc_by_residence(pages) -> list[dict]:
    """Table 9.2 is transposed (rows = visit categories, columns = Urban, Rural, Total)."""
    lines = _last_page(pages, "Table 9.2 Number of antenatal care visits")
    num = r"([\d,]+(?:\.\d+)?)"
    four = next((re.match(rf"^4\+ {num} {num} {num}$", s) for s in lines
                 if re.match(r"^4\+ ", s)), None)
    nw = next((re.match(rf"^Number of women {num} {num} {num}$", s) for s in lines
               if s.startswith("Number of women ")), None)
    if not (four and nw):
        raise ValueError("Table 9.2: '4+' or 'Number of women' row not found")
    out = []
    for i, lab in enumerate(("Urban", "Rural", "Total")):
        slug, bl = ("total", "Total") if lab == "Total" else ("residence", "Residence")
        out.append(_rec("anc_4plus_visits", _WOMEN_5Y, slug, bl, lab, float(four.group(i + 1)),
                        base=float(nw.group(i + 1).replace(",", "")), table="9.2",
                        code="T9.2:4+", **_W))
    return out


def _mmr(pages) -> list[dict]:
    lines = _last_page(pages, "Table 15.4 Maternal mortality")
    for s in lines:
        m = re.search(r"Maternal mortality ratio\d? (\d+)$", s)
        if m:
            return [_rec("maternal_mortality_ratio", _MMR_POP, "total", "Total", "Total",
                         float(m.group(1)), unit="per_100000_live_births", table="15.4",
                         code="T15.4:mmr", **_W)]
    raise ValueError("Table 15.4: MMR row not found")


def read_pages(local_path: str) -> list[list[str]]:
    return _prep(_clip(local_path, read_pdf_lines(local_path)))


def parse(local_path: str):
    pages = read_pages(local_path)
    recs: list[dict] = []
    for spec in SPECS:
        recs.extend(parse_table(pages, spec, HEADINGS, WRAPPED))
    recs += _anc_by_residence(pages) + _mmr(pages)
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"zimbabwe_dhs_2005": parse}
SOURCE_FILE = ("Zimbabwe", "zimbabwe_dhs_2005_final_report.pdf")
CHECKS = {
    ("anc_4plus_visits", _WOMEN_5Y): 71.1,
    ("maternal_mortality_ratio", _MMR_POP): 555.0,
    ("contraceptive_prevalence_any", _CMW): 60.2,
    ("contraceptive_prevalence_modern", _CMW): 58.4,
    ("stunting", _ANTH): 29.4,
    ("underweight", _ANTH): 16.6,
    ("vaccination_dtp3", _V): 62.0,
    ("fully_vaccinated_basic", _V): 52.6,
    ("anaemia_women", _ANW): 37.8,
    ("anaemia_children", _ANC): 58.3,
    ("hiv_prevalence", _HIV["female"]): 21.1,
    ("hiv_prevalence", _HIV["male"]): 14.5,
    ("hiv_prevalence", _HIV["total"]): 18.1,
}
