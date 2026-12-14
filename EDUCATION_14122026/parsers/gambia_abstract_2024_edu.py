"""The Gambia Bureau of Statistics (GBoS), 2024 Gambia Statistical Abstract,
Chapter 5 Education -> education rows (national, 2015-2024).

GBoS publishes the chapter; its source line is the Ministry of Basic and
Secondary Education (MoBSE / PPARBD statistical yearbook 2023/2024) --
NSO-published official statistics: data_owner nso, survey_type admin, one
survey label. "Year" is printed as a single year; period = that year.

READ:
  Table 5.2   ECD participants, boys / girls / total (pre_primary);
  Table 5.3   lower basic (grades 1-6): total enrolment and girls;
  Table 5.9   upper basic (grades 7-9): total enrolment and girls;
  Table 5.17  senior secondary: total enrolment and girls;
  Tables 5.10 / 5.18  upper basic / senior secondary indicators: pupil-
              teacher ratio (PTR), pupil-qualified-teacher ratio (PqTR) and
              repeaters as % of enrolment (%Rep); and (added 2026-12-12) pupils
              per classroom (Enr/Clrm) and per class (Enr/Class), each checked
              against the trend table's enrolment / classrooms / classes.
              No intake, new-entrant or examination figures are printed.
Checks: ECD boys + girls = total every year; each PTR / PqTR recomputes
(within rounding) from the trend table's enrolment and teacher counts.
Girls' enrolment is a printed COUNT (sex female); boys are not printed and
are not derived. NOT READ: day-care centres (Table 5.1), infrastructure,
2024 cross-sections by grade / age.
"""
from __future__ import annotations

import pdfplumber
import pandas as pd

from indicators.education.parsers import _ng_edu as N   # generic row reader only

SURVEY = "Gambia Education Statistics (GBoS Statistical Abstract)"


def _rec(year, topic, level, pop, sex, measure, value, unit, table):
    return {
        "survey": SURVEY, "survey_type": "admin", "data_owner": "nso",
        "topic": topic, "level": level, "category": "Total", "population": pop,
        "sex": sex, "age_group": "Total", "breakdown": "total", "breakdown_label": "Total",
        "characteristic": "Total", "geography": "Total country", "locality": "all",
        "period": str(year), "reference_period": str(year), "frequency": "annual",
        "measure": measure, "value": value, "unit": unit,
        "base_n": "", "flag": "", "table_ref": table, "series_code": "",
    }


def _years(texts, title_rx, k):
    got = [(l, v) for l, v in N.rows(N.table_lines(texts, title_rx, r"^(Source|Table)"), k)
           if l.isdigit() and 2000 <= int(l) <= 2030]
    if len(got) != 10:
        raise ValueError(f"{title_rx}: {len(got)} years")
    return got


def parse(local_path: str) -> pd.DataFrame:
    with pdfplumber.open(local_path) as pdf:
        texts = [(pdf.pages[i].extract_text() or "").replace("%", "") for i in range(48, 66)]
    out = []
    # ECD
    for y, v in _years(texts, r"^Table 5\.2:", 10):
        b, g, t = v[3], v[4], v[5]
        if b + g != t:
            raise ValueError(f"5.2 {y}: {b}+{g} != {t}")
        for sex, x in (("male", b), ("female", g), ("total", t)):
            out.append(_rec(y, "enrolment", "pre_primary", "Participants in early childhood development centres",
                            sex, "count", int(x), "persons", "Table 5.2"))
    enr, rooms_classes = {}, {}
    for tab, k, level, pop, ci, cg, ct, cq in (
            ("5.3", 10, "primary", "Pupils enrolled in lower basic education (grades 1-6)", 5, 6, 8, 9),
            ("5.9", 10, "lower_secondary", "Pupils enrolled in upper basic education (grades 7-9)", 5, 6, 8, 9),
            ("5.17", 10, "upper_secondary", "Students enrolled in senior secondary education", 5, 6, 8, 9)):
        for y, v in _years(texts, rf"^Table {tab.replace('.', '[.]')}:", k):
            enr[(tab, y)] = (v[ci], v[ct], v[cq])
            rooms_classes[(tab, y)] = (v[1], v[4])     # classrooms, classes
            out.append(_rec(y, "enrolment", level, pop, "total", "count", int(v[ci]), "persons", f"Table {tab}"))
            out.append(_rec(y, "enrolment", level, pop, "female", "count", int(v[cg]), "persons", f"Table {tab}"))
    for tab, base, level, lvl_name in (("5.10", "5.9", "lower_secondary", "upper basic"),
                                       ("5.18", "5.17", "upper_secondary", "senior secondary")):
        for y, v in _years(texts, rf"^Table {tab.replace('.', '[.]')}:", 10):
            ptr, pqtr, rep = v[6], v[7], v[9]
            per_room, per_class = v[1], v[2]
            e, t, q = enr[(base, y)]
            if abs(e / t - ptr) > 1 or abs(e / q - pqtr) > 1:
                raise ValueError(f"{tab} {y}: PTR {ptr} / PqTR {pqtr} vs {e / t:.1f} / {e / q:.1f}")
            rooms, classes = rooms_classes[(base, y)]
            if abs(e / rooms - per_room) > 1 or abs(e / classes - per_class) > 1:
                raise ValueError(f"{tab} {y}: Enr/Clrm {per_room} / Enr/Class {per_class} do not recompute")
            out.append(_rec(y, "pupils_per_classroom", level, f"Pupils per classroom, {lvl_name}",
                            "total", "ratio", per_room, "ratio", f"Table {tab}"))
            out.append(_rec(y, "pupils_per_class", level, f"Pupils per class, {lvl_name}",
                            "total", "ratio", per_class, "ratio", f"Table {tab}"))
            out.append(_rec(y, "pupil_teacher_ratio", level, f"Pupils per teacher, {lvl_name}",
                            "total", "ratio", ptr, "ratio", f"Table {tab}"))
            out.append(_rec(y, "pupil_trained_teacher_ratio", level, f"Pupils per qualified teacher, {lvl_name}",
                            "total", "ratio", pqtr, "ratio", f"Table {tab}"))
            out.append(_rec(y, "repetition_rate", level, f"Pupils enrolled in {lvl_name} (repeaters as % of enrolment)",
                            "total", "rate", rep, "percent", f"Table {tab}"))
    return pd.DataFrame(out)


PARSERS = {"gambia_abstract_2024_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Gambia/gambia_statistical_abstract_2024.pdf"
CHECKS = {
    ("enrolment", "primary", "Pupils enrolled in lower basic education (grades 1-6)", "total", "Total", "2015"): 293503,
    ("enrolment", "upper_secondary", "Students enrolled in senior secondary education", "female", "Total", "2024"): 51500,
    ("pupil_teacher_ratio", "lower_secondary", "Pupils per teacher, upper basic", "total", "Total", "2015"): 24,
    ("enrolment", "pre_primary", "Participants in early childhood development centres", "total", "Total", "2020"): 130112,
}
