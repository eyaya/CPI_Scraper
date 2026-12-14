"""Namibia 2011 Population and Housing Census Main Report (Namibia Statistics
Agency) -> education rows. Census 2011 -> period 2011, survey_type census.

Annexure tables read (areas: Namibia / Total = national, Urban / Rural =
residence cut, the 13 regions of 2011 = region cut):
  Table 5.4         population 5+ by literacy status (illiterate / literate)
                    and literacy rate, by sex and area -> literacy_status +
                    literacy_rate;
  Tables 5.5-5.20   population 15+ by five-year age group: total, literate,
                    literacy rate, by sex, one table per area -> literacy_status
                    (Total / Literate counts) + literacy_rate;
  Tables 5.21-5.36  population 5-24 by single year of age: total, at school,
                    enrolment rate, by sex, one table per area ->
                    school_attendance (Total / At school counts) +
                    age_specific_enrolment_rate.
LAYOUT: digits are grouped with spaces exactly like the column separators
("1 808 390 941 376"), so rows are rebuilt from word positions: a 3-digit
word starting < 4 pt after the previous number joins it; the label is the
leading words up to the first gap of 12 pt or more.
Checks: Female + Male = Total on every count; Table 5.4 illiterate +
literate = population and the 13 regions sum to Namibia.
NOT READ: ECD tables 5.2/5.3 (a 0-4 base with a type breakdown), the
two-column attendance annex 5.37-5.52.
"""
from __future__ import annotations

import re

import pdfplumber
import pandas as pd

SURVEY, PERIOD = "Namibia PHC 2011", "2011"
_REGIONS = ("Caprivi", "Erongo", "Hardap", "Karas", "Kavango", "Khomas", "Kunene", "Ohangwena",
            "Omaheke", "Omusati", "Oshana", "Oshikoto", "Otjozondjupa")
_NUM = re.compile(r"^\d+(?:\.\d+)?$")


def _lines(page):
    words = page.extract_words(keep_blank_chars=False, use_text_flow=False)
    rows = {}
    for w in words:
        key = round(w["top"] / 2.5)
        rows.setdefault(key, []).append(w)
    out = []
    for key in sorted(rows):
        ws = sorted(rows[key], key=lambda w: w["x0"])
        cut = len(ws)
        for i in range(1, len(ws)):
            if ws[i]["x0"] - ws[i - 1]["x1"] >= 12:
                cut = i
                break
        label = " ".join(w["text"] for w in ws[:cut])
        nums, prev = [], None
        for w in ws[cut:]:
            t = w["text"]
            if not _NUM.match(t):
                nums.append(None)
                prev = None
                continue
            if prev is not None and re.fullmatch(r"\d{3}", t) and w["x0"] - prev["x1"] < 4 \
                    and "." not in nums[-1]:
                nums[-1] += t
            else:
                nums.append(t)
            prev = w
        text = " ".join(w["text"] for w in ws)
        out.append((label, nums, text))
    return out


def _area(name):
    n = name.strip()
    if n in ("Namibia", "Total"):
        return "total", "Total", "Total country", "all"
    if n in ("Urban", "Rural"):
        return "residence", n, "Total country", n.lower()
    if n in _REGIONS:
        return "region", n, n, "all"
    return None


def _rec(topic, cat, pop, sex, age, area, measure, value, table, age_row=None):
    br, ch, geo, loc = area
    if age_row:
        br, ch = "age", age_row
    return {
        "survey": SURVEY, "survey_type": "census", "data_owner": "nso",
        "topic": topic, "level": "all", "category": cat, "population": pop, "sex": sex,
        "age_group": age_row or age, "breakdown": br,
        "breakdown_label": {"total": "Total", "residence": "Area", "region": "Region", "age": "Age"}[br],
        "characteristic": ch, "geography": geo, "locality": loc, "period": PERIOD,
        "reference_period": PERIOD, "frequency": "ad_hoc", "measure": measure, "value": value,
        "unit": "persons" if measure == "count" else "percent", "base_n": "", "flag": "",
        "table_ref": table, "series_code": "",
    }


def _num(s):
    return float(s) if "." in s else int(s)


