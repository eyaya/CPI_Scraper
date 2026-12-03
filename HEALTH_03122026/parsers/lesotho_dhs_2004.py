"""Lesotho DHS 2004 final report (MOHSW and BOS, with ORC Macro) -> tidy health rows.

Official name: "Lesotho Demographic and Health Survey 2004" (2004 LDHS; DHS-4; DHS
Program FR171), published 2005. Implemented by the Ministry of Health and Social
Welfare (MOHSW) and the Bureau of Statistics (BOS), with technical assistance from ORC
Macro (MEASURE DHS). Fieldwork September 2004 - January 2005 -> period 2004,
reference_period "2004/05".

Source: the Bureau of Statistics' own file (www.bos.gov.ls/New Folder/Copy of
Demography/Lesotho DHS 2004.pdf, 392 pages: chapters 1-15 and appendices, without the
front matter), via its Wayback `id_` capture of 2009-11-13. See
sources/lesotho_dhs_2004.yaml.

GEOGRAPHY: Lesotho's ten districts (heading "District") are the first-level unit ->
breakdown `region`; the four ecological zones (Lowlands, Foothills, Mountains, Senqu
River Valley; heading "Ecological zone") -> breakdown `zone`.

Populations written as the tables state them:
* low birth weight (Table 9.7) is the share of ALL live births in the 5 years weighing
  < 2.5 kg (33 percent were not weighed), hence population "Live births in the 5 years
  preceding the survey", not the "... with a reported birth weight" of later rounds;
* PNC within 2 days (Table 9.9): the caption says "women with a live birth in the five
  years preceding the survey"; its base (1,669) is smaller than all such women (2,859
  in Table 9.1), but the table does not say which births are excluded, so the caption's
  population is used;
* ARI care sought (Table 9.14) is among children with ARI symptoms and/or fever;
* anthropometry uses the NCHS/CDC/WHO reference (DHS-4), not the 2006 WHO standard.

NOT IN THIS ROUND'S REPORT (or not published as a figure):
* ANC from a skilled provider, skilled birth attendance, facility delivery: Tables 9.1,
  9.6 and 9.5 print only the distributions by provider / place, with no "skilled" or
  "health facility" total column; summing columns would be a derived figure;
* demand satisfied by MODERN methods: Table 7.3 prints only demand satisfied (any
  method);
* ITN measures: no malaria module (Lesotho is malaria-free);
* overweight (no weight-for-height > +2 SD column), zinc, newborn PNC, ANC 8+,
  health insurance, fully vaccinated by the national schedule.
HIV prevalence IS in this round (Tables 12.3 by age, 12.4 by socioeconomic
characteristics; women, men and total 15-49 as three populations), and anaemia
(Tables 10.9 children 6-59 months, 10.10 women).

Module-level workarounds (the shared engine is unchanged):
* ANC 4+ is read directly from Table 9.2, which is by residence only and set inside
  two-column text ("delivery. 4+ 83.5 67.0 69.6");
* Table 12.3 prints "Total age 15-49" / "Total age 15-59": the 15-49 row is the total,
  the 15-59 row and men 50-59 rows are out of the 15-49 populations, and the national
  totals are kept from Table 12.4 (identical);
* Table 10.2 (breastfeeding) is by age only: <2, 2-3, 4-5 kept as age rows and the <6
  row as the national figure;
* MMR is the one-line "Maternal mortality ratiob - - 762" in Table 14.3 (ten years
  before the survey), with the 95% interval printed in the chapter text (561 to 964).
"""
from __future__ import annotations

import re

from .dhs_report import Col, TableSpec, _table_pages, parse_table, read_pdf_lines, to_frame

SURVEY = "Lesotho DHS 2004"
PERIOD = "2004"
REFERENCE_PERIOD = "2004/05"

HEADINGS = {
    "district": "region",
    "ecological zone": "zone",
    "children ever born": "children_ever_born",
    "number of living children": "living_children",
    "previous birth interval": "birth_interval",
    "birth size": "size_at_birth",
    "mother's smoking status": "smoking_status",
    "birth interval in months": "birth_interval",
    "mother's interview status": "mother_interview_status",
    "respondent currently working": "employment",
    "religion": "religion",
    "hiv status": "hiv_status",
    "using iucd": "using_iud",
}
WRAPPED = {"senqu river", "primary,", "does not smoke", "children of interviewed",
           "children of non-", "children of uninterviewed", "mother not in the"}

_CMW = "Currently married women age 15-49"
_W5 = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_PNC = "Women age 15-49 with a live birth in the 5 years preceding the survey"
_LB5 = "Live births in the 5 years preceding the survey"
_CH = "Children age 12-23 months"
_ARI = "Children under age 5 with symptoms of ARI and/or fever in the 2 weeks preceding the survey"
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
_EXPO = "based on 250-499 unweighted children"


def _hiv(table, title, **kw):
    """Women / Men / Total columns are three populations: one spec each."""
    return [TableSpec(table, title, 6, [Col(i, "hiv_prevalence", i + 1)], population=pop,
                      sex=sex, age_group="15-49", **kw)
            for i, pop, sex in ((0, _HIV_W, "female"), (2, _HIV_M, "male"), (4, _HIV_T, "total"))]


