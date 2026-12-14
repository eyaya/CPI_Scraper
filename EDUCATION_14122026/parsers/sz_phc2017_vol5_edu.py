"""Eswatini 2017 Population and Housing Census, Volume 5 "Literacy and
Education, Economic Activity and Youth" (Central Statistical Office, December
2019) -> education rows. Census 2017 -> survey "Eswatini PHC 2017"; the 2007
census figures the volume reprints go to "Eswatini PHC 2007" (1997 is before
the collection's 2000 floor and is not read).

Read:
  Table 1.2.1  literacy rate, population 10+, total / male / female, 2007 and
               2017 -> literacy_rate;
  Table 1.2.2  literacy rate by region (4) and total, 2007 and 2017; urban /
               rural for 2017 only;
  Table 1.2.3  literacy rate by five-year age group x region, 2017 (the
               "Total population" count column is the base, kept as base_n);
  Table 1.3.1  school attendance status (never / ever / currently attending),
               persons 5+, by region and total x sex -> school_attendance
               (share);
  Table 1.4.1  ECCDE attendance of children 3-6 by sex, residence, region,
               total -> early_learning_participation;
  Table 1.5.1  percent of persons 5+ (who ever attended) completing primary /
               secondary-high / tertiary, by sex, region and age group.
WITHHELD as self-contradictory:
  * Table 1.2.2 urban / rural for 2007 (rural 95.6, urban 87.8, total 89.1 --
    impossible for a mostly rural population);
  * Table 1.3.1 urban / rural rows and Table 1.5.1 urban / rural rows (they
    cannot average to the printed national / regional figures; the two
    columns look swapped -- not corrected here);
  * Table 1.3.2 (age-specific attendance): its header reads Male / Female /
    Total but its TOTAL row (11.5 11.6 11.4) is Table 1.3.1's Total / Male /
    Female, so the column labels cannot be trusted.
"""
from __future__ import annotations

import re

import pdfplumber
import pandas as pd

_REG = ("Hhohho", "Manzini", "Shiselweni", "Lubombo")


def _rec(year, topic, cat, pop, sex, age, area, measure, value, table, base=""):
    br, ch, geo, loc = area
    bl = {"total": "Total", "residence": "Residence", "region": "Region", "age": "Age group"}[br]
    return {
        "survey": f"Eswatini PHC {year}", "survey_type": "census", "data_owner": "nso",
        "topic": topic, "level": "all", "category": cat, "population": pop, "sex": sex,
        "age_group": age, "breakdown": br, "breakdown_label": bl, "characteristic": ch,
        "geography": geo, "locality": loc, "period": str(year), "reference_period": str(year),
        "frequency": "ad_hoc", "measure": measure, "value": value, "unit": "percent",
        "base_n": base, "flag": "", "table_ref": f"Volume 5, {table}", "series_code": "",
    }


def _area(lab):
    if lab == "Total":
        return ("total", "Total", "Total country", "all")
    if lab in ("Urban", "Rural"):
        return ("residence", lab, "Total country", lab.lower())
    if lab in _REG:
        return ("region", lab, lab, "all")
    return None


def _after(text, title):
    i = text.find(title)
    if i < 0:
        raise ValueError(f"Eswatini Vol 5: {title!r} not found")
    return text[i:].splitlines()[1:]


