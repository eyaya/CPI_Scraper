"""Tanzania NBS 2022 census — literacy (Tier-3 report-PDF parser).

Table 8.1 of the "URT Demographic and Socio-Economic Profile" gives, by sex and
five-year age group, the population aged 5+, the literate population, and the
literacy rate:

    Age | Pop(Both,Male,Female) | Literate(Both,Male,Female) | Rate(Both,Male,Female)
    Total | 52,256,950 25,329,772 26,927,178 | 41,320,859 ... | 79.1 80.8 77.5

We emit the literate head count (topic literacy_status, characteristic "Literate")
and the literacy rate (topic literacy_rate), by sex and age, for the 2022 census.
National only (Tables 8.2/8.3 are the rural/urban split — locality, deferred).
"""
from __future__ import annotations
import re
import pdfplumber
import pandas as pd

_AGE_RE = re.compile(r"^(Total|\d{1,2}\s*[-–—�]\s*\d{1,2}|\d{1,2}\s*\+)\s+(.*)")
_NUM_RE = re.compile(r"\d[\d,]*(?:\.\d+)?")
_SEXES = ("total", "male", "female")


def _norm_age(a: str) -> str:
    a = a.strip()
    return "Total" if a == "Total" else re.sub(r"\s*[-–—�]\s*", "-", a).replace(" ", "")


def _find_page(pdf):
    n = len(pdf.pages)
    order = list(range(120, min(160, n))) + [i for i in range(n) if i < 120 or i >= 160]
    for idx in order:
        t = pdf.pages[idx].extract_text() or ""
        if "Table 8. 1" in t and "Literacy" in t and "; Tanzania," in t:
            return t
    raise ValueError("nbs_tanzania_education: Table 8.1 (literacy) not found")


def parse(local_path: str) -> pd.DataFrame:
    with pdfplumber.open(local_path) as pdf:
        text = _find_page(pdf)
    start = text.find("Table 8. 1")
    end = text.find("Table 8. 2", start)
    block = text[start:end if end > 0 else len(text)]

    rows = []
    for line in block.splitlines():
        m = _AGE_RE.match(line)
        if not m:
            continue
        nums = [x.replace(",", "") for x in _NUM_RE.findall(m.group(2))]
        if len(nums) < 9:                 # 3 population, 3 literate, 3 rate
            continue
        age = _norm_age(m.group(1))
        for j, sex in enumerate(_SEXES):
            rows.append({"topic": "literacy_status", "characteristic": "Literate",
                         "sex": sex, "age_group": age, "geography": "Total country",
                         "locality": "all", "period": "2022", "frequency": "annual",
                         "measure": "count", "value": float(nums[3 + j]),
                         "unit": "persons", "series_code": "PHC2022"})
            rows.append({"topic": "literacy_rate", "characteristic": "Literate",
                         "sex": sex, "age_group": age, "geography": "Total country",
                         "locality": "all", "period": "2022", "frequency": "annual",
                         "measure": "rate", "value": float(nums[6 + j]),
                         "unit": "percent", "series_code": "PHC2022"})
    if not rows:
        raise ValueError("nbs_tanzania_education: no rows parsed")
    return pd.DataFrame.from_records(rows)
