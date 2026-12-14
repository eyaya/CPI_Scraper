"""Zambia 2015 Living Conditions Monitoring Survey (LCMS) Report (Central
Statistical Office / Zambia Statistics Agency) -> education rows. NSO's own
household survey: survey "Zambia LCMS 2015", survey_type household_survey,
period 2015.

Chapter 6 tables read (rows: All Zambia, Rural / Urban, the ten provinces;
each Total / Male / Female; the stratum rows -- small / medium / large scale,
non-agriculture, low / medium / high cost -- are not a standard cut and are
not read):
  Table 6.1 / 6.2  school attendance rates by age group (5-6, 7-10, 11-13,
                   14-15, 16-18, 7-13, 14-18, 19-22) -> current_attendance
                   (measure rate, age_group = the band);
  Table 6.4 / 6.5  gross attendance rates by grade group (1-4, 5-7, 8-9,
                   10-12, 1-7, 1-9, 8-12) -> gross_attendance_ratio;
  Table 6.7 / 6.8  net attendance rates, same grade groups ->
                   net_attendance_ratio.
The last column (weighted population estimate of persons attending) is kept
as base_n. Rows are "<area> Total|Male|Female <values>"; the Male / Female
lines inherit the area of the Total line above them; hyphenated side labels
("Resi- / dence") are ignored.
"""
from __future__ import annotations

import re

import pdfplumber
import pandas as pd

SURVEY, PERIOD = "Zambia LCMS 2015", "2015"
_PROV = ("Central", "Copperbelt", "Eastern", "Luapula", "Lusaka", "Muchinga", "Northern",
         "North Western", "Southern", "Western")
_AGES = ("5-6", "7-10", "11-13", "14-15", "16-18", "7-13", "14-18", "19-22")
_AGE_NOTE = {"5-6": " (pre-primary age)", "7-13": " (primary school age)",
             "14-18": " (secondary school age)", "19-22": " (higher education age)"}
_GRADES = (("1-4", "primary"), ("5-7", "primary"), ("8-9", "lower_secondary"),
           ("10-12", "upper_secondary"), ("1-7", "primary"), ("1-9", "basic"), ("8-12", "secondary"))
_TABLES = {
    "6.1": ("Table 6.1: School Attendance Rates by Age-Group, Residence", "att"),
    "6.2": ("Table 6.2: School Attendance Rates by Age Group, Province", "att"),
    "6.4": ("Table 6.4: Gross Attendance Rates by Grade, Residence", "gar"),
    "6.5": ("Table 6.5: Gross Attendance Rates by Grade, Province", "gar"),
    "6.7": ("Table 6.7: Net Attendance Rates by Grade, Residence", "nar"),
    "6.8": ("Table 6.8: Net Attendance Rate by Grades, Province", "nar"),
}
_ROW = re.compile(r"^(.*?)\b(Total|Male|Female) ((?:[\d.]+ )+)([\d,]+)\s*$")


def _area(prefix):
    p = prefix.replace("North-Western", "North Western")
    p = re.sub(r"\b\w+-(\s+|$)", "", p).strip()            # drop "Resi-" side labels
    p = re.sub(r"^(Residence|Province|Sex|dence)\s*", "", p).strip()
    if p in ("All Zambia", "Total Zambia", "Sex", ""):
        return ("total", "Total", "Total country", "all") if p != "" else None
    if p in ("Rural", "Urban"):
        return ("residence", p, "Total country", p.lower())
    if p in _PROV:
        return ("region", p, p, "all")
    return "skip"


def _rec(topic, level, pop, sex, age, area, value, base, table):
    br, ch, geo, loc = area
    return {
        "survey": SURVEY, "survey_type": "household_survey", "data_owner": "nso",
        "topic": topic, "level": level, "category": "Total", "population": pop, "sex": sex,
        "age_group": age, "breakdown": br,
        "breakdown_label": {"total": "Total", "residence": "Residence", "region": "Province"}[br],
        "characteristic": ch, "geography": geo, "locality": loc, "period": PERIOD,
        "reference_period": PERIOD, "frequency": "ad_hoc", "measure": "rate", "value": value,
        "unit": "percent", "base_n": base, "flag": "", "table_ref": f"Table {table}", "series_code": "",
    }


def parse(local_path: str) -> pd.DataFrame:
    with pdfplumber.open(local_path) as pdf:
        texts = [re.sub(r"[ 	]+", " ", pdf.pages[i].extract_text() or "") for i in range(40, 56)]
    out, seen = [], {}
    for tno, (title, kind) in _TABLES.items():
        text = next((t for t in texts if title in t), None)
        if text is None:
            raise ValueError(f"Zambia LCMS 2015: {title!r} not found")
        body = text[text.index(title):].splitlines()
        area, n = None, 0
        ncol = 8 if kind == "att" else 7
        for l in body[1:]:
            m = _ROW.match(l.strip())
            if not m:
                continue
            prefix, sex, vals, base = m.group(1), m.group(2).lower(), m.group(3).split(), m.group(4)
            if len(vals) != ncol:
                continue
            if sex == "total":
                area = _area(prefix)
            if area in (None, "skip"):
                continue
            v = [float(x) for x in vals]
            b = int(base.replace(",", ""))
            key = (tno[:1], kind, area[1], sex)
            for k, x in enumerate(v):
                if kind == "att":
                    age = _AGES[k]
                    out.append(_rec("current_attendance", "all",
                                    f"Persons aged {age} years{_AGE_NOTE.get(age, '')}, attending school",
                                    sex, age, area, x, b, tno))
                else:
                    g, level = _GRADES[k]
                    topic = "gross_attendance_ratio" if kind == "gar" else "net_attendance_ratio"
                    out.append(_rec(topic, level, f"Official school-age population for grades {g}",
                                    sex, "Total", area, x, b, tno))
            seen[(kind, area[1], sex)] = v
            n += 1
        if n < 9:
            raise ValueError(f"Table {tno}: {n} rows read")
    df = pd.DataFrame(out)
    # national rows are printed in both the residence and the province table: keep one
    df = df.drop_duplicates(["topic", "level", "population", "sex", "age_group", "breakdown",
                             "characteristic", "geography", "locality", "value"])
    return df


PARSERS = {"zm_lcms2015_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Zambia/zambia_lcms_2015_report.pdf"
CHECKS = {
    ("current_attendance", "all", "Persons aged 7-13 years (primary school age), attending school", "total", "Total"): 83.1,
    ("gross_attendance_ratio", "primary", "Official school-age population for grades 1-7", "total", "Total"): 104.1,
    ("gross_attendance_ratio", "upper_secondary", "Official school-age population for grades 10-12", "female", "Total"): 47.1,
    ("net_attendance_ratio", "primary", "Official school-age population for grades 1-7", "male", "Total"): 77.1,
    ("net_attendance_ratio", "secondary", "Official school-age population for grades 8-12", "total", "Total"): 43.7,
}
