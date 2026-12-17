"""Earlier years of countries already held: Tunisia 1979-2018, Botswana 2001-2017, Zambia 2013-2016,
DR Congo marriages and divorces 2015-2016, Cote d'Ivoire 2014-2019 and Nigeria 2014-2016; and Sudan 2015-2017.

Each year is read from the latest edition that prints it, and years already held from a newer source are left out.
"""
from __future__ import annotations

import re

from ._admin import BIRTH_COV, BIRTHS, DEATH_COV, DEATHS, DIVORCES, MARRIAGES, STILL, Table, add_up, between, lines
from .registry_reports import _frame, _row
from .registry_reports_3 import _COV, _D, _SEX, NS, OCC, REG, _age, _c

# --------------------------------------------------------------------------------------------- Tunisia
_TN_D = "registered deaths, not corrected for under-registration (the 2019-2023 figures are corrected)"
_TN_J = "judicial year, from the Ministry of Justice"


def _tn(label, summary, years, take, births=None, sexes=False, monthly=None):
    """summary: page of the table of main characteristics, with its columns for `years`; take: the years read from it.
    births: (page, first year, last year) of the births by sex. The tables are bilingual, so rows are found by their
    French label and figures by their size."""
    def parse(path):
        t = Table(f"Tunisia Annuaire statistique {label}", "2.1" if summary[1] else "1.1", NS, data_owner="nso")
        text = [l.text for l in lines(path, summary[0])]

        def figures(start, rx, small=4):
            i = next(k for k, x in enumerate(text) if re.search(start, x))
            x = next(x for x in text[i:] if re.search(rx, x))
            v = [int(a) for a in re.findall(rf"(?<![\d.,])\d{{{small},6}}(?![\d.,])", x)]
            if len(v) != len(years):
                raise ValueError(f"Tunisia {label} {rx}: {x}")
            return {y: a for y, a in zip(years, v) if y in take}

        rows = [(DEATHS, "total", figures("(?i)d[ée]c[éè]s", r"Observés|Enregistrés"), _TN_D, {}),
                (STILL, "total", figures("Mort-nés", "Mort-nés"), "", {}), (MARRIAGES, "total", figures("Mariages", "Mariages"), "", {}),
                (DIVORCES, "total", figures("Divorce", "Divorce"), _TN_J, dict(population="Divorces granted by the courts"))]
        if sexes:
            b = {s: figures("Nombre de naissances", r) for s, r in zip(_SEX, ("Sexe masculin", "Sexe féminin", "Nombre de naissances"))}
            d = {s: figures("Nombre de décès", r) for s, r in zip(_SEX, ("Sexe masculin", "Sexe féminin", "Nombre de décès"))}
            for y in take:
                add_up(f"Tunisia births {y}", [b["male"][y], b["female"][y]], b["total"][y], _KNOWN)
                add_up(f"Tunisia deaths {y}", [d["male"][y], d["female"][y]], d["total"][y], _KNOWN)
            rows = [(BIRTHS, s, v, "", {}) for s, v in b.items()] + [(DEATHS, s, v, _TN_D, {}) for s, v in d.items()] + rows[1:]
        for topic, sex, v, flag, kw in rows:
            for y, a in v.items():
                ref = dict(reference_period=f"judicial year {y}") if topic == DIVORCES else {}
                t.add(topic, y, a, sex=sex, flag=flag, **kw, **ref)
        out = [t]
        if births:
            page, y0, y1, ref = births
            b = Table(f"Tunisia Annuaire statistique {label}", ref, NS, data_owner="nso")
            got = {}
            for l in lines(path, page):
                c = l.cells
                if not l.label and len(c) == 5:
                    if c[0] and 1970 < c[0] < 2020:
                        got[c[0]] = c[1:4]
                    elif c[4] and 1970 < c[4] < 2020:
                        got[c[4]] = [c[3], c[2], c[1]]
            for y in range(y0, y1 + 1):
                bad = add_up(f"Tunisia births {y}", got[y][:2], got[y][2], _KNOWN)
                for s, v in zip(_SEX, got[y]):
                    b.add(BIRTHS, y, v, sex=s, flag=bad)
            out.append(b)
        for topic, page, ref, ys in monthly or ():
            m = Table(f"Tunisia Annuaire statistique {label}", ref, NS, data_owner="nso")
            for y in ys:
                c = next(l.cells for l in lines(path, page) if not l.label and len(l.cells) == 14 and l.cells[0] == y)
                add_up(f"Tunisia {topic} {y}", c[1:13], c[13], _KNOWN)
                m.add(topic, y, c[13], flag=_TN_D if topic == DEATHS else "")
            out.append(m)
        return _frame(*out)
    return parse


