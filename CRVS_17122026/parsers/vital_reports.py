"""Vital statistics reports of national statistical offices and civil registries: the headline tables
(events registered, completeness, by sex and by first-level area), one function per report.

WHICH EVENTS A COUNT COVERS differs by report and is kept apart in `time_basis` and `population`:
"registration" counts everything entered in the year, however old (Zimbabwe 2023: 627,190 births);
"occurrence" counts events of the year that were registered (134,597). Completeness is always the
publisher's own figure. Marriages, divorces, causes of death and deaths by age of the same reports are read
by `_events.py` and added to each parser below. Mothers' characteristics are not read.
"""
from __future__ import annotations

import re

import pandas as pd

from . import _events
from ._admin import BIRTH_COV, BIRTHS, DEATH_COV, DEATHS, INFANT, STILL, Table, add_up, between, lines

REG, OCC, NS = "registration", "occurrence", "not_stated"
MF, FM = ("male", "female", "total"), ("female", "male", "total")
_D = "indicators/crvs/source_data/"
_COV = dict(measure="share", unit="percent")


def _text(path, page):
    import pymupdf
    with pymupdf.open(path) as doc:
        return re.sub(r"[ \xa0]+", " ", doc[page - 1].get_text())


def _line(ls, label, n):
    """Cells of the one line whose label matches and that carries n figures."""
    hit = [l.cells for l in ls if re.search(label, l.label) and len(l.cells) == n]
    if not hit:
        raise ValueError(f"no line {label!r} with {n} figures")
    return hit[0]


def _by_year(t, topic, ls, label, years, sexes=None, known=(), **kw):
    """A row of figures by year; with `sexes`, the {sex: label} rows that go with the total."""
    tot = _line(ls, label, len(years))
    parts = {s: _line(ls, p, len(years)) for s, p in (sexes or {}).items()}
    for j, y in enumerate(years):
        flag = add_up(f"{t.base['table_ref']} {topic} {y}", [c[j] for c in parts.values()], tot[j], known) if parts else ""
        t.add(topic, y, tot[j], flag=flag, **kw)
        for s, c in parts.items():
            t.add(topic, y, c[j], sex=s, flag=flag, **kw)


def _areas(t, data, total, cols, label, known=(), names=None, outside=()):
    """Sub-national rows. data [(name, cells)], cols {index: (topic, period, kw)}; counts are added up
    against the row named `total`, which is emitted as the national figure."""
    tot = dict(data)[total]
    for k, (topic, y, kw) in cols.items():
        flag = ""
        if kw.get("measure", "count") == "count":
            flag = add_up(f"{t.base['table_ref']} {topic} {y} {kw.get('sex', 'total')}",
                          [c[k] or 0 for n, c in data if n != total], tot[k], known)
        for n, c in data:
            where = {} if n == total else t.place((names or {}).get(n, n), label)
            t.add(topic, y, c[k], flag=flag if n == total else "", **where, **kw)


def _body(ls, n, count, skip=r"^$"):
    out = [(l.label, l.cells) for l in ls if len(l.cells) == n and l.label and not re.search(skip, l.label)]
    if len(out) != count or len({x for x, _ in out}) != count:
        raise ValueError(f"{len(out)} rows read, expected {count}: {[x for x, _ in out]}")
    return out


def _join(*tables):
    t = tables[0]
    t.rows = [r for x in tables for r in x.rows]
    return t.frame()


# ---------------------------------------------------------------------------------------------------
def botswana(path):
    s = "Botswana Vital Statistics Report 2024"
    b = Table(s, "Table 4.0", OCC, data_owner="nso")
    ls = lines(path, 21)
    yrs = list(range(2016, 2025))
    _by_year(b, BIRTHS, ls, r"^Total Number$", yrs, {"male": r"Male Number$", "female": r"^Female Number$"}, _KNOWN)
    i = next(k for k, l in enumerate(ls) if l.text == "Birth")
    if ls[i + 1].label != "Percent" or ls[i + 2].text != "registration":
        raise ValueError("Table 4.0: birth registration row moved")
    for y, v in zip(yrs, ls[i + 1].cells):
        b.add(BIRTH_COV, y, v, **_COV)
    d = Table(s, "Table 6.0", OCC, data_owner="nso")
    ls = lines(path, 40)
    for yrs in (list(range(2014, 2020)), list(range(2020, 2025))):
        _by_year(d, DEATHS, ls, r"^All current deaths", yrs)
        _by_year(d, DEATH_COV, ls, r"^Death registration Percent", yrs, **_COV)
        _by_year(d, INFANT, ls, r"^Infant deaths Number", yrs)
    for p in d.rows:                       # 2016-2021 deaths come from the health ministry (table note 1)
        if 2016 <= int(p["period"]) <= 2021 and p["topic"] != DEATH_COV:
            p["flag"] = "see the table's note on the source of 2016-2021 deaths"
    a = Table(s, "Table D1", OCC, data_owner="nso")
    data = _body(lines(path, 71), 6, 34, skip=r"^Outside the country$")
    data = [(n[:1].upper() + n[1:], c) for n, c in data]
    for k, sex in enumerate(FM):
        add_up(f"Table D1 {sex}", [c[k] or 0 for n, c in data if n != "Total"], dict(data)["Total"][k], _KNOWN)
        for n, c in data:
            if n != "Total" or sex != "total":          # the total is Table 6.0's
                where = {} if n == "Total" else a.place(n, "District of death")
                a.add(DEATHS, 2024, c[k], sex=sex, **where)
    return _join(b, d, a)


