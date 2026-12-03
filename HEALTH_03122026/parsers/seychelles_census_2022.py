"""Seychelles 2022 Population and Housing Census, "Functional Limitation
Thematic Report" (National Bureau of Statistics) -> tidy disability_prevalence
rows.

The report applies the Washington Group short set (six domains: seeing,
hearing, mobility, communication, cognition, self-care) to persons aged 5 and
over: "adults who reported 'a lot of difficulty' or 'cannot do at all' in at
least one domain are considered to have a disability" (section 2.1). National
prevalence 4.2% (3,356 of 79,080 respondents). Census 2022 -> period 2022,
survey_type "census".

Tables read (each cell is its own text line: label + a fixed count of numbers):
  Table 2.4 Number and Prevalence of Disability, by age group and sex: per age
            group population M/F/Both, disabled M/F/Both, prevalence (%)
            M/F/Both -> three populations (males / females / persons), the
            Total row is the national figure;
  Table 2.3 Number of disabled persons by District and sex: population M/F,
            disabled M/F, prevalence M/F (no both-sexes prevalence printed) ->
            breakdown region (the 26 districts and Silhouette Island are the
            first-level units), geography = district. Its Total row repeats
            Table 2.4's (3.7 / 4.8) and is asserted equal, not emitted twice.
Sex is part of the population (house convention, as for HIV), so male, female
and both-sexes rows never share a series.

NOT IN THIS ROUND: degree-of-difficulty distributions (Table 2.1) and type-of-
disability shares (Chapter 3) are different quantities; the main census report
(2022, 301 pp) prints counts only for disability by district (Table E1).
"""
from __future__ import annotations

import re

from .dhs_report import to_frame

SURVEY = "Seychelles PHC 2022"
SURVEY_TYPE = "census"
PERIOD = "2022"
REFERENCE_PERIOD = "2022"
_DEF = ("(a lot of difficulty or cannot do at all in at least one of seeing, hearing, mobility, "
        "communication, cognition or self-care)")
POP = {"male": f"Males age 5 and older {_DEF}",
       "female": f"Females age 5 and older {_DEF}",
       "total": f"Persons age 5 and older {_DEF}"}

_NUM = re.compile(r"^[\d,]+(?:\.\d+)?$")


def _body(doc, title, header_last, end=None):
    for p in doc:
        t = p.get_text()
        i = t.find(title)
        if i < 0 or not re.search(r"\n\s*[\d,]+\s*\n", t[i:]):
            continue
        rest = t[i + len(title):]
        h = [m.end() for m in re.finditer(header_last, rest)]
        if not h:
            raise ValueError(f"{title}: header end {header_last!r} not found")
        rest = rest[h[-1]:]
        if end:
            e = re.search(end, rest)
            rest = rest[:e.start()] if e else rest
        return [s.strip() for s in rest.split("\n") if s.strip()]
    raise ValueError(f"{title!r} not found")


def _rows(lines, ncols):
    rows, cur = [], None
    for s in lines:
        if _NUM.match(s):
            if cur is None:
                raise ValueError(f"number {s!r} before any label")
            cur[1].append(float(s.replace(",", "")))
        else:
            if cur is not None and not cur[1]:
                raise ValueError(f"label-only line {cur[0]!r}")
            cur = [re.sub(r"\s+", " ", s), []]
            rows.append(cur)
    for lab, nums in rows:
        if len(nums) != ncols:
            raise ValueError(f"row {lab!r}: {len(nums)} numbers, expected {ncols}")
    return rows


def _rec(sex, slug, blabel, bval, value, base, table, age="5+"):
    return {
        "topic": "disability_prevalence", "population": POP[sex], "sex": sex,
        "age_group": age, "breakdown": slug, "breakdown_label": blabel,
        "breakdown_value": bval,
        "geography": bval if slug == "region" else "Total country",
        "value": value, "unit": "percent", "ci_low": None, "ci_high": None,
        "base_n": base, "flag": "", "table_ref": f"Table {table}",
        "series_code": f"T{table}:{sex}",
    }


def parse(local_path: str):
    import pymupdf
    pymupdf.TOOLS.mupdf_display_errors(False)
    doc = pymupdf.open(local_path)
    recs, nat = [], {}
    t24 = _rows(_body(doc, "Table 2.4 Number and Prevalence of Disability, by age group and sex",
                      r"Both\s*\nSexes\s*\n"), 9)
    for lab, n in t24:
        for k, sex in enumerate(("male", "female", "total")):
            if lab == "Total":
                nat[sex] = n[6 + k]
                recs.append(_rec(sex, "total", "Total", "Total", n[6 + k], n[k], "2.4"))
            else:
                recs.append(_rec(sex, "age", "Age group", lab, n[6 + k], n[k], "2.4", age=lab))
    t23 = _rows(_body(doc, "Table 2.3: Number of disabled persons by District and sex",
                      r"District\s*\nMale\s*\nFemale\s*\nMale\s*\nFemale\s*\nMale\s*\nFemale\s*\n"), 6)
    for lab, n in t23:
        if lab == "Total":
            if (n[4], n[5]) != (nat["male"], nat["female"]):
                raise ValueError(f"Table 2.3 total {n[4:]} differs from Table 2.4 {nat}")
            continue
        for k, sex in enumerate(("male", "female")):
            recs.append(_rec(sex, "region", "District", lab, n[4 + k], n[k], "2.3"))
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD, survey_type=SURVEY_TYPE)


PARSERS = {"seychelles_census_2022": parse}
SOURCE_FILE = ("Seychelles", "seychelles_phc_2022_functional_limitation_report.pdf")
CHECKS = {
    ("disability_prevalence", POP["total"]): 4.2,
    ("disability_prevalence", POP["male"]): 3.7,
    ("disability_prevalence", POP["female"]): 4.8,
}