tunisia_2001 = _tn("1995-2001", (19, True), range(1995, 2002), (1995, 1996, 1997), births=(27, 1979, 1988, "2.6"),
                   monthly=((DEATHS, 33, "2.12", (1994,)), (MARRIAGES, 38, "2.17", (1993, 1994))))
tunisia_2002 = _tn("1998-2002", (25, True), range(2002, 1997, -1), range(1998, 2003))
tunisia_2007 = _tn("2003-2007", (27, True), range(2007, 2002, -1), range(2003, 2008), births=(35, 1989, 1993, "2.6"))
tunisia_2012 = _tn("2008-2012", (19, False), range(2012, 2007, -1), range(2008, 2013), births=(28, 1994, 2012, "1.7"))
tunisia_2017 = _tn("2013-2017", (19, False), range(2017, 2012, -1), (2013,), sexes=True)
tunisia_2018 = _tn("2014-2018", (19, False), range(2018, 2013, -1), range(2014, 2019), sexes=True)


# -------------------------------------------------------------------------------------------- Botswana
def _bw_ages(path, page, start, order, n, cut=0):
    """Deaths that occurred and were registered in the year, by age. `order`: columns of male, female, total."""
    ls = lines(path, page)
    i = next(k for k, l in enumerate(ls) if re.search(start, l.text))
    rows, tot = {}, None
    for l in ls[i + 1:]:
        lab, c = l.label, l.cells
        if cut:                                    # 2013 prints two halves side by side: the left one is read
            m = re.match(r"(?:CURRENT )?(\d+-\d+|0|85\+|Not stated|Total)-? ([\d,]+) ([\d,]+) ([\d,]+) ", l.text)
            lab, c = (m[1], [int(x.replace(",", "")) for x in m.groups()[1:]]) if m else ("", [])
        elif not lab and len(c) == n + 1 and c[0] == 85 or c[:1] == [80] and len(c) == n + 1:
            lab, c = f"{c[0]}+", c[1:]
        if len(c) < 3 or (not cut and len(c) != n):
            continue
        v = [c[j] for j in order]
        if lab == "Total":
            tot = v
        elif lab.lower() == "not stated":
            rows["Not stated"] = v
        elif re.match(r"\d+-\d+$|\d+\+$|<1$|0$", lab):
            rows[_age(lab)] = v
    if tot is None or len(rows) < 17:
        raise ValueError(f"page {page}: {list(rows)}")
    return rows, tot


def _bw(y, page, ref, start, order, n, cut=0, national=True, gap=""):
    """One year's deaths by age; the national total is added only for the years the 2024 report does not hold."""
    def table(path):
        t = Table(f"Botswana Vital Statistics Report {y}", ref, OCC, data_owner="nso")
        rows, tot = _bw_ages(path, page, start, order, n, cut)
        add_up(f"Botswana deaths {y}", tot[:2], tot[2], _KNOWN)
        for j, s in enumerate(_SEX):
            bad = gap or add_up(f"Botswana ages {y} {s}", [v[j] for v in rows.values()], tot[j], _KNOWN)
            if national:
                t.add(DEATHS, y, tot[j], sex=s)
            for a, v in rows.items():
                t.add(DEATHS, y, v[j], sex=s, age_group=a, flag=bad)
        return t
    return table