def kenya_2023(path):
    s, yrs = "Kenya Vital Statistics Report", list(range(2019, 2024))
    b = Table(s, "Table 4.1", OCC, data_owner="nso")
    ls = lines(path, 62)
    _by_year(b, BIRTHS, ls, r"^Registered$", yrs, {"male": r"^Male$", "female": r"^Female$"}, _KNOWN)
    _by_year(b, BIRTHS, ls, r"^Community Births", yrs, category="Occurred in the community")
    _by_year(b, BIRTHS, ls, r"^Health Facility Births", yrs, category="Occurred in a health facility")
    d = Table(s, "Table 5.1", OCC, data_owner="nso")
    ls = lines(path, 84)
    _by_year(d, DEATHS, ls, r"^Registered$", yrs, {"male": r"^Male$", "female": r"^Female$"}, _KNOWN)
    _by_year(d, DEATHS, ls, r"^Community Deaths", yrs, category="Occurred in the community")
    _by_year(d, DEATHS, ls, r"^Health Institution Deaths", yrs, category="Occurred in a health facility")
    out = [b, d]
    for pages, ref, topic, cov in (((64, 65), "Table 4.2", BIRTHS, BIRTH_COV), ((86, 87), "Table 5.2", DEATHS, DEATH_COV)):
        t = Table(s, ref, OCC, data_owner="nso")
        data = _kenya_counties("\n".join(_text(path, p) for p in pages), ref)
        for j, y in enumerate(yrs):
            flag = add_up(f"{ref} {y}", [c[5 + j] for n, c in data[1:]], data[0][1][5 + j], _KNOWN)
            for n, c in data:
                where = {} if n == "Kenya" else t.place(n, "County")
                if n != "Kenya":                        # the national counts are Table 4.1 / 5.1
                    t.add(topic, y, c[5 + j], **where)
                t.add(cov, y, c[10 + j], flag=flag if n == "Kenya" else "", **where, **_COV)
        out.append(t)
    return _join(*out)


def _kenya_counties(text, ref):
    """[(county, 15 figures)] from the text layer: code, name, expected x5, registered x5, completeness x5."""
    body = text[text.index(f"{ref}:"):]
    body = body[body.index("\nKenya"):]
    parts = re.split(r"\n\s*(0[0-4]\d)\s*\n", body)
    blocks = [parts[0]] + parts[2::2]
    codes = [int(c) for c in parts[1::2]]
    if codes != list(range(1, 48)):
        raise ValueError(f"{ref}: county codes {codes}")
    out = []
    for b in blocks:
        m = re.match(r"\s*([A-Za-z'’/\-\s]+?)\s*(?=\d)", b)
        name = re.sub(r"\s+", " ", m[1]).replace("/ ", "/").replace("- ", "-").replace("’", "'").strip()
        nums = [float(x.replace(",", "")) for x in re.findall(r"\d[\d,]*(?:\.\d+)?", b[m.end():])][:15]
        if len(nums) != 15:
            raise ValueError(f"{ref} {name}: {nums}")
        for e, r, c in zip(nums[:5], nums[5:10], nums[10:]):     # the printed rate proves the columns
            if abs(100 * r / e - c) > 0.6 and f"{ref} {name}" not in _KNOWN:
                raise ValueError(f"{ref} {name}: {r:.0f}/{e:.0f} is not {c}")
        out.append((_KENYA.get(name, name), [int(x) for x in nums[:10]] + nums[10:]))
    return out


_KENYA = {"Taita/Taveta": "Taita Taveta", "Murang'A": "Murang'a", "Nairobi City": "Nairobi", "Homabay": "Homa Bay",
          "Tharaka-Nithi": "Tharaka Nithi", "Elgeyo/Marakwet": "Elgeyo Marakwet", "Muranga": "Murang'a"}


