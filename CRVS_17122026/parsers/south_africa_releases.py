"""Stats SA releases P0305 (births), P0307 (marriages and divorces) and P0309.3 (deaths and causes), read from the
Internet Archive's public copies. Later editions revise earlier years for late registrations, so each year is read
from the latest edition that prints it; sex and age are as first published, see the source notes.
"""
from __future__ import annotations

import re

from ._admin import BIRTHS, CAUSE, DEATHS, DIVORCES, MARRIAGES, Table, add_up, lines
from .registry_reports import _frame

REG, OCC = "registration", "occurrence"
NOSEX = "total includes events with sex unknown"
_PROV = ["Western Cape", "Eastern Cape", "Northern Cape", "Free State", "KwaZulu-Natal", "North West", "Gauteng", "Mpumalanga", "Limpopo"]
_SAY = {"Kwa-Zulu Natal": "KwaZulu-Natal", "Outside RSA": "Outside South Africa", "Unspecified": "Province not stated"}
_AGES = ["Under 1 year", "1-4 years", *(f"{a}-{a + 4} years" for a in range(5, 90, 5)), "90+ years"]


def _years(path, page, n, want):
    """{year: cells} of the lines that begin with a year."""
    out = {l.cells[0]: l.cells[1:] for l in lines(path, page) if not l.label and len(l.cells) == n + 1 and l.cells[0] in want}
    if sorted(out) != sorted(want):
        raise ValueError(f"page {page}: years {sorted(out)}")
    return out


def _provinces(path, page, n, total):
    """(total cells, {province: cells}); n: cells on a full line."""
    ls = [(_SAY.get(l.label, l.label), l.cells) for l in lines(path, page)]
    tot = next(c for a, c in ls if a in total and len(c) == n)
    rows = {a: c for a, c in ls if a in (*_PROV, "Outside South Africa", "Province not stated") and c}
    if [p for p in _PROV if len(rows.get(p, [])) != n]:
        raise ValueError(f"page {page}: provinces {list(rows)}")
    return tot, rows


def births_2024(path):
    s = "South Africa Recorded Live Births (P0305) 2024"
    yrs = range(2005, 2025)
    r = Table(s, "Table 5", REG, data_owner="nso")
    for y, (tot, cur, late, *_) in sorted(_years(path, 12, 6, yrs).items()):
        add_up(f"P0305 Table 5 {y}", [cur, late], tot)
        for cat, v in (("Total", tot), ("Registered in the year of birth", cur), ("Registered later", late)):
            r.add(BIRTHS, y, v, category=cat)
    o = Table(s, "Table 11", OCC, data_owner="nso")
    for y, (tot, m, f, _) in sorted(_years(path, 28, 4, yrs).items()):
        flag = add_up(f"P0305 Table 11 {y}", [m, f], tot, _KNOWN)
        for sex, v in (("male", m), ("female", f), ("total", tot)):
            o.add(BIRTHS, y, v, sex=sex, flag=flag)
    return _frame(r, o)


# ------------------------------------------------------------------------------- marriages and divorces
CIVIL, CUSTOM, UNION = "Civil marriage", "Customary marriage", "Civil union"


def _unions(t, path, page, years, use, ref):
    n = len(years)
    tot, rows = _provinces(path, page, 2 * n, ("Grand Total",))
    for j, y in enumerate(years):
        if y in use:
            add_up(f"P0307 unions {y}", [c[j] or 0 for c in rows.values()], tot[j])
            t.add(MARRIAGES, y, tot[j], category=UNION, table_ref=ref)
            for p, c in rows.items():
                t.add(MARRIAGES, y, c[j], category=UNION, table_ref=ref, **t.place(p, "Province of registration"))


