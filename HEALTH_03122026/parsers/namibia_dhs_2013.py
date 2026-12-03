"""Namibia DHS 2013 final report (MoHSS with NSA, ICF) -> tidy health rows.

Official name: "Namibia Demographic and Health Survey 2013" (2013 NDHS; DHS-6; DHS
Program FR298), September 2014. Implemented by the Ministry of Health and Social
Services (MoHSS) in collaboration with the Namibia Statistics Agency (NSA) and the
National Institute of Pathology (NIP); technical assistance from ICF International.
The title page names MoHSS and NSA as publishers. Fieldwork May-September 2013 ->
period 2013, reference_period "2013".

Source: THE DHS PROGRAM'S COPY (FALLBACK). No NSA-hosted copy could be found: the live
nsa.org.na is a script-rendered portal whose media library is not exposed, and the
Wayback Machine's PDF captures of nsa.org.na / www.nsa.org.na (incl. the old
files/downloads folder) hold no NDHS report. See sources/namibia.yaml.

GEOGRAPHY: the 13 regions (heading "Region"; Kavango not yet split) -> breakdown `region`.

Populations as printed:
* CPR by background characteristics (Table 7.2.2) and demand satisfied by modern
  methods (Table 7.8) are tabulated for ALL women age 15-49 in this report; for
  currently married women CPR is printed by age only (Table 7.2.1, "CURRENTLY MARRIED
  WOMEN" panel, whose Total row is the national figure) and demand satisfied only as a
  national row under Table 7.8's Total ("Currently married women");
* PNC within 2 days (mother: Table 10.8; newborn: Table 10.10) refer to the last live
  birth in the 2 years preceding the survey.

NOT IN THIS ROUND'S REPORT (or not published as a figure):
* ARI care sought: Table 11.5 prints only the prevalence of ARI symptoms;
* health insurance: Tables 18.10.1-2 print coverage by type (social security,
  employer-based, private, other) and "None", with no "any insurance" column;
* zinc / ORS+zinc (Table 11.8 has no zinc column), ANC 8+, fully vaccinated by the
  national schedule.

Module-level workarounds (the shared engine is unchanged):
* wide tables (7.2.1, 7.2.2, 13.1, ...) are set as ROTATED text on portrait pages:
  every page is read from PyMuPDF words with rotated pages turned back into reading
  order (as mozambique_dhs_2011);
* ANC 4+ is read directly from Table 10.2 (by residence only, inside two-column text);
* Table 12.3 (breastfeeding) is by age only: 0-1, 2-3, 4-5 kept as age rows and the
  0-5 row as the national figure;
* HIV tables print "Total 15-49": that row is the total; ages 50-64 are out of the
  15-49 populations; the national totals are kept from Table 15.3.1 (identical);
* MMR is the line "2013 NDHS maternal mortality ratio (MMR)4 385 259 511" in Table 9.3
  (value and 95% confidence interval; 10 years before the survey).
"""
from __future__ import annotations

import collections
import re

from .dhs_report import Col, TableSpec, _group_lines, parse_table, to_frame

SURVEY = "Namibia DHS 2013"
PERIOD = "2013"
REFERENCE_PERIOD = "2013"

HEADINGS = {
    "number of children ever born": "children_ever_born",
    "type of diarrhoea": "diarrhoea_type",
    "employment (last 12 months)": "employment",
    "religion": "religion",
    "mother's interview status": "mother_interview_status",
    "cooking fuel": "cooking_fuel",
    "previous birth interval": "birth_interval",
    "birth size": "size_at_birth",
    "using iud": "using_iud",
    "ethnicity": "ethnicity",
    "age (in months)": "age",
}
WRAPPED = {"smokes cigarettes/", "not interviewed, and", "not interviewed but in",
           "overweight/obese (bmi", "breastfeeding and", "more than", "currently married",
           "sexually active"}