_bw11 = _bw(2011, 40, "Table 20", "^Table 20", (0, 1, 2), 9, gap="the table as printed has no rows for ages under 1 and 55-59")
_bw12 = _bw(2012, 40, "Table 18", "^Table 18", (0, 1, 2), 9, gap="the table as printed has no full row for ages under 1")
_bw13 = _bw(2013, 59, "Table 17", "^Table 17", (1, 0, 2), 3, cut=1)
_bw16 = _bw(2016, 45, "Table D5", "^Table D5", (0, 1, 2), 7, national=False)
_bw17 = _bw(2017, 62, "Table D5", "^Table D5", (0, 1, 2), 3, national=False)


def _bw_marriages(path, page, survey, ref, start, columns, take):
    t = Table(survey, ref, OCC, data_owner="nso")
    ls = between(lines(path, page), start)
    i = next(k for k, l in enumerate(ls) if l.text.startswith("Type of marriage"))
    tot, banns, lic = (_row(x, rx, len(columns)) for x, rx in ((ls, "^Total marriages$"), (ls[i:], "^After Banns$"), (ls[i:], "^Special License$")))
    for j, y in enumerate(columns):
        if y in take:
            rest = {2003: 2, 2010: 3}.get(y, 0)      # marriages with no type stated, printed in the 2011 report
            add_up(f"Botswana marriages {y}", [banns[j], lic[j], rest], tot[j], _KNOWN)
            for cat, v in (("Total", tot[j]), ("After banns", banns[j]), ("Special licence", lic[j])):
                t.add(MARRIAGES, y, v, category=cat)
    return t


def _bw_rates(path, page, survey, ref, take):
    t = Table(survey, ref, OCC, data_owner="nso", population="Persons marrying in the year, per 1,000 population")
    for l in lines(path, page):
        c = l.cells
        if not l.label and len(c) == 5 and c[0] in take:
            t.add("marriage_rate", c[0], c[4], flag="computed from 11,822 persons, but the 5,591 marriages printed make 11,182" if c[0] == 2014 else "")
    if len(t.rows) != len(take):
        raise ValueError(f"{ref}: {len(t.rows)} rates")
    return t


def botswana_2011(path):
    return _frame(_bw11(path), _bw_marriages(path, 30, "Botswana Vital Statistics Report 2011", "Table 9", "^TABLE 9", range(2001, 2012), range(2001, 2005)))


def botswana_2012(path):
    return _frame(_bw12(path))


def botswana_2013(path):
    return _frame(_bw13(path))


def botswana_2014(path):
    s = "Botswana Vital Statistics Report 2014"
    return _frame(_bw_marriages(path, 41, s, "Table M1", "^Table M1", range(2005, 2015), range(2005, 2015)),
                  _bw_rates(path, 20, s, "Table 3.4", range(2002, 2007)))


def botswana_2016(path):
    t = Table("Botswana Vital Statistics Report 2016", "Summary table, births", OCC, data_owner="nso")
    ls, ys = lines(path, 8), range(2011, 2017)
    v = [_row(ls, rx, 6) for rx in ("Male number$", "^Female number$", r"^Total \(registered\)")]
    cov = _row(ls, "^Birth registration Percent$", 6)
    for j, y in enumerate(ys[:-1]):                  # 2016 is held from the 2024 report
        add_up(f"Botswana births {y}", [v[0][j], v[1][j]], v[2][j], _KNOWN)
        for s, a in zip(_SEX, v):
            t.add(BIRTHS, y, a[j], sex=s)
        t.add(BIRTH_COV, y, cov[j], flag="against the births projected from the 2011 census", **_COV)
    return _frame(t, _bw16(path))


def botswana_2017(path):
    return _frame(_bw17(path), _bw_rates(path, 34, "Botswana Vital Statistics Report 2017", "Table 5.4", range(2007, 2018)))


