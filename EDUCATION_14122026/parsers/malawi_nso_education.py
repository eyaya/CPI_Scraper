"""Malawi NSO 2018 census — education (Series C tables).

Two clean tables of the "Series C. Education Tables" workbook share a template:
a geography column, then successive (Total, Male, Female) blocks, each headed by
a characteristic label — a "Total" block plus one block per category.

* C1 — population 5+ by school attendance (Never attended / Ever attended);
* C3 — population 5+ by literacy status (Literate / Illiterate).

Read as `school_attendance` and `literacy_status` topics: one count per
(characteristic, sex, geography), national + region + district. As published.
"""
from __future__ import annotations
import pandas as pd
from openpyxl import load_workbook

_TABLES = {
    "TABLE C1": "school_attendance",
    "TABLE C3": "literacy_status",
}
_SEXES = ("total", "male", "female")


def _num(v):
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v)
    try:
        return float(str(v).replace(",", "").strip())
    except ValueError:
        return None


def _geo(name: str) -> str:
    name = name.strip()
    return "Total country" if name.lower() == "malawi" else name


def _header_blocks(rows, malawi_i):
    """Map each (Total,Male,Female) block's first column -> its characteristic
    label, taken from the nearest non-empty label in the header rows above the
    Malawi data row."""
    # the sub-header row (Total/Male/Female repeated) is the row just above Malawi
    sub_i = malawi_i - 1
    firsts = [c for c in range(1, len(rows[sub_i]))
              if str(rows[sub_i][c]).strip().lower() == "total"]
    blocks = {}
    for c in firsts:
        label = None
        for hr in range(sub_i - 1, malawi_i - 4, -1):   # scan upward
            if hr < 0:
                break
            v = rows[hr][c] if c < len(rows[hr]) else None
            if v and str(v).strip():
                label = str(v).strip()
                break
        blocks[c] = label or "Total"
    return blocks


def _parse_table(ws, topic: str) -> list[dict]:
    rows = list(ws.iter_rows(values_only=True))
    mi = next((i for i, r in enumerate(rows)
               if r and r[0] and str(r[0]).strip().lower() == "malawi"), None)
    if mi is None:
        return []
    blocks = _header_blocks(rows, mi)
    out = []
    for r in rows[mi:]:
        if not r or not r[0] or not str(r[0]).strip():
            continue
        geo = _geo(str(r[0]))
        for first, characteristic in blocks.items():
            for off, sex in enumerate(_SEXES):
                c = first + off
                n = _num(r[c]) if c < len(r) else None
                if n is not None:
                    out.append({
                        "topic": topic, "characteristic": characteristic, "sex": sex,
                        "age_group": "Total", "geography": geo, "locality": "all",
                        "period": "2018", "frequency": "annual", "measure": "count",
                        "value": n, "unit": "persons", "series_code": "MPHC2018",
                    })
    return out


def parse(local_path: str) -> pd.DataFrame:
    wb = load_workbook(local_path, read_only=True, data_only=True)
    rows = []
    for sheet, topic in _TABLES.items():
        if sheet in wb.sheetnames:
            rows += _parse_table(wb[sheet], topic)
    df = pd.DataFrame(rows)
    if df.empty:
        raise ValueError("malawi_nso_education: no rows parsed")
    return df.drop_duplicates(["topic", "characteristic", "sex", "geography", "period"])
