"""Zimbabwe 2022 Population and Housing Census -- Gender Thematic Report
(ZIMSTAT, December 2024), chapter 4 Education -> education rows.
Census 2022 -> survey "Zimbabwe PHC 2022", period 2022. Table 4.8 also prints
the 2012 census figures, which go to their own round "Zimbabwe PHC 2012"
(period 2012; ZIMSTAT's own figures, republished here -- table_ref says so).

Read:
  Table 4.8   gross and net attendance rates, primary and lower secondary,
              female / male, 2012 and 2022 -> gross_ / net_attendance_ratio;
  Table 4.9   literacy rate (completed at least grade 3) of the population
              15+ by five-year age group, rural / urban x female / male
              ("Overall" = all ages 15+ of that residence) -> literacy_rate;
  Tables 4.10 / 4.11  highest education level completed, women / men 20+,
              percent distribution by age group and by urban / rural / total
              -> attainment (share);
  Table 4.13  percent of women / men 20+ who completed lower secondary or a
              higher level, by age group and urban / rural / total ->
              attainment, category "Completed lower secondary or higher".
No both-sexes figure is printed in these tables and none is derived. The
"NS" (age not stated) rows are not read. Check: each attainment row sums to
100 (to rounding).
NOT READ: Table 4.3 (attendance 4-24 by land use; counts split across lines),
4.4/4.5 (GPI tables printed rotated), 4.7 (counts split across lines).
"""
from __future__ import annotations

import re

import pdfplumber
import pandas as pd

_ATT_CATS = ("No education", "Some primary", "Primary", "Some secondary", "Lower secondary",
             "Upper secondary", "Tertiary", "Don't know", "Total")


def _rec(year, topic, level, cat, pop, sex, age, area, measure, value, table):
    br, ch, loc = area
    if br == "age":
        bl = "Age group"
    else:
        bl = {"total": "Total", "residence": "Residence"}[br]
    return {
        "survey": f"Zimbabwe PHC {year}", "survey_type": "census", "data_owner": "nso",
        "topic": topic, "level": level, "category": cat, "population": pop, "sex": sex,
        "age_group": age, "breakdown": br, "breakdown_label": bl, "characteristic": ch,
        "geography": "Total country", "locality": loc, "period": str(year),
        "reference_period": str(year), "frequency": "ad_hoc", "measure": measure, "value": value,
        "unit": "percent", "base_n": "", "flag": "",
        "table_ref": f"{table} (2022 PHC Gender Thematic Report)", "series_code": "",
    }


def _text(pdf, first, title, stop):
    buf = []
    on = False
    for pg in pdf.pages[first:first + 8]:
        for l in re.sub(r"[ \t]+", " ", pg.extract_text() or "").splitlines():
            if l.startswith(title):
                on = True
                continue
            if on and stop and l.startswith(stop):
                return buf
            if on:
                buf.append(l.strip())
    if not on:
        raise ValueError(f"Zimbabwe gender report: {title!r} not found")
    return buf


def _age(lab):
    lab = lab.replace(" ", "")
    return lab


