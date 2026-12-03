"""Lesotho DHS 2009 final report (MOHSW with BOS, ICF Macro) -> tidy health rows.

Official name: "Lesotho Demographic and Health Survey 2009" (2009 LDHS; DHS-5/6; DHS
Program FR241), November 2010. Implementing agencies (section 1.4): "The 2009 LDHS was
implemented by the Ministry of Health and Social Welfare (MOHSW) with the support of the
Bureau of Statistics (BOS)", whose staff also listed the households in every cluster;
ICF Macro provided technical assistance. Fieldwork October 2009 - January 2010 ->
period 2009, reference_period "2009/10".

Source: THE DHS PROGRAM'S COPY (FALLBACK). No BOS-hosted copy of the 2009 report could
be found (live bos.gov.ls and every Wayback capture of the domain searched; BOS posted
only the 2004 report). See sources/lesotho.yaml.

GEOGRAPHY: the ten districts (heading "District") -> breakdown `region`; the four
ecological zones (heading "Ecological zone") -> breakdown `zone`.

Windows: births in the 5 years preceding the survey; vaccination 12-23 months; NMR by
background characteristics for the 10-year period (Tables 8.2, 8.3, no total row; the
5-year national NMR is the 0-4 row of Table 8.1).

NOT IN THIS ROUND'S REPORT (or not published as a figure):
* PNC within 2 days: Table 9.7 prints the timing distribution (<1 hour, 1-4 hours, 4-23
  hours, 2 days, 3-41 days, ...) with no "within 2 days" column; summing would be derived;
* ARI care sought: Table 10.5 prints only the prevalence of ARI symptoms (the share
  taken for treatment is given only in the text, nationally);
* demand satisfied by MODERN methods: Table 7.3 prints demand satisfied (any method);
* health insurance: Tables 17.8.1-2 print coverage by type (employer, mutual/community,
  other) and "None", with no "any insurance" column;
* ITN measures (no malaria module), zinc, newborn PNC, ANC 8+, fully vaccinated by the
  national schedule.

Module-level workarounds (the shared engine is unchanged):
* Table 5.4 (CPR by background characteristics) is printed ROTATED and TRANSPOSED
  (characteristics as columns): the "Any method" and "Any modern method" rows are read
  directly, each with exactly 30 values in the printed column order (number of living
  children 0 / 1-2 / 3-4 / 5+, residence, 4 ecological zones, 10 districts, 4 education
  levels, 5 wealth quintiles, Total); the "Number of women" row is broken over two
  lines in the text layer, so base_n is left empty. The totals are checked against
  Table 7.3 (met need, total = any-method CPR);
* ANC 4+ is read directly from Table 9.2 (by residence only, inside two-column text);
  its printed "Number of women 448 2,411 2,859" repeats the 2004 LDHS denominators (the
  2009 total is 2,984, Table 9.1), so base_n is left empty;
* Table 11.3 (breastfeeding) is by age only: 0-1, 2-3, 4-5 kept as age rows and the 0-5
  row as the national figure;
* Table 13.3 prints "Total age 15-49" / "Age 50-59" / "Total men age 15-59": the 15-49
  row is the total, the national totals are kept from Table 13.4 (identical) and the
  50+ rows are out of the 15-49 populations;
* MMR is the one-line "Maternal mortality ratiob - - 1,155" in Table 16.3 (ten years
  before the survey), with the 95% interval printed in the chapter text (874 to 1,435).
"""
from __future__ import annotations

import re

from .dhs_report import Col, TableSpec, _table_pages, parse_table, read_pdf_lines, to_frame

SURVEY = "Lesotho DHS 2009"
PERIOD = "2009"
REFERENCE_PERIOD = "2009/10"

HEADINGS = {
    "district": "region",
    "type of diarrhoea": "diarrhoea_type",
    "employment status": "employment",
    "employment (past 12 months)": "employment",
    "ethnicity": "ethnicity",
    "marital status": "marital_status",
    "ecological zone": "zone",
    "number of children ever born": "children_ever_born",
    "previous birth interval": "birth_interval",
    "birth size": "size_at_birth",
    "mother's interview status": "mother_interview_status",
    "respondent currently working": "employment",
    "religion": "religion",
    "hiv status": "hiv_status",
    "using iucd": "using_iud",
}
WRAPPED = {"senqu river", "primary,", "does not smoke", "smokes cigarettes/", "mother not in",
           "not interviewed", "not interviewed, and", "overweight/obese (bmi"}

