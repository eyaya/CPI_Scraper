"""Botswana AIDS Impact Survey III (BAIS III) 2008 Statistical Report -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Botswana/
botswana_bais_iii_2008_statistical_report.pdf, the CSO's own file via its
Wayback `id_` capture), read in place through `discover: shared_copy`. BAIS
III was "conducted under the auspices of the Central Statistics Office's
Programme of Household Surveys" (CSO, now Statistics Botswana). Fieldwork
15 July - 22 October 2008 -> period 2008, survey_type "ais". Figures are
WEIGHTED counts with their percentages; the COUNTS are emitted.

WHY THE PERCENTS ARE NOT EMITTED: each count's percent would share its
series_id (topic + category + population + cut; the ID carries no measure), so
the standardiser would clear both as a conflict. The printed percents are the
counts over the printed totals (e.g. Primary 303,948 / 1,017,894 = 29.9) --
nothing is lost, and nothing is derived from them here.

Tables (section 1.2, socio-economic characteristics):
  Table 8  population aged 10-64 by educational attainment (Never attended,
           Non-formal, Primary, Secondary, Higher), by (a) residence, (b)
           district, (c) sex, (d) age group: persons per category (row
           percents printed beside them, see above) and all persons. The column percents (each row's share of
           the category's national total) are not a schema quantity and are
           not emitted. Each block repeats the national Total row; it is
           emitted ONCE, from block (a) -- block (d)'s copy prints Primary
           "19.9" where the other three print 29.9 (= 303,948 / 1,017,894).
  Table 9  persons aged 10-64 by sex (Male / Female / Both sexes): (a) ever
           attended school, (b) educational attainment, (c) literacy ("can read
           and understand newspaper/letter/bible": easily / with difficulty /
           not at all / not stated) -- numbers (percents printed beside them).
Table 8's base (1,017,894) excludes persons whose attainment was not stated;
Table 9's (1,031,677) includes them, under "Never attended/Not stated". The two
are kept as separate populations, worded as each title prints them.

LAYOUT: every cell is its own text line (an empty cell an empty line), so a
row is its label followed by a fixed number of cell lines.

NOT IN THIS ROUND: attendance ratios, out-of-school, completion (not
tabulated).
"""
from __future__ import annotations

import re

import fitz
import pandas as pd

SURVEY = "Botswana BAIS 2008"
PERIOD = "2008"
REFERENCE_PERIOD = "2008"

_T8_POP = "Population age 10-64 years"
_T9_POP = "Persons age 10-64 years"
_T8_CATS = ["Never attended", "Non-formal", "Primary", "Secondary", "Higher"]
_T8_BLOCKS = {"(a) Residence": ("residence", "Residence"),
              "(b) District": ("region", "District"),
              "( c) Sex": ("sex", "Sex"), "(c) Sex": ("sex", "Sex"),
              "(d) Age": ("age", "Age group")}
_T9_BLOCKS = {"(a) Ever attended school": "school_attendance",
              "(b) Educational attainment": "attainment",
              "(c) Literacy (Can read and understand newspaper/letter/bible)": "literacy_status"}


def _num(t: str):
    t = t.strip().rstrip(".")
    return None if t == "" else float(t.replace(",", ""))


def _row(topic, category, pop, sex, breakdown, label, char, measure, value, table, base=""):
    national = breakdown == "total"
    return {
        "survey": SURVEY, "survey_type": "ais", "data_owner": "nso",
        "topic": topic, "level": "all", "category": category, "population": pop,
        "sex": sex, "age_group": char if breakdown == "age" else "10-64",
        "breakdown": breakdown, "breakdown_label": "Total" if national else label,
        "characteristic": "Total" if national else char,
        "geography": char if breakdown == "region" else "Total country",
        "locality": (char.lower() if breakdown == "residence" else "all"),
        "period": PERIOD, "reference_period": REFERENCE_PERIOD, "frequency": "ad_hoc",
        "measure": measure, "value": value,
        "unit": "persons" if measure == "count" else "percent",
        "base_n": base, "flag": "", "table_ref": f"Table {table}", "series_code": "",
    }