SPECS = [
    # Any, Any modern, F.ster., Pill, IUCD, Injectables, Condom, Any trad., Withdrawal,
    # Local trad., Not using, Total, N women (13)
    TableSpec("5.6", "Current use of contraception by background", 13,
              [Col(0, "contraceptive_prevalence_any", 12),
               Col(1, "contraceptive_prevalence_modern", 12)], population=_CMW, **_F),
    # NN, PNN, 1q0, 4q1, 5q0 (5-year periods)
    TableSpec("8.1", "Early childhood mortality rates", 5, _NMR,
              population="Births in the 5-year period indicated", header_end=r"^the survey\b",
              default_breakdown=("years_preceding_survey", "Years preceding the survey")),
    # 10-year rates, no Total row: 8.2 socioeconomic, 8.3 demographic characteristics
    TableSpec("8.2", "Early childhood mortality rates by socioeconomic", 5, _NMR,
              population=_NMR10),
    TableSpec("8.3", "Early childhood mortality rates by demographic", 5, _NMR,
              population=_NMR10, header_end=r"^characteristic\b"),
    # C-section | weight: not weighed, <2.5, 2.5+, DK, Total | size: very small, smaller,
    # average+, DK, Total | N births (12)
    TableSpec("9.7", "Delivery characteristics", 12, [Col(2, "low_birth_weight", 11)],
              population=_LB5),
    # 0-2 days, 3-6 days, 7-41 days, DK, none, Total, N women (7)
    TableSpec("9.9", "Postnatal care by background", 7,
              [Col(0, "postnatal_check_mother_2days", 6)], population=_PNC, **_F),
    # BCG, DPT1-3, Polio0-3, Measles, All, None, HepB1-3, % card, N (16)
    TableSpec("9.12", "Vaccinations by background", 16,
              [Col(3, "vaccination_dtp3", 15), Col(8, "vaccination_mcv1", 15),
               Col(9, "fully_vaccinated_basic", 15)], population=_CH, age_group="12-23 months"),
    # % ARI, % fever, N | % facility/provider, % traditional healer, N (6)
    TableSpec("9.14", "Prevalence and treatment of symptoms of ARI", 6,
              [Col(3, "ari_care_sought", 5)], population=_ARI, age_group="0-59 months"),
    # facility, trad. healer, ORS, RHF, ORS or RHF, increased, ORT, pill, injection, IV,
    # home remedy, none, N (13)
    TableSpec("9.18", "Diarrhoea treatment", 13, [Col(2, "diarrhoea_ors", 12)],
              population=_DIAR, age_group="0-59 months"),
    # Not bf, Exclusive, +water, +liquids, +milk, +complementary, Total, N, % bottle, N (10)
    TableSpec("10.2", "Breastfeeding status by age", 10, [Col(1, "exclusive_breastfeeding", 7)],
              population=_EBF, age_group="0-5 months", header_end=r"^months\b",
              default_breakdown=("age", "Age in months")),
    # Any, mild, moderate, severe, N (5)
    TableSpec("10.9", "Prevalence of anaemia in children", 5, [Col(0, "anaemia_children", 4)],
              population=_AN_CH, age_group="6-59 months"),
    TableSpec("10.10", "Prevalence of anaemia in women", 5, [Col(0, "anaemia_women", 4)],
              population=_AN_W, **_F),
    # HAZ: <-3, <-2, mean | WHZ: <-3, <-2, mean | WAZ: <-3, <-2, mean | N (10)
    TableSpec("10.12", "Nutritional status of children", 10,
              [Col(1, "stunting", 9), Col(4, "wasting", 9), Col(7, "underweight", 9)],
              population=_ANTH, age_group="0-59 months"),
    # Women %, N | Men %, N | Total %, N
    *_hiv("12.3", "HIV prevalence by age", header_end=r"^Age\b",
          default_breakdown=("age", "Age")),
    *_hiv("12.4", "HIV prevalence by socioeconomic"),
]


def _clean_pages(pages: list[list[str]]) -> list[list[str]]:
    out = []
    for lines in pages:
        keep = []
        for line in lines:
            s = line.strip()
            if not s or re.fullmatch(r"[–—_\-\s]+", s):
                continue
            if s.startswith("Total age 15-59"):          # men 15-59: another population
                continue
            s = re.sub(r"^Total age 15-49 ", "Total ", s)
            if re.match(r"^\d+\.\d+(?:\.\d+)?\s+[A-Z]{3,}", s):   # next section starts the text
                s = "Note: " + s
            if s == "Children of interviewed":            # rows printed without a heading
                keep.append("Mother's interview status")
            keep.append(s)
        out.append(keep)
    return out


def _rec(topic, population, value, table, code, breakdown="total", label="Total", bval="Total",
         sex="total", age_group="Total", unit="percent", base=None, ci=(None, None)):
    return {"topic": topic, "population": population, "sex": sex, "age_group": age_group,
            "breakdown": breakdown, "breakdown_label": label, "breakdown_value": bval,
            "geography": "Total country", "value": value, "unit": unit, "ci_low": ci[0],
            "ci_high": ci[1], "base_n": base, "flag": "", "table_ref": f"Table {table}",
            "series_code": code}


