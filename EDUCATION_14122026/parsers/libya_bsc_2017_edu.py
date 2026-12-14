"""Libya Bureau of Statistics and Census (BSC), Statistical Book 2017 (bilingual;
the education pages have a text layer -- most of this book and every other
pre-2023 edition online are image scans, not read: no OCR) -> education rows.

"Indicators of the basic education stage" / "Indicators of secondary
education": total pupils, males and females for the school years 2008-2009,
2009-2010, 2010-2011 and 2017-2018 (source line: Information and Documentation
Center, Ministry of Education; published by the NSO -> data_owner nso,
survey_type admin). Males + females are checked against the total every year.

2017-2018 "do not include the eastern region due to the lack of data": those
figures get their own population label (never chained with national years).
Schools, joint schools and teachers are not schema topics (no ratio printed,
none derived). Same survey label and population wording as libya_bsc_2024_edu.
"""
from __future__ import annotations

import re

import fitz
import pandas as pd

SURVEY = "Libya Education Statistics (BSC Statistical Book)"
_BASIC = ("basic", "Pupils enrolled in basic education (grades 1-9)")
_SEC = ("upper_secondary", "Students enrolled in secondary education")
_EXCL = " -- excluding the Eastern region (no data)"
_YEAR = re.compile(r"^(20\d\d)-(20\d\d)\*?$")
_N = re.compile(r"^\d{1,3}(?:,\d{3})*$|^\d+$")


def _rec(level, pop, sex, period, ref, value, table):
    return {
        "survey": SURVEY, "survey_type": "admin", "data_owner": "nso",
        "topic": "enrolment", "level": level, "category": "Total", "population": pop,
        "sex": sex, "age_group": "Total", "breakdown": "total", "breakdown_label": "Total",
        "characteristic": "Total", "geography": "Total country", "locality": "all",
        "period": period, "reference_period": ref, "frequency": "annual",
        "measure": "count", "value": value, "unit": "persons",
        "base_n": "", "flag": "excl. Eastern region" if _EXCL in pop else "",
        "table_ref": table, "series_code": "",
    }


def _rows(tokens):
    """[(year label, 6 numbers)] whether each year precedes its numbers or the
    year column is printed after all the numbers."""
    years = [t for t in tokens if _YEAR.match(t)]
    out = []
    interleaved = any(_YEAR.match(t) and k + 1 < len(tokens) and _N.match(tokens[k + 1])
                      for k, t in enumerate(tokens))
    if interleaved:
        for k, t in enumerate(tokens):
            if _YEAR.match(t):
                nums = [x for x in tokens[k + 1:k + 12] if _N.match(x)][:6]
                out.append((t, nums))
        return out
    nums = [t for t in tokens if _N.match(t)]
    for k, y in enumerate(years):
        out.append((y, nums[6 * k:6 * k + 6]))
    return out


def parse(local_path: str) -> pd.DataFrame:
    fitz.TOOLS.mupdf_display_errors(False)
    doc = fitz.open(local_path)
    rows = []
    for title, (level, pop), table in (
            ("Indicators of the basic education stage", _BASIC, "Indicators of the basic education stage"),
            ("Indicators of secondary education", _SEC, "Indicators of secondary education")):
        page = next(p for p in doc if title in p.get_text() and "Total of pupils" in p.get_text())
        tok = [l.strip() for l in page.get_text().splitlines() if l.strip()]
        tok = tok[tok.index(title) + 1:]      # drop the running head ("Statistical Book | 2017")
        got = _rows(tok)
        if len(got) != 4:
            raise ValueError(f"{title}: {len(got)} year rows")
        for ylab, nums in got:
            if len(nums) != 6:
                raise ValueError(f"{title} {ylab}: {nums}")
            _schools, _joint, tot, male, fem, _teachers = (int(n.replace(",", "")) for n in nums)
            if male + fem != tot:
                raise ValueError(f"{title} {ylab}: {male}+{fem} != {tot}")
            m = _YEAR.match(ylab)
            ref = f"{m.group(1)}-{m.group(2)}"
            p = pop + (_EXCL if ylab.endswith("*") else "")
            for sex, v in (("total", tot), ("male", male), ("female", fem)):
                rows.append(_rec(level, p, sex, m.group(1), ref, v, f"Statistical Book 2017: {table}"))
    return pd.DataFrame(rows)


PARSERS = {"libya_bsc_2017_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Libya/libya_bsc_statistical_book_2017.pdf"
CHECKS = {
    ("enrolment", "basic", _BASIC[1], "total", "Total", "2008"): 1003940,
    ("enrolment", "basic", _BASIC[1], "female", "Total", "2010"): 466352,
    ("enrolment", "upper_secondary", _SEC[1], "total", "Total", "2009"): 215634,
    ("enrolment", "basic", _BASIC[1] + _EXCL, "total", "Total", "2017"): 915978,
}
