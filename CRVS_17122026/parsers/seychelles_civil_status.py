"""Seychelles: registered live births and deaths, from the Statistical Abstract 2024 workbook (NBS /
Civil Status Office). Births by sex and status of birth since 1971, by month of registration since
1998, by district of the mother's residence since 2002; deaths since 1960, by sex and age since 1987,
by cause since 2009 (persons aged 5 and over). Hidden columns hold the earlier years."""
import re

import openpyxl

from ._admin import BIRTHS, CAUSE, DEATHS, INFANT, Table, add_up

SOURCE_FILE = "indicators/education/source_data/Seychelles/seychelles_statistical_abstract_2024.xlsx"
CHECKS = {(BIRTHS, "1971"): 1837, (BIRTHS, "2022"): 1569, (BIRTHS, "2023"): 1553, (DEATHS, "2022"): 941,
          (DEATHS, "1974"): 496}
SURVEY = "Seychelles Statistical Abstract 2024"
_KNOWN = set()
_LATE = "registration"


def _n(v):
    if isinstance(v, str):
        v = v.strip().replace(",", "")
        v = float(v) if re.fullmatch(r"\d+(\.\d+)?", v) else None
    return None if v is None else int(v)


def _year(v):
    m = re.search(r"(?<!\d)(19[6-9]\d|20[0-2]\d)(?!\d)", str(v if v is not None else ""))
    return int(m[1]) if m else None


def _grid(ws):
    return [list(r) for r in ws.iter_rows(values_only=True)]


def _table(ref, basis, **kw):
    return Table(SURVEY, ref, basis, data_owner="nso", **kw)