def _anc4(pages):
    """Table 9.2 (by residence only, inside two-column text): '4+' and 'Number of women'."""
    pi, li = _table_pages(pages, TableSpec("9.2", "Number of antenatal care visits", 1, []))[0]
    lines = pages[pi][li:]
    m = [re.search(r"(?:^|\s)4\+ ([\d.]+) ([\d.]+) ([\d.]+)$", s) for s in lines]
    m = [x for x in m if x]
    n = [re.search(r"Number of women ([\d,]+) ([\d,]+) ([\d,]+)$", s) for s in lines]
    n = [x for x in n if x]
    if len(m) != 1 or len(n) != 1 or not any("Urban Rural Total" in s for s in lines):
        raise ValueError("Table 9.2: unexpected layout")
    v = [float(x) for x in m[0].groups()]
    b = [float(x.replace(",", "")) for x in n[0].groups()]
    out = [_rec("anc_4plus_visits", _W5, v[2], "9.2", "T9.2:4plus", base=b[2], **_F)]
    for name, val, base in zip(("Urban", "Rural"), v, b):
        out.append(_rec("anc_4plus_visits", _W5, val, "9.2", "T9.2:4plus", "residence",
                        "Residence", name, base=base, **_F))
    return out


def _mmr(pages):
    """Table 14.3: 'Maternal mortality ratiob - - 762'; CI from the chapter text."""
    val = ci = None
    for lines in pages:
        if not any(l.startswith("Table 14.3 Maternal mortality") for l in lines):
            continue
        text = " ".join(lines)
        for l in lines:
            m = re.match(r"^Maternal mortality ratio\w?\s+-\s+-\s+(\d+)$", l)
            if m:
                val = float(m.group(1))
        m = re.search(r"maternal mortality ratio varies from (\d+) to (\d+)", text)
        if m:
            ci = (float(m.group(1)), float(m.group(2)))
    if val is None or ci is None:
        raise ValueError(f"Table 14.3: MMR not found (value={val}, ci={ci})")
    return [_rec("maternal_mortality_ratio", MMR_POP, val, "14.3", "T14.3:MMR",
                 unit="per_100000_live_births", ci=ci, **_F)]


_NO_TOTAL = {"8.1", "8.2", "8.3", "12.3", "10.2"}


def parse_pages(pages: list[list[str]]) -> list[dict]:
    recs: list[dict] = []
    for spec in SPECS:
        rows = parse_table(pages, spec, HEADINGS, WRAPPED)
        if spec.table == "8.1":                 # "0-4" rows
            pass
        if spec.table == "8.3":                 # birth size: 5-year rates, another population
            rows = [r for r in rows if r["breakdown"] != "size_at_birth"]
        if spec.table == "10.2":                # EBF is an under-6-month figure
            keep = []
            for r in rows:
                if r["breakdown_value"] == "<6":
                    r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total")
                    keep.append(r)
                elif r["breakdown_value"] in ("<2", "2-3", "4-5"):
                    keep.append(r)
            rows = keep
        if spec.table == "12.3":                # national Total kept from 12.4; 50+ out of 15-49
            rows = [r for r in rows if r["breakdown"] != "total"
                    and r["breakdown_value"] not in ("50-54", "55-59")]
        if spec.table not in _NO_TOTAL and not any(r["breakdown"] == "total" for r in rows):
            raise ValueError(f"Table {spec.table}: no Total row")
        recs.extend(rows)
    return recs + _anc4(pages) + _mmr(pages)


def parse(local_path: str):
    pages = _clean_pages(read_pdf_lines(local_path))
    return to_frame(parse_pages(pages), SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"lesotho_dhs_2004": parse}
# Retained source + printed national totals, replayed by tests/test_offline.py.
SOURCE_FILE = ("Lesotho", "lesotho_dhs_2004_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_any", _CMW): 37.3,
    ("contraceptive_prevalence_modern", _CMW): 35.2,
    ("anc_4plus_visits", _W5): 69.6,
    ("postnatal_check_mother_2days", _PNC): 23.3,
    ("low_birth_weight", _LB5): 6.5,
    ("vaccination_dtp3", _CH): 82.8,
    ("vaccination_mcv1", _CH): 84.9,
    ("fully_vaccinated_basic", _CH): 67.8,
    ("ari_care_sought", _ARI): 54.4,
    ("diarrhoea_ors", _DIAR): 41.9,
    ("exclusive_breastfeeding", _EBF): 36.4,
    ("anaemia_children", _AN_CH): 48.6,
    ("anaemia_women", _AN_W): 27.1,
    ("stunting", _ANTH): 38.2,
    ("wasting", _ANTH): 4.3,
    ("underweight", _ANTH): 19.8,
    ("hiv_prevalence", _HIV_W): 26.4,
    ("hiv_prevalence", _HIV_M): 19.3,
    ("hiv_prevalence", _HIV_T): 23.5,
    ("maternal_mortality_ratio", MMR_POP): 762.0,
}
