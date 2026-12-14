"""Namibia 2023 Population and Housing Census -- Main Report Excel tables
(Namibia Statistics Agency, 30 October 2024) -> education rows.
Census 2023 -> period 2023, survey_type census, NSO's own file.

Worksheets read (area rows: Namibia = national, Urban / Rural = residence cut,
the 14 regions = region cut; Total / Male / Female columns):
  Table5.4                 children 0-5: count, number attending ECD, percent
                           attending -> early_learning_participation;
  Fig 5.3 Literacy rate    population 15+: total, literate, illiterate,
                           literacy rate -> literacy_status (literate /
                           illiterate counts; the population total is NOT
                           emitted -- literate + illiterate falls short of it
                           by an unprinted not-stated group) and literacy_rate;
  Fig 5.4 Youth Literacy   population 15-34: total, literate, rate;
  Table 5.7                population 6+ by school attendance status (percent
                           block and count block; national, urban/rural,
                           regions; both sexes) -> school_attendance;
  Table 5.8                population 6-13 and number enrolled in primary
                           school, primary enrolment rate (sex x area)
                           -> net_enrolment_ratio (level primary) + the
                           enrolled count (the 6-13 denominator is not read);
  Table 5.9                population 15+ who left school by highest level
                           completed (count + percent, by sex) -> attainment.
Values are taken as DISPLAYED (each cell rounded to its number format's
decimals; "General" cells as stored, float noise removed). Text cells with
thin-space digit groups ("493 103") are read as integers. Percent / rate rows
carry their own population label so they never collide with the counts.
Checks: Male + Female = Total for counts; areas: regions sum to Namibia, urban
+ rural = Namibia; Table 5.7 categories sum to the count total.
The side tables to the right of Table 5.7 (population 15+, a different cut)
are not read.
"""
from __future__ import annotations

import re

import openpyxl
import pandas as pd

SURVEY, PERIOD = "Namibia PHC 2023", "2023"
_REGIONS = ("//Kharas", "Erongo", "Hardap", "Kavango East", "Kavango West", "Khomas", "Kunene",
            "Ohangwena", "Omaheke", "Omusati", "Oshana", "Oshikoto", "Otjozondjupa", "Zambezi")


def _dec(fmt):
    first = (fmt or "General").split(";")[0]
    if first.strip().lower() in ("general", "@", ""):
        return None
    m = re.search(r"\.(0+)", first)
    return len(m.group(1)) if m else 0


def _v(cell):
    v = cell.value
    if v is None:
        return None
    if isinstance(v, str):
        s = v.replace(" ", " ").strip()
        if re.fullmatch(r"\d{1,3}(?: \d{3})+|\d+", s):
            return int(s.replace(" ", ""))
        if re.fullmatch(r"\d+\.\d+", s):
            return float(s)
        return None
    d = _dec(cell.number_format)
    v = round(float(v), 6 if d is None else d)
    if d == 0 or (d is None and v == int(v)):
        return int(v)
    return v


def _area(label):
    lab = str(label).strip()
    if lab == "Namibia":
        return "total", "Total", "Total country", "all"
    if lab in ("Urban", "Rural"):
        return "residence", lab, "Total country", lab.lower()
    if lab in _REGIONS or lab == "!Karas":
        geo = "//Kharas" if lab == "!Karas" else lab
        return "region", geo, geo, "all"
    return None


def _rec(topic, level, cat, pop, sex, age, area, measure, value, unit, table):
    br, ch, geo, loc = area
    return {
        "survey": SURVEY, "survey_type": "census", "data_owner": "nso",
        "topic": topic, "level": level, "category": cat, "population": pop, "sex": sex,
        "age_group": age, "breakdown": br,
        "breakdown_label": {"total": "Total", "residence": "Area", "region": "Region"}[br],
        "characteristic": ch, "geography": geo, "locality": loc, "period": PERIOD,
        "reference_period": PERIOD, "frequency": "ad_hoc", "measure": measure, "value": value,
        "unit": unit, "base_n": "", "flag": "", "table_ref": table, "series_code": "",
    }


