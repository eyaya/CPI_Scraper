"""Mauritius 2022 Housing and Population Census, Thematic Report Volume VI
"Educational Characteristics" (Statistics Mauritius, January 2026) -> education
rows. Census 2022 -> period 2022, survey_type census, NSO's own file.

Read (counts of the resident population, Republic of Mauritius = "Total
country", Island of Mauritius / Island of Rodrigues = region cut; every age row
a breakdown "age" within its area):
  Table E3  population aged 2+ by school attendance (Now / Past / Never & CNYS)
            by single year and five-year age group, both sexes / male / female
            as column groups;
  Table E5  population aged 2+ by educational attainment (13 categories +
            Total), by age, with Both sexes / Male / Female as row blocks.
E5's column heads are printed partly rotated; the labels below are the printed
horizontal text, prefixed with the rotated group heading (Regular / Extended
programme). Categories are checked to sum to the printed Total on every row.

LAYOUT (PyMuPDF text): every cell is its own line; a row is its age label
("All ages" / "Total", "2", "2 - 4", "75+") followed by exactly N numbers.

NOT IN THIS ROUND: E1/E2 (languages read and written -- not a schema topic),
E4 (not attending, by locality -- a sub-national cut of E3), E6-E12 (field of
study of post-secondary qualifications).
"""
from __future__ import annotations

import re

import fitz
import pandas as pd

SURVEY = "Mauritius HPC 2022"
PERIOD = "2022"
_AREAS = ("REPUBLIC OF MAURITIUS", "ISLAND OF MAURITIUS", "ISLAND OF RODRIGUES")
_GEO = {"REPUBLIC OF MAURITIUS": "Total country", "ISLAND OF MAURITIUS": "Island of Mauritius",
        "ISLAND OF RODRIGUES": "Island of Rodrigues"}
_POP = "Resident population 2 years of age and over"
_E3_CATS = ("Total", "Now attending", "Attended in the past",
            "Never attended & child not yet at school")
_E5_CATS = (
    "Total",
    "Nil, early childhood & pre-primary",
    "Primary: Standard I-VI / Grade 1-6 but not passed PSLC/CPE/PSAC",
    "Primary: Passed PSLC/CPE/PSAC",
    "Lower secondary, regular programme: Form I-III / Grades 7-9 (NCE)",
    "Lower secondary, extended programme: Grades 7-9+",
    "Lower secondary: Form I-IV Pre-Vocational / NC Level 2",
    "Upper secondary: Form IV-V / Grade 10-11 but not passed SC / NTC Level 2 & 3 / NC Level 3 & 4",
    "Upper secondary: Passed SC or equivalent",
    "Upper secondary: Passed HSC or equivalent",
    "Post-secondary non-tertiary: Certificate",
    "Short-cycle tertiary: Diploma",
    "University degree or above",
    "Other & not stated",
)
_LABEL = re.compile(r"^(All ages|Total|\d{1,2}(?:\s*-\s*\d{1,2})?|\d{2}\+)$")
_NUM = re.compile(r"^\d{1,3}(?:,\d{3})*$")


def _rows(cells, start, n):
    """Yield (label, [n ints]) from cells[start:], stopping at the first misfit."""
    i = start
    while i + n < len(cells) + 1:
        lab = cells[i]
        nums = cells[i + 1:i + 1 + n]
        if not _LABEL.match(lab) or len(nums) < n or not all(_NUM.match(x) for x in nums):
            return
        yield re.sub(r"\s*-\s*", "-", lab), [int(x.replace(",", "")) for x in nums]
        i += 1 + n


def _rec(topic, cat, sex, area, age, value, table):
    nat_area = area == "REPUBLIC OF MAURITIUS"
    geo = _GEO[area]
    total_age = age in ("All ages", "Total")
    if total_age:
        br, bl, ch = ("total", "Total", "Total") if nat_area else ("region", "Island", geo)
        ag = "2+"
    else:
        br, bl, ch, ag = "age", "Age", age, age
    return {
        "survey": SURVEY, "survey_type": "census", "data_owner": "nso",
        "topic": topic, "level": "all", "category": cat, "population": _POP,
        "sex": sex, "age_group": ag, "breakdown": br, "breakdown_label": bl,
        "characteristic": ch, "geography": geo, "locality": "all",
        "period": PERIOD, "reference_period": PERIOD, "frequency": "ad_hoc",
        "measure": "count", "value": value, "unit": "persons",
        "base_n": "", "flag": "", "table_ref": table, "series_code": "",
    }


def _cells(page):
    return [l.strip() for l in page.get_text().splitlines() if l.strip()]


def parse(local_path: str) -> pd.DataFrame:
    fitz.TOOLS.mupdf_display_errors(False)
    doc = fitz.open(local_path)
    out, seen = [], set()
    for page in doc:
        cells = _cells(page)
        head = " ".join(cells)
        table = "E3" if "Table E3 -" in head else "E5" if "Table E5 -" in head else None
        if table is None:
            continue
        for k, c in enumerate(cells):
            if c not in _AREAS:
                continue
            area = c
            if table == "E3":
                for age, nums in _rows(cells, k + 1, 12):
                    for g, sex in enumerate(("total", "male", "female")):
                        part = nums[4 * g:4 * g + 4]
                        if sum(part[1:]) != part[0]:
                            raise ValueError(f"E3 {area} {age} {sex}: {part[1:]} != {part[0]}")
                        for cat, v in zip(_E3_CATS, part):
                            out.append(_rec("school_attendance", cat, sex, area, age, v, "Table E3"))
            else:
                j = k + 1
                while j < len(cells) and cells[j] in ("Both sexes", "Male", "Female"):
                    sex = {"Both sexes": "total", "Male": "male", "Female": "female"}[cells[j]]
                    got = list(_rows(cells, j + 1, 14))
                    for age, nums in got:
                        if sum(nums[1:]) != nums[0]:
                            raise ValueError(f"E5 {area} {sex} {age}: parts != {nums[0]}")
                        for cat, v in zip(_E5_CATS, nums):
                            out.append(_rec("attainment", cat, sex, area, age, v, "Table E5"))
                    j += 1 + 15 * len(got)
                    if not got:
                        break
                # pages that continue a block print only the area, then the sex
    df = pd.DataFrame(out)
    if df.empty:
        raise ValueError("Mauritius HPC 2022: no rows read")
    key = ["topic", "category", "sex", "geography", "characteristic", "age_group"]
    dup = df.duplicated(key, keep=False)
    if dup.any():
        raise ValueError(f"Mauritius HPC 2022: {int(dup.sum())} rows read twice")
    return df


PARSERS = {"mauritius_phc_2022_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Mauritius/mauritius_hpc_2022_vol6_education.pdf"
CHECKS = {
    ("school_attendance", "all", _POP, "total", "Total"): 1210941,
    ("school_attendance", "all", _POP, "total", "Now attending"): 251907,
    ("school_attendance", "all", _POP, "female", "Never attended & child not yet at school"): 31864,
    ("attainment", "all", _POP, "total", "University degree or above"): 89766,
    ("attainment", "all", _POP, "total", "Upper secondary: Passed SC or equivalent"): 195548,
}
