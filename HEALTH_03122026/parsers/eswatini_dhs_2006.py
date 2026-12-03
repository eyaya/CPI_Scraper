"""Eswatini (Swaziland) DHS 2006-07 final report (CSO, with Macro International) -> tidy health rows.

Official name: "Swaziland Demographic and Health Survey 2006-07" (2006-07
SDHS), DHS-5. Carried out by the Swaziland Central Statistical Office (CSO);
Macro International provided technical assistance through MEASURE DHS.
Fieldwork July 2006 - February 2007 -> period 2006, reference_period "2006/07".

Source: NO copy on the CSO's own domain survives (swazistats.org.sz's "SDHS
Report" page never linked a file; gov.sz holds only the preliminary report), so
this is the FALLBACK copy from The DHS Program (dhsprogram.com/pubs/pdf/FR202/
FR202.pdf); see sources/eswatini.yaml. The four regions (Hhohho, Manzini,
Shiselweni, Lubombo) -> breakdown `region`.

DHS-5 conventions: ANC / delivery tables cover live births (most recent birth)
in the 5 years preceding the survey; birth weight is for the 5 years. The
round tested women and men of all ages (and children age 2-14) for HIV: the
women / men / total columns for age 15-49 are read.

Layout quirks handled in this module (the shared engine is unchanged):
* Table 5.5 is on a landscape page (/Rotate 90) whose text PyMuPDF returns
  column by column; such pages are re-read with the word boxes turned 90
  degrees (_rotated_pages).
* Tables 9.2 and 11.12.1 sit in the right-hand column of a page whose
  left column is narrative text: those pages are re-read keeping only the
  words right of the table title (_clip).
* Table 9.2 (ANC visits) is printed transposed, by residence only: the "4+"
  row is read directly (_anc_by_residence).
* Tables 14.4 / 14.5 (HIV) print WOMEN / MEN / TOTAL blocks with age 2-14,
  15-49, 50+ and total columns; each block is its own spec (sex) and only the
  15-49 column is read. Table 14.5 repeats Table 14.4's Total rows (one
  respondent apart in the base): 14.5's Total rows are dropped.
* MMR (Table 15.3, "Maternal mortality ratio2 589", 0-6 years before the
  survey, no CI) is read with a regex.
* Table 11.12.1 prints its national row as "15-49": read as the Total.
* Table 11.3 (breastfeeding) is by age in months only, with no Total row: the
  exclusive-breastfeeding column is emitted for every printed age band.

NOT IN THIS ROUND (not printed, and nothing is derived): fp demand satisfied
by modern methods (7.3 prints only total demand satisfied), postnatal checks in
2 days (9.7 has no such column; no newborn table), health insurance (12.9.1 /
12.9.2 print the types and "None" but no "any insurance" column),
fully_vaccinated_national, diarrhoea zinc / ORS+zinc, anc_8plus_visits,
ari_care_sought (Table 10.4 prints ARI and fever prevalence only; care seeking
is tabulated for children with ARI or fever combined).
"""
from __future__ import annotations

import re

from .dhs_report import Col, TableSpec, _group_lines, parse_table, read_pdf_lines, to_frame

SURVEY = "Eswatini DHS 2006"
PERIOD = "2006"
REFERENCE_PERIOD = "2006/07"

HEADINGS = {
    "religion": "religion",
    "highest educational level": "education",
    "employment (past 12 months)": "employment",
    "children ever born": "children_ever_born",
    "number of children ever born": "children_ever_born",
    "birth size": "size_at_birth",
    "type of diarrhoea": "diarrhoea_type",
    "mother's status": "mother_interview_status",
}
WRAPPED = {"not interviewed, but", "not interviewed, and not", "no education/lower", "overwieght/obese", "overweight/obese"}

_CMW = "Currently married women age 15-49"
_WOMEN_5Y = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_BIRTHS_5Y = "Live births in the 5 years preceding the survey"
_LBW = "Live births in the 5 years preceding the survey with a reported birth weight"
_MORT10 = "Births in the 10-year period preceding the survey"
_ANTH = "Children under age 5 (de facto, measured)"
_ANC = "Children age 6-59 months tested for anaemia"
_ANW = "Women age 15-49 tested for anaemia"
_V = "Children age 12-23 months"
_HIV = {"female": "Women age 15-49 tested for HIV", "male": "Men age 15-49 tested for HIV",
        "total": "Women and men age 15-49 tested for HIV"}