def parse(local_path: str) -> pd.DataFrame:
    out = []
    with pdfplumber.open(local_path) as pdf:
        pages = [pdf.pages[i] for i in range(105, 135)]
        all_lines = [l for p in pages for l in _lines(p)]
    table = area = None
    t54 = {}
    for label, nums, text in all_lines:
        m = re.match(r"^Table (5\.(\d+))\b", text)
        if m:
            table, no = m.group(1), int(m.group(2))
            area = None
            if 5 <= no <= 36:
                area = _area(text.rsplit(",", 1)[-1].replace("cont’", "").strip()) if "," in text else None
            continue
        if table is None or any(n is None for n in nums):
            continue
        no = int(table.split(".")[1])
        sex_order = ("total", "female", "male")      # printed Total | Female | Male
        if no == 4 and len(nums) == 12 and _area(label):
            a = _area(label)
            v = [_num(x) for x in nums]
            pop, ill, lit, rate = v[0:3], v[3:6], v[6:9], v[9:12]
            for grp in (pop, ill, lit):
                if grp[1] + grp[2] != grp[0]:
                    raise ValueError(f"Table 5.4 {label}: F+M != T")
            if ill[0] + lit[0] != pop[0]:
                raise ValueError(f"Table 5.4 {label}: illiterate + literate != population")
            t54[a[1]] = pop[0]
            p = "Population aged 5 years and above"
            for k, sex in enumerate(sex_order):
                out.append(_rec("literacy_status", "Total", p, sex, "5+", a, "count", pop[k], "Table 5.4"))
                out.append(_rec("literacy_status", "Illiterate", p, sex, "5+", a, "count", ill[k], "Table 5.4"))
                out.append(_rec("literacy_status", "Literate", p, sex, "5+", a, "count", lit[k], "Table 5.4"))
                out.append(_rec("literacy_rate", "Total", p, sex, "5+", a, "rate", rate[k], "Table 5.4"))
        elif 5 <= no <= 36 and area and len(nums) == 9:
            lab = re.sub(r"\s*-\S*\s*", "-", label.replace("\xad", "")).replace(" +", "+").strip()
            if not (lab == "Total" or re.fullmatch(r"\d{1,2}(-\d{1,2}|\+)?", lab)):
                continue
            v = [_num(x) for x in nums]
            tots, cnts, rates = v[0::3], v[1::3], v[2::3]
            if tots[1] + tots[2] != tots[0] or cnts[1] + cnts[2] != cnts[0]:
                raise ValueError(f"Table {table} {area[1]} {lab}: F+M != T")
            age_row = None if lab == "Total" else lab
            if no <= 20:
                p, age, tc, rt, cat = "Population aged 15 years and above", "15+", "literacy_status", "literacy_rate", "Literate"
            else:
                p, age, tc, rt, cat = "Population aged 5-24 years", "5-24", "school_attendance", "age_specific_enrolment_rate", "At school"
            for k, sex in enumerate(sex_order):
                out.append(_rec(tc, "Total", p, sex, age, area, "count", tots[k], f"Table {table}", age_row))
                out.append(_rec(tc, cat, p, sex, age, area, "count", cnts[k], f"Table {table}", age_row))
                out.append(_rec(rt, "Total", p, sex, age, area, "rate", rates[k], f"Table {table}", age_row))
    if len(t54) != 16 or sum(t54[r] for r in _REGIONS) != t54["Total"]:
        raise ValueError(f"Table 5.4: {len(t54)} areas / regions do not sum")
    df = pd.DataFrame(out)
    tabs = set(df["table_ref"])
    if len(tabs) != 33:
        raise ValueError(f"expected 33 tables (5.4, 5.5-5.36), read {len(tabs)}: {sorted(tabs)}")
    return df


PARSERS = {"na_phc2011_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Namibia/namibia_phc_2011_main_report.pdf"
CHECKS = {
    ("literacy_rate", "all", "Population aged 5 years and above", "total", "Total"): 85.3,
    ("literacy_status", "all", "Population aged 5 years and above", "female", "Literate"): 801372,
    ("literacy_rate", "all", "Population aged 15 years and above", "total", "Total"): 88.7,
    ("literacy_status", "all", "Population aged 15 years and above", "male", "Literate"): 561002,
    ("age_specific_enrolment_rate", "all", "Population aged 5-24 years", "total", "Total"): 63.2,
    ("school_attendance", "all", "Population aged 5-24 years", "female", "At school"): 302596,
}
