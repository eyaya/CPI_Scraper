"""Sierra Leone DHS 2019 final report (Stats SL, with ICF) -> tidy health rows.

Official name: "Sierra Leone Demographic and Health Survey 2019" (SLDHS 2019),
DHS-7. Source: Statistics Sierra Leone's own file
(statistics.sl/images/StatisticsSL/Documents/2019SLDHS/SIERRA_LEONE_2019_DHS_REPORT.pdf,
via its Wayback `id_` capture; see sources/sierra_leone.yaml). Fieldwork 15 May
- 31 August 2019, so period = 2019, reference_period = "2019".

Geography: the 5 provinces (Eastern, Northern, North West, Southern, Western
Area) -> breakdown `region`; the 16 districts -> breakdown `district`.

DHS-7 differences from the Ghana 2022 (DHS-8) worked example, handled here:
* ANC / delivery / birth-weight tables cover births in the 5 years preceding
  the survey (populations written as the tables state them);
* Table 9.2 (ANC visits) is a residence-only cross-tab with categories as
  ROWS; its "4+" row is read by `_anc_visits` (residence + total);
* Table 11.3 is by age only: the "0-5" months row is the national exclusive
  breastfeeding figure (population as in Ghana, breakdown total);
* men's and HIV tables print "Total 15-49" / "50-59" / "Total 15-59" and HIV
  prints a "Confidence interval (a, b)" line under each total; `_prep` folds
  the CI into the total line and puts an "Age" heading over a trailing
  "50-59" row, `_fix` turns the "Total 15-xx" rows into total rows;
* "<0.1" cells in the HIV tables are not numbers: they are left out (as "*");
* the MMR (Table 14.4) is a one-line statement read by `_mmr`.

NOT IN THIS ROUND: anc_8plus_visits (no 8+ category in DHS-7). Table 9.2 has
no background breakdown beyond residence.
"""
from __future__ import annotations

import re

from .dhs_report import Col, TableSpec, parse_table, read_pdf_lines, to_frame

SURVEY = "Sierra Leone DHS 2019"
REFERENCE_PERIOD = "2019"
PERIOD = "2019"

HEADINGS = {
    "province": "region",
    "district": "district",
    "district (continued)": "district",
    "province (continued)": "region",
    "ethnic group": "ethnicity",
    "religion": "religion",
    "employment (past 12 months)": "employment",
    "birth size": "size_at_birth",
    "cigarette use": "smoking_status",
}
WRAPPED = {"western area", "don't know/", "not seen/", "normal", "overweight/obese",
           "does not smoke"}

_W5 = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_W2 = "Women age 15-49 with a live birth in the 2 years preceding the survey (most recent birth)"
_B5 = "Live births in the 5 years preceding the survey"
_FP = {"CURRENTLY MARRIED WOMEN": "Currently married women age 15-49",
       "SEXUALLY ACTIVE UNMARRIED WOMEN": "Sexually active unmarried women age 15-49"}
_F = dict(sex="female", age_group="15-49")


def _hiv(table, title, header_end=r"^(background\s+)?characteristic\b", ci=False, **kw):
    """Women / men / total columns of one HIV table -> three specs."""
    out = []
    for i, (sex, pop) in enumerate((("female", "Women age 15-49 tested for HIV"),
                                    ("male", "Men age 15-49 tested for HIV"),
                                    ("total", "Women and men age 15-49 tested for HIV"))):
        out.append(TableSpec(table, title, 6, [Col(2 * i, "hiv_prevalence", 2 * i + 1)],
                             population=pop, sex=sex, age_group="15-49",
                             header_end=header_end, ci=ci, **kw))
    return out