# ---------------------------------------------------------------------------------------------- Zambia
_ZM = ["Central", "Copperbelt", "Eastern", "Luapula", "Lusaka", "Muchinga", "Northern", "North Western", "Southern", "Western"]


def zambia_2016(path):
    s, ls = "Zambia Vital Statistics Report 2016", lines(path, 35)
    b = Table(s, "Table 3.2", NS, data_owner="nso")
    part = between(ls, "^Table 3.2", "^Table 3.3 shows")
    for n in ["Zambia"] + _ZM:
        for y, v in zip((2013, 2014, 2015, 2016), _row(part, f"^{n}$", 4)):
            b.add(BIRTH_COV, y, v, **_COV, **({} if n == "Zambia" else b.place(n, "Province")))
    d = Table(s, "Table 3.3", NS, data_owner="nso")
    part = between(ls, "^Table 3.3:")
    rows = {n: _row(part, f"^{n}$", 3) for n in ["Zambia", "Rural", "Urban"] + _ZM}
    add_up("Zambia residence", [rows["Rural"][1], rows["Urban"][1]], rows["Zambia"][1], _KNOWN)
    add_up("Zambia provinces", [rows[n][1] for n in _ZM], rows["Zambia"][1], _KNOWN)
    for n, (est, reg, cov) in rows.items():
        kw = {} if n == "Zambia" else d.place(n, "Province")
        if n in ("Rural", "Urban"):
            kw = dict(locality=n.lower(), breakdown="residence", breakdown_label="Residence", characteristic=n)
        d.add(DEATHS, 2016, reg, **kw)
        d.add(DEATH_COV, 2016, cov, base_n=est, **_COV, **kw)
    return _frame(b, d)


# -------------------------------------------------------------------------------------------- DR Congo
_CD = {"Bas-Uele": "Bas-Uele", "Equateur": "Équateur", "Haut-Katanga": "Haut-Katanga", "Haut-Lomami": "Haut-Lomami", "Haut-Uele": "Haut-Uele",
       "Ituri": "Ituri", "Kasai": "Kasaï", "Kasai Central": "Kasaï-Central", "Kasai Oriental": "Kasaï Oriental", "Kinshasa": "Kinshasa",
       "Kongo Central": "Kongo Central", "Kwango": "Kwango", "Kwilu": "Kwilu", "Lomami": "Lomami", "Lualaba": "Lualaba", "Mai Ndombe": "Mai-Ndombe",
       "Maniema": "Maniema", "Mongala": "Mongala", "Nord Kivu": "Nord-Kivu", "Nord Ubangi": "Nord-Ubangi", "Sankuru": "Sankuru", "Sud Kivu": "Sud-Kivu",
       "Sud Ubangi": "Sud-Ubangi", "Tanganyika": "Tanganyika", "Tshopo": "Tshopo", "Tshuapa": "Tshuapa"}


def drc_2020(path):
    """Marriages and divorces by province. No national total is printed and several provinces did not report."""
    out, held = [], {}
    for y, page, ref in ((2015, 108, "Tableau 72"), (2016, 109, "Tableau 73")):
        t = Table("DR Congo Annuaire statistique 2020", ref, REG, data_owner="ministry")
        rows = {l.label: l.cells for l in between(lines(path, page), f"^{ref}", "^Source") if l.label in _CD}
        if set(_CD) - set(rows) - {"Kwango"}:
            raise ValueError(f"{ref}: missing {set(_CD) - set(rows)}")
        for n, c in rows.items():
            for topic, v in zip((MARRIAGES, DIVORCES), c):
                same = y == 2016 and v and held.get((n, topic)) == v
                flag = "Nord-Kivu and Sud-Kivu print the same figure, probably a misprint" if v == 9484 else "same figure as printed for 2015" if same else ""
                held[n, topic] = v
                t.add(topic, y, v, flag=flag, **t.place(_CD[n], "Province"))
        out.append(t)
    return _frame(*out)


# --------------------------------------------------------------------------------------- Cote d'Ivoire
_GRANTED = "Divorces granted by the courts"


