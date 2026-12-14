"""Shared reader for Cabo Verde INE "Estatísticas das famílias e condições de
vida" workbooks of the Inquérito Multiobjectivo Contínuo (IMC) -- helper, not
a round.

INE (the NSO) runs the IMC every year and publishes, per edition, a
"Principais Quadros" workbook. Every edition from 2015 prints the same
literacy table (Tabela 9: taxa de alfabetização of the population 15+ and the
youth 15-24, by sex, for CABO VERDE, Urbano / Rural and the 22 concelhos);
2017-2019 add the evolution tables 2012-<year> (Tabelas 10 / 11); 2025 adds
SDG 4 evolution tables 2022-2025 (completion, Tabelas 13.2-13.5; out of
school, Tabelas 14.2-14.4).

Rows: CABO VERDE -> national; Urbano / Rural -> residence cut; every label
after the CONCELHO(S) heading -> concelho (region cut, geography = concelho).
Values are taken AS DISPLAYED: the cells store full-precision floats but show
one decimal ("0.0" / "###0.0"); "General" cells are taken as stored.
Each survey year is its own round ("Cabo Verde IMC <year>", survey_type
household_survey, data_owner nso). A figure printed for a year in a LATER
edition's evolution table is emitted only for years that have no edition of
their own in this collection (2012-2014 from IMC 2019; 2023 from IMC 2025).
"""
from __future__ import annotations

import os
import re

import pandas as pd

SEXES = {"total": "total", "ambos os sexos": "total", "masculino": "male", "feminino": "female"}


class Book:
    """Displayed-value access to an .xls (xlrd) or .xlsx (openpyxl) workbook."""

    def __init__(self, path):
        self.xlsx = os.path.splitext(path)[1].lower() == ".xlsx"
        if self.xlsx:
            import openpyxl
            self.wb = openpyxl.load_workbook(path, data_only=True)
            self.names = self.wb.sheetnames
        else:
            import xlrd
            self.wb = xlrd.open_workbook(path, formatting_info=True)
            self.names = self.wb.sheet_names()

    def grid(self, name):
        """List of rows; each cell (value, decimals-or-None)."""
        out = []
        if self.xlsx:
            ws = self.wb[name]
            for row in ws.iter_rows():
                out.append([(c.value, _dec(c.number_format)) for c in row])
        else:
            sh = self.wb.sheet_by_name(name)
            b = self.wb
            for r in range(sh.nrows):
                out.append([(sh.cell_value(r, c),
                             _dec(b.format_map[b.xf_list[sh.cell_xf_index(r, c)].format_key].format_str))
                            for c in range(sh.ncols)])
        return out

    def sheet(self, *candidates):
        for c in candidates:
            if c in self.names:
                return c
        raise ValueError(f"none of {candidates} in workbook")


def _dec(fmt):
    first = str(fmt or "").split(";")[0].strip().lower()
    if first in ("general", "@", ""):
        return None
    m = re.search(r"\.(0+)", first)
    return len(m.group(1)) if m else 0


def shown(cell):
    v, d = cell
    if v is None or (isinstance(v, str) and not v.strip()):
        return None
    if isinstance(v, str):
        try:
            v = float(v.replace(",", "."))
        except ValueError:
            return None
    v = float(v)
    return round(v, d) if d is not None else round(v, 6)


def text(cell):
    v = cell[0]
    return "" if v is None else str(v).strip()


def geo_rows(g):
    """[(kind, label, row_index)] for national / residence / concelho rows."""
    lab_col = None
    for r, row in enumerate(g):
        for c, cell in enumerate(row[:4]):
            if text(cell).upper() == "CABO VERDE":
                lab_col, start = c, r
                break
        if lab_col is not None:
            break
    if lab_col is None:
        raise ValueError("CABO VERDE row not found")
    out, kind = [("national", "CABO VERDE", start)], None
    for r in range(start + 1, len(g)):
        lab = text(g[r][lab_col]) if lab_col < len(g[r]) else ""
        if not lab:
            continue
        up = lab.upper()
        if up.startswith("FONTE") or up.startswith("NOTA"):
            break
        if up.startswith("MEIO"):
            kind = "residence"
            continue
        if up.startswith("CONCELHO"):
            kind = "concelho"
            continue
        if kind == "residence" and lab in ("Urbano", "Rural"):
            out.append(("residence", lab, r))
        elif kind == "concelho":
            out.append(("concelho", lab, r))
    return out, lab_col