def kenya_2024(path):
    s = "Kenya Vital Statistics Report"
    t = Table(s, "Table 1", OCC, data_owner="nso")
    c = next(l.cells for l in lines(path, 12) if len(l.cells) == 6 and l.cells[4] == 1110563)
    t.add(BIRTHS, 2024, c[4])
    d = Table(s, "Table 3", OCC, data_owner="nso")
    ls = lines(path, 18)
    tot, m, f = (_line(ls, p, 5)[4] for p in (r"^Registered deaths$", r"Male$", r"Female$"))
    flag = add_up("Table 3 2024", [m, f], tot, _KNOWN)
    for sex, v in (("male", m), ("female", f), ("total", tot)):
        d.add(DEATHS, 2024, v, sex=sex, flag=flag)
    m = re.search(r"completeness was ([\d.]+) per\s*cent in 2024 with that for males at ([\d.]+) and\s*females at ([\d.]+)",
                  _text(path, 13))
    for sex, v in zip(("total", "male", "female"), m.groups()):
        t.add(BIRTH_COV, 2024, float(v), sex=sex, table_ref="Section 3, text", **_COV)
    return _join(t, d)


def namibia(path):
    s = "Namibia Vital Statistics Report 2018-2021"
    out = []
    for page, ref, topic in ((46, "Table 4.1", BIRTHS), (67, "Table 6.1", DEATHS)):
        rows = [l.cells for l in lines(path, page) if not l.label and len(l.cells) == 9 and 2018 <= l.cells[0] <= 2021]
        if [r[0] for r in rows] != [2018, 2019, 2020, 2021]:
            raise ValueError(f"{ref}: {rows}")
        for k, basis in ((1, OCC), (5, REG)):
            t = Table(s, ref, basis, data_owner="nso")
            for r in rows:
                # births print Total first, deaths print it last; the rest is Female, Male, Unknown
                v = r[k:k + 4]
                tot, f, m, u = v if topic == BIRTHS else (v[3], *v[:3])
                flag = add_up(f"{ref} {r[0]} {basis}", [f, m, u], tot, _KNOWN) or "total includes sex unknown"
                for sex, x in (("male", m), ("female", f), ("total", tot)):
                    t.add(topic, r[0], x, sex=sex, flag=flag)
            out.append(t)
    return _join(*out)


def rwanda_2025(path):
    s, yrs = "Rwanda Civil Registration and Vital Statistics", list(range(2019, 2026))
    out = []
    for page, ref, topic, cov, a, b in ((8, "Table 3", BIRTHS, BIRTH_COV, r"^Registered live births", r"^Registration completeness"),
                                        (13, "Table 5", DEATHS, DEATH_COV, r"^Registered deaths", r"^Death registration completeness")):
        t = Table(s, ref, NS, data_owner="nso")
        ls = [l for l in lines(path, page) if len(l.cells) == 7]
        for head, tp, kw in ((a, topic, {}), (b, cov, _COV)):
            i = next(k for k, l in enumerate(ls) if re.search(head, l.label))
            if not ls[i + 1].label.startswith("Male") or not ls[i + 2].label.startswith("Female"):
                raise ValueError(f"{ref}: rows after {head}")
            tot, m, f = (ls[i + k].cells for k in range(3))
            for j, y in enumerate(yrs):
                flag = "" if kw else add_up(f"{ref} {y}", [m[j], f[j]], tot[j], _KNOWN)
                for sex, c in (("total", tot), ("male", m), ("female", f)):
                    odd = "; misprint in the source: this is the EXPECTED number" if c[j] == 195629 else ""
                    t.add(tp, y, c[j], sex=sex, flag=flag + odd, **kw)
        out.append(t)
    return _join(*out)


def rwanda_2024(path):
    s = "Rwanda Vital Statistics Report 2024"
    b = Table(s, "Table 6", NS, data_owner="nso")
    _areas(b, _body(lines(path, 37), 4, 32), "Total",
           {k: (BIRTHS, 2024, dict(sex=x)) for k, x in enumerate(FM)}, "District of residence of mother", _KNOWN)
    d = Table(s, "Table 14", NS, data_owner="nso")
    ls = [l._replace(cells=l.cells[-4:] if len(l.cells) == 5 else (l.cells + [0])) for l in lines(path, 50)
          if len(l.cells) == 5 or l.label == "Not stated"]
    _areas(d, _body(ls, 4, 7), "Rwanda", {0: (DEATHS, 2024, {}), 1: (DEATHS, 2024, dict(sex="female")),
                                          2: (DEATHS, 2024, dict(sex="male"))}, "Province of residence", _KNOWN)
    return _join(b, d)