def cote_divoire_2018(path):
    t = Table("Côte d'Ivoire rapport d'analyse de l'annuaire d'état civil 2018", "Graphique 3", REG, data_owner="ministry")
    chart = next(l for l in _chart(path, 19) if len(l) == 8)
    for y, v in zip(range(2015, 2019), chart[4:]):
        t.add(BIRTHS, y, v)
    for y, v in zip(range(2014, 2019), (74.8, 72.8, 74.8, 70.8, 72.2)):      # Graphique 2 is a picture, read by eye
        t.add(BIRTH_COV, y, v, table_ref="Graphique 2", flag="the text prints 70.4 as well" if y == 2017 else "", **_COV)
    ls = between(lines(path, 21), "^Tableau 7")
    reg, cov = _row(ls, "^Enregistrés$", 5), next(l.cells for l in ls if l.label.startswith("% d"))      # then Abidjan
    for y, a, b in zip(range(2014, 2019), reg, cov):
        t.add(DEATHS, y, a, table_ref="Tableau 7", flag="Tableau 6 prints 45,995" if y == 2016 else "")
        t.add(DEATH_COV, y, b, table_ref="Tableau 7", **_COV)
    rows = {l.cells[0]: l.cells[1:] for l in lines(path, 25) if l.label.startswith("ENSEMBLE") and len(l.cells) == 4}
    for y in (2016, 2017, 2018):
        t.add(MARRIAGES, y, rows[y][0], table_ref="Tableau 13")
        t.add(DIVORCES, y, rows[y][1], table_ref="Tableau 13", population=_GRANTED)
    return _frame(t)


def _chart(path, page):
    """Runs of six-figure data labels of a chart, in the order drawn (the axis labels end in three zeros)."""
    import pymupdf
    with pymupdf.open(path) as d:
        text = d[page - 1].get_text()
    v = [int(x) for x in re.findall(r"(?<!\d)\d{6}(?!\d)", text)]
    return [[x for x in v if x % 50000]]


def cote_divoire_2019(path):
    """Only 2019: the later years are held from the 2024 report."""
    t = Table("Côte d'Ivoire rapport d'analyse de l'annuaire d'état civil 2023", "Tableau 2", REG, data_owner="ministry")
    c = next(l.cells for l in lines(path, 15) if not l.label and len(l.cells) == 7 and l.cells[0] == 2019)
    for topic, v in ((BIRTHS, c[1]), (MARRIAGES, c[3]), (DEATHS, c[5])):
        t.add(topic, 2019, v)
    cov = next(l.cells for l in lines(path, 20) if l.label.startswith("% d") and len(l.cells) == 5)
    t.add(DEATH_COV, 2019, cov[0], table_ref="Tableau 3", **_COV)
    c = next(l.cells for l in lines(path, 27) if not l.label and len(l.cells) == 6 and l.cells[0] == 2019)
    t.add(DIVORCES, 2019, c[3], table_ref="Tableau 7", population=_GRANTED)
    return _frame(t)


# --------------------------------------------------------------------------------------------- Nigeria
_NG = {"F C T": "FCT", "Nassarawa": "Nasarawa"}


