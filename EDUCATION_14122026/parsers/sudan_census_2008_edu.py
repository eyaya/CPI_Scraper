"""Sudan 5th Population and Housing Census 2008 (CBS Sudan), education tables
-> education rows (round "Sudan Census 2008", period 2008, census counts).

Same archive the labour indicator retains (indicators/labour/source_data/
Sudan/CBS_Sudan_Census2008_Tables.zip, CBS's own workbooks), read in place
with `unzip: false`; members Census _Tables/Education/ED1_Sudan.xls and
ED3_Sudan.xls.

THE CENSUS PREDATES THE 2011 SECESSION. As in the labour indicator, only the
"Northern Sudan" block (today's Sudan) is national here, and only the 15
northern states are read; "All Sudan" and the southern block are not.
  ED1  population 6+ by literacy (literate / illiterate / not stated + total),
       by age group and sex -- Northern Sudan by residence (total / urban /
       rural / nomad), each northern state (all ages, total residence)
  ED3  population 6+ by school attendance (currently attending / previously
       attended / never attended / not stated + total), by single age 6-19,
       20-24, 25+ and sex -- Northern Sudan by residence
Values are weighted census estimates stored with decimals; kept to 6 places
(as the labour indicator keeps them). Checks: categories sum to the printed
total on every row (to 0.01%), the 15 states sum to the Northern Sudan block.
NOT READ: ED2 (same attendance counts in five-year groups), ED4 (state by
single age), ED5 (attainment -- multi-row header with level codes not
reliably attributable to its columns).
"""
from __future__ import annotations

import io
import re
import zipfile

import pandas as pd

from indicators.education.parsers import _eaf_edu as E

SURVEY, PERIOD = "Sudan Census 2008", "2008"
_DIR = "Census _Tables/Education/"
_NAT = "Northern Sudan"
_STATES = ("Northern", "Nahr El Nil", "Red Sea", "Kassala", "Al Gedarif", "Khartoum", "Al Gezira",
           "White Nile", "Sinnar", "Blue Nile", "North Kordofan", "South Kordofan", "North Darfur",
           "West Darfur", "South Darfur")
_LIT = ("Total", "Literate", "Illiterate", "Not stated")
_ATT = ("Total", "Currently attending", "Previously attended", "Never attended", "Not stated")
_POP = "Population 6 years and over (Northern Sudan, census before the 2011 secession)"
_RES = {"Urban": "urban", "Rural": "rural", "Nomad": "other"}


def _sheet(zf, member, sheet):
    return pd.read_excel(io.BytesIO(zf.read(_DIR + member)), sheet_name=sheet, header=None)


def _blocks(d, names):
    """{(area, residence): [(age label, [values])]} for the named areas."""
    out, area, res = {}, None, None
    for i in range(len(d)):
        a, r, age = d.iat[i, 0], d.iat[i, 1], d.iat[i, 2]
        if pd.notna(a) and str(a).strip():
            area = str(a).strip()
        if pd.notna(r) and str(r).strip():
            res = str(r).strip()
        if area not in names or pd.isna(age):
            continue
        vals = [d.iat[i, c] for c in range(3, d.shape[1])]
        vals = [float(v) for v in vals if pd.notna(v) and re.fullmatch(r"-?[\d.]+(e[+-]?\d+)?", str(v))]
        out.setdefault((area, res), []).append((str(age).strip(), vals))
    return out


def _age(label):
    l = re.sub(r"\s*-\s*", "-", label)
    if l.startswith("Total"):
        return "6+", True
    return l.replace(" and over", "+"), False


def _emit(rows, topic, cats, area, res, age_lab, vals, table):
    k = len(cats)
    if len(vals) != 3 * k:
        raise ValueError(f"{table} {area} {res} {age_lab}: {len(vals)} values")
    age, total_age = _age(age_lab)
    for s, sex in enumerate(("total", "male", "female")):
        part = vals[k * s:k * s + k]
        if abs(sum(part[1:]) - part[0]) > max(1.0, 1e-4 * part[0]):
            raise ValueError(f"{table} {area} {res} {age_lab} {sex}: categories != total")
        for cat, v in zip(cats, part):
            if area == _NAT:
                geo = "Total country"
            else:
                geo = area
            if res != "Total":
                kw = dict(breakdown="residence", blabel="Urban / Rural / Nomad", char=res,
                          locality=_RES[res], geo=geo)
                if not total_age:
                    continue                      # residence cut: all-ages rows only
            elif not total_age:
                kw = dict(breakdown="age", blabel="Age group", char=age, geo=geo)
            else:
                kw = dict(geo=geo, blabel="State") if geo != "Total country" else {}
            rows.append(E.rec(SURVEY, topic, "all", cat, sex, PERIOD, PERIOD, "count",
                              round(v, 6), "persons", table, survey_type="census", category=cat,
                              age=age if not total_age else "6+", frequency="ad_hoc", **kw)
                        | {"population": _POP})


def parse(local_path: str) -> pd.DataFrame:
    zf = zipfile.ZipFile(local_path)
    rows = []
    reg = _blocks(_sheet(zf, "ED1_Sudan.xls", "Region"), {_NAT})
    for (area, res), lst in reg.items():
        for age_lab, vals in lst:
            _emit(rows, "literacy_status", _LIT, area, res, age_lab, vals, "ED1 (Region)")
    st = _blocks(_sheet(zf, "ED1_Sudan.xls", "State"), set(_STATES))
    nat_tot = next(v for a, v in reg[(_NAT, "Total")] if a.startswith("Total"))
    sums = [0.0] * 12
    for area in _STATES:
        lst = st.get((area, "Total"))
        if not lst:
            raise ValueError(f"ED1 state {area} missing")
        age_lab, vals = lst[0]
        if not age_lab.startswith("Total"):
            raise ValueError(f"ED1 state {area}: first row {age_lab}")
        sums = [a + b for a, b in zip(sums, vals)]
        for s, sex in enumerate(("total", "male", "female")):
            for cat, v in zip(_LIT, vals[4 * s:4 * s + 4]):
                rows.append(E.rec(SURVEY, "literacy_status", "all", cat, sex, PERIOD, PERIOD, "count",
                                  round(v, 6), "persons", "ED1 (State)", survey_type="census",
                                  category=cat, age="6+", frequency="ad_hoc", geo=area, blabel="State")
                            | {"population": _POP})
    if abs(sums[0] - nat_tot[0]) > 1e-3 * nat_tot[0]:
        raise ValueError(f"ED1: states {sums[0]} != Northern Sudan {nat_tot[0]}")
    reg = _blocks(_sheet(zf, "ED3_Sudan.xls", "Region"), {_NAT})
    for (area, res), lst in reg.items():
        for age_lab, vals in lst:
            _emit(rows, "school_attendance", _ATT, area, res, age_lab, vals, "ED3 (Region)")
    return pd.DataFrame(rows)


PARSERS = {"sudan_census_2008_edu": parse}
SOURCE_FILE = "indicators/labour/source_data/Sudan/CBS_Sudan_Census2008_Tables.zip"
CHECKS = {
    ("literacy_status", "all", _POP, "total", "Total"): 24965967.175616,
    ("literacy_status", "all", _POP, "total", "Literate"): 14273638.232498,
    ("school_attendance", "all", _POP, "total", "Currently attending"): 6795790.722106,
}
