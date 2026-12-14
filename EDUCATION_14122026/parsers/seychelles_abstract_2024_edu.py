"""Seychelles National Bureau of Statistics, Statistical Abstract 2024 edition
(Excel workbook), Education chapter -> education rows.

The NBS publishes the abstract; the education figures come from the Ministry of
Education's Education Management Information System, as the sheets' source
line says. Like Ghana's StatsBank series they are NSO-published official
statistics: data_owner nso, survey_type admin (the source is named in notes).

Read:
  ED_Chart_01  "School enrolment" by level, 2011-2023 (the data table behind
               the enrolment chart; both sexes): Creche, Primary, Special
               Education, Secondary, Upper Secondary (A Level), Tertiary
               Non-University Education, Tertiary University Education;
  ED.05.00 / ED.06.00 / ED.07.00  pupils enrolled in state and private
               creches / primary / secondary schools in 2023, Grand Total
               row, MALE and FEMALE (the both-sexes Grand Total equals the
               chart's 2023 figure and is asserted, not emitted twice).
Blank chart cells (A Level before 2015, University before 2014) are skipped.
Also (2026-12-12): the Grand Total pupil/class ratio of ED.05-07 (pupils_per_class,
as displayed: integer) and the printed Total pass rate of each A-level / IGCSE
results table (exam_pass_rate; ED.04.03's 103% withheld; tables without a
Total row not read).
NOT IN THIS ROUND: teachers by nationality (no ratio printed -- none derived),
per-school pupil/class ratios, pass rates by subject.
"""
from __future__ import annotations

import re

import pandas as pd

SURVEY = "Seychelles Education Statistics (NBS Statistical Abstract)"
_LEVEL = {
    "Creche": ("pre_primary", "Pupils enrolled in creches"),
    "Primary": ("primary", "Pupils enrolled in primary schools"),
    "Special Education": ("other", "Pupils enrolled in special education"),
    "Secondary": ("secondary", "Pupils enrolled in secondary schools (S1-S5)"),
    "Upper Secondary (A Level)": ("upper_secondary", "Students enrolled in upper secondary (A Level)"),
    "Tertiary Non-University Education": ("tertiary", "Students enrolled in tertiary non-university education"),
    "Tertiary_University Education": ("tertiary", "Students enrolled in university education"),
}
_BY_SEX = {"ED.05.00.": "Creche", "ED.06.00.": "Primary", "ED.07.00.": "Secondary"}


def _row(level, pop, sex, period, value, table):
    return {
        "survey": SURVEY, "survey_type": "admin", "data_owner": "nso",
        "topic": "enrolment", "level": level, "category": "Total", "population": pop,
        "sex": sex, "age_group": "Total", "breakdown": "total", "breakdown_label": "Total",
        "characteristic": "Total", "geography": "Total country", "locality": "all",
        "period": period, "reference_period": period, "frequency": "annual",
        "measure": "count", "value": value, "unit": "persons",
        "base_n": "", "flag": "", "table_ref": table, "series_code": "",
    }


def parse(local_path: str) -> pd.DataFrame:
    x = pd.ExcelFile(local_path)
    ch = x.parse("ED_Chart_01", header=None)
    hdr = next(i for i in range(len(ch)) if str(ch.iat[i, 13]).strip() == "School enrolment")
    years = {}
    for c in range(14, ch.shape[1]):
        v = ch.iat[hdr, c]
        if pd.notna(v):
            years[c] = str(int(float(v)))
    rows, chart2023 = [], {}
    for i in range(hdr + 1, hdr + 1 + len(_LEVEL)):
        lab = str(ch.iat[i, 13]).strip()
        key = next((k for k in _LEVEL if lab.startswith(k[:25])), None)
        if key is None:
            raise ValueError(f"Seychelles abstract: unexpected chart row {lab!r}")
        level, pop = _LEVEL[key]
        for c, yr in years.items():
            v = ch.iat[i, c]
            if pd.notna(v) and str(v).strip() != "":
                rows.append(_row(level, pop, "total", yr, int(float(v)), "ED_Chart_01"))
                if yr == "2023":
                    chart2023[key] = int(float(v))
    for sheet, key in _BY_SEX.items():
        d = x.parse(sheet, header=None)
        gt = next(i for i in range(len(d)) if str(d.iat[i, 0]).strip() == "Grand Total")
        hrow = next(i for i in range(len(d)) if str(d.iat[i, 1]).strip() == "Male")
        # the level total block is the last Male/Female/Total triple before the ratio column
        male_cols = [c for c in range(d.shape[1]) if str(d.iat[hrow, c]).strip() == "Male"]
        mc = male_cols[-1]
        m, f, t = (int(float(d.iat[gt, mc + k])) for k in range(3))
        if m + f != t or t != chart2023.get(key):
            raise ValueError(f"{sheet}: {m}+{f} != {t} or != chart {chart2023.get(key)}")
        level, pop = _LEVEL[key]
        rows.append(_row(level, pop, "male", "2023", m, sheet.rstrip(".")))
        rows.append(_row(level, pop, "female", "2023", f, sheet.rstrip(".")))
        # the Grand Total row's pupil/class ratio (last column), as displayed
        ratio_col = mc + 4
        v = _shown(local_path, sheet, gt, ratio_col)
        r = _row(level, f"Pupils per class, {key.lower()} (state and private)", "total", "2023", v,
                 sheet.rstrip("."))
        r.update(topic="pupils_per_class", measure="ratio", unit="ratio")
        rows.append(r)
    rows.extend(_exam_rows(local_path))
    return pd.DataFrame(rows)


