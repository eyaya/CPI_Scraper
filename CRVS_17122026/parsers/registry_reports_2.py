"""Registered events published by the statistics offices of three countries that had no CRVS figure before:
Cabo Verde (INE, from the civil registry RNI and the Ministry of Health), Libya (Bureau of Statistics and
Census, from the Civil Status Authority) and Morocco (HCP, marriages and divorces from the Ministry of Justice).
"""
from __future__ import annotations

import re

from ._admin import BIRTH_COV, BIRTHS, DEATHS, DIVORCES, INFANT, MARRIAGES, Table, add_up, lines
from .registry_reports import _frame, _row

OCC, NS = "occurrence", "not_stated"
_COV = dict(measure="share", unit="percent")
_D = "indicators/crvs/source_data/"

# ------------------------------------------------------------------------------------------- Cabo Verde
_CV = {"Paúl": "Paul", "Rª Grande Santiago": "Ribeira Grande de Santiago", "Tarrafal São Nicolau": "Tarrafal de São Nicolau",
       "Santa Catarina Fogo": "Santa Catarina do Fogo", "Estrangeiro": "Abroad"}


def _cv_rows(path, page, n, total):
    """{row: cells by year} of one table; the unnamed rows are "95+" (a bare number) and not stated ("-")."""
    out = {}
    for l in lines(path, page):
        lab, c = re.sub(r'^"', "", l.label), l.cells
        if not lab and len(c) == n + 1 and c[0] in (None, 95):
            lab, c = ("95+" if c[0] else "Not stated"), c[1:]
        if len(c) == n and lab and lab not in out and not lab.startswith("Fonte"):
            out[lab] = c
    tot = next((k for k in out if k.upper() == total), None)
    if tot is None:
        raise ValueError(f"page {page}: no row {total}: {list(out)[:5]}")
    return out.pop(tot), out


def _cv(years, use, pages, place, survey):
    """pages: the 1-based pages of the tables of one edition; use: the years taken from it."""
    def parse(path):
        out = []
        for topic, key, ref, sexes in ((BIRTHS, "births", "Tabela {}", (8, 9, 10)), (DEATHS, "deaths", "Tabela {}", (24, 25, 26))):
            yrs = years[key]
            got = {s: _cv_rows(path, p, len(yrs), "CABO VERDE") for s, p in zip(("total", "male", "female"), pages[key])}
            for s, t in zip(("total", "male", "female"), sexes):
                tab = Table(survey, ref.format(t), OCC, data_owner="nso")
                tot, rows = got[s]
                for j, y in enumerate(yrs):
                    if y not in use:
                        continue
                    flag = add_up(f"{survey} Tabela {t} {y}", [c[j] or 0 for c in rows.values()], tot[j], _KNOWN)
                    if s == "total":
                        add_up(f"{survey} {topic} {y} by sex", [got["male"][0][j], got["female"][0][j]], tot[j], _KNOWN)
                    tab.add(topic, y, tot[j], sex=s, flag=flag)
                    for r, c in rows.items():
                        r = _CV.get(r, r)
                        tab.add(topic, y, c[j], sex=s, **tab.place("Municipality not stated" if r == "Not stated" else r, place[key]))
                out.append(tab)
        yrs = years["deaths"]
        for s, p, t in zip(("total", "male", "female"), pages["ages"], (30, 31, 32)):
            tab = Table(survey, f"Tabela {t}", OCC, data_owner="nso")
            tot, rows = _cv_rows(path, p, len(yrs), "TOTAL")
            for j, y in enumerate(yrs):
                if y not in use:
                    continue
                flag = add_up(f"{survey} Tabela {t} {y}", [c[j] or 0 for c in rows.values()], tot[j], _KNOWN)
                for r, c in rows.items():
                    age = "Under 1 year" if r.startswith("<") else r if r == "Not stated" else r.replace(" ", "") + " years"
                    tab.add(DEATHS, y, c[j], sex=s, age_group=age, flag=flag)
            out.append(tab)
        tab = Table(survey, "Tabela 41", OCC, data_owner="nso")
        tot, rows = _cv_rows(path, pages["infant"], len(yrs), "CABO VERDE")
        for j, y in enumerate(yrs):
            if y in use:
                flag = add_up(f"{survey} Tabela 41 {y}", [c[j] or 0 for c in rows.values()], tot[j], _KNOWN)
                tab.add(INFANT, y, tot[j], flag=flag)
        out.append(tab)
        tab = Table(survey, "Tabela 48", OCC, data_owner="nso")
        yrs = years["marriages"]
        tot, rows = _cv_rows(path, pages["marriages"], len(yrs), "CABO VERDE")
        for j, y in enumerate(yrs):
            if y in use:
                flag = add_up(f"{survey} Tabela 48 {y}", [c[j] or 0 for c in rows.values()], tot[j], _KNOWN)
                tab.add(MARRIAGES, y, tot[j], flag=flag)
                for r, c in rows.items():
                    r = _CV.get(r, r)
                    tab.add(MARRIAGES, y, c[j], **tab.place("Municipality not stated" if r == "Not stated" else r, "Municipality of the ceremony"))
        _, rows = _cv_rows(path, pages["form"], len(yrs), "CABO VERDE")
        for j, y in enumerate(yrs):
            if y in use:
                for lab, cat in (("Casamento Civil", "Civil"), ("Casamento Religioso", "Religious")):
                    tab.add(MARRIAGES, y, rows[lab][j], category=cat, table_ref="Tabela 59")
        out.append(tab)
        tab = Table(survey, "Tabela 4", OCC, data_owner="nso")
        yrs = years["coverage"]
        for y, v in zip(yrs, _row(lines(path, pages["coverage"]), r"^Estimativa de cobertura", len(yrs))):
            if y in use:
                tab.add(BIRTH_COV, y, v, **_COV)
        out.append(tab)
        return _frame(*out)
    return parse


