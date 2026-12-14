"""Zambia Living Conditions Monitoring Survey Report 2006 & 2010 (Central
Statistical Office) -> education rows for TWO rounds: "Zambia LCMS 2010"
(the "a" tables) and "Zambia LCMS 2006" (the "b" tables), survey_type
household_survey, labels and populations as in zm_lcms2015.

Tables read (chapter 6; each Total / Male / Female):
  6.1a / 6.1b  school attendance rates by age group, rural / urban (+ All
               Zambia) -> current_attendance (age bands 5-6 ... 19-22);
  6.2a / 6.2b  the same by province;
  6.4a / 6.4b  gross attendance rates by grade group, rural / urban;
  6.5a / 6.5b  the same by province (6.5b is titled "rural/urban, stratum"
               in the report but prints the provinces);
  6.7a / 6.7b  net attendance rates by grade group, rural / urban;
  6.8a / 6.8b  the same by province.
PER-TABLE COLUMN MAPS: the age-band columns are printed in different orders
(6.1a ends 7-13 | 14-18 | 19-22, the others 19-22 | 7-13 | 14-18), so each
table's map is read from its own printed header line and must be a
permutation of the expected bands. 2006 values are printed as whole numbers,
2010 values to one decimal.
ROWS: area blocks of three lines (Total, Male, Female) in printed order; the
area labels wrap across lines ("Medium / scale"), so blocks are assigned by
position from the printed area order and the area's name must appear in the
block's text. Stratum blocks (small / medium / large scale, non-agricultural,
low / medium / high cost) are not read, as in zm_lcms2015.
The weighted population estimates are printed in thousands ('000s) and are
not carried as base_n.
Checks: the All-Zambia block printed in a residence table and in the matching
province table must be identical (it is read once); a Total outside the
male-female range (tolerance 0.15 for 2010, 0.6 for the rounded 2006 whole
numbers) withholds that cell's three values.
NOT READ: poverty-status tables 6.3/6.6/6.9 (not a standard cut), 6.10
(type of school), 6.11/6.12 (reasons for not attending / leaving).
"""
from __future__ import annotations

import re

import pdfplumber
import pandas as pd

_AGES = ("5-6", "7-10", "11-13", "14-15", "16-18", "7-13", "14-18", "19-22")
_AGE_NOTE = {"5-6": " (pre-primary age)", "7-13": " (primary school age)",
             "14-18": " (secondary school age)", "19-22": " (higher education age)"}
_GRADES = {"1-4": "primary", "5-7": "primary", "8-9": "lower_secondary", "10-12": "upper_secondary",
           "1-7": "primary", "1-9": "basic", "8-12": "secondary"}
_RES_ORDER = ("Rural", "Urban", "Small scale", "Medium scale", "Large scale", "Non-agricultural",
              "Low cost", "Medium cost", "High cost", "All Zambia")
_PROV_ORDER = ("Central", "Copperbelt", "Eastern", "Luapula", "Lusaka", "Northern", "North-Western",
               "Southern", "Western", "All Zambia")
_KEEP = {"Rural": ("residence", "Rural", "Total country", "rural"),
         "Urban": ("residence", "Urban", "Total country", "urban"),
         "All Zambia": ("total", "Total", "Total country", "all")}
_PROV_NAME = {"North-Western": "North Western"}       # as zm_lcms2015 prints it
_TABLES = (  # (table, kind, layout)
    ("6.1a", "att", "res"), ("6.1b", "att", "res"), ("6.2a", "att", "prov"), ("6.2b", "att", "prov"),
    ("6.4a", "gar", "res"), ("6.4b", "gar", "res"), ("6.5a", "gar", "prov"), ("6.5b", "gar", "prov"),
    ("6.7a", "nar", "res"), ("6.7b", "nar", "res"), ("6.8a", "nar", "prov"), ("6.8b", "nar", "prov"),
)
_ROW = re.compile(r"\b(Total|Male|Female) ((?:\d+(?:\.\d+)? ){7,8})(\d[\d,]*)\s*$")


def _rec(year, topic, level, pop, sex, age, area, value, table):
    br, ch, geo, loc = area
    return {
        "survey": f"Zambia LCMS {year}", "survey_type": "household_survey", "data_owner": "nso",
        "topic": topic, "level": level, "category": "Total", "population": pop, "sex": sex,
        "age_group": age, "breakdown": br,
        "breakdown_label": {"total": "Total", "residence": "Residence", "region": "Province"}[br],
        "characteristic": ch, "geography": geo, "locality": loc, "period": year,
        "reference_period": year, "frequency": "ad_hoc", "measure": "rate", "value": value,
        "unit": "percent", "base_n": "", "flag": "", "table_ref": f"LCMS 2006 & 2010 report, Table {table}",
        "series_code": "",
    }


