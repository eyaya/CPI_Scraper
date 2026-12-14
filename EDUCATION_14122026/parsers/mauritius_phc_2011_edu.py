"""Mauritius 2011 Housing and Population Census, Thematic Report Volume III
"Educational Characteristics" -- tables workbook HPC_TR_Vol3_Educational_Yr11.xls
(Statistics Mauritius) -> education rows. Census 2011 -> period 2011.

Mirrors mauritius_phc_2022_edu (same survey label pattern "Mauritius HPC <year>",
same population wording, same area / age layout: Republic of Mauritius = "Total
country", Island of Mauritius / Island of Rodrigues = region cut, every age row
a breakdown "age" within its area; area totals age_group "2+" / "10+"):
  Table E3   population aged 2+ by school attendance -- the 2022 labels "Now
             attending", "Attended in the past", "Never attended & child not
             yet at school", plus 2011's own "Not stated" column; sexes as
             column groups;
  Table E5   population aged 2+ by educational attainment (10 categories +
             Total), sexes as row blocks; labels as printed in 2011, written
             like 2022's where the category is the same ("Upper secondary:
             Passed SC or equivalent", "... Passed HSC or equivalent");
  Table E2a  population aged 10+ by literacy (Literate / Illiterate / Not
             stated + Total) -> literacy_status (2022's volume has no such table).
A "-" cell is printed for nil and read as 0. Every row's categories are
checked to sum to its printed Total.
NOT READ: E1 / E2 (languages read and written), E1a (literacy by district --
a sub-national cut of E2a), E4 (not attending by locality), E6-E12 (fields of
study).
"""
from __future__ import annotations

import re

import pandas as pd

SURVEY = "Mauritius HPC 2011"
PERIOD = "2011"
_AREAS = {"REPUBLIC OF MAURITIUS": "Total country", "ISLAND OF MAURITIUS": "Island of Mauritius",
          "ISLAND OF RODRIGUES": "Island of Rodrigues"}
_POP2 = "Resident population 2 years of age and over"
_POP10 = "Resident population 10 years of age and over"
_E3_CATS = ("Total", "Now attending", "Attended in the past", "Never attended & child not yet at school",
            "Not stated")
_E5_CATS = (
    "Total",
    "Nil & pre-primary",
    "Primary: Std I-VI but not passed CPE",
    "Primary: Passed CPE",
    "Lower secondary: Forms I-III Academic",
    "Lower secondary: Forms I-III Pre-Vocational",
    "Upper secondary: Forms IV-V but not passed SC",
    "Upper secondary: Passed SC or equivalent",
    "Upper secondary: Passed HSC or equivalent",
    "University degree or equivalent",
    "Not stated",
)
_E2A_CATS = ("Total", "Literate", "Illiterate", "Not stated")
_SEXB = {"Both sexes": "total", "Male": "male", "Female": "female"}


def _label(v):
    s = re.sub(r"[.\s]+$", "", str(v)).strip()
    s = re.sub(r"\s*\.\s*(\.\s*)+", "", s).strip()
    return re.sub(r"\s*-\s*", "-", s)


def _num(v):
    if pd.isna(v):
        return None
    s = str(v).strip()
    if s in ("-", "–"):
        return 0
    if re.fullmatch(r"\d+(\.0+)?", s):
        return int(float(s))
    return None


def _rec(topic, cat, pop, sex, area, age, value, table, total_age):
    geo = _AREAS[area]
    if age in ("All ages", "Total"):
        if geo == "Total country":
            br, bl, ch = "total", "Total", "Total"
        else:
            br, bl, ch = "region", "Island", geo
        ag = total_age
    else:
        br, bl, ch, ag = "age", "Age", age, age
    return {
        "survey": SURVEY, "survey_type": "census", "data_owner": "nso",
        "topic": topic, "level": "all", "category": cat, "population": pop,
        "sex": sex, "age_group": ag, "breakdown": br, "breakdown_label": bl,
        "characteristic": ch, "geography": geo, "locality": "all",
        "period": PERIOD, "reference_period": PERIOD, "frequency": "ad_hoc",
        "measure": "count", "value": value, "unit": "persons",
        "base_n": "", "flag": "", "table_ref": f"Table {table}", "series_code": "",
    }