def _page(doc, title, marker):
    """The table's own page (the list of tables also prints the title)."""
    for p in doc:
        t = p.get_text()
        cells = [l.strip() for l in t.splitlines()]
        if re.search(title, t) and any(c.startswith(marker) for c in cells):
            return cells
    raise ValueError(f"BAIS III: {title!r} not found")


def _table8(cells):
    rows, block, total_done = [], None, False
    i = next(k for k, c in enumerate(cells) if c == "(a) Residence")
    while i < len(cells):
        c = cells[i]
        if c in _T8_BLOCKS:
            block = _T8_BLOCKS[c]; i += 18; continue          # heading + 17 empty cells
        if not c:
            i += 1; continue
        vals = [_num(x) for x in cells[i + 1:i + 18]]
        if len(vals) < 17 or vals[15] is None:
            break
        allp = vals[15]
        if c == "Total":
            if not total_done:
                bd, char, sex = "total", "Total", "total"
                total_done = True
            else:
                i += 18; continue
        else:
            bd, char = block
            char, sex = c, "total"
            if bd == "sex":
                sex = c.lower()
        for k, cat in enumerate(_T8_CATS):
            p, r = vals[3 * k], vals[3 * k + 1]
            if p is None or r is None:
                raise ValueError(f"Table 8 {c}: missing persons/row% for {cat}")
            rows.append(_row("attainment", cat, _T8_POP, sex, bd, block[1], char, "count", p, "8"))
        rows.append(_row("attainment", "Total", _T8_POP, sex, bd, block[1], char, "count", allp, "8"))
        i += 18
    return rows


def _table9(cells):
    rows, topic = [], None
    i = next(k for k, c in enumerate(cells) if c.startswith("(a) Ever attended"))
    while i < len(cells):
        c = re.sub(r"\s+", " ", cells[i])
        if c in _T9_BLOCKS:
            topic = _T9_BLOCKS[c]; i += 1; continue
        if not c or topic is None:
            i += 1; continue
        vals = [x for x in cells[i + 1:i + 8] if x != ""]
        nums = [_num(x) for x in vals[:6]] if len(vals) >= 6 else []
        if len(nums) < 6 or any(v is None for v in nums):
            break
        cat = "Total" if c == "Total" else c
        for (n, pct), sex in zip(((nums[0], nums[1]), (nums[2], nums[3]), (nums[4], nums[5])),
                                 ("male", "female", "total")):
            rows.append(_row(topic, cat, _T9_POP, sex, "total", "Total", "Total", "count", n, "9"))
        # advance past the label and its six cells (empty lines interleave)
        j, seen = i + 1, 0
        while seen < 6 and j < len(cells):
            if cells[j] != "":
                seen += 1
            j += 1
        i = j
    return rows


def parse(local_path: str):
    doc = fitz.open(local_path)
    t8 = _page(doc, r"Table 8\. Distribution of population aged 10-64 years by educational attainment",
               "(a) Residence")
    t9 = _page(doc, r"Table 9\. Distribution of persons aged 10-64 years by sex",
               "(a) Ever attended school")
    df = pd.DataFrame(_table8(t8) + _table9(t9))
    if df.empty:
        raise ValueError("BAIS III: no education rows read")
    return df


PARSERS = {"botswana_bais_2008_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Botswana/botswana_bais_iii_2008_statistical_report.pdf"
# National Total rows (sex as given, category "Total"): only the Total category
# carries a single printed figure per key (the other categories print a count
# AND a percent under the same key, told apart by `measure`).
CHECKS = {
    ("attainment", "all", _T8_POP, "total", "Total"): 1017894.0,
    ("attainment", "all", _T9_POP, "total", "Total"): 1031677.0,
    ("attainment", "all", _T9_POP, "female", "Total"): 561998.0,
    ("school_attendance", "all", _T9_POP, "male", "Total"): 469679.0,
    ("literacy_status", "all", _T9_POP, "total", "Total"): 1031677.0,
}
# Further figures verified against the printed tables (count / percent):
# T8 Primary 303,948 / 29.9; T9 female Higher 70,513 / 12.5; T9 ever attended
# 919,501 / 89.1; T9 reads easily 810,124 / 78.5.
