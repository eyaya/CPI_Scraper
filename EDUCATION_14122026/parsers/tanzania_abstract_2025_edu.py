"""Tanzania NBS Statistical Abstract 2025, chapter 12 Education -> education rows.

Same PDF the trade indicator retains (indicators/trade/source_data/Tanzania/
en-1790933026-Statistical Abstract 2025.pdf), read in place. See _tz_edu.

Read (2020-2025, this edition being the latest for these years):
  12.16  mainland secondary enrolment (public + private), by sex, Total column
  12.17  mainland private secondary enrolment, by sex (2025 withheld: its
         Total block does not equal male + female -- 144,533 Form I vs
         38,987 + 44,201)
  12.14  Zanzibar secondary enrolment by sex, Total row, 2021-2024 (the 2025
         Total row is not printed)
  12.11  Zanzibar primary enrolment (public + private) by sex, 2023-2025
NOT READ: mainland primary (12.3 / 12.4 are in thousands and contradict each
other -- 2025 total 13,453 vs 11,428 thousand; 12.4's 2023 columns repeat
2022), dropouts by reason, disability, orphans, ICT.
"""
from __future__ import annotations

import pandas as pd

from indicators.education.parsers import _eaf_edu as E
from indicators.education.parsers import _tz_edu as T


def parse(local_path: str) -> pd.DataFrame:
    texts = T.page_texts(local_path, 125, 150)
    rows = []
    for key, title, tab in (("sec", r"^Table 12\.16 Enrolment in Public and Private Secondary", "Table 12.16"),
                            ("sec_pvt", r"^Table 12\.17 Enrolment in Private Secondary", "Table 12.17")):
        b = T.year_blocks(E.table(texts, title))
        yrs = [y for y in T.valid_years(b) if 2020 <= y <= 2025]
        if not yrs:
            raise ValueError(f"{tab}: no valid years")
        for y in yrs:
            for sex in ("male", "female", "total"):
                rows.append(T.rec(key, "secondary", sex, T.MAINLAND, y, b[sex][y][6], tab))
    z = T.sex_by_year(E.table(texts, r"^Table 12\.14 Number of Students in Public and Private Secondary"),
                      [2021, 2022, 2023, 2024, 2025])
    for y, (m, f, t) in z.items():
        for sex, v in (("male", m), ("female", f), ("total", t)):
            rows.append(T.rec("sec", "secondary", sex, T.ZANZIBAR, y, v, "Table 12.14"))
    p = T.sex_by_year(E.table(texts, r"^Table 12\.11 Number of Boys and Girls Enrolled in Public and Private Primary"),
                      [2023, 2024, 2025])
    for y, (m, f, t) in p.items():
        for sex, v in (("male", m), ("female", f), ("total", t)):
            rows.append(T.rec("pri", "primary", sex, T.ZANZIBAR, y, v, "Table 12.11"))
    return pd.DataFrame(rows)


PARSERS = {"tanzania_abstract_2025_edu": parse}
SOURCE_FILE = "indicators/trade/source_data/Tanzania/en-1790933026-Statistical Abstract 2025.pdf"
CHECKS = {}   # region rows only (no United Republic total); checked in REGION_CHECKS
REGION_CHECKS = {
    (T.MAINLAND, "sec", "total", 2025): 3425822,
    (T.MAINLAND, "sec", "female", 2020): 1284096,
    (T.MAINLAND, "sec_pvt", "total", 2024): 314668,
    (T.ZANZIBAR, "sec", "total", 2022): 200515,
    (T.ZANZIBAR, "pri", "female", 2024): 226280,
}