def _old_marriages(edition, years, civ, cus, div, uni, uni_years):
    def parse(path):
        s = f"South Africa Marriages and divorces (P0307) {edition}"
        t = Table(s, "Table 1", REG, data_owner="nso")
        printed = range(years[0], edition + 1)
        c, k = _years(path, civ, 1, printed), _years(path, cus, 1, printed)
        d = {l.cells[0]: l.cells[1:8] for l in lines(path, div) if not l.label and len(l.cells) in (8, 15) and l.cells[0] in printed}
        if sorted(d) != list(printed):
            raise ValueError(f"divorces: {sorted(d)}")
        dt = Table(s, "Table 11", "not_stated", data_owner="nso")
        for y in years:
            t.add(MARRIAGES, y, c[y][0], category=CIVIL)
            t.add(MARRIAGES, y, k[y][0], category=CUSTOM, table_ref="Table 6")
            flag = add_up(f"P0307 divorces {y}", [v or 0 for v in d[y][1:]], d[y][0], _KNOWN)
            dt.add(DIVORCES, y, d[y][0], flag=flag)
        _unions(t, path, uni, list(range(edition - 4, edition + 1)), uni_years, "Table 9")
        return _frame(t, dt)
    return parse


marriages_2015 = _old_marriages(2015, range(2003, 2010), 24, 31, 40, 36, range(2011, 2015))
marriages_2019 = _old_marriages(2019, range(2010, 2015), 26, 33, 42, 38, range(2015, 2020))

# labels of the charts, read from the page; every year the three kinds must add up to the printed total
_FIG1 = [143279, 144821, 139403, 136050, 134157, 92394, 111415, 118621, 105123, 102373]
_RATE = [2.6, 2.6, 2.4, 2.3, 2.3, 1.5, 1.8, 1.9, 1.7, 1.6]
_FIG7 = [3467, 3978, 2588, 3160, 2789, 1585, 2676, 4376, 3537, 2634]
_FIG11 = [1185, 1331, 1357, 1650, 1771, 1471, 2240, 2461, 2297, 2229]


def _on_page(path, page, values):
    text = " ".join(l.text for l in lines(path, page)).replace(" ", "")
    miss = [v for v in values if str(v) not in text and str(v).replace(".", ",") not in text]
    if miss:
        raise ValueError(f"page {page}: chart labels not found {miss}")


def marriages_2024(path):
    s = "South Africa Marriages and divorces (P0307) 2024"
    yrs = list(range(2015, 2025))
    t = Table(s, "Figure 1", REG, data_owner="nso")
    for page, v in ((9, _FIG1 + _RATE), (18, _FIG7), (21, _FIG11)):
        _on_page(path, page, v)
    civil = next(l.cells for l in lines(path, 10) if len(l.cells) == 10 and l.cells[0] == 138627)
    for y, tot, rate, c, k, u in zip(yrs, _FIG1, _RATE, civil, _FIG7, _FIG11):
        add_up(f"P0307 Figure 1 {y}", [c, k, u], tot)
        t.add(MARRIAGES, y, tot, population="Marriages and civil unions")
        t.add("marriage_rate", y, rate)
        t.add(MARRIAGES, y, c, category=CIVIL, table_ref="Figure 2")
        t.add(MARRIAGES, y, k, category=CUSTOM, table_ref="Figure 7")
        if y < 2020:
            t.add(MARRIAGES, y, u, category=UNION, table_ref="Figure 11")
    for page, n, cat, ref, total in ((11, 8, CIVIL, "Table 1", civil[-1]), (20, 10, CUSTOM, "Table 4", _FIG7[-1])):
        tot, rows = _provinces(path, page, n, ("Grand Total", "Total"))
        add_up(f"P0307 {ref}", [c[0] or 0 for c in rows.values()], total)
        add_up(f"P0307 {ref} total", [tot[0]], total)
        for p, c in rows.items():
            t.add(MARRIAGES, 2024, c[0], category=cat, table_ref=ref, **t.place(p, "Province of registration"))
    _unions(t, path, 21, list(range(2020, 2025)), range(2020, 2025), "Table 5")
    # 2024 counts decrees granted in 2024; earlier editions say "published divorces", so the basis is left open
    d = Table(s, "Table 7", "not_stated", data_owner="nso")
    div = {l.cells[0]: l.cells[1:8] for l in lines(path, 24) if not l.label and len(l.cells) == 15 and l.cells[0] in yrs}
    if sorted(div) != yrs:
        raise ValueError(f"Table 7: {sorted(div)}")
    for y, c in sorted(div.items()):
        add_up(f"P0307 divorces {y}", c[1:], c[0])
        d.add(DIVORCES, y, c[0])
    tot, rows = _provinces(path, 26, 10, ("Grand Total",))
    if tot[0] != div[2024][0] or sum(c[0] for c in rows.values()) != tot[0]:
        # courts of nine provinces; a difference would be divorces without a province
        raise ValueError(f"Table 8: {tot[0]} and {sum(c[0] for c in rows.values())}")
    for p, c in rows.items():
        d.add(DIVORCES, 2024, c[0], table_ref="Table 8", **d.place(p, "Province of divorce"))
    return _frame(t, d)