_R21 = list(range(2015, 2022))
_CV21 = "Cabo Verde Estatísticas Vitais 2021"
_CV18 = "Cabo Verde Estatísticas Vitais 2006-2018"
cabo_verde_2021 = _cv({k: _R21 for k in ("births", "deaths", "marriages", "coverage")}, set(_R21),
                      {"births": (37, 38, 39), "deaths": (64, 65, 66), "ages": (70, 71, 72), "infant": 81, "marriages": 96, "form": 105, "coverage": 22},
                      {"births": "Municipality of residence of mother", "deaths": "Municipality of death"}, _CV21)
# 2015-2018 are read from the later edition, which revises them for late registrations
cabo_verde_2018 = _cv({"births": list(range(2006, 2019)), "deaths": list(range(2007, 2019)), "marriages": list(range(2006, 2019)),
                       "coverage": list(range(2010, 2019))}, set(range(2006, 2015)),
                      {"births": (41, 42, 43), "deaths": (70, 71, 72), "ages": (76, 77, 78), "infant": 87, "marriages": 102, "form": 111, "coverage": 24},
                      {"births": "Municipality of residence of mother", "deaths": "Municipality of residence"}, _CV18)


# ------------------------------------------------------------------------------------------------ Libya
_LY_AGES = ["Under 1 year", "1-4 years", *(f"{a}-{a + 4} years" for a in range(5, 85, 5)), "85+ years"]


def libya(path):
    s = "Libya Statistical Book 2024"
    kw = dict(data_owner="nso")
    b = Table(s, "Births and deaths 2016-2022", NS, **kw)
    rows = [l.cells for l in lines(path, 37) if not l.label and len(l.cells) == 10]
    if [r[-1] for r in rows] != list(range(2016, 2023)):
        raise ValueError(f"page 37: {rows}")
    for r in rows:
        y = r[-1]
        for topic, (tot, f, m) in ((DEATHS, r[3:6]), (BIRTHS, r[6:9])):
            if topic == DEATHS and y == 2019:
                m = 18513                  # this table misprints 18,568; the table of deaths by sex (page 26) adds up
                if [x for x in _ly(path, 26, 5) if x[-1] == 2019][0][1:4] != [tot, f, m]:
                    raise ValueError("page 26: deaths of 2019 changed")
            add_up(f"Libya {topic} {y}", [m, f], tot)
            for sex, v in (("total", tot), ("female", f), ("male", m)):
                b.add(topic, y, v, sex=sex)
    a = Table(s, "Deaths by age and sex 2022", NS, **kw)
    # labels are Arabic bands printed right to left ("4-1"); "85 and over" arrives after its figures
    got = []
    for l in lines(path, 28):
        n = [int(x) for x in re.findall(r"(?<![\d-])\d+(?![\d-])", l.text)]
        if len(n) >= 3 and n[0] == n[1] + n[2]:
            got.append(n[:3])
    if len(got) != 20 or got[-1] != [24048, 9215, 14833]:
        raise ValueError(f"page 28: {len(got)} rows, {got[-1]}")
    for k, sex in enumerate(("total", "female", "male")):
        add_up(f"Libya ages {sex}", [g[k] for g in got[:-1]], got[-1][k])
        for age, g in zip(_LY_AGES, got):
            a.add(DEATHS, 2022, g[k], sex=sex, age_group=age)
    i = Table(s, "Infant deaths 2018-2022", NS, **kw)
    for _, tot, f, m, y in _ly(path, 33, 5):
        add_up(f"Libya infant {y}", [m, f], tot)
        for sex, v in (("total", tot), ("female", f), ("male", m)):
            i.add(INFANT, y, v, sex=sex)
    v = Table(s, "Marriages and divorces 2018-2022", NS, **kw)
    surge = "September to December 2021 print 10,000 to 41,000 marriages a month against about 5,000 in other years; kept as published"
    for row in _ly(path, 36, 5):
        div, mar, y = row[2:]
        v.add(MARRIAGES, y, mar, flag=surge if y == 2021 else "")
        v.add(DIVORCES, y, div)
    years = (2022, 2021, 2020, 2019, 2018)
    for page, topic in ((35, MARRIAGES), (32, DIVORCES)):       # the twelve months add up to the totals
        mon = [[int(x) for x in re.findall(r"\b\d{3,6}\b", l.text)] for l in lines(path, page)
               if re.match(r"^(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)", l.text)]
        mon = [x for x in mon if len(x) == 5]
        if len(mon) != 12:
            raise ValueError(f"page {page}: {len(mon)} months")
        want = {r["period"]: r["value"] for r in v.rows if r["topic"] == topic}
        for j, y in enumerate(years):
            add_up(f"Libya {topic} {y} months", [x[j] for x in mon], want[str(y)], _KNOWN)
    return _frame(b, a, i, v)