def _shown(path, sheet, r0, c0):
    """The cell at 0-based (row, col) of `sheet` rounded as its number format
    displays it ("#,##0" -> integer, "0%" -> percent, "0.00%" -> 2 decimals)."""
    import openpyxl
    ws = openpyxl.load_workbook(path, data_only=True)[sheet]
    c = ws.cell(row=r0 + 1, column=c0 + 1)
    fmt = (c.number_format or "General").split(";")[0]
    m = re.search(r"0\.(0+)", fmt)
    d = len(m.group(1)) if m else 0
    v = float(c.value)
    if "%" in fmt:
        v *= 100
    elif fmt == "General":
        return v
    v = round(v, d)
    return int(v) if d == 0 else v


# Exam tables (ED.03.x A level, ED.04.x IGCSE): the printed "Total" pass rate of
# each table, category = the exam as titled + the school(s). Tables printing no
# Total row are not read (no rate derived). ED.04.03 (International School
# Seychelles, IGCSE S5) prints a Total pass rate of 103% -- impossible, withheld.
_EXAMS = {
    ("ED.03.01.", 66): "Cambridge A and AS Level (School of Advanced Level Studies)",
    ("ED.03.02.", 81): "AS & A Level (SIDOL)",
    ("ED.03.05.", 159): "GCE A Level (Independent School)",
    ("ED.03.05.", 173): "GCE A-Level (Vijay International)",
    ("ED.04.02.", 25): "IGCSE, S5 candidates (State Schools)",
    ("ED.04.04.", 77): "IGCSE, S4/S5 candidates (Independent School)",
    ("ED.04.05.", 88): "IGCSE, S4 candidates (Vijay International School)",
    ("ED.04.06.", 108): "IGCSE, S5 candidates (Vijay International School)",
}
_WITHHELD = {("ED.04.03.", 55)}


def _exam_rows(path):
    import openpyxl
    wb = openpyxl.load_workbook(path, data_only=True)
    out, seen = [], set()
    for sheet in ("ED.03.01._ED.03.05.", "ED.04.01._ED.04.06."):
        ws = wb[sheet]
        tid, rate_col = None, None
        for row in ws.iter_rows(min_row=1, max_row=ws.max_row):
            a = str(row[0].value).strip() if row[0].value is not None else ""
            if re.match(r"^ED\.0[34]\.0\d\.$", a):
                tid, rate_col = a, None
                continue
            for c in row:   # the table's FIRST "Pass rate" header (ED.04.04 prints a stray second one)
                if rate_col is None and c.value is not None and re.fullmatch(r"(?i)pass rate( %)?", str(c.value).strip()):
                    rate_col = c.column - 1
            if a == "Total" and tid:
                key = (tid, row[0].row)
                if key in _WITHHELD:
                    seen.add(key)
                    continue
                if key not in _EXAMS or rate_col is None:
                    raise ValueError(f"unexpected exam Total row {key}")
                v = _shown(path, sheet, row[0].row - 1, rate_col)
                if not 0 <= v <= 100:
                    raise ValueError(f"{key}: pass rate {v}")
                exam = _EXAMS[key]
                r = _row("all", f"Candidates sitting the {exam}", "total", "2023", v, tid.rstrip("."))
                r.update(topic="exam_pass_rate", measure="rate", unit="percent", category=exam,
                         level="upper_secondary")
                out.append(r)
                seen.add(key)
    if seen != set(_EXAMS) | _WITHHELD:
        raise ValueError(f"exam Total rows read {sorted(seen)}")
    return out


PARSERS = {"seychelles_abstract_2024_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Seychelles/seychelles_statistical_abstract_2024.xlsx"
CHECKS = {
    ("enrolment", "primary", "Pupils enrolled in primary schools", "total", "Total", "2011"): 8695,
    ("enrolment", "primary", "Pupils enrolled in primary schools", "female", "Total", "2023"): 4705,
    ("enrolment", "secondary", "Pupils enrolled in secondary schools (S1-S5)", "total", "Total", "2023"): 7465,
    ("enrolment", "pre_primary", "Pupils enrolled in creches", "male", "Total", "2023"): 1671,
    ("pupils_per_class", "primary", "Pupils per class, primary (state and private)", "total", "Total", "2023"): 22,
    ("exam_pass_rate", "upper_secondary", "Candidates sitting the IGCSE, S5 candidates (State Schools)",
     "total", "IGCSE, S5 candidates (State Schools)", "2023"): 99,
}