# -------------------------------------------------------------------------------------------- deaths
def _deaths(edition, age, prov, cause, sex):
    """One edition: deaths of its year by age, province and main cause group, and the totals by sex."""
    def parse(path):
        s = f"South Africa Mortality and causes of death (P0309.3) {edition}"
        t = Table(s, "Table 3.1", OCC, data_owner="nso")
        rows = []
        for l in lines(path, age):
            lab = re.sub(r"[−–]", "-", l.label)
            if not lab and len(l.cells) == 3 and l.cells[0] in (0, 90):
                rows.append(l.cells[1])
            elif re.fullmatch(r"\d+-\d+|90\+|Total|Unspecified", lab) and len(l.cells) == 2:
                rows.append(l.cells[0])
        if len(rows) != 21:
            raise ValueError(f"{s} Table 3.1: {len(rows)} rows")
        total = rows.pop()
        add_up(f"{s} Table 3.1", rows, total)
        if edition > 2020:                                  # 2020 is in the age and sex tables of its edition
            for a, v in zip(_AGES, rows):
                t.add(DEATHS, edition, v, age_group=a)
        tot, pr = _provinces(path, prov, 4, ("Total",))
        pr = {p: c[0] for p, c in pr.items()}
        for l in lines(path, prov):                         # "Unknown 710 0,1 -" leaves its figures in the label
            m = re.match(r"Unknown (\d{2,4})\b", l.text)
            if m:
                pr["Province unknown"] = int(m[1])
        add_up(f"{s} Table 3.6", list(pr.values()), total)
        for p, v in pr.items():
            t.add(DEATHS, edition, v, table_ref="Table 3.6", **t.place(p, "Province of death"))
        causes = []
        for l in lines(path, cause):
            if len(l.cells) == 2 and (re.match(r"\d{1,2} [A-Z]", l.label) or l.label.upper().startswith("COVID")):
                n = re.sub(r"^\d+ |\s*\*+$", "", l.label).strip().replace("etc, (", "etc. (")
                causes.append(("COVID-19" if n.upper().startswith("COVID") else n, l.cells[0]))
        if len(causes) != 20:
            raise ValueError(f"{s} Table 4.3: {len(causes)} causes {causes}")
        add_up(f"{s} Table 4.3", [v for _, v in causes], total)
        for c, v in causes:
            t.add(CAUSE, edition, v, category=c, table_ref="Table 4.3")
        if edition > 2020:
            m = next(l.cells for l in lines(path, sex) if l.label == "Total" and len(l.cells) == 4)
            if not 0 <= total - m[0] - m[2] < 5000:
                raise ValueError(f"{s} Table 4.6: {m}, total {total}")
            for x, v in (("male", m[0]), ("female", m[2])):
                t.add(DEATHS, edition, v, sex=x, table_ref="Table 4.6")
        out = [t]
        if edition == 2020:
            out += _by_age_and_sex(path, s)
        if edition == 2024:
            out.append(_trend(path, s))
        return _frame(*out)
    return parse


def _by_age_and_sex(path, s):
    """Appendix D to D7: eight pages of three years, male, female, unspecified and total by age."""
    out = []
    for k, page in enumerate(range(90, 98)):
        ref = f"Appendix D{k or ''}"
        t = Table(s, ref, OCC, data_owner="nso")
        data = [l.cells[-12:] for l in lines(path, page)
                if len(l.cells) == 13 and not l.label and l.cells[0] in (0, 90)
                or len(l.cells) == 12 and re.fullmatch(r"\d+[–−-]\d+|90\+|Unspecified|Total", l.label)]
        if len(data) != 22:
            raise ValueError(f"{ref}: {len(data)} rows")
        tot = data.pop()
        for j in range(3):
            y = 1997 + 3 * k + j
            for i, sex in enumerate(("male", "female", None, "total")):
                c = 4 * j + i
                flag = add_up(f"P0309.3 {ref} {y} {sex}", [r[c] or 0 for r in data], tot[c], _KNOWN)
                if sex is None:
                    continue
                if sex != "total" or y < 2003:              # totals from 2003 are revised in the 2024 edition
                    t.add(DEATHS, y, tot[c], sex=sex, flag="; ".join(x for x in (flag, NOSEX if sex == "total" else "") if x))
                for a, r in zip((*_AGES, "Not stated"), data):
                    if r[c]:
                        t.add(DEATHS, y, r[c], sex=sex, age_group=a, flag="; ".join(x for x in (flag, NOSEX if sex == "total" else "") if x))
            for a, r in zip((*_AGES, "Not stated", "Total"), (*data, tot)):
                add_up(f"P0309.3 {ref} {y} {a} by sex", [v or 0 for v in r[4 * j:4 * j + 3]], r[4 * j + 3], _KNOWN)
        out.append(t)
    return out