def _age_ok(lab):
    return lab in ("All ages", "Total") or re.fullmatch(r"\d{1,2}(-\d{1,2})?|\d{2}\+", lab)


def _check(table, area, sex, age, vals):
    if sum(vals[1:]) != vals[0]:
        raise ValueError(f"{table} {area} {sex} {age}: {vals[1:]} sum != {vals[0]}")


def parse(local_path: str) -> pd.DataFrame:
    x = pd.ExcelFile(local_path)
    out = []

    # E3: col 0 label; Both sexes 1-5, Male 6-10, Female 11-15 (Total, Now, Past, Never & CNYS, Not stated)
    d = x.parse("E3", header=None)
    area = None
    for i in range(len(d)):
        lab = _label(d.iat[i, 0]) if pd.notna(d.iat[i, 0]) else ""
        if lab in _AREAS:
            area = lab; continue
        if not area or not _age_ok(lab):
            continue
        vals = [_num(d.iat[i, c]) for c in range(1, 16)]
        if any(v is None for v in vals):
            continue
        for g, sex in enumerate(("total", "male", "female")):
            part = vals[5 * g:5 * g + 5]
            _check("E3", area, sex, lab, part)
            for cat, v in zip(_E3_CATS, part):
                out.append(_rec("school_attendance", cat, _POP2, sex, area, lab, v, "E3", "2+"))

    # E5 / E2a: area heading, then sex heading, then rows
    for sheet, cats, ncol, topic, pop, tage in (("E5", _E5_CATS, 11, "attainment", _POP2, "2+"),
                                                ("E2a", _E2A_CATS, 4, "literacy_status", _POP10, "10+")):
        d = x.parse(sheet, header=None)
        area = sex = None
        for i in range(len(d)):
            lab = _label(d.iat[i, 0]) if pd.notna(d.iat[i, 0]) else ""
            if lab in _AREAS:
                area, sex = lab, None; continue
            if lab in _SEXB:
                sex = _SEXB[lab]; continue
            if not (area and sex) or not _age_ok(lab):
                continue
            vals = [_num(d.iat[i, c]) for c in range(1, 1 + ncol)]
            if any(v is None for v in vals):
                continue
            _check(sheet, area, sex, lab, vals)
            for cat, v in zip(cats, vals):
                out.append(_rec(topic, cat, pop, sex, area, lab, v, sheet, tage))
    df = pd.DataFrame(out)
    key = ["topic", "category", "sex", "geography", "characteristic", "age_group"]
    if df.duplicated(key).any():
        raise ValueError(f"{int(df.duplicated(key).sum())} rows read twice")
    for t, n in (("school_attendance", 3), ("attainment", 3), ("literacy_status", 3)):
        if df.loc[df.topic == t, "geography"].nunique() != n:
            raise ValueError(f"{t}: areas {sorted(df.loc[df.topic == t, 'geography'].unique())}")
    return df


PARSERS = {"mauritius_phc_2011_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Mauritius/mauritius_hpc_2011_vol3_education.xls"
CHECKS = {
    ("school_attendance", "all", _POP2, "total", "Total"): 1209680,
    ("school_attendance", "all", _POP2, "total", "Now attending"): 309794,
    ("school_attendance", "all", _POP2, "female", "Never attended & child not yet at school"): 47796,
    ("attainment", "all", _POP2, "total", "Upper secondary: Passed SC or equivalent"): 180502,
    ("attainment", "all", _POP2, "total", "University degree or equivalent"): 45641,
    ("literacy_status", "all", _POP10, "total", "Literate"): 957683,
}
