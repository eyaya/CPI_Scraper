"""Zimbabwe DHS 2010-11 final report (ZIMSTAT, with ICF International) -> tidy health rows.

Official name: "Zimbabwe Demographic and Health Survey 2010-11" (2010-11 ZDHS),
DHS-6. Implemented by the Zimbabwe National Statistics Agency (ZIMSTAT, the
former Central Statistical Office); ICF International provided technical
assistance through the MEASURE DHS programme. Fieldwork September 2010 - March
2011 -> period 2010, reference_period "2010/11".

Source: ZIMSTAT's own file on its former website
(www.zimstat.co.zw/dmdocuments/Census/ZDHS2011/ZDHS2011.pdf) via its Wayback
`id_` capture; see sources/zimbabwe_dhs_2010.yaml. Ten provinces -> `region`.

DHS-6 conventions: ANC / delivery tables cover live births (most recent birth)
in the 5 years preceding the survey, postnatal tables the 2 years; birth
weight is for the 5 years. Vaccination coverage is "all basic vaccinations"
only. Anaemia in women (11.11.1) is one table for pregnant and non-pregnant
women (pregnancy-specific cut-offs).

Layout quirks handled in this module (the shared engine is unchanged):
* Table 7.3.1 is printed sideways on an unrotated page (the text runs bottom to
  top), so PyMuPDF returns it column by column. Such pages are re-read with the
  word boxes turned 90 degrees (_rotated_pages) and the running header that
  then precedes the title ("Family Planning Table 7.3.1 ...") is cut off.
* Tables 9.2 and 11.11.1 sit in the right-hand column of a page whose left
  column is narrative text, so text and table rows share printed lines: those
  pages are re-read keeping only the words right of the table title (_clip).
* Table 8.1 (5-year NMR by period) sits beside narrative text too; its rows are
  read directly (_nmr_by_period). MMR (Table 17.3, no CI printed) likewise.
* Table 9.2 (ANC visits) is printed transposed, by residence only: the "4+"
  row is read directly (_anc_by_residence).
* Table 14.4 (HIV) prints "Total 15-49", then a men-only "50-54" / "Total
  15-54" block: "Total 15-49" is read as the Total, the 15-54 block dropped.
* Table 11.3 (breastfeeding) is by age in months only, with no Total row: the
  exclusive-breastfeeding column is emitted for every printed age band.

NOT IN THIS ROUND: health_insurance_coverage (Tables 3.8.1/3.8.2 have no "any
insurance" column, and nothing is derived); fully_vaccinated_national (only
"all basic vaccinations"); diarrhoea_ors_zinc (not tabulated);
anc_8plus_visits (not tabulated); a 5-year national neonatal rate by background
(Tables 8.3/8.4 are 10-year; Table 8.1 gives the 5-year rates by period).
"""
from __future__ import annotations

import re

from .dhs_report import Col, TableSpec, _group_lines, parse_table, read_pdf_lines, to_frame

SURVEY = "Zimbabwe DHS 2010"
PERIOD = "2010"
REFERENCE_PERIOD = "2010/11"

HEADINGS = {
    "province": "region",
    "religion": "religion",
    "employment (last 12 months)": "employment",
    "number of children ever born": "children_ever_born",
    "birth size": "size_at_birth",
    "type of diarrhoea": "diarrhoea_type",
    "age (in months)": "age",
    "employment (past 12 months )": "employment",
}
WRAPPED = {"mashonaland", "matabeleland", "no food cooked in", "not interviewed, but", "not interviewed, and not"}

