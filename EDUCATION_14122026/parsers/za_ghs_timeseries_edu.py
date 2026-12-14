"""Statistics South Africa, General Household Survey (P0318) -- "GHS 2023 Time
Series of selected variables, 2002-2023" (Excel, revised 12 July 2024) ->
education rows. Each year is its own GHS round ("South Africa GHS <year>",
survey_type household_survey, data_owner nso).

Worksheets read (each prints a COUNT block, then a PERCENT block, for the
national population; categories incl. "DO NOT KNOW"/"DNK" and a Total):
  12  children aged 0-4 by child care arrangement, 2013-2023
      -> topic early_learning_participation (the full arrangement
         distribution; "Grade R, pre-school, nursery school, creche,
         educare centre" is the participation category);
  13  individuals 5+ by attendance at an educational institution, 2002-2023
      -> topic school_attendance;
  14  individuals 7-24 by attendance, 2002-2023 -> school_attendance;
  18  highest level of educational attainment, persons 20+, 2002-2023
      -> attainment (the first category is printed "None");
  19  persons 20+ with Grade 7 and above / Grade 6 and lower (functional
      literacy), 2002-2023 -> literacy_status.
Values are taken as DISPLAYED: each cell is rounded to the decimals of its own
number format (percent cells "0.0" -> 1 decimal; "General" cells -> as stored,
float noise removed). Counts are weighted persons as printed; the percent block carries the
population label suffixed ", percent distribution".
Checks: categories sum to the printed count Total in every year (to rounding of
weighted counts, a few persons).
NOT READ: no-fee schooling, school nutrition, corporal punishment (not
schema topics).
"""
from __future__ import annotations

import re

import openpyxl
import pandas as pd

_SHEETS = {
    "12. Care arrangement": ("early_learning_participation", "Children aged 0-4 years by child care arrangement", "0-4"),
    "13. Education attendance": ("school_attendance", "Individuals aged 5 years and older", "5+"),
    "14. Educ attend 7 - 24": ("school_attendance", "Individuals aged 7-24 years", "7-24"),
    "18. Highest level Educ": ("attainment", "Persons aged 20 years and older", "20+"),
    "19. Functional literacy": ("literacy_status", "Persons aged 20 years and older (functional literacy)", "20+"),
}


def _decimals(fmt: str):
    first = (fmt or "General").split(";")[0]
    if first.strip().lower() in ("general", "@", ""):
        return None
    m = re.search(r"\.(0+)", first)
    return len(m.group(1)) if m else 0


def _val(cell):
    v = cell.value
    if v is None or isinstance(v, str):
        return None
    d = _decimals(cell.number_format)
    v = round(float(v), 6 if d is None else d)
    return int(v) if v == int(v) and d in (0, None) and abs(v) > 200 else v


def _blocks(ws):
    """[(years{col:year}, [(label, {col: cell})...])] for each year-header block."""
    out, r = [], 1
    while r <= ws.max_row:
        years = {c: int(ws.cell(r, c).value) for c in range(3, ws.max_column + 1)
                 if isinstance(ws.cell(r, c).value, (int, float))
                 and 2000 <= float(ws.cell(r, c).value) <= 2030}
        if len(years) >= 5:
            rows, k = [], r + 1
            while k <= ws.max_row:
                lab = ws.cell(k, 2).value
                if lab is None and all(ws.cell(k, c).value is None for c in years):
                    break
                rows.append((str(lab).strip() if lab is not None else "", {c: ws.cell(k, c) for c in years}))
                if str(lab).strip() == "Total":
                    break
                k += 1
            out.append((years, rows))
            r = k + 1
        else:
            r += 1
    return out


def _rec(year, topic, cat, pop, age, measure, value, sheet):
    return {
        "survey": f"South Africa GHS {year}", "survey_type": "household_survey", "data_owner": "nso",
        "topic": topic, "level": "all", "category": cat,
        "population": pop if measure == "count" else f"{pop}, percent distribution", "sex": "total",
        "age_group": age, "breakdown": "total", "breakdown_label": "Total", "characteristic": "Total",
        "geography": "Total country", "locality": "all", "period": str(year),
        "reference_period": str(year), "frequency": "annual", "measure": measure, "value": value,
        "unit": "persons" if measure == "count" else "percent", "base_n": "", "flag": "",
        "table_ref": f"GHS time series 2002-2023, worksheet {sheet}", "series_code": "",
    }


def parse(local_path: str) -> pd.DataFrame:
    wb = openpyxl.load_workbook(local_path, data_only=True)   # cached formula values
    rows = []
    for sheet, (topic, pop, age) in _SHEETS.items():
        ws = wb[sheet]
        blocks = _blocks(ws)
        if len(blocks) != 2:
            raise ValueError(f"{sheet}: {len(blocks)} year blocks")
        for b, (years, lines) in enumerate(blocks):
            measure = "count" if b == 0 else "share"
            labs = [l for l, _ in lines]
            if labs[-1] != "Total" or "" in labs:
                raise ValueError(f"{sheet}: labels {labs}")
            for col, year in years.items():
                vals = {lab: _val(cells[col]) for lab, cells in lines}
                if measure == "count":
                    parts = sum(v for l, v in vals.items() if l != "Total" and v is not None)
                    if abs(parts - vals["Total"]) > max(5, vals["Total"] * 1e-6):   # weighted-count rounding
                        raise ValueError(f"{sheet} {year}: parts {parts} != Total {vals['Total']}")
                for lab, v in vals.items():
                    if v is None:
                        continue
                    cat = {"DO NOT KNOW": "Do not know", "DNK": "Do not know"}.get(lab, lab)
                    rows.append(_rec(year, topic, cat, pop, age, measure, v, sheet.split(".")[0]))
    return pd.DataFrame(rows)


PARSERS = {"za_ghs_timeseries_edu": parse}
SOURCE_FILE = "indicators/education/source_data/South_Africa/za_ghs_time_series_2002_2023.xlsx"
CHECKS = {
    ("school_attendance", "all", "Individuals aged 5 years and older", "total", "Attending Educational institution", "2002"): 14873147,
    ("school_attendance", "all", "Individuals aged 7-24 years", "total", "Attending Educational institution", "2023"): 14854662,
    ("attainment", "all", "Persons aged 20 years and older", "total", "None", "2002"): 2916660,
    ("attainment", "all", "Persons aged 20 years and older", "total", "Total", "2023"): 38787446,
    ("literacy_status", "all", "Persons aged 20 years and older (functional literacy)", "total", "Grade 7 and above", "2010"): 24742003,
    ("literacy_status", "all", "Persons aged 20 years and older (functional literacy), percent distribution", "total", "Grade 6 and lower", "2023"): 9.8,
    ("school_attendance", "all", "Individuals aged 7-24 years, percent distribution", "total", "Attending Educational institution", "2002"): 75.0,
    ("early_learning_participation", "all", "Children aged 0-4 years by child care arrangement", "total", "Total", "2013"): 5503694,
}