def uganda(path):
    s, yrs = "Uganda Vital Statistics Report 2024", list(range(2020, 2025))
    b = Table(s, "Table 4.1", REG, data_owner="nso")
    ls = lines(path, 28)
    i = next(k for k, l in enumerate(ls) if l.text.startswith("Sex of registered live births (all"))
    sex = ls[i + 1:i + 3]
    _by_year(b, BIRTHS, ls[:i] + sex, r"^Total number of live births registered", yrs, {"male": r"^Male$", "female": r"^Female$"}, _KNOWN)
    _by_year(b, BIRTHS, ls, r"^Number of live births registered \(under-1\)", yrs, population="Live births registered before age 1")
    _by_year(b, BIRTHS, ls, r"^Number of live births registered \(under-5\)", yrs, population="Live births registered before age 5")
    d = Table(s, "Table 5.1", REG, data_owner="nso")
    ls = lines(path, 35)
    i = next(k for k, l in enumerate(ls) if l.text.startswith("Sex of registered deaths (all"))
    _by_year(d, DEATHS, ls[:i] + ls[i + 1:i + 3], r"^Total number of deaths registered", yrs, {"male": r"^Male$", "female": r"^Female$"}, _KNOWN)
    _by_year(d, INFANT, ls, r"^Number of deaths registered \(infant\)", yrs)
    c = Table(s, "Table 3.2", OCC, data_owner="nso")
    ls = lines(path, 26)
    _by_year(c, BIRTH_COV, ls, r"^Birth Registration Completeness", yrs, **_COV)
    _by_year(c, DEATH_COV, ls, r"^Deaths Registration Completeness", yrs, table_ref="Table 3.3", **_COV)
    return _join(b, d, c)


def zimbabwe(path):
    s = "Zimbabwe Vital Statistics Report 2023-2024"
    r = Table(s, "Table 3.3", REG, data_owner="nso")
    ls = lines(path, 28)
    rows = {n: _line(ls, f"^{n}$", 4) for n in ("Current", "Late", "Delayed", "Total")}
    for j, y in ((0, 2023), (2, 2024)):
        add_up(f"Table 3.3 {y}", [rows[n][j] for n in ("Current", "Late", "Delayed")], rows["Total"][j], _KNOWN)
        for n, c in rows.items():
            r.add(BIRTHS, y, c[j], category=n if n == "Total" else f"{n} registration")
    o = Table(s, "Table 4.2", OCC, data_owner="nso")
    text = _text(path, 30)
    data = []
    for n in _ZW:
        m = re.search(rf"\n{n} ?\n((?: ?[\d,.]+ *\n){{6}})", text)
        c = [float(x.replace(",", "")) for x in m[1].split()]
        data.append((n, [int(x) for x in c[:4]] + c[4:]))
    cols = {0: (BIRTHS, 2023, {}), 1: (BIRTHS, 2024, {}), 4: (BIRTH_COV, 2023, _COV), 5: (BIRTH_COV, 2024, _COV)}
    _areas(o, data, "National", cols, "Province of registration", _KNOWN)
    x = Table(s, "Table 4.3", OCC, data_owner="nso")
    for n, c in _body(lines(path, 31), 6, 11):
        for k, (y, sex) in {0: (2023, "male"), 1: (2023, "female"), 3: (2024, "male"), 4: (2024, "female")}.items():
            x.add(BIRTHS, y, c[k], sex=sex, **({} if n == "Total" else x.place(n, "Province of registration")))
    d = Table(s, "Table 5.2", OCC, data_owner="nso")
    _areas(d, _body(lines(path, 38), 6, 11), "Total", {0: (DEATHS, 2023, {}), 2: (DEATH_COV, 2023, _COV), 3: (DEATHS, 2024, {}),
                                                      5: (DEATH_COV, 2024, _COV)}, "Province of registration", _KNOWN)
    return _join(r, o, x, d)


_ZW = ("Harare", "Bulawayo", "Masvingo", "Matabeleland South", "Midlands", "Mashonaland East", "Matabeleland North",
       "Mashonaland West", "Mashonaland Central", "Manicaland", "National")


def malawi(path):
    s = "Malawi Vital Statistics Report 2017-2022"
    out = []
    for page, key, ref, topic, cov, years in ((31, "Table 3.4 Birth", "Table 3.4", BIRTHS, BIRTH_COV, range(2015, 2023)),
                                              (33, "Table 3.6 Death", "Table 3.6", DEATHS, DEATH_COV, range(2018, 2023))):
        t = Table(s, ref, OCC, data_owner="nso")
        text = _text(path, page)
        text = text[text.index(key):]
        for y in years:
            m = re.search(rf"\n{y} ?\n((?:[\d,.]+%?\s+){{9}})", text)
            v = [float(x.strip("%").replace(",", "")) for x in m[1].split()]
            flag = add_up(f"{ref} {y}", v[:2], v[2], _KNOWN)
            for sex, n, c in zip(MF, v[:3], v[6:]):
                t.add(topic, y, int(n), sex=sex, flag=flag)
                t.add(cov, y, c, sex=sex, **_COV)
        out.append(t)
    a = Table(s, "Table 3.5a", OCC, data_owner="nso")
    data = [("Outside Malawi" if n.startswith("Outside") else n, c) for n, c in _body(lines(path, 32), 3, 30)]
    _areas(a, [x for x in data if x[0] != "Grand Total"] + [("Malawi", dict(data)["Grand Total"])], "Malawi",
           {0: (BIRTHS, 2022, {}), 2: (BIRTH_COV, 2022, _COV)}, "District of occurrence", _KNOWN)
    a.rows = [r for r in a.rows if r["geography"] not in ("Total country", "Outside Malawi")]   # national: Table 3.4
    d = Table(s, "Table 5.1", OCC, data_owner="nso")
    _areas(d, _body(lines(path, 52), 6, 30), "All deaths",
           {k + 3: (DEATHS, 2022, dict(sex=x)) for k, x in enumerate(MF)}, "District of usual residence", _KNOWN,
           names={"Missing": "District not stated"})
    d.rows = [r for r in d.rows if r["geography"] != "Total country"]
    return _join(*out, a, d)