def nigeria_2017(path):
    s = "Nigeria Demographic Statistics Bulletin 2017"
    b = Table(s, "Table 5", REG, population="Births registered in the year, persons of all ages")
    rows = {l.label: l.cells[3] for p in (19, 20) for l in lines(path, p) if len(l.cells) == 4 and l.cells[3] and l.cells[3] > 10000}
    nat = rows.pop("NATIONAL")
    if len(rows) != 37:
        raise ValueError(f"Table 5: {len(rows)} states")
    b.add(BIRTHS, 2016, nat, flag=add_up("Nigeria births 2016", list(rows.values()), nat, _KNOWN))
    for n, v in rows.items():
        b.add(BIRTHS, 2016, v, **b.place(_NG.get(n, n), "State"))
    m = Table(s, "Table 8", REG, data_owner="other")
    chart = [l.cells[0] for l in lines(path, 24) if not l.label and len(l.cells) == 1 and l.cells[0] and l.cells[0] % 1000 and l.cells[0] > 50000]
    if len(chart) != 3:
        raise ValueError(f"Figure 5: {chart}")
    for y, v in zip((2014, 2015, 2016), chart):
        m.add(MARRIAGES, y, v, table_ref="Figure 5", flag="far more than the states printed in Table 8 add up to; 16 states did not report")
    rows = {l.label: l.cells for p, rx in ((24, "^Table 8"), (25, "^State$|^State 2014")) for l in between(lines(path, p), rx)
            if len(l.cells) == 3 and l.label and l.label != "State"}
    if len(rows) != 37:
        raise ValueError(f"Table 8: {len(rows)} states {list(rows)}")
    for n, c in rows.items():
        for y, v in zip((2014, 2015, 2016), c):
            m.add(MARRIAGES, y, v, flag="misprint: repeats the figures of Benue" if n == "Lagos" else "", **m.place(_NG.get(n, n), "State"))
    return _frame(b, m)


# ----------------------------------------------------------------------------------------------- Sudan
def sudan_2017(path):
    """Two charts whose data labels are text; the year of each bar was checked by eye (the labels follow the years)."""
    import pymupdf
    t = Table("Sudan CBS Birth and Death statistics", "Chart: Number of Births", NS, data_owner="nso")
    with pymupdf.open(path) as d:
        text = [" ".join(d[p].get_text().split()) for p in (1, 4)]
    b = re.fullmatch(r"Source: civil Register (\d+) (\d+) (\d+) 2015 2016 2017 Number of Births", text[0])
    m = re.search(r"(\d+) (\d+) (\d+) 2015 2016 2017 Number of Deaths", text[1])
    for k, y in enumerate((2015, 2016, 2017), 1):
        t.add(BIRTHS, y, int(b[k]), flag="very high for one year's births; may include late registrations, the source does not say")
        t.add(DEATHS, y, int(m[k]), table_ref="Chart: Number of Deaths", flag="very low against 2016 and 2017; kept as published" if y == 2015 else "")
    return _frame(t)


# parts that do not add up to the printed total, checked against the page
_KNOWN: set[str] = set()

PARSERS = {"tunisia_annuaire_1995_2001": tunisia_2001, "tunisia_annuaire_1998_2002": tunisia_2002, "tunisia_annuaire_2003_2007": tunisia_2007,
           "tunisia_annuaire_2008_2012": tunisia_2012, "tunisia_annuaire_2013_2017": tunisia_2017, "tunisia_annuaire_2014_2018": tunisia_2018,
           "botswana_vsr_2011": botswana_2011, "botswana_vsr_2012": botswana_2012, "botswana_vsr_2013": botswana_2013,
           "botswana_vsr_2014": botswana_2014, "botswana_vsr_2016": botswana_2016, "botswana_vsr_2017": botswana_2017,
           "zambia_vsr_2016": zambia_2016, "drc_annuaire_2020": drc_2020, "cote_divoire_analyse_2018": cote_divoire_2018,
           "cote_divoire_analyse_2023": cote_divoire_2019, "nigeria_demographic_bulletin_2017": nigeria_2017,
           "sudan_births_deaths_2017": sudan_2017}
_F = {"tunisia": "Tunisia", "botswana": "Botswana", "zambia": "Zambia", "drc": "DR_Congo", "cote": "Cote_dIvoire", "nigeria": "Nigeria", "sudan": "Sudan"}
SOURCE_FILE = {n: f"{_D}{_F[n.split('_')[0]]}/{n}.pdf" for n in PARSERS}

