"""Zimbabwe DHS 2023-24 final report (ZIMSTAT, with ICF) -> tidy health rows.

Official name: "Zimbabwe Demographic and Health Survey 2023-24" (2023-24 ZDHS),
DHS-8. Implemented by the Zimbabwe National Statistics Agency (ZIMSTAT); ICF
provided technical assistance through The DHS Program. Fieldwork 2023-24 ->
period 2023, reference_period "2023/24".

Source: ZIMSTAT's own file
(zimstat.co.zw/wp-content/uploads/demography/zdhs/zhds2023_24_report.pdf; see
sources/zimbabwe.yaml). Ten provinces -> breakdown `region`; the malaria
programmatic zones (ITN zone / IRS zone) of Chapter 12 -> `malaria_zone`.

Layout quirks handled in this module (the shared engine is unchanged):
* Continuation pages of a table carry NO "Table x.y (Continued)" title in this
  report (only Table 10.3 has one): a titled page whose table runs off the
  page without a Note / footnote is joined with the following untitled page(s)
  before parsing (_join_untitled), and the page-number line between is dropped.
* Table 8.1 prints approximate calendar years and CI bounds as plain columns
  ("0-4 2,020 2,024 37 31 43 ..."), the "10-14" label wrapped above its row:
  read directly (_nmr_by_period).
* Table 11.1 prints some "Number of children" cells clipped ("1,0", "1,3") and
  a zero mean Z-score as "-": those cells are blanked (base_n = None) before
  parsing; the percentages are intact.
* The men's health insurance table prints "Total 15-49" and then a men-only
  "50-54" / "Total 15-54" block: the first becomes "Total", the 15-54 block is
  dropped (the population is men age 15-49).
* MMR (Table 19.4) is a key-figure list: its line "Maternal mortality ratio
  (MMR)2 212 126 297" is read with a regex (estimate, 95% CI).

NOT IN THIS ROUND: hiv_prevalence (the 2023-24 ZDHS did not test for HIV; HIV
prevalence comes from ZIMPHIA, which is not a ZIMSTAT survey).
Column positions are 0-based among each row's numeric columns; the comment
above each spec lists the printed header order.
"""
from __future__ import annotations

import re

from .dhs_report import HEADINGS as _BASE_HEADINGS
from .dhs_report import Col, _norm_heading, TableSpec, _table_pages, parse_table, read_pdf_lines, to_frame

SURVEY = "Zimbabwe DHS 2023"
PERIOD = "2023"
REFERENCE_PERIOD = "2023/24"

HEADINGS = {
    "province": "region",
    "malaria programmatic zones": "malaria_zone",
    "religion": "religion",
    "number of children ever born": "children_ever_born",
    "using iucd": "using_iud",
}
WRAPPED = {"not seen or no", "mashonaland", "matabeleland"}

_BIRTHS_2Y = {
    "LIVE BIRTHS": "Live births in the 2 years preceding the survey",
    "STILLBIRTHS": "Stillbirths in the 2 years preceding the survey",
    "LIVE BIRTHS AND STILLBIRTHS": "Live births and stillbirths in the 2 years preceding the survey",
}
_WOMEN_RECENT = {
    "LIVE BIRTHS": "Women age 15-49 with a live birth in the 2 years preceding the survey (most recent birth)",
    "STILLBIRTHS": "Women age 15-49 with a stillbirth in the 2 years preceding the survey (most recent birth)",
    "LIVE BIRTHS AND STILLBIRTHS": "Women age 15-49 with a live birth and/or stillbirth in the 2 years preceding the survey (most recent birth)",
}
_CPR = {
    "CURRENTLY MARRIED WOMEN": "Currently married women age 15-49",
    "SEXUALLY ACTIVE UNMARRIED WOMEN": "Sexually active unmarried women age 15-49",
}
_ANTH = "Children under age 5 (de facto, measured)"
_MORT = dict(unit="per_1000_live_births")
_W = dict(sex="female", age_group="15-49")