def lesotho(path):
    s = "Lesotho Vital Statistics Report 2022"
    out = []
    for page, ref, topic, cov in ((24, "Table 3.2", BIRTHS, BIRTH_COV), (25, "Table 3.4", DEATHS, DEATH_COV)):
        t = Table(s, ref, OCC, data_owner="nso")
        rows = [l.cells for l in lines(path, page) if not l.label and len(l.cells) == 4 and 2018 <= l.cells[0] <= 2022]
        if [r[0] for r in rows] != list(range(2018, 2023)):
            raise ValueError(f"{ref}: {rows}")
        for y, n, _, c in rows:
            t.add(topic, y, n)
            t.add(cov, y, c, **_COV)
        out.append(t)
    b = Table(s, "Table 3.3", OCC, data_owner="nso")
    data = _body([l for l in lines(path, 24)], 3, 11)
    # "RSA 1,426 (**) (**)": mothers living in South Africa, part of the total
    add_up("Table 3.3", [c[0] for n, c in data if n != "Total"] + [1426], dict(data)["Total"][0], _KNOWN)
    for n, c in data:
        if n != "Total":
            b.add(BIRTHS, 2022, c[0], **b.place(n, "District of residence of mother"))
            b.add(BIRTH_COV, 2022, c[2], **b.place(n, "District of residence of mother"), **_COV)
    # DEATHS BY SEX ARE NOT READ: Tables 3.5 and 5.2 head 7,537 "Male" and 8,094 "Female", Table 5.4 (by
    # age) the other way round, and nothing in the report settles it. District totals are unaffected.
    d = Table(s, "Table 5.2", OCC, data_owner="nso")
    data = _body(lines(path, 36), 3, 12)
    _areas(d, data, "Total", {2: (DEATHS, 2022, {})}, "District of occurrence", _KNOWN, names={"RSA": "South Africa"})
    d.rows = [r for r in d.rows if r["geography"] != "Total country"]        # national: Table 3.4
    return _join(*out, b, d)


def eswatini(path):
    t = Table("Eswatini Vital Statistics Report 2022", "Table 3.3", REG, data_owner="civil_registration_authority")
    ls = [l._replace(label="Outside Eswatini" if l.label == "Outside" else l.label) for l in lines(path, 24)]
    _areas(t, _body(ls, 4, 6), "Total", {
        0: (BIRTHS, 2022, {}), 1: (BIRTHS, 2022, dict(population="Live births registered before age 5")), 2: (DEATHS, 2022, {})},
        "Region of birth", _KNOWN)
    return t.frame()


def zambia(path):
    s = "Zambia Vital Statistics Report 2017"
    out = []
    for page, stop, ref, topic, cov in ((19, r"^Table 3\.2", "Table 3.1", BIRTHS, BIRTH_COV), (20, None, "Table 3.4", DEATHS, DEATH_COV)):
        t = Table(s, ref, NS, data_owner="nso")
        data = _body(between(lines(path, page), rf"^{ref}:", stop), 3, 11)
        _areas(t, data, "Zambia", {1: (topic, 2017, {}), 2: (cov, 2017, _COV)}, "Province", _KNOWN, names={"Northwestern": "North Western"})
        out.append(t)
    c = Table(s, "Table 4.1", NS, data_owner="nso", population="Live births registered with a birth certificate issued")
    data = _body(between(lines(path, 23), r"^Table 4\.1 Total"), 5, 11, skip=r"^Province$")
    _areas(c, data, "Zambia", {j: (BIRTHS, y, {}) for j, y in enumerate(range(2013, 2018))}, "Province", _KNOWN)
    return _join(*out, c)


