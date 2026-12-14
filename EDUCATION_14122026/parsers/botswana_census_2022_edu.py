"""Botswana Population and Housing Census 2022, Analytical Report Volume 3
(Statistics Botswana, May 2025) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Botswana/
botswana_phc_2022_analytical_report_vol3.pdf, Statistics Botswana's own file),
read in place through `discover: shared_copy`. Census night 2022 -> period 2022.

Table 2 (section 3, "Gender, Disability, ..."): percentage of the population
aged 2 and over by school attendance status (still at school, completed
school, discontinued school, never attended school), Total / Male / Female, and
the gender parity index (percentage female / percentage male). Table 1 prints
the same percentages without the indices and is not read again. The "gender
gap" column (percentage-point difference) is not a schema topic.

LAYOUT: every cell is its own text line; a row is its label + 5 cells.

NOT IN THIS ROUND: Tables 5 / 6 / 6A (the distribution of DISABILITY status
within each attendance status -- disability shares, not education ones);
Appendix Table 2 (attainment by independence cohort, printed with broken digit
grouping "63, 322" and stray "%" signs); Table A.3 (education MPI indicators).
"""
from __future__ import annotations

import re

import fitz
import pandas as pd

SURVEY = "Botswana PHC 2022"
PERIOD = "2022"
REFERENCE_PERIOD = "2022"
_POP = "Population age 2 and over"
_GPI = "Ratio of female to male percentage, population age 2 and over"
_CATS = ("Still at school", "Completed school", "Discontinued school", "Never attended school")


def _row(category, pop, sex, measure, value, unit):
    return {
        "survey": SURVEY, "survey_type": "census", "data_owner": "nso",
        "topic": "school_attendance" if measure == "share" else "gender_parity_index",
        "level": "all", "category": category, "population": pop, "sex": sex,
        "age_group": "2+", "breakdown": "total", "breakdown_label": "Total",
        "characteristic": "Total", "geography": "Total country", "locality": "all",
        "period": PERIOD, "reference_period": REFERENCE_PERIOD, "frequency": "ad_hoc",
        "measure": measure, "value": value, "unit": unit,
        "base_n": "", "flag": "", "table_ref": "Table 2", "series_code": "",
    }


def parse(local_path: str):
    fitz.TOOLS.mupdf_display_errors(False)
    doc = fitz.open(local_path)
    for p in doc:
        cells = [l.strip() for l in p.get_text().splitlines() if l.strip()]
        if any(c.startswith("TABLE 2:") and "School attendance by sex" in c for c in cells):
            break
    else:
        raise ValueError("Botswana PHC 2022: Table 2 not found")
    start = next(i for i, c in enumerate(cells) if c.startswith("TABLE 2:"))
    rows = []
    for cat in _CATS:
        i = cells.index(cat, start)
        tot, male, fem, _gap, gpi = cells[i + 1:i + 6]
        for sex, v in (("total", tot), ("male", male), ("female", fem)):
            rows.append(_row(cat, _POP, sex, "share", float(v), "percent"))
        rows.append(_row(cat, _GPI, "total", "index", float(gpi), "index"))
    return pd.DataFrame(rows)


PARSERS = {"botswana_census_2022_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Botswana/botswana_phc_2022_analytical_report_vol3.pdf"
CHECKS = {
    ("school_attendance", "all", _POP, "total", "Still at school"): 29.1,
    ("school_attendance", "all", _POP, "female", "Completed school"): 54.1,
    ("school_attendance", "all", _POP, "male", "Never attended school"): 12.8,
    ("gender_parity_index", "all", _GPI, "total", "Completed school"): 1.05,
}