_AW = "All women age 15-49"
_CMW = "Currently married women age 15-49"
_W5 = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_PNC_M = "Women age 15-49 with a live birth in the 2 years preceding the survey (most recent birth)"
_PNC_N = "Last live births in the 2 years preceding the survey"
_LB5 = "Live births in the 5 years preceding the survey"
_LBW = "Live births in the 5 years preceding the survey with a reported birth weight"
_CH = "Children age 12-23 months"
_DIAR = "Children under age 5 with diarrhoea in the 2 weeks preceding the survey"
_ANTH = "Children under age 5 (de facto, measured)"
_EBF = "Youngest children age 0-5 months living with their mother"
_AN_CH = "Children age 6-59 months tested for anaemia"
_AN_W = "Women age 15-49 tested for anaemia"
_HH = "Households"
_ITN_CH = "Children under age 5 who stayed in the household the night before the survey"
_HIV_W = "Women age 15-49 tested for HIV"
_HIV_M = "Men age 15-49 tested for HIV"
_HIV_T = "Women and men age 15-49 tested for HIV"
_NMR10 = "Births in the 10-year period preceding the survey"
MMR_POP = "Live births in the 10 years preceding the survey"
_F = dict(sex="female", age_group="15-49")
_NMR = [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")]
_EXPO = "based on 250-499 unweighted person-years of exposure"
_CPR = [Col(0, "contraceptive_prevalence_any", 20), Col(1, "contraceptive_prevalence_modern", 20)]


def _hiv(table, title, **kw):
    """Women / Men / Total columns are three populations: one spec each."""
    return [TableSpec(table, title, 6, [Col(i, "hiv_prevalence", i + 1)], population=pop,
                      sex=sex, age_group="15-49", **kw)
            for i, pop, sex in ((0, _HIV_W, "female"), (2, _HIV_M, "male"), (4, _HIV_T, "total"))]


SPECS = [
    # Any, Any modern, F.ster., M.ster., Pill, IUD, Patch, Injectables, Implants, M.condom,
    # F.condom, Diaphragm, LAM, Other modern, Any trad., Rhythm, Withdrawal, Other trad.,
    # Not using, Total, N women (21)
    TableSpec("7.2.1", "Current use of contraception by age", 21, _CPR,
              sections={"CURRENTLY MARRIED WOMEN": _CMW},
              skip_sections=("ALL WOMEN", "SEXUALLY ACTIVE UNMARRIED WOMEN"),
              header_end=r"^Age method\b", default_breakdown=("age", "Age"), **_F),
    TableSpec("7.2.2", "Current use of contraception by background", 21, _CPR,
              population=_AW, **_F),
    # Unmet (sp, lim, tot), met (x3), demand (x3), % satisfied, % satisfied modern, N (12)
    TableSpec("7.8", "Need and demand for family planning for all women", 12,
              [Col(10, "fp_demand_satisfied_modern", 11)], population=_AW, **_F),
    # NN, PNN, 1q0, 4q1, 5q0 (5-year periods; label carries the calendar years)
    TableSpec("8.1", "Early childhood mortality rates", 5, _NMR,
              population="Births in the 5-year period indicated",
              header_end=r"^the survey (?:calendar|years)",
              default_breakdown=("years_preceding_survey", "Years preceding the survey")),
    # 10-year rates, no Total row
    TableSpec("8.2", "Early childhood mortality rates by socioeconomic", 5, _NMR,
              population=_NMR10, paren_flag=_EXPO),
    TableSpec("8.3", "Early childhood mortality rates by demographic", 5, _NMR,
              population=_NMR10, paren_flag=_EXPO),
    # Doctor, Nurse/midwife, CHW, TBA, Other, Missing, No ANC, Total, % skilled, N (10)
    TableSpec("10.1", "Antenatal care", 10, [Col(8, "anc_skilled_provider", 9)],
              population=_W5, **_F),
    # Public, Private, Home, Other, Missing, Total, % facility, N births (8)
    TableSpec("10.5", "Place of delivery", 8, [Col(6, "facility_delivery", 7)], population=_LB5),
    # Doctor, Nurse/midwife, TBA, Relative/other, No one, DK, Total, % skilled, % C-section,
    # N births (10)
    TableSpec("10.7", "Assistance during delivery", 10, [Col(7, "skilled_birth_attendance", 9)],
              population=_LB5),
    # <4h, 4-23h, 1-2 days, 3-6 days, 7-41 days, DK, none, Total, % in 2 days, N women (10)
    TableSpec("10.8", "Timing of first postnatal checkup", 10,
              [Col(8, "postnatal_check_mother_2days", 9)], population=_PNC_M, **_F),
    # <1h, 1-3h, 4-23h, 1-2 days, 3-6 days, DK, none, Total, % in 2 days, N births (10)
    TableSpec("10.10", "Timing of first postnatal checkup for the newborn", 10,
              [Col(8, "postnatal_check_newborn_2days", 9)], population=_PNC_N),
    # size: very small, smaller, average+, DK, Total | % reported, N births | % <2.5 kg, N (9)
    TableSpec("11.1", "Child", 9, [Col(7, "low_birth_weight", 8)], population=_LBW),
    # BCG, DPT1-3, Polio0-3, Measles, All basic, None, % card, N (13)
    TableSpec("11.3", "Vaccinations by background", 13,
              [Col(3, "vaccination_dtp3", 12), Col(8, "vaccination_mcv1", 12),
               Col(9, "fully_vaccinated_basic", 12)], population=_CH, age_group="12-23 months"),
    # % advice, ORS, RHF, ORS or RHF, increased, ORT or increased, antibiotic, home remedy,
    # none, N (10)
    TableSpec("11.8", "Diarrhoea treatment", 10, [Col(1, "diarrhoea_ors", 9)],
              population=_DIAR, age_group="0-59 months"),
    # HAZ: <-3, <-2, mean | WHZ: <-3, <-2, >+2, mean | WAZ: <-3, <-2, >+2, mean | N (12)
    TableSpec("12.1", "Nutritional status of children", 12,
              [Col(1, "stunting", 11), Col(4, "wasting", 11), Col(5, "overweight", 11),
               Col(8, "underweight", 11)], population=_ANTH, age_group="0-59 months"),
    # Not bf, Exclusive, +water, +liquids, +milk, +complementary, Total, % bf, N youngest,
    # % bottle, N (11)
    TableSpec("12.3", "Breastfeeding status by age", 11, [Col(1, "exclusive_breastfeeding", 8)],
              population=_EBF, age_group="0-5 months", header_end=r"^months\b",
              default_breakdown=("age", "Age in months")),
    # Any, mild, moderate, severe, N (5)
    TableSpec("12.7", "Prevalence of anaemia in children", 5, [Col(0, "anaemia_children", 4)],
              population=_AN_CH, age_group="6-59 months"),
    TableSpec("12.11.1", "Prevalence of anaemia in women", 5, [Col(0, "anaemia_women", 4)],
              population=_AN_W, **_F),
    # % any net, % ITN, % LLIN, avg x3, N hh | 1 per 2 persons x3, N (11)
    TableSpec("13.1", "Household possession of mosquito nets", 11,
              [Col(1, "itn_household_ownership", 6)], population=_HH),
    # % any net, % ITN, % LLIN, % ITN or IRS, N | in hh with ITN: % ITN, N (7)
    TableSpec("13.6", "Use of mosquito nets by children", 7, [Col(1, "itn_use_children", 4)],
              population=_ITN_CH, age_group="0-59 months"),
    # Women %, N | Men %, N | Total %, N
    *_hiv("15.2", "HIV prevalence by age", header_end=r"^Age\b",
          default_breakdown=("age", "Age")),
    *_hiv("15.3.1", "HIV prevalence by socioeconomic characteristics: Respondents age 15-49"),
]


# ------------------------------------------------------------------ reading
def _page_words(p):
    """Words of a PyMuPDF page in reading order; rotated-text pages turned back."""
    import pymupdf
    blocks = p.get_text("dict", flags=pymupdf.TEXTFLAGS_WORDS)["blocks"]
    dirs = collections.Counter(tuple(round(x) for x in l["dir"])
                               for b in blocks for l in b.get("lines", []))
    words = p.get_text("words")
    if not dirs or dirs.most_common(1)[0][0] not in ((0, -1), (0, 1)):
        return [w[:5] for w in words]
    d = dirs.most_common(1)[0][0]
    H, W = p.rect.height, p.rect.width
    out = []
    for w in words:
        if tuple(round(x) for x in blocks[w[5]]["lines"][w[6]]["dir"]) != d:
            continue           # page number / running head printed horizontally
        x0, y0, x1, y1 = w[:4]
        out.append((H - y1, x0, H - y0, x1, w[4]) if d == (0, -1)
                   else (y0, W - x1, y1, W - x0, w[4]))
    return out


def _clean(lines: list[str]) -> list[str]:
    keep = []
    for line in lines:
        s = line.strip()
        if not s or re.fullmatch(r"[–—_\-\s•]+", s):
            continue
        if re.match(r"^(?:Total 15-64|Total men 15-64|50-64) ", s):   # out of 15-49
            continue
        s = re.sub(r"^Total 15-49 ", "Total ", s)
        if s == "(last 12 months)" and keep and keep[-1] == "Employment":
            keep[-1] = "Employment (last 12 months)"          # heading wrapped over two lines
            continue
        if re.match(r"^\d+\.\d+(?:\.\d+)?\s+[A-Z][A-Za-z]{2,}", s) and not re.search(r"\d$", s):
            s = "Note: " + s                                  # next section starts the text
        keep.append(s)
    return keep


def read_pages(path: str) -> list[list[str]]:
    import pymupdf
    pymupdf.TOOLS.mupdf_display_errors(False)
    with pymupdf.open(path) as doc:
        return [_clean(_group_lines(_page_words(p))) for p in doc]


# ------------------------------------------------------------------ custom tables
def _rec(topic, population, value, table, code, breakdown="total", label="Total", bval="Total",
         sex="total", age_group="Total", unit="percent", base=None, ci=(None, None)):
    return {"topic": topic, "population": population, "sex": sex, "age_group": age_group,
            "breakdown": breakdown, "breakdown_label": label, "breakdown_value": bval,
            "geography": "Total country", "value": value, "unit": unit, "ci_low": ci[0],
            "ci_high": ci[1], "base_n": base, "flag": "", "table_ref": f"Table {table}",
            "series_code": code}


def _anc4(pages):
    """Table 10.2 (by residence only, inside two-column text): '4+' and 'Number of women'."""
    hits = [lines for lines in pages if sum("...." in l for l in lines) < 3
            and any(l.startswith("Table 10.2 Number of antenatal care visits") for l in lines)]
    if len(hits) != 1:
        raise ValueError("Table 10.2: page not found once")
    lines = hits[0]
    m = [x for x in (re.search(r"(?:^|\s)4\+ ([\d.]+) ([\d.]+) ([\d.]+)$", s) for s in lines) if x]
    n = [x for x in (re.search(r"Number of women ([\d,]+) ([\d,]+) ([\d,]+)$", s) for s in lines) if x]
    if len(m) != 1 or len(n) != 1 or not any(s.endswith("Urban Rural Total") for s in lines):
        raise ValueError("Table 10.2: unexpected layout")
    v = [float(x) for x in m[0].groups()]
    b = [float(x.replace(",", "")) for x in n[0].groups()]
    out = [_rec("anc_4plus_visits", _W5, v[2], "10.2", "T10.2:4plus", base=b[2], **_F)]
    for name, val, base in zip(("Urban", "Rural"), v, b):
        out.append(_rec("anc_4plus_visits", _W5, val, "10.2", "T10.2:4plus", "residence",
                        "Residence", name, base=base, **_F))
    return out


def _mmr(pages):
    """Table 9.3: '2013 NDHS maternal mortality ratio (MMR)4 385 259 511'."""
    for lines in pages:
        if not any(l.startswith("Table 9.3 Maternal mortality") for l in lines):
            continue
        for l in lines:
            m = re.match(r"^2013 NDHS maternal mortality ratio \(MMR\)\d?\s+(\d+) (\d+) (\d+)$", l)
            if m:
                v, lo, hi = (float(x) for x in m.groups())
                return [_rec("maternal_mortality_ratio", MMR_POP, v, "9.3", "T9.3:MMR",
                             unit="per_100000_live_births", ci=(lo, hi), **_F)]
    raise ValueError("Table 9.3: MMR line not found")


_NO_TOTAL = {"8.1", "8.2", "8.3", "15.2"}


def parse_records(local_path: str) -> list[dict]:
    pages = read_pages(local_path)
    recs: list[dict] = []
    for spec in SPECS:
        rows = parse_table(pages, spec, HEADINGS, WRAPPED)
        if spec.table == "8.1":                 # "0-4 2009-2013" -> "0-4"
            for r in rows:
                r["breakdown_value"] = r["breakdown_value"].split()[0]
        if spec.table == "7.8":                 # rows printed under Total: other populations
            keep = []
            for r in rows:
                if r["breakdown_value"] == "Currently married women":
                    r.update(population=_CMW, breakdown="total", breakdown_label="Total",
                             breakdown_value="Total")
                elif r["breakdown_value"].startswith("Sexually active"):
                    continue
                keep.append(r)
            rows = keep
        if spec.table == "8.3":                 # birth size: 5-year rates, another population
            rows = [r for r in rows if r["breakdown"] != "size_at_birth"]
        if spec.table == "12.3":                # EBF is an under-6-month figure
            keep = []
            for r in rows:
                if r["breakdown_value"] == "0-5":
                    r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total")
                    keep.append(r)
                elif r["breakdown_value"] in ("0-1", "2-3", "4-5"):
                    keep.append(r)
            rows = keep
        if spec.table == "15.2":                # 15-49 only; national Total kept from 15.3.1
            rows = [r for r in rows if r["breakdown"] != "total"
                    and r["breakdown_value"] not in ("50-54", "55-59", "60-64")]
        if spec.table not in _NO_TOTAL and not any(r["breakdown"] == "total" for r in rows):
            raise ValueError(f"Table {spec.table}: no Total row")
        recs.extend(rows)
    return recs + _anc4(pages) + _mmr(pages)


def parse(local_path: str):
    return to_frame(parse_records(local_path), SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"namibia_dhs_2013": parse}
# Retained source + printed national totals, replayed by tests/test_offline.py.
SOURCE_FILE = ("Namibia", "namibia_dhs_2013_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_any", _CMW): 56.1,
    ("contraceptive_prevalence_modern", _CMW): 55.3,
    ("contraceptive_prevalence_modern", _AW): 49.7,
    ("fp_demand_satisfied_modern", _AW): 80.4,
    ("fp_demand_satisfied_modern", _CMW): 75.0,
    ("anc_skilled_provider", _W5): 96.6,
    ("anc_4plus_visits", _W5): 62.5,
    ("facility_delivery", _LB5): 87.4,
    ("skilled_birth_attendance", _LB5): 88.2,
    ("postnatal_check_mother_2days", _PNC_M): 68.8,
    ("postnatal_check_newborn_2days", _PNC_N): 19.7,
    ("low_birth_weight", _LBW): 13.0,
    ("vaccination_dtp3", _CH): 83.5,
    ("vaccination_mcv1", _CH): 89.5,
    ("fully_vaccinated_basic", _CH): 68.4,
    ("diarrhoea_ors", _DIAR): 71.6,
    ("stunting", _ANTH): 23.8,
    ("wasting", _ANTH): 6.2,
    ("underweight", _ANTH): 13.4,
    ("exclusive_breastfeeding", _EBF): 48.5,
    ("anaemia_children", _AN_CH): 47.5,
    ("anaemia_women", _AN_W): 20.7,
    ("itn_household_ownership", _HH): 24.4,
    ("itn_use_children", _ITN_CH): 5.6,
    ("hiv_prevalence", _HIV_W): 16.9,
    ("hiv_prevalence", _HIV_M): 10.9,
    ("hiv_prevalence", _HIV_T): 14.0,
    ("maternal_mortality_ratio", MMR_POP): 385.0,
}