_HIV_SECTIONS = {"female": "WOMEN", "male": "MEN", "total": "TOTAL"}
_MORT = dict(unit="per_1000_live_births")
_PY = "based on 250-499 unweighted person-years"
_W = dict(sex="female", age_group="15-49")


def _hiv(tid: str, title: str, col: int) -> list[TableSpec]:
    out = []
    for sex, sec in _HIV_SECTIONS.items():
        others = tuple(s for s in _HIV_SECTIONS.values() if s != sec)
        out.append(TableSpec(tid, title, 8 if tid == "14.4" else 6,
                             [Col(col, "hiv_prevalence", col + 1)],
                             sections={sec: _HIV[sex]}, skip_sections=others,
                             sex=sex, age_group="15-49"))
    return out


SPECS = [
    # Any, Any modern, F.ster, M.ster, Pill, IUD, Inj, Impl, M.condom, F.condom, LAM,
    # Any trad, Rhythm/Billings, Withdrawal, Folk, Not using, Total, N women
    TableSpec("5.5", "Current use of contraception by background", 18,
              [Col(0, "contraceptive_prevalence_any", 17),
               Col(1, "contraceptive_prevalence_modern", 17)], population=_CMW, **_W),
    # (label carries the calendar period, e.g. "0-4 2002-2006") NN, PNN, 1q0, 4q1, 5q0
    TableSpec("8.1", "Early childhood mortality rates", 5,
              [Col(0, "neonatal_mortality_rate", **_MORT)],
              population="Births in the 5-year period indicated",
              header_end=r"^the survey calendar period",
              default_breakdown=("years_preceding_survey", "Years preceding the survey")),
    TableSpec("8.2", "Early childhood mortality rates by socio-economic", 5,
              [Col(0, "neonatal_mortality_rate", **_MORT)], population=_MORT10, paren_flag=_PY),
    TableSpec("8.3", "Early childhood mortality rates by demographic", 5,
              [Col(0, "neonatal_mortality_rate", **_MORT)], population=_MORT10, paren_flag=_PY),
    # Doctor, Nurse/midwife, Nursing assistant, Other, No one, Missing, Total, % skilled, N
    TableSpec("9.1", "Antenatal care provider", 9, [Col(7, "anc_skilled_provider", 8)],
              population=_WOMEN_5Y, **_W),
    # Public, Mission, Private medical/NGO, Home, Other, Missing, Total, % facility, N births
    TableSpec("9.5", "Place of delivery", 9, [Col(7, "facility_delivery", 8)],
              population=_BIRTHS_5Y),
    # Doctor, Nurse/midwife, Nursing assistant, TBA/healer, Relative/friends, No one, DK,
    # Total, % skilled, % C-section, N births
    TableSpec("9.6", "Assistance during delivery", 11,
              [Col(8, "skilled_birth_attendance", 10)], population=_BIRTHS_5Y),
    # Among births with weight: <2.5 kg, 2.5+, Total, N | % with weight | size: v.small,
    # smaller, average+, DK, Total, N births
    TableSpec("10.1", "Child's weight and size at birth", 11,
              [Col(0, "low_birth_weight", 3)], population=_LBW),
    # BCG, DPT1-3, Polio0-3, HepB1-3, Measles, all basic, none, % card seen, N
    TableSpec("10.3", "Vaccinations by background characteristics", 16,
              [Col(3, "vaccination_dtp3", 15), Col(11, "vaccination_mcv1", 15),
               Col(12, "fully_vaccinated_basic", 15)], population=_V, age_group="12-23 months",
              header_end=r"^1 2 3 0 1 2 3 1 2 3$"),
    # Sought, ORS, RHF, ORS or RHF, Incr. fluids, ORT or incr., Antibiotic, Antimotility,
    # Vitamin A, Other pill/syrup/injection, Home remedy, No treatment, N
    TableSpec("10.6", "Diarrhoea treatment", 13, [Col(1, "diarrhoea_ors", 12)],
              population="Children under age 5 with diarrhoea in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # HAZ: <-3, <-2, mean | WHZ: <-3, <-2, >+2, mean | WAZ: <-3, <-2, >+2, mean | N
    TableSpec("11.1", "Nutritional status of children", 12,
              [Col(1, "stunting", 11), Col(4, "wasting", 11), Col(5, "overweight", 11),
               Col(8, "underweight", 11)], population=_ANTH, age_group="0-59 months"),
    # Not bf, Exclusive, +water, +non-milk, +other milk, +complementary, Total,
    # % currently bf, N youngest under 3, % bottle, N all under 3
    TableSpec("11.3", "Breastfeeding status by age", 11,
              [Col(1, "exclusive_breastfeeding", 8)],
              population="Youngest children under age 3 living with their mother",
              header_end=r"^Age in months feeding",
              default_breakdown=("age", "Age in months")),
    # Mild, moderate, severe, any, N
    TableSpec("11.8.1", "Prevalence of anaemia in children 6-59", 5,
              [Col(3, "anaemia_children", 4)], population=_ANC, age_group="6-59 months"),
    # Mild, moderate, severe, any, N (national row printed "15-49", read as Total)
    TableSpec("11.12.1", "Prevalence of anaemia in women age 15-49", 5,
              [Col(3, "anaemia_women", 4)], population=_ANW, **_W),
    # Any (>=1, >1, avg), Ever-treated (>=1, >1, avg), ITN (>=1, >1, avg), N households
    TableSpec("12.1", "Ownership of mosquito nets", 10,
              [Col(6, "itn_household_ownership", 9)], population="Households"),
    # % any net, % ever-treated, % ITN, N children
    TableSpec("12.2", "Use of mosquito nets by children", 4, [Col(2, "itn_use_children", 3)],
              population="Children under age 5 who stayed in the household the night before the survey",
              age_group="0-59 months"),
] + _hiv("14.4", "HIV prevalence among the population age 2", 2) + _hiv(
    "14.5", "HIV prevalence by education and employment", 0)

_CLIP = {"9.2": "Number of antenatal care visits",
         "11.12.1": "Prevalence of anaemia in women age 15-49"}
_DROP_TOTAL = {"14.5"}
_MMR_POP = "Live births in the 7 years preceding the survey"


def _rotated_pages(path: str, pages: list[list[str]]) -> list[list[str]]:
    """Re-read pages whose text PyMuPDF returns column by column (vertical text)."""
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
            if up > 3 * max(hor, 1):
                h = p.rect.height
                ws = [(h - w[3], w[0], h - w[1], w[2], w[4]) for w in p.get_text("words")]
                pages[i] = _group_lines(ws)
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
        new = []
        anw = any(l.startswith("Table 11.12.1 Prevalence of anaemia") for l in lines)
        for s in lines:
            if anw and s.startswith("15-49 "):     # Table 11.12.1 national row
                s = "Total " + s[len("15-49 "):]
            if new and re.fullmatch(r"\d", new[-1]) and re.match(r"^[A-Z][a-z]", s):
                s = new.pop() + " " + s      # footnote marker on its own line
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
    lines = _last_page(pages, "Table 15.3 Maternal mortality")
    for s in lines:
        m = re.search(r"Maternal mortality ratio\d? (\d+)$", s)
        if m:
            return [_rec("maternal_mortality_ratio", _MMR_POP, "total", "Total", "Total",
                         float(m.group(1)), unit="per_100000_live_births", table="15.3",
                         code="T15.3:mmr", **_W)]
    raise ValueError("Table 15.3: MMR row not found")


def read_pages(local_path: str) -> list[list[str]]:
    pages = read_pdf_lines(local_path)
    return _prep(_clip(local_path, _rotated_pages(local_path, pages)))


def parse(local_path: str):
    pages = read_pages(local_path)
    recs: list[dict] = []
    for spec in SPECS:
        got = parse_table(pages, spec, HEADINGS, WRAPPED)
        if spec.table in _DROP_TOTAL:
            got = [r for r in got if r["breakdown"] != "total"]
        recs.extend(got)
    recs += _anc_by_residence(pages) + _mmr(pages)
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"eswatini_dhs_2006": parse}
SOURCE_FILE = ("Eswatini", "eswatini_dhs_2006_final_report.pdf")
CHECKS = {
    ("maternal_mortality_ratio", _MMR_POP): 589.0,
    ("hiv_prevalence", _HIV["female"]): 31.2,
    ("hiv_prevalence", _HIV["male"]): 19.7,
    ("hiv_prevalence", _HIV["total"]): 25.9,
    ("contraceptive_prevalence_modern", _CMW): 47.7,
    ("contraceptive_prevalence_any", _CMW): 50.6,
    ("anc_4plus_visits", _WOMEN_5Y): 79.3,
    ("anc_skilled_provider", _WOMEN_5Y): 97.1,
    ("skilled_birth_attendance", _BIRTHS_5Y): 74.3,
    ("facility_delivery", _BIRTHS_5Y): 74.1,
    ("stunting", _ANTH): 28.9,
    ("vaccination_dtp3", _V): 91.7,
    ("anaemia_women", _ANW): 30.4,
    ("anaemia_children", _ANC): 41.8,
}