def cote_divoire(path):
    s, owner = "Côte d'Ivoire rapport d'analyse de l'annuaire d'état civil 2024", "ministry"
    r = Table(s, "Tableau 5", REG, data_owner=owner)
    rows = [l.cells for l in lines(path, 21) if not l.label and len(l.cells) == 9]
    if [x[0] for x in rows] != [2024, 2023, 2022, 2021, 2020]:
        raise ValueError(f"Tableau 5: {rows}")
    for x in rows:
        for k, topic in ((1, BIRTHS), (5, DEATHS)):
            m, f, tot = x[k:k + 3]
            flag = add_up(f"Tableau 5 {topic} {x[0]}", [m, f], tot, _KNOWN)
            for sex, v in (("male", m), ("female", f), ("total", tot)):
                r.add(topic, x[0], v, sex=sex, flag=flag)
    for row in r.rows:
        if row["topic"] == DEATHS and row["period"] == "2022" and row["sex"] == "total":
            row["flag"] = "; ".join(x for x in (row["flag"], "Tableaux 3 and 4 of the same report print 58,787") if x)
    c = Table(s, "Tableau 4", REG, data_owner=owner)
    _by_year(c, DEATH_COV, lines(path, 19), r"^% d.enregistr", range(2020, 2025), **_COV)
    o = Table(s, "Tableau 2", OCC, data_owner=owner, population="Live births registered within 12 months")
    data = [(_ci(l.label), l.cells) for l in lines(path, 15) if len(l.cells) == 5]
    if len(data) != 16:
        raise ValueError(f"Tableau 2: {[n for n, _ in data]}")
    _areas(o, data, "Ensemble", {2: (BIRTHS, 2024, {}), 4: (BIRTH_COV, 2024, dict(population="Estimated births in the year", **_COV))},
           "District", _KNOWN)
    return _join(r, c, o)


def _ci(label):
    n = re.sub(r"^DISTRICT (?:AUTONOME )?(?:D'|DE LA |DE |DU |DES )", "", label.replace("’", "'"))
    n = "Ensemble" if n.startswith("ENSEMBLE") else "Hors district" if n.startswith("HORS") else n
    return _CI.get(n, "-".join(w.capitalize() for w in n.split("-")) if n.isupper() else n)


_CI = {"COMOE": "Comoé", "DENGUELE": "Denguélé", "GOH-DJIBOUA": "Gôh-Djiboua", "VALLEE DU BANDAMA": "Vallée du Bandama",
       "SASSANDRA-MARAHOUE": "Sassandra-Marahoué", "BAS-SASSANDRA": "Bas-Sassandra"}


def tunisia(path):
    s, yrs = "Tunisia Annuaire statistique 2019-2023", [2023, 2022, 2021, 2020, 2019]
    t = Table(s, "Tableau 1.1", NS, data_owner="nso")
    ls = [re.match(r"^(\D+?) ((?:\d+ ){4}\d+)(?= \D)", l.text) for l in lines(path, 19)]
    ls = [(m[1], [int(x) for x in m[2].split()]) for m in ls if m]
    for head, topic, flag in (("Nombre de naissances", BIRTHS, ""),
                              ("Nombre de décès (corrigés)", DEATHS, "corrected by the publisher for under-registration")):
        i = next(k for k, (n, _) in enumerate(ls) if n == head)
        if [n for n, _ in ls[i + 1:i + 3]] != ["Sexe masculin", "Sexe féminin"]:
            raise ValueError(f"Tableau 1.1: rows after {head}")
        for j, y in enumerate(yrs):
            tot, m, f = (ls[i + k][1][j] for k in range(3))
            bad = add_up(f"1.1 {topic} {y}", [m, f], tot, _KNOWN)
            for sex, v in (("total", tot), ("male", m), ("female", f)):
                t.add(topic, y, v, sex=sex, flag="; ".join(x for x in (flag, bad) if x))
    for j, y in enumerate(yrs):
        t.add(STILL, y, dict(ls)["Mort-nés"][j])
    g = Table(s, "Tableau 1.9", NS, data_owner="nso")
    rows = [re.match(r"^([^\d]+?) [\d.]+ (\d+) (\d+) [\d.]+ (\d+) (\d+)(?= \D)", l.text) for l in lines(path, 30)]
    _governorates(g, [(m[1], [int(x) for x in m.groups()[1:]]) for m in rows if m],
                  {0: (2023, "female"), 1: (2023, "male"), 2: (2022, "female"), 3: (2022, "male")}, BIRTHS, "")
    d = Table(s, "Tableau 1.11", NS, data_owner="nso")
    rows = [re.match(r"^([^\d]+?) ((?:\d+ ){5}\d+)(?= \D)", l.text) for l in lines(path, 32)]
    _governorates(d, [(m[1], [int(x) for x in m[2].split()]) for m in rows if m],
                  {0: (2023, "total"), 1: (2023, "female"), 2: (2023, "male"), 3: (2022, "total"), 4: (2022, "female"), 5: (2022, "male")},
                  DEATHS, "corrected by the publisher for under-registration")
    return _join(t, g, d)


