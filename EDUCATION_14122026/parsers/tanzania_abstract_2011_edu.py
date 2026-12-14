"""Tanzania NBS Statistical Abstract 2011, Section M Education -> education
rows.

Same file the trade indicator retains (indicators/trade/source_data/Tanzania/
en-1705576004-Statistical_Abstract_2011.zip, one PDF inside), read in place.
See _tz_edu. Kept years are those no later edition prints:
  M.7   mainland secondary enrolment (public + private) by sex, 2000-2009
        (2010-2011 are re-printed by the 2019 edition)
  M.9   mainland private secondary enrolment by sex, 2000-2010
  M.8   Zanzibar secondary enrolment (Forms I-VI) by sex, 2007-2011
"""
from __future__ import annotations

import pandas as pd

from indicators.education.parsers import _eaf_edu as E
from indicators.education.parsers import _tz_edu as T


def parse(local_path: str) -> pd.DataFrame:
    texts = T.page_texts(local_path, 120, 135)
    rows = []
    for key, title, tab, hi in (("sec", r"^Table M\.7: Enrolment in Public and Private Secondary", "Table M.7", 2009),
                                ("sec_pvt", r"^Table M\.9: Enrolment in Private Secondary", "Table M.9", 2010)):
        b = T.year_blocks(E.table(texts, title))
        yrs = [y for y in T.valid_years(b) if 2000 <= y <= hi]
        if len(yrs) < 5:
            raise ValueError(f"{tab}: valid years {yrs}")
        for y in yrs:
            for sex in ("male", "female", "total"):
                rows.append(T.rec(key, "secondary", sex, T.MAINLAND, y, b[sex][y][6], tab))
    lines = E.table(texts, r"^Table M\.8: Enrolment in Public and Private Secondary Schools by Sex; Tanzania Zanzibar")
    for y, (m, f, t) in T.sex_by_year(lines, [2007, 2008, 2009, 2010, 2011]).items():
        for sex, v in (("male", m), ("female", f), ("total", t)):
            rows.append(T.rec("sec", "secondary", sex, T.ZANZIBAR, y, v, "Table M.8"))
    return pd.DataFrame(rows)


PARSERS = {"tanzania_abstract_2011_edu": parse}
SOURCE_FILE = "indicators/trade/source_data/Tanzania/en-1705576004-Statistical_Abstract_2011.zip"
CHECKS = {}
REGION_CHECKS = {
    (T.MAINLAND, "sec", "total", 2000): 261896,
    (T.MAINLAND, "sec", "female", 2009): 653457,
    (T.MAINLAND, "sec_pvt", "male", 2000): 61138,
    (T.ZANZIBAR, "sec", "total", 2010): 84099,
}