CHECKS = {
    "sudan_births_deaths_2017": [_c(BIRTHS, "2016", 2404577), _c(DEATHS, "2015", 9290), _c(DEATHS, "2017", 103542)],
    "tunisia_annuaire_1995_2001": [_c(BIRTHS, "1979", 218181), _c(BIRTHS, "1983", 216365), _c(BIRTHS, "1983", None, sex="male"), _c(DEATHS, "1994", 41272),
                                   _c(MARRIAGES, "1993", 54120), _c(DIVORCES, "1995", 7738), _c(BIRTHS, "1994", None)],
    "tunisia_annuaire_1998_2002": [_c(DEATHS, "2002", 46686), _c(MARRIAGES, "2002", 61322), _c(DIVORCES, "2001", 9706), _c(STILL, "1998", 1756)],
    "tunisia_annuaire_2003_2007": [_c(DEATHS, "2007", 48308), _c(MARRIAGES, "2003", 63676), _c(BIRTHS, "1990", 205315), _c(DIVORCES, "2006", 11711)],
    "tunisia_annuaire_2008_2012": [_c(BIRTHS, "2012", 207929), _c(DEATHS, "2008", 51258), _c(DIVORCES, "2012", 13256), _c(STILL, "2011", 2074)],
    "tunisia_annuaire_2013_2017": [_c(BIRTHS, "2013", 222962), _c(DEATHS, "2013", 25948, sex="female"), _c(MARRIAGES, "2013", 110119)],
    "tunisia_annuaire_2014_2018": [_c(BIRTHS, "2018", 104041, sex="male"), _c(DEATHS, "2014", 62785), _c(DIVORCES, "2018", 16750), _c(STILL, "2016", 2475)],
    "botswana_vsr_2011": [_c(DEATHS, "2011", 13301), _c(MARRIAGES, "2001", 4091), _c(MARRIAGES, "2003", 3874, category="After banns"),
                          _c(DEATHS, "2011", 3396, age_group="80+ years")],
    "botswana_vsr_2012": [_c(DEATHS, "2012", 12270), _c(DEATHS, "2012", 870, age_group="30-34 years")],
    "botswana_vsr_2013": [_c(DEATHS, "2013", 11967), _c(DEATHS, "2013", 6301, sex="male"), _c(DEATHS, "2013", 960, age_group="Under 1 year")],
    "botswana_vsr_2014": [_c(MARRIAGES, "2014", 5591), _c(MARRIAGES, "2005", 4379), _c("marriage_rate", "2002", 5.03)],
    "botswana_vsr_2016": [_c(BIRTHS, "2011", 39368), _c(BIRTHS, "2015", 23413, sex="male"), _c(BIRTH_COV, "2013", 83.7), _c(BIRTHS, "2016", None),
                          _c(DEATHS, "2016", 1041, age_group="Under 1 year")],
    "botswana_vsr_2017": [_c(DEATHS, "2017", 1971, age_group="85+ years"), _c("marriage_rate", "2015", 6.11), _c(DEATHS, "2017", None)],
    "zambia_vsr_2016": [_c(BIRTH_COV, "2013", 1.3), _c(DEATHS, "2016", 40889), _c(DEATH_COV, "2016", 65.0, geography="Lusaka")],
    "drc_annuaire_2020": [_c(MARRIAGES, "2015", 15317, geography="Kinshasa"), _c(DIVORCES, "2016", 18, geography="Maniema"), _c(MARRIAGES, "2016", None)],
    "cote_divoire_analyse_2018": [_c(BIRTHS, "2015", 626783), _c(BIRTHS, "2018", 635924), _c(DEATHS, "2014", 45023), _c(DIVORCES, "2017", 1317),
                                  _c(DEATH_COV, "2018", 18.0), _c(MARRIAGES, "2016", 26678)],
    "cote_divoire_analyse_2023": [_c(BIRTHS, "2019", 698615), _c(DEATHS, "2019", 51509), _c(DIVORCES, "2019", 1470), _c(DEATH_COV, "2019", 19.8)],
    "nigeria_demographic_bulletin_2017": [_c(BIRTHS, "2016", 7742488), _c(BIRTHS, "2016", 146668, geography="FCT"), _c(MARRIAGES, "2014", 67445),
                                          _c(MARRIAGES, "2016", 3363, geography="Ogun")],
}
