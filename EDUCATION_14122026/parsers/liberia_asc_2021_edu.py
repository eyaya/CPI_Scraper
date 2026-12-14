"""Liberia Education Statistics Report 2021-2022 (Ministry of Education Annual
School Census) as PUBLISHED BY LISGIS on its open-data API
(dataset moe-asc-education-observations; publisher LISGIS, originator MoE)
-> education rows (national).

NSO-published ministry figures (as Ghana / Seychelles): data_owner nso,
survey_type admin; period = first year of the school year.

READ (national rows only):
  * the 2021-22 enrolment block -- enrolment by level (ECE, primary, JSE,
    SSE) and sex, gross enrolment rate by sex, net enrolment ratio, student-
    teacher and student-qualified-teacher ratios, gender parity index and
    (added 2026-12-12) student-classroom ratio (pupils_per_classroom; the
    classroom counts are not published alongside, so it is taken as printed).
    The workbook's "gross / net intake rate" rows are for ECE ENTRY, not the
    first grade of primary, so they are not mapped to the first-grade intake
    topics. Checks:
    female + male = total enrolment; every GER recomputes from the block's own
    enrolment / school-age population (primary 574,544 / 755,969 = 76.0);
  * the enrolment trend by level for 2015-16, 2019-20, 2020-21 ("students",
    national, no sex). 2021-22 is taken from the enrolment block only.
WITHHELD (the workbook contradicts itself): the "students" by-sex cells for
2021-22 (JSE female 28,726 vs 98,726 in the enrolment block; SSE female
66,917 vs 65,767; SSE total 133,447 vs 133,358) and the 2019-2021 "percent"
cells that carry head-counts. NOT READ: county / district rows, schools,
classrooms, intake rates, TVET / adult education.
WHY NOT LISGIS "Sectoral education indicators 2014-2024": that series repeats
values across years (primary 2015 = 2016, 2019 = 2020), prints 320,969 girls
of 426,629 primary pupils (2014), female literacy above the total (2017) and
4,497.6 female teachers -- withheld as a whole.
"""
from __future__ import annotations

import json

import pandas as pd

SURVEY = "Liberia Education Statistics (MoE Annual School Census, LISGIS)"
_LEVEL = {"ECE": ("pre_primary", "early childhood education"), "PRIMARY": ("primary", "primary"),
          "Primary": ("primary", "primary"), "JSE": ("lower_secondary", "junior secondary"),
          "SSE": ("upper_secondary", "senior secondary")}
_SEX = {"Female": "female", "Male": "male", "Total": "total"}


def _rec(ay, topic, level, pop, sex, measure, value, unit):
    return {
        "survey": SURVEY, "survey_type": "admin", "data_owner": "nso",
        "topic": topic, "level": level, "category": "Total", "population": pop,
        "sex": sex, "age_group": "Total", "breakdown": "total", "breakdown_label": "Total",
        "characteristic": "Total", "geography": "Total country", "locality": "all",
        "period": ay[:4], "reference_period": ay, "frequency": "annual",
        "measure": measure, "value": value, "unit": unit,
        "base_n": "", "flag": "", "table_ref": "Liberia Education Statistics 2020-2021-2022 (MoE ASC)",
        "series_code": "",
    }


def parse(local_path: str) -> pd.DataFrame:
    d = json.load(open(local_path, encoding="utf-8"))
    r = pd.DataFrame(d["rows"])
    n = r[r["geography_level"] == "national"].copy()
    n["ownership"] = n["ownership"].fillna("")
    n = n[n["ownership"] == ""]
    out = []

    def one(**kw):
        m = n
        for k, v in kw.items():
            m = m[m[k].isna()] if v is None else m[m[k] == v]
        vals = sorted(set(m["value"].dropna()))
        if len(vals) != 1:
            raise ValueError(f"{kw}: {vals}")
        return float(vals[0])

    ay = "2021-22"
    for lvl in ("ECE", "PRIMARY", "JSE", "SSE"):
        level, name = _LEVEL[lvl]
        e = {s: one(indicator="enrollment", education_level=lvl, gender=s, year=ay) for s in _SEX}
        if e["Female"] + e["Male"] != e["Total"]:
            raise ValueError(f"{lvl}: F + M != T")
        pop_age = {s: one(indicator="school-age population", education_level=lvl, gender=s, year=ay) for s in _SEX}
        for s, sx in _SEX.items():
            out.append(_rec(ay, "enrolment", level, f"Students enrolled in {name}", sx, "count",
                            int(e[s]), "persons"))
            ger = one(indicator="gross enrollment rate", education_level=lvl, gender=s, year=ay)
            if abs(100 * e[s] / pop_age[s] - ger) > 0.1:
                raise ValueError(f"{lvl} {s}: GER {ger} vs {100 * e[s] / pop_age[s]:.1f}")
            out.append(_rec(ay, "gross_enrolment_ratio", level, f"Population of official {name} school age",
                            sx, "rate", ger, "percent"))
        lv2 = "Primary" if lvl == "PRIMARY" else lvl
        out.append(_rec(ay, "net_enrolment_ratio", level, f"Population of official {name} school age", "total",
                        "rate", one(indicator="net enrollment ratio", education_level=lv2, year=ay), "percent"))
        out.append(_rec(ay, "pupil_teacher_ratio", level, f"Students per teacher, {name}", "total", "ratio",
                        one(indicator="student-teacher ratio", education_level=lv2, year=ay), "ratio"))
        out.append(_rec(ay, "pupil_trained_teacher_ratio", level, f"Students per qualified teacher, {name}",
                        "total", "ratio",
                        one(indicator="student-qualified-teacher ratio", education_level=lv2, year=ay), "ratio"))
        out.append(_rec(ay, "gender_parity_index", level, f"Gender parity index, {name}", "total", "index",
                        one(indicator="gender parity index", education_level=lv2, year=ay), "index"))
        out.append(_rec(ay, "pupils_per_classroom", level, f"Students per classroom, {name}", "total", "ratio",
                        one(indicator="student-classroom ratio", education_level=lv2, year=ay), "ratio"))
    # trend: national students by level, no sex, 2015-16 / 2019-20 / 2020-21
    tr = n[(n["indicator"] == "students") & n["gender"].isna() & n["sub_level"].isna()
           & (n["unit"] == "people")]
    for lvl in ("ECE", "PRIMARY", "JSE", "SSE"):
        level, name = _LEVEL[lvl]
        for yr in ("2015", "2019", "2020"):
            m = tr[(tr["education_level"] == lvl) & tr["year"].astype(str).str.startswith(yr)]
            vals = sorted(set(m["value"].dropna()))
            if len(vals) != 1:
                raise ValueError(f"trend {lvl} {yr}: {vals}")
            ref = {"2015": "2015-16", "2019": "2019-20", "2020": "2020-21"}[yr]
            out.append(_rec(ref, "enrolment", level, f"Students enrolled in {name}", "total", "count",
                            int(vals[0]), "persons"))
    return pd.DataFrame(out)


PARSERS = {"liberia_asc_2021_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Liberia/liberia_moe_asc_2021_22_lisgis.json"
CHECKS = {
    ("enrolment", "primary", "Students enrolled in primary", "total", "Total", "2021"): 574544,
    ("enrolment", "primary", "Students enrolled in primary", "total", "Total", "2015"): 655049,
    ("gross_enrolment_ratio", "primary", "Population of official primary school age", "total", "Total", "2021"): 76.0,
    ("net_enrolment_ratio", "upper_secondary", "Population of official senior secondary school age",
     "total", "Total", "2021"): 17.1,
}