def _governorates(t, data, cols, topic, flag):
    """24 governorates; the 7 planning regions printed between them and the total are only checked."""
    regions = [n for n, _ in data if re.match(r"(Distr|Nord|Centre|Sud)", n)]
    gov = [(n, c) for n, c in data if n not in regions and not n.startswith("T o")]
    if len(gov) != 24 or len(regions) != 7:
        raise ValueError(f"{t.base['table_ref']}: {len(gov)} governorates, {len(regions)} regions")
    for k, (y, sex) in cols.items():
        total = data[-1][1][k]
        got = sum(c[k] for _, c in gov)
        if abs(got - total) > max(12, total / 1000):    # corrected deaths are rounded row by row
            raise ValueError(f"{t.base['table_ref']} {y} {sex}: {got} against {total}")
        for n, c in gov:
            t.add(topic, y, c[k], sex=sex, flag=flag and flag + "; rounded row by row, so men and women may not add up", **t.place(n, "Governorate of residence"))


def seychelles_2025(path):
    t = Table("Seychelles Population and Vital Statistics 2025", "Table 1a", REG, data_owner="nso")
    n = 0
    for l in lines(path, 5):
        m = re.match(r"^((?:19|20)\d\d)(?:\(2\))? ", l.text + " ")
        c = l.cells if not l.label and len(l.cells) == 9 else ([int(m[1])] + l.cells if m and len(l.cells) == 8 else None)
        if not m or not c:
            continue
        for k, topic in ((2, BIRTHS), (3, DEATHS), (4, INFANT)):
            t.add(topic, int(m[1]), c[k])
        n += 1
    if n != 39:
        raise ValueError(f"Table 1a: {n} years")
    return t.frame()


def south_africa(path):
    s = "South Africa Recorded Live Births (P0305) 2021"
    r = Table(s, "Table 5", REG, data_owner="nso")
    rows = [l.cells for l in lines(path, 12) if not l.label and len(l.cells) == 7]
    if [x[0] for x in rows] != list(range(1998, 2022)):
        raise ValueError(f"Table 5: {[x[0] for x in rows]}")
    # the 2024 edition prints 2005 onwards, with births by year of birth revised; only earlier years are taken here
    for y, tot, cur, late, *_ in rows:
        if y > 2004:
            continue
        flag = add_up(f"Table 5 {y}", [cur, late], tot, _KNOWN)
        for cat, v in (("Total", tot), ("Registered in the year of birth", cur), ("Registered later", late)):
            r.add(BIRTHS, y, v, category=cat, flag=flag)
    o = Table(s, "Table 11", OCC, data_owner="nso")
    rows = [l.cells for l in lines(path, 27) if not l.label and len(l.cells) == 5]
    if [x[0] for x in rows] != list(range(2001, 2022)):
        raise ValueError(f"Table 11: {[x[0] for x in rows]}")
    for y, tot, m, f, _ in rows:
        if y > 2004:
            continue
        flag = add_up(f"Table 11 {y}", [m, f], tot, _KNOWN)
        for sex, v in (("male", m), ("female", f), ("total", tot)):
            o.add(BIRTHS, y, v, sex=sex, flag=flag)
    return _join(r, o)


# tables that do not add up AS PRINTED (checked against the page); their rows carry a flag
_KNOWN = {
    "Table 4.1 registered_births 2019", "Table 4.1 registered_births 2023", "Table 3 2024",    # Kenya, by sex
    "Table 3 2025",                                  # Rwanda: prints 195,629 male births, the EXPECTED male figure
    *(f"Table 5.1 registered_deaths {y}" for y in range(2020, 2025)),                           # Uganda: some without sex
    "Tableau 5 registered_deaths 2022",              # Cote d'Ivoire: men + women = 58,787, total printed 57,745
    "1.1 registered_deaths 2023",                    # Tunisia: rounding of corrected deaths
}

PARSERS = {
    "botswana_vsr_2024": botswana, "kenya_vsr_2023": kenya_2023, "kenya_vsr_2024": kenya_2024, "namibia_vsr_2021": namibia,
    "rwanda_crvs_2025": rwanda_2025, "rwanda_vsr_2024": rwanda_2024, "uganda_vsr_2024": uganda, "zimbabwe_vsr_2024": zimbabwe,
    "malawi_vsr_2022": malawi, "lesotho_vsr_2022": lesotho, "eswatini_vsr_2022": eswatini, "zambia_vsr_2017": zambia,
    "cote_divoire_etat_civil_2024": cote_divoire, "tunisia_annuaire_2023": tunisia, "seychelles_pvs_2025": seychelles_2025,
    "south_africa_rlb_2021": south_africa,
}
_F = {
    "botswana_vsr_2024": "Botswana", "kenya_vsr_2023": "Kenya", "kenya_vsr_2024": "Kenya", "namibia_vsr_2021": "Namibia",
    "rwanda_crvs_2025": "Rwanda", "rwanda_vsr_2024": "Rwanda", "uganda_vsr_2024": "Uganda", "zimbabwe_vsr_2024": "Zimbabwe",
    "malawi_vsr_2022": "Malawi", "lesotho_vsr_2022": "Lesotho", "eswatini_vsr_2022": "Eswatini", "zambia_vsr_2017": "Zambia",
    "cote_divoire_etat_civil_2024": "Cote_dIvoire", "tunisia_annuaire_2023": "Tunisia", "seychelles_pvs_2025": "Seychelles",
    "south_africa_rlb_2021": "South_Africa",
}
SOURCE_FILE = {n: f"{_D}{c}/{n}.pdf" for n, c in _F.items()}


