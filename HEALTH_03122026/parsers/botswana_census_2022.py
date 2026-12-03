"""Botswana 2022 Population and Housing Census, Analytical Report Volume 3
(Gender, Disability, Nuptiality, Migration and Urbanization; Statistics
Botswana) -> tidy disability_prevalence rows.

Census night 2022 -> period 2022, survey_type "census". The disability
chapter ("Number of Persons with Disability") uses the Washington Group Short
Set for persons aged 5 and over; a person "with disability" has a lot of
difficulty, or cannot do at all, in at least one of the six domains (the
chapter: "Of the 2.7 percent prevalence reported nationally, 1.2 percent ...
under the sight disability. These are people with a lot of difficulty or
cannot see at all").

Tables read (each cell is one text line, so rows are label + a fixed count of
numbers):
  Table 1  Disability Prevalence by District-2022 (p104 of the report): per
           district WITHOUT number, WITH number, WITH percent, TOTAL ->
           breakdown region (Botswana's districts and towns are its first-level
           units), geography = district; TOTAL row = the national figure;
  Table 2  Number of Persons with Disability by Sex and Type of locality-2022
           (p105): sex, place of residence (Town / Urban Village / Rural),
           age group; WITHOUT number + percent, WITH number + percent, TOTAL.
The WITH-disability percent is the value; the row TOTAL is base_n. Nothing is
derived (the WITHOUT percent is not emitted; it is 100 - value). The national
row printed in both tables (TOTAL 2.7 / NATIONAL 2.7) is emitted once, from
Table 1.

NOT IN THIS ROUND: the domain-by-degree percentages (Table 4 of the gender
chapter, Table 3 of the disability chapter) are distributions of each degree,
not disability prevalence; child-disability tables use a different (CFM)
module and are not emitted.
"""
from __future__ import annotations

import re

from .dhs_report import to_frame

SURVEY = "Botswana PHC 2022"
SURVEY_TYPE = "census"
PERIOD = "2022"
REFERENCE_PERIOD = "2022"
POP = ("Persons age 5 and older (a lot of difficulty or cannot do at all in seeing, hearing, "
       "communicating, walking, remembering or self-care)")

_NUM = re.compile(r"^[\d,]+(?:\.\d+)?$")
_T2_HEAD = {"SEX": ("sex", "Sex"), "PLACE OF RESIDENCE": ("residence", "Place of residence"),
            "AGE GROUP": ("age", "Age group")}
_SEX = {"Male": "male", "Female": "female"}


def _lines(page, start_pat, end_pat):
    t = page.get_text()
    m = re.search(start_pat, t)
    if not m:
        raise ValueError(f"p{page.number + 1}: {start_pat!r} not found")
    body = t[m.end():]
    e = re.search(end_pat, body)
    if not e:
        raise ValueError(f"p{page.number + 1}: end {end_pat!r} not found")
    return [s.strip() for s in body[:e.start()].split("\n") if s.strip()]


def _rows(lines, ncols):
    rows, cur = [], None
    for s in lines:
        if _NUM.match(s):
            if cur is None:
                raise ValueError(f"number {s!r} before any label")
            cur[1].append(float(s.replace(",", "")))
        else:
            cur = [re.sub(r"\s+", " ", s), []]
            rows.append(cur)
    for lab, nums in rows:
        if nums and len(nums) != ncols:
            raise ValueError(f"row {lab!r}: {len(nums)} numbers, expected {ncols}")
    return rows


def _rec(slug, blabel, bval, value, base, table, sex="total", age="5+"):
    return {
        "topic": "disability_prevalence", "population": POP, "sex": sex,
        "age_group": age, "breakdown": slug, "breakdown_label": blabel,
        "breakdown_value": bval,
        "geography": bval if slug == "region" else "Total country",
        "value": value, "unit": "percent", "ci_low": None, "ci_high": None,
        "base_n": base, "flag": "", "table_ref": f"Table {table}",
        "series_code": f"T{table}:with_pct",
    }


def parse(local_path: str):
    import pymupdf
    pymupdf.TOOLS.mupdf_display_errors(False)
    doc = pymupdf.open(local_path)
    p1 = next(p for p in doc if "Table 1: Disability Prevalence by District-2022" in p.get_text())
    p2 = next(p for p in doc if "Table 2: Number of Persons with Disability by Sex and Type of locality-2022"
              in p.get_text())
    recs = []
    # Table 1: WITHOUT n, WITH n, WITH %, TOTAL
    t1 = _rows(_lines(p1, r"TOTAL\s*\nNUMBER\s*\nNUMBER\s*\nPERCENT\s*\n", r"\nNumber of Persons with Disability"), 4)
    for lab, n in t1:
        if not n:
            raise ValueError(f"Table 1: label-only line {lab!r}")
        if lab == "TOTAL":
            recs.append(_rec("total", "Total", "Total", n[2], n[3], "1"))
        else:
            recs.append(_rec("region", "District", lab, n[2], n[3], "1"))
    # Table 2: WITHOUT n, WITHOUT %, WITH n, WITH %, TOTAL
    t2 = _rows(_lines(p2, r"TOTAL\s*\nNUMBER\s*\nPERCENT\s*\nNUMBER\s*\nPERCENT\s*\n", r"\nType of disability"), 5)
    group = None
    for lab, n in t2:
        if not n:
            if lab not in _T2_HEAD:
                raise ValueError(f"Table 2: unknown heading {lab!r}")
            group = _T2_HEAD[lab]
            continue
        if lab == "NATIONAL":
            nat = n[3]
            continue
        if group is None:
            raise ValueError(f"Table 2: row {lab!r} before any heading")
        slug, blabel = group
        recs.append(_rec(slug, blabel, lab, n[3], n[4], "2",
                         sex=_SEX.get(lab, "total") if slug == "sex" else "total",
                         age=lab if slug == "age" else "5+"))
    t1_nat = next(r["value"] for r in recs if r["breakdown"] == "total")
    if nat != t1_nat:
        raise ValueError(f"national prevalence differs: Table 1 {t1_nat}, Table 2 {nat}")
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD, survey_type=SURVEY_TYPE)


PARSERS = {"botswana_census_2022": parse}
SOURCE_FILE = ("Botswana", "botswana_phc_2022_analytical_report_vol3.pdf")
CHECKS = {("disability_prevalence", POP): 2.7}
