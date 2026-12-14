"""Seychelles Population and Housing Census 2022 main report (National Bureau
of Statistics) -> education rows. Census 2022 -> period 2022, survey_type census.

Read (section 3.4, "Education characteristics"; national only):
  Table 3.4  percentage distribution of school attendance of the population
             aged 4-29 by five-year age group and sex. The table is a JOINT
             distribution: in each age row, Male + Female = Both sexes and
             attending + not attending = 100 -- a male cell is male attenders
             as a percent of ALL persons in the age group, not a male
             attendance rate. The population label says so, so the male /
             female shares are never read as sex-specific rates.
  Table 3.5  highest level of education attained by the population aged 15+,
             counts by sex (incl. Non-response, which the questionnaire's short
             form never asked -- footnote 2) and the "valid percentage
             distribution" (Non-response excluded; both sexes only).
Checks: Male + Female = Total on every Table 3.5 row and male + female = both
sexes on every Table 3.4 cell (to 0.1 for rounding), and categories sum to the
printed totals.
NOT IN THIS ROUND: area of specialisation (not a schema topic); the 2010
census (separate round).
"""
from __future__ import annotations

import re

import fitz
import pandas as pd

SURVEY = "Seychelles PHC 2022"
PERIOD = "2022"
_POP34 = ("Population aged 4-29 with a stated attendance status; each sex as a percent "
          "of all persons (both sexes) in the age group")
_POP35 = "Population aged 15 years and above"
_POP35V = "Population aged 15 years and above with a stated level of education"
_CATS35 = ("No schooling", "Creche", "Primary year 1-6", "Secondary year 1-3",
           "Secondary year 4-5", "Advanced level", "Vocational",
           "Diploma/higher national diploma", "First degree", "Post graduate and higher",
           "Non-response", "Total")
_AGES34 = ("4", "5-9", "10-14", "15-19", "20-24", "25-29", "Total")


def _rec(topic, cat, pop, sex, age, measure, value, unit, table):
    tot = age in ("Total", "4-29", "15+")
    return {
        "survey": SURVEY, "survey_type": "census", "data_owner": "nso",
        "topic": topic, "level": "all", "category": cat, "population": pop,
        "sex": sex, "age_group": age, "breakdown": "total" if tot else "age",
        "breakdown_label": "Total" if tot else "Age group",
        "characteristic": "Total" if tot else age, "geography": "Total country",
        "locality": "all", "period": PERIOD, "reference_period": PERIOD,
        "frequency": "ad_hoc", "measure": measure, "value": value, "unit": unit,
        "base_n": "", "flag": "", "table_ref": table, "series_code": "",
    }


def _cells(page):
    return [re.sub(r"[–—]", "-", l).strip() for l in page.get_text().splitlines()
            if l.strip() and l.strip() != "\xa0"]


def _num(s):
    return float(s.replace(",", ""))


def parse(local_path: str) -> pd.DataFrame:
    fitz.TOOLS.mupdf_display_errors(False)
    doc = fitz.open(local_path)
    rows = []
    found = set()
    for page in doc:
        cells = _cells(page)
        if any(c.startswith("Table 3.4: Percentage distribution of school attendance") for c in cells):
            i = next(k for k, c in enumerate(cells) if c.startswith("Table 3.4:"))
            for age in _AGES34:
                j = cells.index(age, i)
                v = [_num(x) for x in cells[j + 1:j + 8]]
                if abs(v[0] + v[1] - v[2]) > 0.15 or abs(v[3] + v[4] - v[5]) > 0.15 \
                        or abs(v[2] + v[5] - v[6]) > 0.15:
                    raise ValueError(f"Table 3.4 row {age}: {v} does not add up")
                a = "4-29" if age == "Total" else age
                for cat, off in (("Presently attending school", 0), ("Not attending school presently", 3)):
                    for k, sex in enumerate(("male", "female", "total")):
                        rows.append(_rec("current_attendance", cat, _POP34, sex, a, "share",
                                         v[off + k], "percent", "Table 3.4"))
                rows.append(_rec("current_attendance", "Total", _POP34, "total", a, "share",
                                 v[6], "percent", "Table 3.4"))
                i = j + 8
            found.add("3.4")
        if any(c.startswith("Table 3.5: Highest level of education attained") for c in cells):
            i = next(k for k, c in enumerate(cells) if c.startswith("Table 3.5:"))
            sums = [0, 0, 0]
            for cat in _CATS35:
                j = cells.index(cat, i)
                m, f, t = (_num(x) for x in cells[j + 1:j + 4])
                if m + f != t:
                    raise ValueError(f"Table 3.5 {cat}: {m}+{f} != {t}")
                for sex, v in (("male", m), ("female", f), ("total", t)):
                    rows.append(_rec("attainment", cat, _POP35, sex, "15+", "count", int(v),
                                     "persons", "Table 3.5"))
                if cat != "Non-response":
                    pct = _num(cells[j + 4])
                    rows.append(_rec("attainment", cat, _POP35V, "total", "15+", "share", pct,
                                     "percent", "Table 3.5"))
                if cat != "Total":
                    sums = [s + x for s, x in zip(sums, (m, f, t))]
                else:
                    if sums != [m, f, t]:
                        raise ValueError(f"Table 3.5 categories {sums} != Total {[m, f, t]}")
                i = j + 1
            found.add("3.5")
    if found != {"3.4", "3.5"}:
        raise ValueError(f"Seychelles PHC 2022: tables found {sorted(found)}")
    return pd.DataFrame(rows)


PARSERS = {"seychelles_phc_2022_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Seychelles/seychelles_phc_2022_main_report.pdf"
CHECKS = {
    ("current_attendance", "all", _POP34, "total", "Presently attending school"): 63.8,
    ("current_attendance", "all", _POP34, "female", "Not attending school presently"): 17.0,
    ("attainment", "all", _POP35, "total", "Total"): 83038,
    ("attainment", "all", _POP35, "male", "Vocational"): 6480,
    ("attainment", "all", _POP35V, "total", "Secondary year 4-5"): 28.8,
}