SPECS = [
    # Social security, employer, mutual/community, private, other, none, any, N
    TableSpec("3.9.1", "Health insurance coverage: Women", 8,
              [Col(6, "health_insurance_coverage", 7)], population="Women age 15-49", **_F),
    TableSpec("3.9.2", "Health insurance coverage: Men", 8,
              [Col(6, "health_insurance_coverage", 7)], population="Men age 15-49",
              sex="male", age_group="15-49"),
    # Any, any modern, steril, pill, IUD, inj, impl, condom, EC, SDM, LAM, any trad,
    # other, not using, Total, N
    TableSpec("7.4", "Current use of contraception according to background", 16,
              [Col(0, "contraceptive_prevalence_any", 15),
               Col(1, "contraceptive_prevalence_modern", 15)], sections=_FP, **_F),
    # Unmet (x3), Met (x3), Demand (x3), N, % satisfied, % satisfied modern
    TableSpec("7.12.1", "Need and demand for family planning among currently married", 12,
              [Col(11, "fp_demand_satisfied_modern", 9)],
              population="Currently married women age 15-49", **_F),
    # NN, PNN, 1q0, 4q1, 5q0 (no CI printed in this round)
    TableSpec("8.1", "Early childhood mortality rates", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 5-year period indicated",
              header_end=r"^years preceding the survey\b",
              default_breakdown=("years_preceding_survey", "Years preceding the survey")),
    TableSpec("8.2", "Five-year early childhood mortality rates", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 5-year period preceding the survey"),
    TableSpec("8.3", "Ten-year early childhood mortality rates", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 10-year period preceding the survey",
              paren_flag="based on 250-499 children"),
    # Doctor, nurse/midwife, aux midwife, CHW, TBA, other, no ANC, Total, % skilled, N
    TableSpec("9.1", "Antenatal care", 10, [Col(8, "anc_skilled_provider", 9)],
              population=_W5, **_F),
    # Public, private, home, other, Total, % facility, N births
    TableSpec("9.5", "Place of delivery", 7, [Col(5, "facility_delivery", 6)], population=_B5),
    # Doctor, nurse/midwife, aux midwife, TBA, relative, no one, Total, % skilled, % skin, N
    TableSpec("9.6", "Assistance during delivery", 10,
              [Col(7, "skilled_birth_attendance", 9)], population=_B5),
    # <4h, 4-23h, 1-2d, 3-6d, 7-41d, DK, no PNC, Total, % in 2 days, N women
    TableSpec("9.9", "Timing of first postnatal check for the mother", 10,
              [Col(8, "postnatal_check_mother_2days", 9)], population=_W2, **_F),
    # <1h, 1-3h, 4-23h, 1-2d, 3-6d, DK, no PNC, Total, % in 2 days, N births
    TableSpec("9.11", "Timing of first postnatal check for the newborn", 10,
              [Col(8, "postnatal_check_newborn_2days", 9)],
              population="Most recent live births in the 2 years preceding the survey"),
    # Very small, smaller, average+, DK, Total, % reported, N | % <2.5 kg, N reported
    TableSpec("10.1", "Child", 9, [Col(7, "low_birth_weight", 8)],
              population="Live births in the 5 years preceding the survey with a reported birth weight"),
    # BCG, DPT1-3, Polio0-3, IPV, PCV1-3, Rota1-2, Measles1, YF, all basic, all age-appropriate,
    # none, N (12-23m) | Measles2, all age-appropriate, N (24-35m)
    TableSpec("10.3", "Vaccinations by background characteristics", 23,
              [Col(3, "vaccination_dtp3", 19), Col(14, "vaccination_mcv1", 19),
               Col(16, "fully_vaccinated_basic", 19), Col(17, "fully_vaccinated_national", 19)],
              population="Children age 12-23 months", age_group="12-23 months"),
    # % ARI, N children, % sought, % same/next day, N with ARI
    TableSpec("10.5", "Prevalence and treatment of symptoms of ARI", 5,
              [Col(2, "ari_care_sought", 4)],
              population="Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # ORS, RHF, ORS or RHF, zinc, ORS+zinc, ORS or incr. fluids, ORT, cont. feeding+ORT,
    # antibiotic, antimotility, IV, home remedy, none, N
    TableSpec("10.10", "Oral rehydration therapy, zinc", 14,
              [Col(0, "diarrhoea_ors", 13), Col(3, "diarrhoea_zinc", 13),
               Col(4, "diarrhoea_ors_zinc", 13)],
              population="Children under age 5 with diarrhoea in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # HAZ <-3, <-2, mean, N | WHZ <-3, <-2, >+2, mean, N | WAZ <-3, <-2, >+2, mean, N (14)
    TableSpec("11.1", "Nutritional status of children", 14,
              [Col(1, "stunting", 3), Col(5, "wasting", 8), Col(6, "overweight", 8),
               Col(10, "underweight", 13)],
              population="Children under age 5 (de facto, measured)", age_group="0-59 months"),
    # Not bf, excl., +water, +non-milk, +other milk, +compl., Total, % bf, N youngest, % bottle, N all
    TableSpec("11.3", "Breastfeeding status by age", 11,
              [Col(1, "exclusive_breastfeeding", 8)],
              population="Youngest children under age 2 living with their mother",
              header_end=r"^age in months\b", default_breakdown=("age", "Age in months")),
    # Any, mild, moderate, severe, N
    TableSpec("11.8", "Prevalence of anaemia in children", 5, [Col(0, "anaemia_children", 4)],
              population="Children age 6-59 months tested for anaemia", age_group="6-59 months"),
    TableSpec("11.12", "Prevalence of anaemia in women", 5, [Col(0, "anaemia_women", 4)],
              population="Women age 15-49 tested for anaemia", **_F),
    # Women %, N | Men %, N | Total %, N
    *_hiv("13.3", "HIV prevalence by age", header_end=r"^age\b", ci=True,
          default_breakdown=("age", "Age")),
    *_hiv("13.4", "HIV prevalence by socioeconomic characteristics"),
    # % any net, % ITN, avg nets, avg ITNs, N hh, % 1 net/2 any, ITN, N hh
    TableSpec("18.1", "Household possession of mosquito nets", 8,
              [Col(1, "itn_household_ownership", 4)], population="Households"),
    # % any net, % ITN, N children | in hh with ITN: % ITN, N
    TableSpec("18.7", "Use of mosquito nets by children", 5, [Col(1, "itn_use_children", 2)],
              population="Children under age 5 who stayed in the household the night before the survey",
              age_group="0-59 months"),
]

_CI = re.compile(r"^Confidence interval((?:\s*\(\s*[\d.]+\s*,\s*[\d.]+\s*\))+)\s*$")


def _prep(pages):
    """Line fixes for the men's / HIV totals block (see module docstring)."""
    out = []
    for lines in pages:
        new: list[str] = []
        for s in lines:
            m = _CI.match(s)
            if m and new and new[-1].startswith("Total 15-"):
                pairs = re.findall(r"\(\s*([\d.]+)\s*,\s*([\d.]+)\s*\)", m.group(1))
                head, toks = new[-1].split()[:2], new[-1].split()[2:]
                # CIs belong to the percentage columns (even positions) that hold a number
                slots = [i for i in range(0, len(toks), 2) if toks[i] not in ("na", "*")]
                if len(slots) == len(pairs):
                    for i, (lo, hi) in zip(slots, pairs):
                        toks[i] = f"{toks[i]} [{lo}, {hi}]"
                    new[-1] = " ".join(head + toks)
                    continue
            if re.match(r"^50-59 ", s) and new and new[-1].startswith("Total 15-49"):
                new.append("Age")
            if s == "(past 12 months)" and new:     # heading wrapped over two lines
                new[-1] += " " + s
                continue
            # "<0.1" (HIV) and "nc" (not calculated) are not numbers: treat as suppressed
            new.append(" ".join("*" if t in ("<0.1", "nc") else t for t in s.split()))
        out.append(new)
    return out


def _rec(topic, population, value, breakdown, label, bval, table, col, sex="total",
         age_group="Total", unit="percent", lo=None, hi=None, base=None):
    return {"topic": topic, "population": population, "sex": sex, "age_group": age_group,
            "breakdown": breakdown, "breakdown_label": label, "breakdown_value": bval,
            "geography": "Total country", "value": value, "unit": unit, "ci_low": lo,
            "ci_high": hi, "base_n": base, "flag": "", "table_ref": f"Table {table}",
            "series_code": f"T{table}:{col}"}


def _num(t):
    return float(t.replace(",", ""))


def _anc_visits(pages):
    """Table 9.2: residence columns (Urban, Rural, Total), '4+' row."""
    for lines in pages:
        if lines and re.match(r"^Table 9\.2 Number of antenatal care visits", lines[0]):
            four = next(l.split()[1:] for l in lines if l.startswith("4+ "))
            n = next(l.split()[-3:] for l in lines if l.startswith("Number of women "))
            out = []
            for v, b, lab in zip(four, n, ("Urban", "Rural", "Total")):
                tot = lab == "Total"
                out.append(_rec("anc_4plus_visits", _W5, _num(v),
                                "total" if tot else "residence", "Total" if tot else "Residence",
                                lab, "9.2", "4+", sex="female", age_group="15-49", base=_num(b)))
            return out
    raise ValueError("Table 9.2 not found")


def _mmr(pages):
    rx = re.compile(r"^Maternal mortality ratio \(MMR\)\d?\s+([\d,]+)\s+\(CI:\s*([\d,]+),\s*([\d,]+)\)")
    for lines in pages:
        if lines and lines[0].startswith("Table 14.4 Maternal mortality ratio"):
            for s in lines:
                if m := rx.match(s):
                    v, lo, hi = (_num(x) for x in m.groups())
                    return [_rec("maternal_mortality_ratio",
                                 "Live births in the 7 years preceding the survey", v, "total",
                                 "Total", "Total", "14.4", "MMR", unit="per_100000_live_births",
                                 lo=lo, hi=hi)]
    raise ValueError("Table 14.4 MMR not found")


def _fix(recs):
    out = []
    for r in recs:
        v = r["breakdown_value"]
        m = re.fullmatch(r"Total (15-\d\d)", v)
        if m:
            r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total",
                     age_group=m.group(1))
        if r["age_group"] in ("15-59", "50-59"):
            r["population"] = r["population"].replace("15-49", "15-59")
        # 13.3 carries the HIV totals (with CI) and the age rows; drop 13.4's copies
        if r["table_ref"] == "Table 13.4" and r["breakdown"] in ("total", "age"):
            continue
        # Table 11.3: the 0-5 months row is the national EBF figure
        if r["topic"] == "exclusive_breastfeeding" and v == "0-5":
            r.update(population="Youngest children age 0-5 months living with their mother",
                     breakdown="total", breakdown_label="Total", breakdown_value="Total",
                     age_group="0-5 months")
        out.append(r)
    return out


def parse(local_path: str):
    pages = _prep(read_pdf_lines(local_path))
    recs = []
    for spec in SPECS:
        recs.extend(parse_table(pages, spec, HEADINGS, WRAPPED))
    recs = _fix(recs) + _anc_visits(pages) + _mmr(pages)
    for r in recs:
        if r["breakdown"] != "region":
            r["geography"] = "Total country"
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"sierra_leone_dhs_2019": parse}
SOURCE_FILE = ("Sierra_Leone", "sierra_leone_dhs_2019_final_report.pdf")
CHECKS = {
    ("stunting", "Children under age 5 (de facto, measured)"): 29.5,
    ("wasting", "Children under age 5 (de facto, measured)"): 5.4,
    ("underweight", "Children under age 5 (de facto, measured)"): 13.6,
    ("contraceptive_prevalence_modern", "Currently married women age 15-49"): 20.9,
    ("fp_demand_satisfied_modern", "Currently married women age 15-49"): 45.4,
    ("skilled_birth_attendance", "Live births in the 5 years preceding the survey"): 86.9,
    ("facility_delivery", "Live births in the 5 years preceding the survey"): 83.4,
    ("anaemia_women", "Women age 15-49 tested for anaemia"): 46.5,
    ("anaemia_children", "Children age 6-59 months tested for anaemia"): 67.8,
    ("hiv_prevalence", "Women and men age 15-49 tested for HIV"): 1.7,
    ("itn_household_ownership", "Households"): 67.9,
    ("maternal_mortality_ratio", "Live births in the 7 years preceding the survey"): 717.0,
    ("exclusive_breastfeeding", "Youngest children age 0-5 months living with their mother"): 54.1,
}