def _ly(path, page, n):
    rows = [l.cells for l in lines(path, page) if not l.label and len(l.cells) == n and l.cells[-1] in range(2018, 2023) and l.cells[0] != 2022]
    if [r[-1] for r in rows] != list(range(2018, 2023)):
        raise ValueError(f"page {page}: {rows}")
    return rows


# ---------------------------------------------------------------------------------------------- Morocco
def _morocco(edition, mar_page, div_page, printed, use):
    def parse(path):
        s = f"Morocco Les indicateurs sociaux du Maroc {edition}"
        m = Table(s, "Tableau 1.39", NS, data_owner="ministry")
        c = _row(lines(path, mar_page), r"^Total des actes$", 10)
        ls = lines(path, div_page)
        judicial = [l.cells for l in ls if l.label == "Total des divorces judiciaires prononcés"]
        deeds = [l.cells for l in ls if l.label == "Total des actes de divorces"]
        total = [l.cells for l in ls if l.label == "Total" and len(l.cells) == 5][-1]
        if [l.cells for l in ls if len(l.cells) == 5 and l.cells == printed] == [] or len(judicial) != 2 or len(deeds) != 1:
            raise ValueError(f"{s}: divorce tables changed")
        for j, y in enumerate(printed):
            add_up(f"{s} divorces {y}", [judicial[-1][j], deeds[0][j]], total[j])
            if y not in use:
                continue
            m.add(MARRIAGES, y, int(round(c[2 * j] * 1000)), population="Marriage deeds", flag="printed in thousands, to one decimal")
            kw = dict(table_ref="Tableau 1.43", population="Divorces by deed or court ruling")
            m.add(DIVORCES, y, total[j], **kw)
            m.add(DIVORCES, y, judicial[-1][j], category="Judicial divorce", **kw)
            m.add(DIVORCES, y, deeds[0][j], category="Divorce by deed", **kw)
        return m.frame()
    return parse


morocco_2026 = _morocco("2026", 45, 46, [2008, 2018, 2019, 2023, 2024], {2008, 2018, 2019, 2023, 2024})
morocco_2024 = _morocco("2024", 45, 46, [2008, 2018, 2019, 2021, 2022], {2021, 2022})

_KNOWN: set[str] = set()

PARSERS = {"cabo_verde_vitais_2021": cabo_verde_2021, "cabo_verde_vitais_2006_2018": cabo_verde_2018, "libya_statistical_book_2024": libya,
           "morocco_indicateurs_sociaux_2026": morocco_2026, "morocco_indicateurs_sociaux_2024": morocco_2024}
_F = {"cabo_verde_vitais_2021": "Cabo_Verde", "cabo_verde_vitais_2006_2018": "Cabo_Verde", "libya_statistical_book_2024": "Libya",
      "morocco_indicateurs_sociaux_2026": "Morocco", "morocco_indicateurs_sociaux_2024": "Morocco"}
SOURCE_FILE = {n: f"{_D}{c}/{n}.pdf" for n, c in _F.items()}


def _c(topic, period, value, **kw):
    return dict(topic=topic, period=period, locality="all", **kw), value


CHECKS = {
    "cabo_verde_vitais_2021": [_c(BIRTHS, "2021", 7632), _c(DEATHS, "2021", 3178), _c(MARRIAGES, "2021", 2263), _c(BIRTH_COV, "2021", 74.2),
                               _c(DEATHS, "2021", 209, age_group="95+ years"), _c(BIRTHS, "2015", 1554, sex="male", breakdown="region", geography="Praia")],
    "cabo_verde_vitais_2006_2018": [_c(BIRTHS, "2006", 9765), _c(DEATHS, "2007", 2484), _c(MARRIAGES, "2014", 1390), _c(BIRTHS, "2015", None)],
    "libya_statistical_book_2024": [_c(BIRTHS, "2022", 216023), _c(DEATHS, "2021", 36309), _c(MARRIAGES, "2020", 48298), _c(DIVORCES, "2022", 7589),
                                    _c(DEATHS, "2022", 4671, age_group="85+ years"), _c(DEATHS, "2019", 18513, sex="male")],
    "morocco_indicateurs_sociaux_2026": [_c(MARRIAGES, "2024", 239300), _c(DIVORCES, "2024", 91674), _c(DIVORCES, "2008", 27441, category="Judicial divorce")],
    "morocco_indicateurs_sociaux_2024": [_c(MARRIAGES, "2021", 269900), _c(DIVORCES, "2022", 88683)],
}