_WOMEN_5Y = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_WOMEN_2Y = "Women age 15-49 with a live birth in the 2 years preceding the survey (most recent birth)"
_BIRTHS_5Y = "Live births in the 5 years preceding the survey"
_NB_2Y = "Most recent live births in the 2 years preceding the survey"
_LBW = "Live births in the 5 years preceding the survey with a reported birth weight"
_MORT10 = "Births in the 10-year period preceding the survey"
_CMW = "Currently married women age 15-49"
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
    # Any, Any modern, F.ster, Pill, IUD, Inj, Impl, M.condom, F.condom, LAM, Any trad,
    # Rhythm, Withdrawal, Other, Not using, Total, N women
    TableSpec("7.3.1", "Current use of contraception by background", 17,
              [Col(0, "contraceptive_prevalence_any", 16),
               Col(1, "contraceptive_prevalence_modern", 16)], population=_CMW, **_W),
    # Unmet (x3), Met (x3), Demand (x3), % satisfied, % satisfied modern, N
    TableSpec("7.10.1", "Need and demand for family planning among currently married", 12,
              [Col(10, "fp_demand_satisfied_modern", 11)], population=_CMW, **_W),
    # NN, PNN, 1q0, 4q1, 5q0
    TableSpec("8.3", "Early childhood mortality rates by socioeconomic", 5,
              [Col(0, "neonatal_mortality_rate", **_MORT)], population=_MORT10, paren_flag=_PY),
    TableSpec("8.4", "Early childhood mortality rates by demographic", 5,
              [Col(0, "neonatal_mortality_rate", **_MORT)], population=_MORT10, paren_flag=_PY),
    # Doctor, Nurse-midwife, Nurse, Village health worker, Other, No ANC, Total, % skilled, N
    TableSpec("9.1", "Antenatal care", 9, [Col(7, "anc_skilled_provider", 8)],
              population=_WOMEN_5Y, **_W),
    # Public, Private, Mission hospital, Home, Other, Missing, Total, % facility, N births
    TableSpec("9.5", "Place of delivery", 9, [Col(7, "facility_delivery", 8)],
              population=_BIRTHS_5Y),
    # Doctor, Nurse-midwife, Nurse, VHW, TBA, Relative/other, No one, DK, Total, % skilled,
    # % C-section, N births
    TableSpec("9.6", "Assistance during delivery", 12,
              [Col(9, "skilled_birth_attendance", 11)], population=_BIRTHS_5Y),
    # <4h, 4-23h, 1-2d, 3-6d, 7-41d, DK, No checkup, Total, % in 2 days, N women
    TableSpec("9.7", "Timing of first postnatal checkup for the mother", 10,
              [Col(8, "postnatal_check_mother_2days", 9)], population=_WOMEN_2Y, **_W),
    # <1h, 1-3h, 4-23h, 1-2d, 3-6d, DK, No checkup, Total, % in 2 days, N births
    TableSpec("9.9", "Timing of first postnatal checkup for the newborn", 10,
              [Col(8, "postnatal_check_newborn_2days", 9)], population=_NB_2Y),
    # % with reported weight | among reported: <2.5 kg, 2.5+, Total, N | size: v.small,
    # smaller, average+, DK, Total, N births
    TableSpec("10.1", "Child's weight and size at birth", 11,
              [Col(1, "low_birth_weight", 4)], population=_LBW),
    # BCG, DPT/penta1-3, Polio1-3, Measles, all basic, none, % card seen, N
    TableSpec("10.3", "Vaccinations by background characteristics", 12,
              [Col(3, "vaccination_dtp3", 11), Col(7, "vaccination_mcv1", 11),
               Col(8, "fully_vaccinated_basic", 11)], population=_V, age_group="12-23 months"),
    # % ARI, N children, % sought from facility/provider, % antibiotics, N with ARI
    TableSpec("10.5", "Prevalence and treatment of symptoms of ARI", 5,
              [Col(2, "ari_care_sought", 4)],
              population="Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # Sought, ORS, RHF, ORS or RHF, Incr. fluids, ORT or incr., Antibiotic, Antimotility,
    # Zinc, IV, Home remedy, No treatment, N with diarrhoea
    TableSpec("10.8", "Diarrhoea treatment", 13,
              [Col(1, "diarrhoea_ors", 12), Col(8, "diarrhoea_zinc", 12)],
              population="Children under age 5 with diarrhoea in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # HAZ: <-3, <-2, mean | WHZ: <-3, <-2, >+2, mean | WAZ: <-3, <-2, >+2, mean | N
    TableSpec("11.1", "Nutritional status of children", 12,
              [Col(1, "stunting", 11), Col(4, "wasting", 11), Col(5, "overweight", 11),
               Col(8, "underweight", 11)], population=_ANTH, age_group="0-59 months"),
    # Not bf, Exclusive, +water, +non-milk, +other milk, +complementary, Total,
    # % currently bf, N youngest <2 with mother, % bottle, N all <2
    TableSpec("11.3", "Breastfeeding status by age", 11,
              [Col(1, "exclusive_breastfeeding", 8)],
              population="Youngest children under age 2 living with their mother",
              header_end=r"^months feeding",
              default_breakdown=("age", "Age in months")),
    # Any, mild, moderate, severe, N
    TableSpec("11.7", "Prevalence of anaemia in children", 5, [Col(0, "anaemia_children", 4)],
              population=_ANC, age_group="6-59 months"),
    TableSpec("11.11.1", "Prevalence of anaemia in women", 5, [Col(0, "anaemia_women", 4)],
              population=_ANW, **_W),
    # Any (>=1, >1, avg), ITN (>=1, >1, avg), LLIN (>=1, >1, avg), N households
    TableSpec("12.1", "Household possession of mosquito nets", 10,
              [Col(3, "itn_household_ownership", 9)], population="Households"),
    # % any, ITN, LLIN, ITN or IRS, N | in hh with ITN: % ITN, N
    TableSpec("12.4", "Use of mosquito nets by children", 7, [Col(1, "itn_use_children", 4)],
              population="Children under age 5 who stayed in the household the night before the survey",
              age_group="0-59 months"),
] + [
    # Women: %, N | Men: %, N | Total: %, N
    TableSpec("14.4", "HIV prevalence by socioeconomic", 6, [Col(i, "hiv_prevalence", i + 1)],
              population=_HIV[sex], sex=sex, age_group="15-49")
    for i, sex in ((0, "female"), (2, "male"), (4, "total"))
]

_AGE_TOTAL_TABLES = ("14.4",)
_CLIP = {"9.2": "Number of antenatal care visits", "11.11.1": "Prevalence of anaemia in women"}
_MMR_POP = "Live births in the 7 years preceding the survey"


def _rotated_pages(path: str, pages: list[list[str]]) -> list[list[str]]:
    """Re-read pages whose text runs bottom-to-top on an unrotated page."""
    import pymupdf
    pymupdf.TOOLS.mupdf_display_errors(False)
    with pymupdf.open(path) as doc:
        for i, p in enumerate(doc):
            up = hor = 0
            for b in p.get_text("dict")["blocks"]:
                for l in b.get("lines", []):
                    n = sum(len(s["text"]) for s in l["spans"])
                    if abs(l["dir"][0]) > 0.9:
                        hor += n
                    elif l["dir"][1] < 0:
                        up += n
            if p.rotation == 0 and up > 3 * max(hor, 1):
                h = p.rect.height
                ws = [(h - w[3], w[0], h - w[1], w[2], w[4]) for w in p.get_text("words")]
                pages[i] = [re.sub(r"^.*?(?=Table \d+\.\d)", "", l) if re.search(r"\S Table \d+\.\d", l) else l
                            for l in _group_lines(ws)]
    return pages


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
        toc = sum("...." in l for l in lines) >= 3
        new, tid = [], None
        for s in lines:
            if not toc and s.startswith("Table "):
                m = re.match(r"^Table ([\d.]*\d)", s)
                tid = m.group(1) if m else None
            if tid in _AGE_TOTAL_TABLES:
                if s.startswith("Total 15-49 "):
                    s = "Total " + s[len("Total 15-49 "):]
                elif s.startswith(("50-54 ", "Total 15-54 ")):
                    continue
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


def _nmr_by_period(pages) -> list[dict]:
    """Table 8.1 rows ("0-4 31 26 57 29 84") printed beside narrative text."""
    lines = _last_page(pages, "Table 8.1 Early childhood mortality rates")
    i = next(k for k, s in enumerate(lines) if s.startswith("Table 8.1 Early childhood"))
    out = []
    for s in lines[i:i + 25]:
        m = re.match(r"^(0-4|5-9|10-14) (\d+) \d+ \d+ \d+ \d+$", s)
        if m:
            out.append(_rec("neonatal_mortality_rate", "Births in the 5-year period indicated",
                            "years_preceding_survey", "Years preceding the survey", m.group(1),
                            float(m.group(2)), unit="per_1000_live_births", table="8.1",
                            code="T8.1:c0"))
    if [r["breakdown_value"] for r in out] != ["0-4", "5-9", "10-14"]:
        raise ValueError(f"Table 8.1: periods not read ({len(out)})")
    return out


def _mmr(pages) -> list[dict]:
    lines = _last_page(pages, "Table 17.3 Maternal mortality")
    for s in lines:
        m = re.search(r"Maternal mortality ratio\d? (\d+)$", s)
        if m:
            return [_rec("maternal_mortality_ratio", _MMR_POP, "total", "Total", "Total",
                         float(m.group(1)), unit="per_100000_live_births", table="17.3",
                         code="T17.3:mmr", **_W)]
    raise ValueError("Table 17.3: MMR row not found")


def read_pages(local_path: str) -> list[list[str]]:
    pages = read_pdf_lines(local_path)
    return _prep(_clip(local_path, _rotated_pages(local_path, pages)))


def parse(local_path: str):
    pages = read_pages(local_path)
    recs: list[dict] = []
    for spec in SPECS:
        recs.extend(parse_table(pages, spec, HEADINGS, WRAPPED))
    recs += _anc_by_residence(pages) + _nmr_by_period(pages) + _mmr(pages)
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"zimbabwe_dhs_2010": parse}
SOURCE_FILE = ("Zimbabwe", "zimbabwe_dhs_2010_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_any", _CMW): 58.5,
    ("contraceptive_prevalence_modern", _CMW): 57.3,
    ("anc_4plus_visits", _WOMEN_5Y): 64.8,
    ("maternal_mortality_ratio", _MMR_POP): 960.0,
    ("fp_demand_satisfied_modern", _CMW): 77.9,
    ("stunting", _ANTH): 32.0,
    ("underweight", _ANTH): 9.7,
    ("skilled_birth_attendance", _BIRTHS_5Y): 66.2,
    ("facility_delivery", _BIRTHS_5Y): 65.1,
    ("vaccination_dtp3", _V): 72.9,
    ("fully_vaccinated_basic", _V): 64.5,
    ("anaemia_women", _ANW): 28.2,
    ("anaemia_children", _ANC): 56.3,
    ("hiv_prevalence", _HIV["female"]): 17.7,
    ("hiv_prevalence", _HIV["male"]): 12.3,
    ("hiv_prevalence", _HIV["total"]): 15.2,
}
