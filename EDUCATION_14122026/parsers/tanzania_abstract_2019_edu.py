"""Tanzania NBS Statistical Abstract 2019 (published July 2021), Section K
Education -> education rows.

Same file the trade indicator retains (indicators/trade/source_data/Tanzania/
en-1705575886-Statistical_Abstract_2019.zip, one PDF inside), read in place.
See _tz_edu. Kept years are those no later edition prints:
  K.7   mainland secondary enrolment (public + private) by sex, 2010-2019
  K.9   mainland private secondary enrolment by sex, 2011-2019 (2015 printed
        as all zeros -> withheld)
  K.8   Zanzibar secondary enrolment by sex, 2015-2019 -- FORMS I-IV ONLY in
        this edition (its own population; the 2011 / 2025 editions print
        Forms I-VI)
  K.6   Zanzibar primary enrolment (public + private) by sex, 2015-2019
"""
from __future__ import annotations

import re

import pandas as pd

from indicators.education.parsers import _eaf_edu as E
from indicators.education.parsers import _tz_edu as T


def parse(local_path: str) -> pd.DataFrame:
    texts = T.page_texts(local_path, 144, 162)
    rows = []
    for key, title, tab, lo in (("sec", r"^Table K\.7: Enrolment in Public and Private Secondary", "Table K.7", 2010),
                                ("sec_pvt", r"^Table K\. 9: Enrolment in Private Secondary", "Table K.9", 2011)):
        b = T.year_blocks(E.table(texts, title))
        yrs = [y for y in T.valid_years(b) if lo <= y <= 2019]
        if len(yrs) < 5:
            raise ValueError(f"{tab}: valid years {yrs}")
        for y in yrs:
            for sex in ("male", "female", "total"):
                rows.append(T.rec(key, "secondary", sex, T.MAINLAND, y, b[sex][y][6], tab))
    yrs = [2015, 2016, 2017, 2018, 2019]
    lines = E.table(texts, r"^Table K\. 8: Number of Students in Public and Private Secondary")
    if any(re.match(r"^(V|VI) ", l) for l in lines):
        raise ValueError("K.8 now prints Forms V-VI; population label must change")
    for y, (m, f, t) in T.sex_by_year(lines, yrs).items():
        for sex, v in (("male", m), ("female", f), ("total", t)):
            rows.append(T.rec("sec_o", "secondary", sex, T.ZANZIBAR, y, v, "Table K.8"))
    lines = E.table(texts, r"^Table K\. 6: Boys and Girls Enrolment in Public and Private Primary")
    for y, (m, f, t) in T.sex_by_year(lines, yrs).items():
        for sex, v in (("male", m), ("female", f), ("total", t)):
            rows.append(T.rec("pri", "primary", sex, T.ZANZIBAR, y, v, "Table K.6"))
    return pd.DataFrame(rows)


PARSERS = {"tanzania_abstract_2019_edu": parse}
SOURCE_FILE = "indicators/trade/source_data/Tanzania/en-1705575886-Statistical_Abstract_2019.zip"
CHECKS = {}
REGION_CHECKS = {
    (T.MAINLAND, "sec", "total", 2010): 1638699,
    (T.MAINLAND, "sec", "male", 2019): 1133088,
    (T.MAINLAND, "sec_pvt", "total", 2016): 337366,
    (T.ZANZIBAR, "sec_o", "total", 2019): 130711,
}