def _table_text(full, tno):
    m = re.search(rf"^Table {re.escape(tno)}:", full, re.M)
    if not m:
        raise ValueError(f"Zambia LCMS 2006-2010: Table {tno} not found")
    rest = full[m.end():]
    nxt = re.search(r"^(Table 6\.\d+[ab]?:|Table 6\.\d+ shows|Figure 6\.)", rest, re.M)
    return rest[:nxt.start()] if nxt else rest


def _colmap(text, kind):
    if kind == "att":
        m = re.search(r"^5-6 ((?:\d+-\d+ ){6}\d+-\d+)", text, re.M)
        cols = ["5-6"] + (m.group(1).split() if m else [])
        if sorted(cols) != sorted(_AGES):
            raise ValueError(f"age header not found / not a permutation: {cols}")
    else:
        m = re.search(r"^1-4 5-7 8-9 10-12 1-7 1-9 8-12\b", text, re.M)
        if not m:
            raise ValueError("grade header not found")
        cols = ["1-4", "5-7", "8-9", "10-12", "1-7", "1-9", "8-12"]
    return cols


def _blocks(text, ncol, order):
    """[(area name, {sex: [values]})] by printed position, name verified in the block's text."""
    lines = text.splitlines()
    rows = []
    for i, l in enumerate(lines):
        m = _ROW.search(l.strip())
        if m and len(m.group(2).split()) == ncol:
            rows.append((i, m.group(1).lower(), [float(x) for x in m.group(2).split()]))
    if len(rows) != 3 * len(order):
        raise ValueError(f"{len(rows)} value rows for {len(order)} areas")
    out, prev_end = [], 0
    for k, name in enumerate(order):
        trip = rows[3 * k:3 * k + 3]
        if [t[1] for t in trip] != ["total", "male", "female"]:
            raise ValueError(f"block {name}: sex order {[t[1] for t in trip]}")
        span = " ".join(lines[prev_end:trip[2][0] + 2])
        if name.split()[0].split("-")[0] not in span:
            raise ValueError(f"block {name}: name not found near its rows")
        prev_end = trip[2][0] + 1
        out.append((name, {t[1]: t[2] for t in trip}))
    return out


def parse(local_path: str) -> pd.DataFrame:
    with pdfplumber.open(local_path) as pdf:
        full = "\n".join(re.sub(r"[ \t]+", " ", pdf.pages[i].extract_text() or "") for i in range(92, 109))
    out, withheld, national = [], [], {}
    for tno, kind, layout in _TABLES:
        year = "2010" if tno.endswith("a") else "2006"
        tol = 0.15 if year == "2010" else 0.6
        text = _table_text(full, tno)
        cols = _colmap(text, kind)
        order = _RES_ORDER if layout == "res" else _PROV_ORDER
        for name, vals in _blocks(text, len(cols), order):
            if name == "All Zambia":
                key = (year, kind)
                mapped = {sex: dict(zip(cols, v)) for sex, v in vals.items()}
                if key in national:
                    if national[key] != mapped:
                        raise ValueError(f"Table {tno}: All Zambia differs from the residence table")
                    continue
                national[key] = mapped
                area = _KEEP[name]
            elif layout == "res":
                if name not in _KEEP:
                    continue
                area = _KEEP[name]
            else:
                p = _PROV_NAME.get(name, name)
                area = ("region", p, p, "all")
            for c, band in enumerate(cols):
                t, m, f = vals["total"][c], vals["male"][c], vals["female"][c]
                if not (min(m, f) - tol <= t <= max(m, f) + tol):
                    withheld.append((tno, name, band))
                    continue
                for sex, v in (("total", t), ("male", m), ("female", f)):
                    v = int(v) if year == "2006" else v
                    if kind == "att":
                        out.append(_rec(year, "current_attendance", "all",
                                        f"Persons aged {band} years{_AGE_NOTE.get(band, '')}, attending school",
                                        sex, band, area, v, tno))
                    else:
                        topic = "gross_attendance_ratio" if kind == "gar" else "net_attendance_ratio"
                        out.append(_rec(year, topic, _GRADES[band], f"Official school-age population for grades {band}",
                                        sex, "Total", area, v, tno))
    df = pd.DataFrame(out)
    df.attrs["withheld"] = withheld
    return df


PARSERS = {"zm_lcms2006_2010_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Zambia/zambia_lcms_2006_2010_report.pdf"
CHECKS = {
    ("current_attendance", "all", "Persons aged 7-13 years (primary school age), attending school", "total", "Total", "2010"): 82.8,
    ("current_attendance", "all", "Persons aged 19-22 years (higher education age), attending school", "male", "Total", "2006"): 36,
    ("gross_attendance_ratio", "primary", "Official school-age population for grades 1-7", "total", "Total", "2010"): 107.9,
    ("gross_attendance_ratio", "secondary", "Official school-age population for grades 8-12", "female", "Total", "2006"): 50,
    ("net_attendance_ratio", "primary", "Official school-age population for grades 1-7", "total", "Total", "2010"): 79.9,
    ("net_attendance_ratio", "upper_secondary", "Official school-age population for grades 10-12", "male", "Total", "2006"): 19,
}