_CMW = "Currently married women age 15-49"
_W5 = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_LB5 = "Live births in the 5 years preceding the survey"
_LBW = "Live births in the 5 years preceding the survey with a reported birth weight"
_CH = "Children age 12-23 months"
_DIAR = "Children under age 5 with diarrhoea in the 2 weeks preceding the survey"
_ANTH = "Children under age 5 (de facto, measured)"
_EBF = "Youngest children age 0-5 months living with their mother"
_AN_CH = "Children age 6-59 months tested for anaemia"
_AN_W = "Women age 15-49 tested for anaemia"
_HIV_W = "Women age 15-49 tested for HIV"
_HIV_M = "Men age 15-49 tested for HIV"
_HIV_T = "Women and men age 15-49 tested for HIV"
_NMR10 = "Births in the 10-year period preceding the survey"
MMR_POP = "Live births in the 10 years preceding the survey"
_F = dict(sex="female", age_group="15-49")
_NMR = [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")]
_EXPO = "based on 250-499 unweighted person-years of exposure"


def _hiv(table, title, **kw):
    """Women / Men / Total columns are three populations: one spec each."""
    return [TableSpec(table, title, 6, [Col(i, "hiv_prevalence", i + 1)], population=pop,
                      sex=sex, age_group="15-49", **kw)
            for i, pop, sex in ((0, _HIV_W, "female"), (2, _HIV_M, "male"), (4, _HIV_T, "total"))]


SPECS = [
    # NN, PNN, 1q0, 4q1, 5q0 (5-year periods; label carries the calendar years)
    TableSpec("8.1", "Early childhood mortality rates", 5, _NMR,
              population="Births in the 5-year period indicated", header_end=r"^the survey calendar year",
              default_breakdown=("years_preceding_survey", "Years preceding the survey")),
    # 10-year rates, no Total row: 8.2 socioeconomic, 8.3 demographic characteristics
    TableSpec("8.2", "Early childhood mortality rates by socioeconomic", 5, _NMR,
              population=_NMR10, paren_flag=_EXPO),
    TableSpec("8.3", "Early childhood mortality rates by demographic", 5, _NMR,
              population=_NMR10, paren_flag=_EXPO),
    # Doctor, Nurse/midwife, TBA, Other, No one, Missing, Total, % skilled, N women (9)
    TableSpec("9.1", "Antenatal care", 9, [Col(7, "anc_skilled_provider", 8)],
              population=_W5, **_F),
    # Public, Private, Home, Other, Missing, Total, % facility, N births (8)
    TableSpec("9.5", "Place of delivery", 8, [Col(6, "facility_delivery", 7)], population=_LB5),
    # Doctor, Nurse/midwife, CHW, TBA, Relative/other, No one, DK, Total, % skilled,
    # % C-section, N births (11)
    TableSpec("9.6", "Assistance during delivery", 11, [Col(8, "skilled_birth_attendance", 10)],
              population=_LB5),
    # <2.5, 2.5+, Total, N with weight | % reported | size: very small, smaller, average+,
    # DK, Total, N births (11)
    TableSpec("10.1", "Child's weight and size at birth", 11, [Col(0, "low_birth_weight", 3)],
              population=_LBW),
    # BCG, DPT1-3, Polio0-3, Measles, All basic, None, % card, N (13)
    TableSpec("10.3", "Vaccinations by background", 13,
              [Col(3, "vaccination_dtp3", 12), Col(8, "vaccination_mcv1", 12),
               Col(9, "fully_vaccinated_basic", 12)], population=_CH, age_group="12-23 months"),
    # % advice/treatment, ORS, RHF, ORS or RHF, increased, ORT or increased, IV, home
    # remedy, none, N (10)
    TableSpec("10.8", "Diarrhoea treatment", 10, [Col(1, "diarrhoea_ors", 9)],
              population=_DIAR, age_group="0-59 months"),
    # HAZ: <-3, <-2, mean | WHZ: <-3, <-2, >+2, mean | WAZ: <-3, <-2, >+2, mean | N (12)
    TableSpec("11.1", "Nutritional status of children", 12,
              [Col(1, "stunting", 11), Col(4, "wasting", 11), Col(5, "overweight", 11),
               Col(8, "underweight", 11)], population=_ANTH, age_group="0-59 months"),
    # Not bf, Exclusive, +water, +liquids, +milk, +complementary, Total, % bf, N youngest,
    # % bottle, N (11)
    TableSpec("11.3", "Breastfeeding status by age", 11, [Col(1, "exclusive_breastfeeding", 8)],
              population=_EBF, age_group="0-5 months", header_end=r"^months\b",
              default_breakdown=("age", "Age in months")),
    # Mild, Moderate, Severe, Any, N (5)
    TableSpec("11.7", "Prevalence of anaemia in children", 5, [Col(3, "anaemia_children", 4)],
              population=_AN_CH, age_group="6-59 months"),
    TableSpec("11.11.1", "Prevalence of anaemia in women", 5, [Col(3, "anaemia_women", 4)],
              population=_AN_W, **_F),
    # Women %, N | Men %, N | Total %, N
    *_hiv("13.3", "HIV prevalence by age and sex", header_end=r"^Age\b",
          default_breakdown=("age", "Age")),
    *_hiv("13.4", "HIV prevalence by socioeconomic", header_end=r"^Socioeconomic characteristic\b"),
]


def _clean_pages(pages: list[list[str]]) -> list[list[str]]:
    out = []
    for lines in pages:
        keep = []
        for line in lines:
            s = line.strip()
            if not s or re.fullmatch(r"[–—_\-\s]+", s):
                continue
            if s.startswith(("Total men age 15-59", "Age 50-59")):   # men 15-59 / 50+: out
                continue
            s = re.sub(r"^Total age 15-49 ", "Total ", s)
            s = re.sub(r"(?<=\s)\)(\d+\.\d\))", r"(\1", s)    # typo ")64.9)" in Table 10.8
            if re.match(r"^\d+\.\d+(?:\.\d+)?\s+[A-Z]{3,}", s):        # next section's text
                s = "Note: " + s
            keep.append(s)
        out.append(keep)
    return out


def _rec(topic, population, value, table, code, breakdown="total", label="Total", bval="Total",
         sex="total", age_group="Total", unit="percent", base=None, ci=(None, None)):
    return {"topic": topic, "population": population, "sex": sex, "age_group": age_group,
            "breakdown": breakdown, "breakdown_label": label, "breakdown_value": bval,
            "geography": bval if breakdown == "region" else "Total country", "value": value,
            "unit": unit, "ci_low": ci[0], "ci_high": ci[1], "base_n": base, "flag": "",
            "table_ref": f"Table {table}", "series_code": code}


# Table 5.4 columns in printed order: (breakdown slug, heading as printed, value)
_T54_COLS = (
    [("living_children", "Number of living children", v) for v in ("0", "1-2", "3-4", "5+")]
    + [("residence", "Residence", v) for v in ("Urban", "Rural")]
    + [("zone", "Ecological zone", v) for v in ("Lowlands", "Foothills", "Mountains",
                                                 "Senqu River Valley")]
    + [("region", "District", v) for v in ("Butha-Buthe", "Leribe", "Berea", "Maseru",
                                           "Mafeteng", "Mohale's Hoek", "Quthing",
                                           "Qacha's Nek", "Mokhotlong", "Thaba-Tseka")]
    + [("education", "Education", v) for v in ("No education", "Primary incomplete",
                                               "Primary complete", "Secondary+")]
    + [("wealth_quintile", "Wealth quintile", v) for v in ("Lowest", "Second", "Middle",
                                                           "Fourth", "Highest")]
    + [("total", "Total", "Total")])


def _cpr(pages):
    """Table 5.4 (rotated, transposed): 'Any method' and 'Any modern method' rows."""
    hits = [lines for lines in pages
            if any(l.endswith("5.4 Butha-Buthe Mokhotlong Thaba-Tseka Secondary+") for l in lines)]
    if len(hits) != 1:
        raise ValueError("Table 5.4: rotated page not found")
    lines = hits[0]
    recs = []
    for prefix, topic in (("Any method ", "contraceptive_prevalence_any"),
                          ("Any modern method ", "contraceptive_prevalence_modern")):
        row = [l for l in lines if l.startswith(prefix)]
        if len(row) != 1:
            raise ValueError(f"Table 5.4: row {prefix!r} not found once")
        vals = row[0][len(prefix):].split()
        if len(vals) != len(_T54_COLS) or not all(re.fullmatch(r"\d+\.\d", v) for v in vals):
            raise ValueError(f"Table 5.4: {prefix!r} has {len(vals)} values, expected 30")
        for (slug, label, bval), v in zip(_T54_COLS, vals):
            recs.append(_rec(topic, _CMW, float(v), "5.4", f"T5.4:{prefix.strip()}", slug,
                             label, bval, **_F))
    return recs


def _anc4(pages):
    """Table 9.2 (by residence only, inside two-column text): the '4+' row."""
    hits = [lines for lines in pages if sum("...." in l for l in lines) < 3
            and any("Table 9.2 Number of antenatal care visits" in l for l in lines)]
    if len(hits) != 1:
        raise ValueError("Table 9.2: page not found once")
    lines = hits[0]
    m = [x for x in (re.search(r"(?:^|\s)4\+ ([\d.]+) ([\d.]+) ([\d.]+)$", s) for s in lines) if x]
    if len(m) != 1 or not any(s.endswith("Urban Rural Total") for s in lines):
        raise ValueError("Table 9.2: unexpected layout")
    v = [float(x) for x in m[0].groups()]
    out = [_rec("anc_4plus_visits", _W5, v[2], "9.2", "T9.2:4plus", **_F)]
    for name, val in zip(("Urban", "Rural"), v):
        out.append(_rec("anc_4plus_visits", _W5, val, "9.2", "T9.2:4plus", "residence",
                        "Residence", name, **_F))
    return out


def _mmr(pages):
    """Table 16.3: 'Maternal mortality ratiob - - 1,155'; CI from the chapter text."""
    val = ci = None
    for lines in pages:
        if not any(l.startswith("Table 16.3 Maternal mortality") for l in lines):
            continue
        text = " ".join(lines)
        for l in lines:
            m = re.match(r"^Maternal mortality ratio\w?\s+-\s+-\s+([\d,]+)$", l)
            if m:
                val = float(m.group(1).replace(",", ""))
        m = re.search(r"lies between ([\d,]+) and ([\d,]+) deaths per 100,000", text)
        if m:
            ci = (float(m.group(1).replace(",", "")), float(m.group(2).replace(",", "")))
    if val is None or ci is None:
        raise ValueError(f"Table 16.3: MMR not found (value={val}, ci={ci})")
    return [_rec("maternal_mortality_ratio", MMR_POP, val, "16.3", "T16.3:MMR",
                 unit="per_100000_live_births", ci=ci, **_F)]


_NO_TOTAL = {"8.1", "8.2", "8.3", "13.3"}


def parse_pages(pages: list[list[str]]) -> list[dict]:
    recs: list[dict] = []
    for spec in SPECS:
        rows = parse_table(pages, spec, HEADINGS, WRAPPED)
        if spec.table == "8.1":                 # "0-4 2005-2009" -> "0-4"
            for r in rows:
                r["breakdown_value"] = r["breakdown_value"].split()[0]
        if spec.table == "8.3":                 # birth size: 5-year rates, another population
            rows = [r for r in rows if r["breakdown"] != "size_at_birth"]
        if spec.table == "11.3":                # EBF is an under-6-month figure
            keep = []
            for r in rows:
                if r["breakdown_value"] == "0-5":
                    r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total")
                    keep.append(r)
                elif r["breakdown_value"] in ("0-1", "2-3", "4-5"):
                    keep.append(r)
            rows = keep
        if spec.table == "13.3":                # national Total kept from 13.4
            rows = [r for r in rows if r["breakdown"] != "total"]
        if spec.table not in _NO_TOTAL and not any(r["breakdown"] == "total" for r in rows):
            raise ValueError(f"Table {spec.table}: no Total row")
        recs.extend(rows)
    return recs + _cpr(pages) + _anc4(pages) + _mmr(pages)


def parse(local_path: str):
    pages = _clean_pages(read_pdf_lines(local_path))
    return to_frame(parse_pages(pages), SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"lesotho_dhs_2009": parse}
# Retained source + printed national totals, replayed by tests/test_offline.py.
SOURCE_FILE = ("Lesotho", "lesotho_dhs_2009_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_any", _CMW): 47.0,
    ("contraceptive_prevalence_modern", _CMW): 45.6,
    ("anc_skilled_provider", _W5): 91.8,
    ("anc_4plus_visits", _W5): 70.4,
    ("facility_delivery", _LB5): 58.7,
    ("skilled_birth_attendance", _LB5): 61.5,
    ("low_birth_weight", _LBW): 9.3,
    ("vaccination_dtp3", _CH): 83.5,
    ("vaccination_mcv1", _CH): 80.3,
    ("fully_vaccinated_basic", _CH): 61.7,
    ("diarrhoea_ors", _DIAR): 51.3,
    ("stunting", _ANTH): 39.2,
    ("wasting", _ANTH): 3.8,
    ("underweight", _ANTH): 13.2,
    ("exclusive_breastfeeding", _EBF): 53.5,
    ("anaemia_children", _AN_CH): 47.1,
    ("anaemia_women", _AN_W): 26.3,
    ("hiv_prevalence", _HIV_W): 26.7,
    ("hiv_prevalence", _HIV_M): 18.0,
    ("hiv_prevalence", _HIV_T): 23.0,
    ("maternal_mortality_ratio", MMR_POP): 1155.0,
}