def header_cols(g, lab_col):
    """Columns -> (block_label, sex) from the sex header row and the row(s) above."""
    for r, row in enumerate(g[:12]):
        sx = {c: SEXES[text(cell).lower()] for c, cell in enumerate(row) if text(cell).lower() in SEXES}
        if len(sx) >= 3:
            cols, block = {}, ""
            above = g[r - 1] if r else []
            for c in range(len(row)):
                if c < len(above) and text(above[c]):
                    block = text(above[c])
                if c in sx:
                    cols[c] = (block, sx[c])
            return r, cols
    raise ValueError("sex header row not found")


def rec(year, topic, level, pop, age, sex, kind, label, value, table, edition):
    br = {"national": "total", "residence": "residence", "concelho": "region"}[kind]
    return {
        "survey": f"Cabo Verde IMC {year}", "survey_type": "household_survey", "data_owner": "nso",
        "topic": topic, "level": level, "category": "Total", "population": pop,
        "sex": sex, "age_group": age, "breakdown": br,
        "breakdown_label": {"total": "Total", "residence": "Meio de residência",
                            "region": "Concelho"}[br],
        "characteristic": "Total" if br == "total" else label,
        "geography": label if br == "region" else "Total country",
        "locality": {"Urbano": "urban", "Rural": "rural"}.get(label, "all") if br == "residence" else "all",
        "period": str(year), "reference_period": str(year), "frequency": "annual",
        "measure": "rate", "value": value, "unit": "percent",
        "base_n": "", "flag": "", "table_ref": f"{table} (IMC {edition} workbook)", "series_code": "",
    }


LIT = {"15": ("Population aged 15 and over", "15+"), "15-24": ("Population aged 15-24", "15-24")}


def literacy_t9(book, year):
    """Tabela 9: literacy 15+ (first block) and 15-24 (second block)."""
    name = book.sheet("TAB_9", "Tx. Alfabetização, 15+ e 15-24")
    g = book.grid(name)
    rows, lab_col = geo_rows(g)
    hr, cols = header_cols(g, lab_col)
    blocks = sorted({b for b, _ in cols.values()})
    out = []
    for c, (block, sex) in cols.items():
        key = "15-24" if "15-24" in block else "15" if "15 anos" in block else None
        if key is None:
            raise ValueError(f"T9 block {block!r}")
        pop, age = LIT[key]
        for kind, label, r in rows:
            v = shown(g[r][c]) if c < len(g[r]) else None
            if v is not None:
                out.append(rec(year, "literacy_rate", "all", pop, age, sex, kind, label, v,
                               "Tabela 9", year))
    if len(blocks) != 2:
        raise ValueError(f"T9 blocks {blocks}")
    return out


def evolution(book, sheet, years_wanted, topic, level, pop, age, edition, table):
    """An evolution table: a year row above the sex row; emit only years_wanted."""
    g = book.grid(sheet)
    rows, lab_col = geo_rows(g)
    hr, cols = header_cols(g, lab_col)
    out = []
    for c, (block, sex) in cols.items():
        m = re.search(r"(20\d\d)", block)
        if not m or m.group(1) not in years_wanted:
            continue
        for kind, label, r in rows:
            v = shown(g[r][c]) if c < len(g[r]) else None
            if v is not None:
                out.append(rec(m.group(1), topic, level, pop, age, sex, kind, label, v, table, edition))
    return out


def frame(rows):
    df = pd.DataFrame(rows)
    if df.empty:
        raise ValueError("no rows")
    return df