def _area_rows(ws, label_col):
    for r in range(1, ws.max_row + 1):
        a = _area(ws.cell(r, label_col).value) if ws.cell(r, label_col).value is not None else None
        if a:
            yield r, a


def _check_areas(got, what):
    """got: {(area_char): value} for one measure -> regions sum / urban+rural = national."""
    nat = got.get("Total")
    regs = [got[r] for r in _REGIONS if r in got]
    if nat is None or len(regs) != 14:
        raise ValueError(f"{what}: areas incomplete")
    if sum(regs) != nat or got["Urban"] + got["Rural"] != nat:
        raise ValueError(f"{what}: regions {sum(regs)} / urban+rural {got['Urban'] + got['Rural']} != {nat}")


def _sex_table(ws, label_col, blocks, table, out):
    """blocks: [(first_col, topic, level, cat, pop, age, measure, unit)] each spanning T/M/F."""
    for c0, topic, level, cat, pop, age, measure, unit in blocks:
        tots = {}
        for r, area in _area_rows(ws, label_col):
            t, m, f = (_v(ws.cell(r, c0 + k)) for k in range(3))
            if measure == "count":
                if t is None or m + f != t:
                    raise ValueError(f"{table} {area[1]} {cat}: {m}+{f} != {t}")
                tots[area[1]] = t
            for sex, v in (("total", t), ("male", m), ("female", f)):
                if v is not None:
                    out.append(_rec(topic, level, cat, pop, sex, age, area, measure, v, unit, table))
        if measure == "count":
            _check_areas(tots, f"{table} {cat}")