SPECS = [
    # Mutual/community, employer, social security, private commercial, Other, None, Any, N women
    TableSpec("3.9.1", "Health insurance coverage: Women", 8,
              [Col(6, "health_insurance_coverage", 7)], population="Women age 15-49", **_W),
    # Mutual/community, employer, social security, private commercial, None, Any, N men
    TableSpec("3.9.2", "Health insurance coverage: Men", 7,
              [Col(5, "health_insurance_coverage", 6)], population="Men age 15-49",
              sex="male", age_group="15-49"),
    # Any, Any modern, F.ster, M.ster, IUCD, Inj, Impl, Pill, M.condom, F.condom, EC, LAM,
    # Any trad, Rhythm, Withdrawal, Other, Not using, Total, N women
    TableSpec("7.4", "Current use of contraception according to background", 19,
              [Col(0, "contraceptive_prevalence_any", 18),
               Col(1, "contraceptive_prevalence_modern", 18)], sections=_CPR, **_W),
    # Unmet (spacing, limiting, total), Met (x3), Demand (x3), N, % satisfied, % satisfied modern
    TableSpec("7.14.1", "Need and demand for family planning among currently married", 12,
              [Col(11, "fp_demand_satisfied_modern", 9)],
              population="Currently married women age 15-49", **_W),
    # NN, PNN, 1q0, 4q1, 5q0
    TableSpec("8.2", "Five-year early childhood mortality rates", 5,
              [Col(0, "neonatal_mortality_rate", **_MORT)],
              population="Births in the 5-year period preceding the survey"),
    TableSpec("8.3", "Ten-year early childhood mortality rates", 5,
              [Col(0, "neonatal_mortality_rate", **_MORT)],
              population="Births in the 10-year period preceding the survey",
              header_end=r"^characteristic\b", paren_flag="based on 250-499 unweighted cases"),
    # Doctor, Nurse/midwife, CHW, Religious birth attendant, Other, No ANC, Total, % skilled, N
    TableSpec("9.1", "Antenatal care", 9, [Col(7, "anc_skilled_provider", 8)],
              sections=_WOMEN_RECENT, **_W),
    # Visits: None, 1, 2-3, 4-7, 8+, DK, Total, 4+ | months at first: No ANC, <4, 4-6, 7+, DK,
    # Total | N women, median months, N with ANC
    TableSpec("9.2", "Number of antenatal care visits", 17,
              [Col(7, "anc_4plus_visits", 14), Col(4, "anc_8plus_visits", 14)],
              sections=_WOMEN_RECENT, **_W),
    # Public, Private medical, Mission hospital/clinic, Home, Other, Total, % facility, N births
    TableSpec("9.7", "Place of delivery", 8, [Col(6, "facility_delivery", 7)],
              sections=_BIRTHS_2Y),
    # Doctor, Nurse/midwife, TBA, Religious BA, CHW, Relative/other, No one, Total, % skilled,
    # N births | % skin-to-skin, N most recent live births
    TableSpec("9.9", "Assistance during delivery", 12,
              [Col(8, "skilled_birth_attendance", 9)], sections=_BIRTHS_2Y),
    # <4h, 4-23h, 1-2d, 3-6d, 7-41d, DK/missing, No PNC, Total, % in 2 days, N women
    TableSpec("9.11", "Timing of first postnatal check for the mother", 10,
              [Col(8, "postnatal_check_mother_2days", 9)], sections=_WOMEN_RECENT, **_W),
    # <1h, 1-3h, 4-23h, 1-2d, 3-6d, DK, No PNC, Total, % in 2 days, N births
    TableSpec("9.14", "Timing of first postnatal check for the newborn", 10,
              [Col(8, "postnatal_check_newborn_2days", 9)],
              population="Most recent live births in the 2 years preceding the survey"),
    # Size: v.small, smaller, average+, DK, Total | reported weight: written, mother, either,
    # N births | % <2.5 kg, N with weight
    TableSpec("10.1", "Child's size and weight at birth", 11,
              [Col(9, "low_birth_weight", 10)],
              population="Live births in the 2 years preceding the survey with a reported birth weight"),
    # BCG, DPT-HepB-Hib1-3, OPV1-3, IPV1-2, PCV1-3, Rota1-2, MR1, fully basic, fully national,
    # none, N (12-23m) | DPT booster, OPV booster, MR2, fully national, N (24-35m)
    TableSpec("10.3", "Vaccinations by background characteristics", 24,
              [Col(3, "vaccination_dtp3", 18), Col(14, "vaccination_mcv1", 18),
               Col(15, "fully_vaccinated_basic", 18), Col(16, "fully_vaccinated_national", 18)],
              population="Children age 12-23 months", age_group="12-23 months"),
    # % ARI symptoms, N children, % advice/treatment sought, % same/next day, N with ARI
    TableSpec("10.5", "Children with symptoms of ARI", 5, [Col(2, "ari_care_sought", 4)],
              population="Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # ORS, Zinc, ORS+zinc, ORS+CF, ORS+zinc+CF, ORS or fluids, RHF, ORT, ORT+CF, Antibiotic,
    # Antimotility, Home remedy/other, DK, No treatment, N with diarrhoea
    TableSpec("10.9", "Oral rehydration salts, zinc", 15,
              [Col(0, "diarrhoea_ors", 14), Col(1, "diarrhoea_zinc", 14),
               Col(2, "diarrhoea_ors_zinc", 14)],
              population="Children under age 5 with diarrhoea in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # HAZ: <-3, <-2, mean, N | WHZ: <-3, <-2, >+2, mean, N | WAZ: <-3, <-2, mean, N
    TableSpec("11.1", "Nutritional status of children", 13,
              [Col(1, "stunting", 3), Col(5, "wasting", 8), Col(6, "overweight", 8),
               Col(10, "underweight", 12)], population=_ANTH, age_group="0-59 months"),
    # 0-5m: % exclusive, % mixed milk, N | 12-23m: % currently bf, N | 0-23m: % bottle, N
    TableSpec("11.4", "Breastfeeding status according to age", 7,
              [Col(0, "exclusive_breastfeeding", 2)],
              population="Youngest children age 0-5 months living with their mother",
              age_group="0-5 months"),
    # Any, mild, moderate, severe, mean Hb, N
    TableSpec("11.12", "Prevalence of anemia in children", 6, [Col(0, "anaemia_children", 5)],
              population="Children age 6-59 months tested for anaemia", age_group="6-59 months"),
    TableSpec("11.17.1", "Prevalence of anemia in women", 6, [Col(0, "anaemia_women", 5)],
              population="Women age 15-49 tested for anaemia", **_W),
    # % any net, % ITN, avg nets, avg ITNs, N hh | % 1 net per 2 persons: any, ITN, N hh
    TableSpec("12.1", "Household possession of mosquito nets", 8,
              [Col(1, "itn_household_ownership", 4)], population="Households"),
    # % any net, % ITN, N children | in hh with ITN: % ITN, N
    TableSpec("12.6", "Use of mosquito nets by children", 5, [Col(1, "itn_use_children", 2)],
              population="Children under age 5 who stayed in the household the night before the survey",
              age_group="0-59 months"),
]

_END = re.compile(r"^(Notes?\s?:|\d{1,2}\s+[A-Z][a-z]|Table\s)")
_TITLE = re.compile(r"^Table \d+\.\d+(?:\.\d+)?\s+[A-Z]")
_PAGENO = re.compile(r"^\d{1,3}$")


def _starts_table_body(line: str) -> bool:
    """A continuation page opens with a group heading, a SECTION or a data row."""
    s = line.strip()
    return (_norm_heading(s) in {**_BASE_HEADINGS, **HEADINGS}
            or (len(s) > 3 and s.upper() == s and re.search(r"[A-Z]{3}", s) is not None)
            or re.search(r"\d\)?$", s) is not None)


def _join_untitled(pages: list[list[str]]) -> list[list[str]]:
    """Append untitled continuation pages to the titled page whose table runs on."""
    out = [list(p) for p in pages]
    for p in out:                      # page-number line at the foot of every page
        while p and _PAGENO.match(p[-1]):
            p.pop()
    pages = [list(p) for p in out]
    for pi in range(len(out)):
        lines = out[pi]
        if sum("...." in l for l in lines) >= 3:
            continue
        titles = [i for i, l in enumerate(lines) if _TITLE.match(l)]
        if not titles:
            continue
        start, nxt = titles[-1] + 1, pi + 1
        while nxt < len(pages):
            if any(_END.match(l) for l in out[pi][start:]):
                break
            cont = pages[nxt]
            if not cont or any(_TITLE.match(l) or "Continued" in l for l in cont[:3]):
                break
            if not _starts_table_body(cont[0]):
                break
            while out[pi] and _PAGENO.match(out[pi][-1]):
                out[pi].pop()
            start = len(out[pi])
            out[pi] = out[pi] + list(cont)
            nxt += 1
    return out


def _edit(pages):
    for pi, li in _table_pages(pages, TableSpec("3.9.2", "Health insurance coverage: Men", 1, [])):
        new = pages[pi][:li + 1]
        for s in pages[pi][li + 1:]:
            if re.match(r"^(50-54|Total 15-54)\s", s):
                continue
            if s.startswith("Total 15-49 "):
                s = "Total " + s[len("Total 15-49 "):]
            new.append(s)
        pages[pi] = new
    for pi, li in _table_pages(pages, TableSpec("11.1", "Nutritional status of children", 1, [])):
        new = pages[pi][:li + 1]
        for s in pages[pi][li + 1:]:
            s = re.sub(r"(?<=\s)(?:\d,\d{1,2}|-)(?=\s|$)", "na", s)
            new.append(s)
        pages[pi] = new
    return pages


def _rec(topic, population, slug, blabel, bval, value, unit, table, code,
         lo=None, hi=None, sex="total", age_group="Total"):
    return {"topic": topic, "population": population, "sex": sex, "age_group": age_group,
            "breakdown": slug, "breakdown_label": blabel, "breakdown_value": bval,
            "geography": "Total country", "value": value, "unit": unit, "ci_low": lo,
            "ci_high": hi, "base_n": None, "flag": "", "table_ref": f"Table {table}",
            "series_code": code}


def _nmr_by_period(pages) -> list[dict]:
    pi, li = _table_pages(pages, TableSpec("8.1", "Early childhood mortality rates", 1, []))[0]
    lines = pages[pi][li:]
    out, label = [], None
    for s in lines:
        if re.fullmatch(r"\d+-\d+", s):
            label = s
            continue
        m = re.match(r"^(\d+-\d+ )?([\d,]+) ([\d,]+) (\d+) (\d+) (\d+)( \d+){12}$", s)
        if m:
            lab = (m.group(1) or "").strip() or label
            nn, lo, hi = float(m.group(4)), float(m.group(5)), float(m.group(6))
            out.append(_rec("neonatal_mortality_rate", "Births in the 5-year period indicated",
                            "years_preceding_survey", "Years preceding the survey", lab, nn,
                            "per_1000_live_births", "8.1", "T8.1:c2", lo, hi))
            label = None
    if len(out) != 3:
        raise ValueError(f"Table 8.1: expected 3 periods, got {len(out)}")
    return out


def _mmr(pages) -> list[dict]:
    pi, li = _table_pages(pages, TableSpec("19.4", "Maternal mortality ratio", 1, []))[0]
    for s in pages[pi][li:]:
        m = re.match(r"^Maternal mortality ratio \(MMR\)\d?\s+(\d+)\s+(\d+)\s+(\d+)$", s)
        if m:
            v, lo, hi = map(float, m.groups())
            return [_rec("maternal_mortality_ratio", "Live births in the 7 years preceding the survey",
                         "total", "Total", "Total", v, "per_100000_live_births", "19.4",
                         "T19.4:mmr", lo, hi, sex="female", age_group="15-49")]
    raise ValueError("Table 19.4: MMR line not found")


_NUMS = re.compile(r"^(?:(?:\(?-?[\d,]+(?:\.\d+)?\)?|\*|na)\s+){3,}(?:\(?-?[\d,]+(?:\.\d+)?\)?|\*|na)$")


# Label-only lines printed damaged: a stray "x" footnote marker (Table 10.1) and a
# heading whose second word is clipped at the page foot (Table 11.1).
_FIX = {"Birth orderx": "Birth order", "Mother's nutritional": "Mother's nutritional status"}


def _rejoin_labels(lines: list[str]) -> list[str]:
    """'Total' printed one baseline above its numbers: join the two lines."""
    out: list[str] = []
    for s in lines:
        s = _FIX.get(s, s)
        # Chapter 12: "Malaria Programmatic / Zones3 <figures>" after the wealth rows is
        # the subtotal of both zones (households in an ITN or IRS zone): not a zone, dropped.
        if out and out[-1] == "Malaria Programmatic" and re.match(r"^Zones\d? [\d(]", s):
            out.pop()
            continue
        if re.match(r"^[A-Z][A-Za-z]{1,5} = [A-Za-z]", s):   # abbreviation legend ends a table
            s = "Note: " + s
        if out and _NUMS.match(s) and out[-1].strip() == "Total":
            out[-1] = out[-1] + " " + s
        else:
            out.append(s)
    return out


def read_pages(local_path: str) -> list[list[str]]:
    pages = [_rejoin_labels(p) for p in read_pdf_lines(local_path)]
    return _edit(_join_untitled(pages))


_NO_TOTAL = {"8.3"}


def parse(local_path: str):
    pages = read_pages(local_path)
    recs: list[dict] = []
    for spec in SPECS:
        got = parse_table(pages, spec, HEADINGS, WRAPPED)
        if spec.table not in _NO_TOTAL:
            pops = {r["population"] for r in got}
            done = {r["population"] for r in got if r["breakdown"] == "total"}
            if pops - done:
                raise ValueError(f"Table {spec.table}: no Total row for {sorted(pops - done)}")
        recs.extend(got)
    recs += _nmr_by_period(pages) + _mmr(pages)
    # Table 12.6 prints a "Malaria Programmatic Zones" subtotal line after the
    # wealth block; it is a heading row, not a quintile (found 2026-11-27).
    recs = [r for r in recs if r.get("breakdown_value") != "Malaria Programmatic Zones"]
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"zimbabwe_dhs_2023": parse}
SOURCE_FILE = ("Zimbabwe", "zimbabwe_dhs_2023_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_modern", "Currently married women age 15-49"): 68.7,
    ("contraceptive_prevalence_any", "Currently married women age 15-49"): 70.1,
    ("health_insurance_coverage", "Women age 15-49"): 8.3,
    ("health_insurance_coverage", "Men age 15-49"): 6.4,
    ("neonatal_mortality_rate", "Births in the 5-year period preceding the survey"): 37.0,
    ("maternal_mortality_ratio", "Live births in the 7 years preceding the survey"): 212.0,
    ("fp_demand_satisfied_modern", "Currently married women age 15-49"): 87.4,
    ("stunting", _ANTH): 27.0,
    ("wasting", _ANTH): 1.5,
    ("vaccination_dtp3", "Children age 12-23 months"): 81.9,
    ("vaccination_mcv1", "Children age 12-23 months"): 84.5,
    ("skilled_birth_attendance", "Live births in the 2 years preceding the survey"): 84.6,
    ("facility_delivery", "Live births in the 2 years preceding the survey"): 83.6,
    ("exclusive_breastfeeding", "Youngest children age 0-5 months living with their mother"): 42.4,
    ("anaemia_women", "Women age 15-49 tested for anaemia"): 41.8,
    ("itn_household_ownership", "Households"): 38.5,
}