def parse(local_path: str) -> pd.DataFrame:
    with pdfplumber.open(local_path) as pdf:
        text = "\n".join(re.sub(r"[ \t]+", " ", pdf.pages[i].extract_text() or "") for i in range(6, 13))
    out = []
    p10 = "Population aged 10 years and above"
    # 1.2.1
    n = 0
    for l in _after(text, "Table 1.2.1:"):
        m = re.match(r"^(2007|2017) ([\d.]+) ([\d.]+) ([\d.]+)$", l)
        if m:
            for k, sex in enumerate(("total", "male", "female")):
                out.append(_rec(m.group(1), "literacy_rate", "Total", p10, sex, "10+", _area("Total"), "rate",
                                float(m.group(k + 2)), "Table 1.2.1"))
            n += 1
        if l.startswith("1.2.3"):
            break
    if n != 2:
        raise ValueError(f"Table 1.2.1: {n} rows")
    # 1.2.2 (1997 2007 2017); national Total already from 1.2.1 -> regions / residence only
    n = 0
    for l in _after(text, "Table 1.2.2:"):
        m = re.match(r"^(Urban|Rural|Hhohho|Manzini|Shiselweni|Lubombo|Total) ([\d.]+) ([\d.]+) ([\d.]+)$", l)
        if not m:
            if l.startswith("1.2.4"):
                break
            continue
        lab, v07, v17 = m.group(1), float(m.group(3)), float(m.group(4))
        n += 1
        if lab == "Total":
            continue
        for year, v in (("2007", v07), ("2017", v17)):
            if lab in ("Urban", "Rural") and year == "2007":
                continue                                   # withheld, see docstring
            out.append(_rec(year, "literacy_rate", "Total", p10, "total", "10+", _area(lab), "rate", v, "Table 1.2.2"))
    if n != 7:
        raise ValueError(f"Table 1.2.2: {n} rows")
    # 1.2.3 age x region, 2017
    n = 0
    for l in _after(text, "Table 1.2.3"):
        m = re.match(r"^(\d{2})- ?(\d{2}) ([\d,]+) ([\d.]+) ([\d.]+) ([\d.]+) ([\d.]+) ([\d.]+)$", l) or \
            re.match(r"^(65)(\+) ([\d,]+) ([\d.]+) ([\d.]+) ([\d.]+) ([\d.]+) ([\d.]+)$", l)
        if not m:
            if l.startswith("1.2.6"):
                break
            continue
        age = f"{m.group(1)}-{m.group(2)}" if m.group(2) != "+" else "65+"
        base = int(m.group(3).replace(",", ""))
        for k, lab in enumerate(("Total",) + _REG):
            area = ("age", age, "Total country", "all") if lab == "Total" else _area(lab)
            r = _rec("2017", "literacy_rate", "Total", p10, "total", age, area, "rate", float(m.group(k + 4)),
                     "Table 1.2.3", base if lab == "Total" else "")
            if lab != "Total":      # region x age: the age goes in age_group, region is the cut
                r["breakdown"], r["breakdown_label"], r["characteristic"] = "region", "Region", lab
            out.append(r)
        n += 1
    if n != 12:
        raise ValueError(f"Table 1.2.3: {n} age rows")
    # 1.3.1 attendance (regions + total only)
    cats = ("Has never attended", "Has ever attended", "Is currently attending")
    n = 0
    for l in _after(text, "Table 1.3.1:"):
        m = re.match(r"^(Urban|Rural|Hhohho|Manzini|Shiselweni|Lubombo|Total) ((?:[\d.]+ ){8}[\d.]+)$", l)
        if not m:
            if l.startswith("1.3.2"):
                break
            continue
        lab = m.group(1)
        n += 1
        if lab in ("Urban", "Rural"):
            continue                                       # withheld
        v = [float(x) for x in m.group(2).split()]
        if abs(v[0] + v[3] + v[6] - 100) > 0.3:
            raise ValueError(f"Table 1.3.1 {lab}: shares do not sum to 100")
        for c, cat in enumerate(cats):
            for k, sex in enumerate(("total", "male", "female")):
                out.append(_rec("2017", "school_attendance", cat, "Persons aged 5 years and above", sex, "5+",
                                _area(lab), "share", v[3 * c + k], "Table 1.3.1"))
    if n != 7:
        raise ValueError(f"Table 1.3.1: {n} rows")
    # 1.4.1 ECCDE 3-6
    n = 0
    for l in _after(text, "Table 1.4.1:"):
        m = re.match(r"^(Male|Female|Urban|Rural|Hhohho|Manzini|Shiselweni|Lubombo|Total) ([\d.]+)$", l)
        if not m:
            if l.startswith("1.5"):
                break
            continue
        lab, v = m.group(1), float(m.group(2))
        sex = lab.lower() if lab in ("Male", "Female") else "total"
        area = _area("Total") if sex != "total" else _area(lab)
        out.append(_rec("2017", "early_learning_participation", "Total",
                        "Children aged 3-6 years attending a registered ECCDE centre", sex, "3-6", area, "rate", v,
                        "Table 1.4.1"))
        n += 1
    if n != 9:
        raise ValueError(f"Table 1.4.1: {n} rows")
    # 1.5.1 completion of each level (sex, regions, age; residence withheld)
    pop = "Persons aged 5 years and above who ever attended school"
    n = 0
    for l in _after(text, "Table 1.5.1"):
        m = re.match(r"^(Male|Female|Urban|Rural|Hhohho|Manzini|Shiselweni|Lubombo|\d{1,2} ?[–-] ?\d{2}|\d ?[–-] ?\d|80\+|Not stated) "
                     r"([\d.]+) ([\d.]+) ([\d.]+)$", l)
        if not m:
            continue
        lab = m.group(1)
        n += 1
        if lab in ("Urban", "Rural", "Not stated"):
            continue
        if lab in ("Male", "Female"):
            sex, age, area = lab.lower(), "5+", _area("Total")
        elif lab in _REG:
            sex, age, area = "total", "5+", _area(lab)
        else:
            age = re.sub(r"\s*[–-]\s*", "-", lab)
            sex, area = "total", ("age", age, "Total country", "all")
        for k, cat in enumerate(("Completed primary", "Completed secondary/high school", "Completed tertiary")):
            out.append(_rec("2017", "attainment", cat, pop, sex, age, area, "share", float(m.group(k + 2)),
                            "Table 1.5.1"))
    if n != 25:
        raise ValueError(f"Table 1.5.1: {n} rows")
    return pd.DataFrame(out)


PARSERS = {"sz_phc2017_vol5_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Eswatini/eswatini_phc_2017_volume5_education.pdf"
CHECKS = {
    ("literacy_rate", "all", "Population aged 10 years and above", "total", "Total", "2017"): 96.0,
    ("literacy_rate", "all", "Population aged 10 years and above", "female", "Total", "2007"): 88.3,
    ("school_attendance", "all", "Persons aged 5 years and above", "female", "Is currently attending", "2017"): 31.6,
    ("early_learning_participation", "all", "Children aged 3-6 years attending a registered ECCDE centre", "total", "Total", "2017"): 21.8,
    ("attainment", "all", "Persons aged 5 years and above who ever attended school", "male", "Completed tertiary", "2017"): 11.34,
}