def _c(topic, period, value, **kw):
    return dict(topic=topic, period=period, locality="all", **kw), value


CHECKS = {
    "botswana_vsr_2024": [_c(BIRTHS, "2024", 41784), _c(BIRTH_COV, "2018", 112), _c(DEATHS, "2024", 14070), _c(DEATH_COV, "2023", 79.1)],
    "kenya_vsr_2023": [_c(BIRTHS, "2023", 1192884), _c(BIRTH_COV, "2023", 77.1), _c(DEATHS, "2021", 231944), _c(DEATH_COV, "2023", 45.1)],
    "kenya_vsr_2024": [_c(BIRTHS, "2024", 1110563), _c(BIRTH_COV, "2024", 70.3), _c(DEATHS, "2024", 206417)],
    "namibia_vsr_2021": [_c(BIRTHS, "2021", 43598, time_basis=OCC), _c(BIRTHS, "2021", 85853, time_basis=REG),
                         _c(DEATHS, "2021", 24388, time_basis=REG)],
    "rwanda_crvs_2025": [_c(BIRTHS, "2025", 356838), _c(BIRTH_COV, "2024", 90.3), _c(DEATHS, "2025", 39355), _c(DEATH_COV, "2025", 50.5)],
    "rwanda_vsr_2024": [_c(BIRTHS, "2024", 341029), _c(DEATHS, "2024", 36021)],
    "uganda_vsr_2024": [_c(BIRTHS, "2022", 692799, population="Live births"), _c(BIRTH_COV, "2024", 3.4), _c(DEATHS, "2024", 22182)],
    "zimbabwe_vsr_2024": [_c(BIRTHS, "2023", 627190, time_basis=REG), _c(BIRTHS, "2024", 114385, time_basis=OCC),
                          _c(BIRTH_COV, "2024", 26.4), _c(DEATH_COV, "2023", 47.5)],
    "malawi_vsr_2022": [_c(BIRTHS, "2022", 205069), _c(BIRTH_COV, "2022", 32.8), _c(DEATHS, "2022", 13653), _c(DEATH_COV, "2022", 10.8)],
    "lesotho_vsr_2022": [_c(BIRTHS, "2022", 30756), _c(BIRTH_COV, "2021", 74.7), _c(DEATHS, "2022", 15631), _c(DEATH_COV, "2022", 86.4)],
    "eswatini_vsr_2022": [_c(BIRTHS, "2022", 47524, population="Live births"), _c(DEATHS, "2022", 5968, time_basis=REG)],
    "zambia_vsr_2017": [_c(BIRTHS, "2017", 131208, population="Live births"), _c(BIRTH_COV, "2017", 19.2), _c(DEATHS, "2017", 42453, population="Deaths")],
    "cote_divoire_etat_civil_2024": [_c(BIRTHS, "2024", 1058113, time_basis=REG), _c(BIRTH_COV, "2024", 57.6), _c(DEATHS, "2024", 62471),
                                     _c(DEATH_COV, "2024", 22.9)],
    "tunisia_annuaire_2023": [_c(BIRTHS, "2023", 135148), _c(DEATHS, "2021", 107006), _c(STILL, "2023", 1410)],
    "seychelles_pvs_2025": [_c(BIRTHS, "2024", 1333), _c(DEATHS, "2024", 850), _c(BIRTHS, "1986", 1722)],
    "south_africa_rlb_2021": [_c(BIRTHS, "2004", 1475809, time_basis=REG), _c(BIRTHS, "2004", 1028735, time_basis=OCC),
                              _c(BIRTHS, "2003", 1677415, time_basis=REG)],
}


def _with_events(name, headline):
    extra = _events.EVENTS.get(name)
    if extra is None:
        return headline
    return lambda path: pd.concat([headline(path), extra(path)], ignore_index=True)


PARSERS = {n: _with_events(n, f) for n, f in PARSERS.items()}
CHECKS = {n: c + _events.CHECKS.get(n, []) for n, c in CHECKS.items()}
