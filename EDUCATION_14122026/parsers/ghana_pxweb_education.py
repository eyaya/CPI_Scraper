"""Parser for Ghana GSS StatsBank education (PxWeb, Tier 1).

Input is the list of saved json-stat2 tables, each tagged with its `topic`
(attainment, school_attendance, current_attendance, literacy_status). All are
count-by-characteristic tables with the common census skeleton; the characteristic
variable is auto-detected as the one dimension not shared by the common census
dimensions. Locality labels vary in capitalisation across GSS tables, so we match
them case-insensitively.
"""
from __future__ import annotations
import json
import os
import pandas as pd

_COMMON = {"Geographic_Area", "Locality", "Age", "Sex", "Education"}
_SEX = {"Both sexes": "total", "Male": "male", "Female": "female"}
_LOCALITY = {"all locality types": "all", "rural": "rural", "urban": "urban"}


def _decode_coords(flat: int, sizes: list[int]) -> list[int]:
    coords = []
    for i in range(len(sizes)):
        stride = 1
        for s in sizes[i + 1:]:
            stride *= s
        coords.append(flat // stride % sizes[i])
    return coords


def _parse_table(path: str, topic: str) -> list[dict]:
    with open(path, "r", encoding="utf-8") as f:
        d = json.load(f)
    dims, sizes, values = d["id"], d["size"], d["value"]

    char_vars = [dim for dim in dims if dim not in _COMMON]
    if len(char_vars) != 1:
        raise ValueError(f"{os.path.basename(path)}: expected one characteristic "
                         f"variable, found {char_vars}")
    char_var = char_vars[0]
    has_sex, has_age = "Sex" in dims, "Age" in dims
    series_code = os.path.basename(path)

    pos2code = {}
    for dim in dims:
        cat = d["dimension"][dim]["category"]
        pos2code[dim] = {p: c for c, p in cat["index"].items()}

    items = values.items() if isinstance(values, dict) else enumerate(values)
    rows = []
    for flat, val in items:
        if val is None:
            continue
        coords = _decode_coords(int(flat), sizes)
        codes = {dim: pos2code[dim][coords[i]] for i, dim in enumerate(dims)}

        area = str(codes["Geographic_Area"]).strip()
        geography = "Total country" if area == "Ghana" else area
        sex = _SEX.get(str(codes["Sex"]).strip(), "total") if has_sex else "total"
        if has_age:
            age = str(codes["Age"]).strip()
            age_group = "Total" if age in ("All ages", "Total") else age
        else:
            age_group = "Total"
        locality = _LOCALITY.get(str(codes.get("Locality", "")).strip().lower(), "all")

        rows.append({
            "topic": topic, "characteristic": str(codes[char_var]).strip(),
            "sex": sex, "age_group": age_group, "geography": geography,
            "locality": locality, "period": "2021", "frequency": "annual",
            "measure": "count", "value": float(val), "unit": "persons",
            "series_code": series_code,
        })
    return rows


def parse(tables: list[dict]) -> pd.DataFrame:
    rows = []
    for t in tables:
        rows.extend(_parse_table(t["path"], t["topic"]))
    if not rows:
        raise ValueError("ghana_pxweb_education: no rows decoded")
    return pd.DataFrame.from_records(rows)