def _trend(path, s):
    t = Table(s, "Table 4.4", OCC, data_owner="nso")
    for y, (nat, non, tot) in sorted(_years(path, 37, 3, range(2003, 2025)).items()):
        add_up(f"P0309.3 Table 4.4 {y}", [nat, non], tot)
        t.add(DEATHS, y, tot)
        t.add(CAUSE, y, nat, category="Natural causes")
        t.add(CAUSE, y, non, category="Non-natural causes")
    return t


# as printed, male + female is short of the total by 18, 1,000 and 800; the last two look like misprints
_KNOWN = {f"P0305 Table 11 {y}" for y in (2005, 2009, 2022)} | {
    # misprints in the "unspecified sex" column, which is not collected: 30-34 years in 2018, under 1 in 2020
    "P0309.3 Appendix D7 2018 None", "P0309.3 Appendix D7 2018 30-34 years by sex",
    "P0309.3 Appendix D7 2020 None", "P0309.3 Appendix D7 2020 Under 1 year by sex"}

PARSERS = {"south_africa_rlb_2024": births_2024, "south_africa_marriages_2015": marriages_2015,
           "south_africa_marriages_2019": marriages_2019, "south_africa_marriages_2024": marriages_2024,
           "south_africa_deaths_2020": _deaths(2020, 22, 36, 42, None), "south_africa_deaths_2021": _deaths(2021, 17, 30, 34, 45),
           "south_africa_deaths_2022": _deaths(2022, 17, 30, 35, 46), "south_africa_deaths_2023": _deaths(2023, 17, 30, 35, 48),
           "south_africa_deaths_2024": _deaths(2024, 17, 30, 35, 47)}
SOURCE_FILE = {n: f"indicators/crvs/source_data/South_Africa/{n}.pdf" for n in PARSERS}


def _c(topic, period, value, **kw):
    return dict(topic=topic, period=period, locality="all", **kw), value


CHECKS = {
    "south_africa_rlb_2024": [_c(BIRTHS, "2024", 863858, time_basis=REG), _c(BIRTHS, "2024", 798581, time_basis=OCC)],
    "south_africa_marriages_2015": [_c(MARRIAGES, "2003", 178689, category=CIVIL), _c(MARRIAGES, "2007", 20259, category=CUSTOM)],
    "south_africa_marriages_2019": [_c(DIVORCES, "2010", 22936), _c(MARRIAGES, "2014", 150852, category=CIVIL)],
    "south_africa_marriages_2024": [_c(MARRIAGES, "2024", 102373), _c(DIVORCES, "2024", 24202), _c(MARRIAGES, "2024", 97510, category=CIVIL)],
    "south_africa_deaths_2020": [_c(DEATHS, "1997", 318178), _c(DEATHS, "2020", 249332, sex="male"), _c(CAUSE, "2020", 32757, category="COVID-19")],
    "south_africa_deaths_2021": [_c(DEATHS, "2021", 312232, sex="male")],
    "south_africa_deaths_2022": [_c(DEATHS, "2022", 55742, breakdown="region", geography="Western Cape")],
    "south_africa_deaths_2023": [_c(DEATHS, "2023", 58068, breakdown="region", geography="Western Cape"),
                                 _c(DEATHS, "2023", 710, breakdown="region", geography="Province unknown")],
    "south_africa_deaths_2024": [_c(DEATHS, "2024", 474366), _c(DEATHS, "2003", 559239), _c(DEATHS, "2024", 20018, age_group="Under 1 year")],
}