def parse(path):
    wb = openpyxl.load_workbook(path, data_only=True)
    out = []

    # PV.03 vital events: the long annual series of births and deaths
    t = _table( "PV.03.00", _LATE)
    births, deaths = {}, {}
    infants = {}
    for r in _grid(wb["PV.03.00."]):
        y = _year(r[0])
        if y and _n(r[2]) and _n(r[4]) and str(r[0]).strip().startswith(str(y)):
            births.setdefault(y, _n(r[2]))
            deaths.setdefault(y, _n(r[4]))
            infants.setdefault(y, _n(r[6]))
    # PV.05 births by sex and status; its total is the registered figure where both tables cover a year
    s = _table( "PV.05.00", _LATE)
    by_sex = {}
    for r in _grid(wb["PV.05.00._PV.06.00."])[7:]:
        y = _year(r[0])
        if not y or _n(r[3]) is None:
            if by_sex and str(r[0] or "").startswith("Source"):
                break
            continue
        m, f, b, nup, ack, oth = (_n(v) for v in r[1:7])
        flag = add_up(f"PV.05 {y} sex", [m, f], b, _KNOWN) or add_up(f"PV.05 {y} status", [nup, ack, oth], b, _KNOWN)
        by_sex[y] = b
        for sex, v in (("male", m), ("female", f), ("total", b)):
            s.add(BIRTHS, y, v, sex=sex, flag=flag)
        for c, v in (("Nuptial", nup), ("Ex-nuptial, acknowledged", ack), ("Ex-nuptial, other", oth)):
            s.add(BIRTHS, y, v, category=c, flag=flag)
    for y, v in births.items():
        if y not in by_sex:
            t.add(BIRTHS, y, v)
    for y, v in deaths.items():
        # 2019 prints 808 births, 403 deaths and 13 infant deaths beside rates that imply 1,605, 795 and 27
        # (the bureau's Population and Vital Statistics figures): a half-year count in the annual row
        flag = "misprint in the source: a half-year count in the annual row" if y == 2019 and v == 403 else ""
        t.add(DEATHS, y, v, flag=flag)
        t.add(INFANT, y, infants[y], flag=flag)
    out += t.rows + s.rows

    # PV.04 births by month of registration
    t = _table( "PV.04.00", _LATE, breakdown="month", breakdown_label="Month of registration")
    g = _grid(wb["PV.04.00."])
    head = next(i for i, r in enumerate(g) if str(r[0]).startswith("Month"))
    total = next(r for r in g if str(r[0]).strip() == "TOTAL")
    months = [r for r in g[head + 1:] if str(r[0]).strip() in _MONTHS][:12]
    for c, y in enumerate(g[head]):
        if c and _year(y):
            vals = [_n(r[c]) for r in months]
            flag = add_up(f"PV.04 {_year(y)}", vals, _n(total[c]), _KNOWN)
            for r, v in zip(months, vals):
                t.add(BIRTHS, _year(y), v, characteristic=str(r[0]).strip(), flag=flag)
    out += t.rows

    # PV.07.03 births by district of residence of the mother
    t = _table( "PV.07.03", _LATE)
    g = _grid(wb["PV.07.03."])
    head = next(i for i, r in enumerate(g) if str(r[0]).strip() == "Districts")
    end = next(i for i in range(head, len(g)) if str(g[i][0]).strip().lower() == "total")
    year = None
    for c in range(1, len(g[head])):
        year = _year(g[head][c]) or year
        kind = str(g[head + 1][c] or g[head][c] or "").strip().lower()
        sex = {"female": "female", "male": "male", "total": "total"}.get(kind)
        if not sex or year is None:
            continue
        cells = [(str(r[0]).strip(), _n(r[c])) for r in g[head + 2:end] if r[0]]
        if all(v is None for _, v in cells):
            continue
        flag = add_up(f"PV.07.03 {year} {sex}", [v or 0 for _, v in cells], _n(g[end][c]), _KNOWN)
        for name, v in cells:
            name = re.sub(r"\s*\(\d+\)$|\s+(?=\s)", "", name)
            t.add(BIRTHS, year, v, sex=sex, flag=flag, **t.place(name, "District of residence of mother"))
    out += t.rows

    # PV.09.01 deaths by sex and age
    t = _table( "PV.09.01", _LATE, breakdown="age", breakdown_label="Age group")
    g = _grid(wb["PV.09.01."])
    head = next(i for i, r in enumerate(g) if sum(_year(v) is not None for v in r) > 5)
    end = next(i for i in range(head, len(g)) if str(g[i][0]).strip() == "TOTAL")
    ages = [i for i in range(head + 1, end) if re.match(r"\s*(Under 1|\d)", str(g[i][0] or ""))]
    year = None
    nsex = _table( "PV.09.01", _LATE)
    for c in range(1, len(g[head])):
        year = _year(g[head][c]) or year
        sex = next((k for i in range(head, ages[0]) for k in ("female", "male")
                    if str(g[i][c] or "").strip().lower().startswith(k)), None)
        vals = [_n(g[i][c]) for i in ages]
        if not sex or year is None or all(v is None for v in vals):
            continue
        flag = add_up(f"PV.09.01 {year} {sex}", [v or 0 for v in vals], _n(g[end][c]), _KNOWN)
        nsex.add(DEATHS, year, _n(g[end][c]), sex=sex, flag=flag)
        for i, v in zip(ages, vals):
            lab = re.sub(r"\s*-\s*", "-", str(g[i][0]).strip())
            t.add(DEATHS, year, v, sex=sex, flag=flag, age_group=lab, characteristic=lab)
    out += nsex.rows + t.rows

    # PV.10.01 deaths by cause, persons aged 5 and over
    t = _table( "PV.10.01", _LATE, age_group="5+", population="Deaths, persons aged 5 years and above")
    g = _grid(wb["PV.10.01."])
    head = next(i for i, r in enumerate(g) if sum(_year(v) is not None for v in r) > 5)
    end = next(i for i in range(head, len(g)) if str(g[i][0]).strip() == "Total")
    year = None
    for c in range(2, len(g[head])):
        year = _year(g[head][c]) or year
        sex = {"m": "male", "f": "female"}.get(str(g[head + 1][c] or "").strip().lower()[:1])
        cells = [(re.sub(r"\s+", " ", str(r[1])).strip(), _n(r[c])) for r in g[head + 2:end] if r[1]]
        if not sex or year is None or all(v is None for _, v in cells):
            continue
        flag = add_up(f"PV.10.01 {year} {sex}", [v or 0 for _, v in cells], _n(g[end][c]), _KNOWN)
        for name, v in cells:
            t.add(CAUSE, year, v, sex=sex, flag=flag, category=name)
    out += t.rows
    t.rows = out
    return t.frame()


_MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
           "November", "December")
PARSERS = {"seychelles_civil_status": parse}