def parse(local_path: str) -> pd.DataFrame:
    out = []
    with pdfplumber.open(local_path) as pdf:
        t48 = _text(pdf, 44, "Table 4.8:", "4.2.3")
        t49 = _text(pdf, 46, "Table 4.9:", "The literacy rates")
        t410 = _text(pdf, 48, "Table 4.10:", "Table 4.11")
        t411 = _text(pdf, 50, "Table 4.11:", "Table 4.12")
        t413 = _text(pdf, 51, "Table 4.13:", "7 Question")
    # Table 4.8: "Primary 103 98.4 106 99.0" under GAR / NAR headings (F2012 F2022 M2012 M2022)
    kind = None
    n48 = 0
    for l in t48:
        if l.startswith("Gross Attendance Rate"):
            kind = "gross_attendance_ratio"
        elif l.startswith("Net Attendance Rate"):
            kind = "net_attendance_ratio"
        m = re.match(r"^(Primary|Lower secondary) ([\d.]+) ([\d.]+) ([\d.]+) ([\d.]+)$", l)
        if m and kind:
            level = "primary" if m.group(1) == "Primary" else "lower_secondary"
            for k, (sex, year) in enumerate((("female", 2012), ("female", 2022), ("male", 2012), ("male", 2022))):
                out.append(_rec(year, kind, level, "Total", f"Official {m.group(1).lower()} school-age population",
                                sex, "Total", ("total", "Total", "all"), "rate", float(m.group(k + 2)), "Table 4.8"))
            n48 += 1
    if n48 != 4:
        raise ValueError(f"Table 4.8: {n48} rows")
    # Table 4.9: age rows "15-19 95.8 94.6 97.8 97.7" = rural F, rural M, urban F, urban M
    n49 = 0
    for l in t49:
        m = re.match(r"^(\d{2}-\d{2}|\d{2}\+|Overall) ([\d.]+) ([\d.]+) ([\d.]+) ([\d.]+)$", l)
        if not m:
            continue
        lab = m.group(1)
        for k, (res, sex) in enumerate((("Rural", "female"), ("Rural", "male"), ("Urban", "female"), ("Urban", "male"))):
            loc = res.lower()
            if lab == "Overall":
                area, age = ("residence", res, loc), "15+"
            else:
                area, age = ("age", lab, loc), lab
            pop = f"Population aged 15 years and above, {res.lower()} areas"
            out.append(_rec(2022, "literacy_rate", "all", "Total", pop, sex, age, area, "rate",
                            float(m.group(k + 2)), "Table 4.9"))
        n49 += 1
    if n49 < 15:
        raise ValueError(f"Table 4.9: {n49} rows")
    # Tables 4.10 / 4.11
    for lines, sex, table in ((t410, "female", "Table 4.10"), (t411, "male", "Table 4.11")):
        n = 0
        for l in lines:
            m = re.match(r"^(\d{2} - \d{2}|65 \+|Urban|Rural|Total) ((?:[\d.]+ ){8}[\d.]+)$", l)
            if not m:
                continue
            v = [float(x) for x in m.group(2).split()]
            if abs(sum(v[:8]) - v[8]) > 0.6:
                raise ValueError(f"{table} {m.group(1)}: parts {sum(v[:8])} != {v[8]}")
            lab = m.group(1)
            if lab == "Total":
                area, age = ("total", "Total", "all"), "20+"
            elif lab in ("Urban", "Rural"):
                area, age = ("residence", lab, lab.lower()), "20+"
            else:
                a = _age(lab)
                area, age = ("age", a, "all"), a
            for cat, x in zip(_ATT_CATS, v):
                out.append(_rec(2022, "attainment", "all", cat, "Persons aged 20 years and above", sex, age,
                                area, "share", x, table))
            n += 1
        if n < 13:
            raise ValueError(f"{table}: {n} rows")
    # Table 4.13
    n = 0
    for l in t413:
        m = re.match(r"^(\d{2} - \d{2}|65 \+|Urban 20\+|Rural 20\+|Total 20\+) ([\d.]+) ([\d.]+)$", l)
        if not m:
            continue
        lab = m.group(1).replace(" 20+", "")
        if lab == "Total":
            area, age = ("total", "Total", "all"), "20+"
        elif lab in ("Urban", "Rural"):
            area, age = ("residence", lab, lab.lower()), "20+"
        else:
            a = _age(lab)
            area, age = ("age", a, "all"), a
        for k, sex in enumerate(("female", "male")):
            out.append(_rec(2022, "attainment", "all", "Completed lower secondary or higher",
                            "Persons aged 20 years and above (completion, with or without passes)", sex, age,
                            area, "share", float(m.group(k + 2)), "Table 4.13"))
        n += 1
    if n != 13:
        raise ValueError(f"Table 4.13: {n} rows")
    return pd.DataFrame(out)


PARSERS = {"zw_phc2022_gender_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Zimbabwe/zimbabwe_phc_2022_gender_thematic_report.pdf"
CHECKS = {
    ("gross_attendance_ratio", "primary", "Official primary school-age population", "female", "Total", "2012"): 103.0,
    ("net_attendance_ratio", "lower_secondary", "Official lower secondary school-age population", "male", "Total", "2022"): 61.5,
    ("attainment", "all", "Persons aged 20 years and above", "male", "Lower secondary", "2022"): 42.8,
    ("attainment", "all", "Persons aged 20 years and above", "female", "Tertiary", "2022"): 7.9,
    ("attainment", "all", "Persons aged 20 years and above (completion, with or without passes)", "female",
     "Completed lower secondary or higher", "2022"): 47.8,
}