def parse(local_path: str) -> pd.DataFrame:
    wb = openpyxl.load_workbook(local_path, data_only=True)   # cached formula values
    out = []
    # Table 5.4 ECD (label col A=1; T/M/F at B, F, I)
    p04, p04r = "Children aged 0-5 years", "Children aged 0-5 years, percent attending ECD"
    _sex_table(wb["Table5.4"], 1, [
        (2, "early_learning_participation", "pre_primary", "Total", p04, "0-5", "count", "persons"),
        (6, "early_learning_participation", "pre_primary", "Attending ECD", p04, "0-5", "count", "persons"),
        (9, "early_learning_participation", "pre_primary", "Total", p04r, "0-5", "rate", "percent"),
    ], "Table 5.4", out)
    # Literacy 15+ (label col B=2; pop C, literate G, illiterate K, rate O)
    p15 = "Population aged 15 years and above"
    _sex_table(wb["Fig 5.3 Literacy rate"], 2, [
        (7, "literacy_status", "all", "Literate", p15, "15+", "count", "persons"),
        (11, "literacy_status", "all", "Illiterate", p15, "15+", "count", "persons"),
        (15, "literacy_rate", "all", "Total", p15, "15+", "rate", "percent"),
    ], "Figure 5.3 table", out)
    # Youth literacy 15-34 (label col A; pop B, literate F, rate J)
    p1534 = "Population aged 15-34 years"
    _sex_table(wb["Fig 5.4 Youth Literacy rate"], 1, [
        (2, "literacy_status", "all", "Total", p1534, "15-34", "count", "persons"),
        (6, "literacy_status", "all", "Literate", p1534, "15-34", "count", "persons"),
        (10, "literacy_rate", "all", "Total", p1534, "15-34", "rate", "percent"),
    ], "Figure 5.4 table", out)
    # Table 5.8 primary enrolment 6-13 (label col A; pop B, enrolled F, rate J)
    p613 = "Population aged 6-13 years"
    _sex_table(wb["Table 5.8"], 1, [
        (6, "enrolment", "primary", "Total", p613 + ", enrolled in primary school", "6-13", "count", "persons"),
        (10, "net_enrolment_ratio", "primary", "Total", p613 + " (primary school enrolment rate)", "6-13",
         "rate", "percent"),
    ], "Table 5.8", out)
    # Table 5.7 attendance 6+: percent block cols A..I (label A), counts block L..T (label L)
    ws = wb["Table 5.7"]
    cats = ["Never attended", "Attending pre-primary", "Attending primary or secondary",
            "Attending tertiary", "Attending adult education programme", "Left school", "Don't know"]
    head = [str(ws.cell(3, c).value or "") for c in range(3, 10)]
    if not head[0].startswith("Never") or not head[6].startswith("Don"):
        raise ValueError(f"Table 5.7 header {head}")
    p6 = "Population aged 6 years and above"
    tot_cnt = {}
    for r, area in _area_rows(ws, 12):
        tot = _v(ws.cell(r, 13))
        parts = [_v(ws.cell(r, 14 + k)) for k in range(7)]
        if sum(parts) != tot:
            raise ValueError(f"Table 5.7 counts {area[1]}: {sum(parts)} != {tot}")
        tot_cnt[area[1]] = tot
        out.append(_rec("school_attendance", "all", "Total", p6, "total", "6+", area, "count", tot, "persons", "Table 5.7"))
        for cat, v in zip(cats, parts):
            out.append(_rec("school_attendance", "all", cat, p6, "total", "6+", area, "count", v, "persons", "Table 5.7"))
    _check_areas(tot_cnt, "Table 5.7")
    for r, area in _area_rows(ws, 1):
        for k, cat in enumerate(cats):
            v = _v(ws.cell(r, 3 + k))
            out.append(_rec("school_attendance", "all", cat, p6 + ", percent distribution", "total", "6+",
                            area, "share", v, "percent", "Table 5.7"))
    # Table 5.9 attainment 15+ who left school (national, by sex)
    ws = wb["Table 5.9"]
    pl = "Population aged 15 years and above who left school"
    nat = _area("Namibia")
    sums = None
    for r in range(5, ws.max_row + 1):
        lab = ws.cell(r, 1).value
        if lab is None:
            continue
        cat = str(lab).strip().replace("Educatiion", "Education")
        cnt = [_v(ws.cell(r, 2 + k)) for k in range(3)]
        pct = [_v(ws.cell(r, 6 + k)) for k in range(3)]
        if cnt[1] + cnt[2] != cnt[0]:
            raise ValueError(f"Table 5.9 {cat}: M+F != T")
        if cat == "Total":
            total = cnt
        else:
            sums = cnt if sums is None else [a + b for a, b in zip(sums, cnt)]
        for k, sex in enumerate(("total", "male", "female")):
            out.append(_rec("attainment", "all", cat, pl, sex, "15+", nat, "count", cnt[k], "persons", "Table 5.9"))
            out.append(_rec("attainment", "all", cat, pl + ", percent distribution", sex, "15+", nat, "share",
                            pct[k], "percent", "Table 5.9"))
    if sums != total:
        raise ValueError(f"Table 5.9 categories {sums} != Total {total}")
    return pd.DataFrame(out)


PARSERS = {"na_phc2023_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Namibia/namibia_phc_2023_main_report_tables.xlsx"
CHECKS = {
    ("literacy_rate", "all", "Population aged 15 years and above", "total", "Total"): 87.3,
    ("literacy_status", "all", "Population aged 15 years and above", "female", "Illiterate"): 122705,
    ("early_learning_participation", "pre_primary", "Children aged 0-5 years", "total", "Attending ECD"): 105377,
    ("school_attendance", "all", "Population aged 6 years and above", "total", "Left school"): 1249757,
    ("attainment", "all", "Population aged 15 years and above who left school", "male",
     "Complete Primary Education"): 251819,
    ("enrolment", "primary", "Population aged 6-13 years, enrolled in primary school", "total", "Total"): 524002,
}
