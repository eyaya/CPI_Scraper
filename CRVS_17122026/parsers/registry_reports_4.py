"""Registered events of countries whose registers were missing or thin before December 2026, second part:
Equatorial Guinea, Ghana (births) and mainland Tanzania, and the declaration of births and deaths to
civil registration as asked in the censuses of Mali and Senegal.
"""
from __future__ import annotations

import re

from ._admin import (BIRTH_COV, BIRTHS, CAUSE, DEATH_COV, DEATHS, DIVORCES, MARRIAGES, STILL, Table, add_up, between, lines)
from .registry_reports import _frame, _row
from .registry_reports_3 import _COV, _D, _SEX, NOSEX, OCC, REG, _age, _c, _say

# ----------------------------------------------------------------------------------- Equatorial Guinea
_GQ = "events reported by health facilities, private clinics and local councils, not entries in the civil register"
_GQM = "Customary marriages recorded by village and neighbourhood councils"
_GQD = "Customary marriages dissolved before village and neighbourhood councils"


def _guinea_ecuatorial(y, p2, p5, pm, pd_):
    def parse(path):
        s = f"Equatorial Guinea Hechos Vitales {y}"
        b = Table(s, "Tabla 2", OCC, data_owner="nso")
        c = [l.cells for l in lines(path, p2) if re.search(r"Total$", l.label) and len(l.cells) == 7][0]
        add_up(f"Tabla 2 {y}", c[:2], c[2])
        add_up(f"Tabla 2 {y} fetal", c[3:5], c[5])
        for j, sex in enumerate(_SEX):
            b.add(BIRTHS, y, c[j], sex=sex, flag=_GQ)
            b.add(STILL, y, c[3 + j], sex=sex, flag=_GQ, population="Foetal deaths")
        d = Table(s, "Tabla 5" if y == 2023 else "Tabla 4", OCC, data_owner="nso")
        n = {}
        for l in lines(path, p5):
            m = re.match(r"(Menos de 1|\d+ ?- ?\d+ años|75 años y más|Sin especificar|Total) ([\dn].+)", l.text)
            if m:
                v = [re.sub(r"[^\d]", "", x) if re.fullmatch(r"\d{1,3}\.\d{3}", x) else x.replace(",", ".") for x in m[2].split()]
                v = [None if x == "nd" else float(x) if "." in x else int(x) for x in v if re.fullmatch(r"nd|[\d.]+", x)]
                n.setdefault(m[1], v)
        k = 4 if y == 2023 else 2
        ages = {a: v[k] for a, v in n.items() if a != "Total"}
        if len(ages) != 12:
            raise ValueError(f"deaths by age {y}: {n}")
        tot = n["Total"][k]
        add_up(f"deaths by age {y}", list(ages.values()), tot, _KNOWN)
        d.add(DEATHS, y, tot, flag=f"{NOSEX}; {_GQ}" if y == 2023 else _GQ)
        for a, v in ages.items():
            d.add(DEATHS, y, v, age_group="Not stated" if a.startswith("Sin") else _age(a), flag=_GQ)
        if y == 2023:
            d.add(DEATHS, y, n["Total"][0], sex="male", flag=f"{NOSEX}; {_GQ}")
            d.add(DEATHS, y, n["Total"][2], sex="female", flag=f"{NOSEX}; {_GQ}")
        m = Table(s, "Marriages and divorces (text)", OCC, data_owner="nso")
        m.add(MARRIAGES, y, _say(path, pm, r"total de (\d+) matrimonios consuetudinarios")[0], population=_GQM, flag=_GQ)
        m.add(DIVORCES, y, _say(path, pd_, r"total de (\d+) casos de disolución")[0], population=_GQD, flag=_GQ)
        out = [b, d, m]
        if y == 2024:
            out += [_gq_districts(s, path), _gq_causes(s, path)]
        return _frame(*out)
    return parse


def _gq_districts(s, path):
    r = Table(s, "Tabla 7", OCC, data_owner="nso")
    rows, ls = {}, lines(path, 34)
    for i, l in enumerate(ls):
        lab, c = l.label, l.cells
        g = re.match(r"(Bata) ([\d. ]+) Hechos", l.text)
        if g:                                      # the vertical page title runs into this line
            lab, c = g[1], [int(x.replace(".", "")) for x in g[2].split()]
        if len(c) == 8:
            rows["Nsok-Nsomo" if not lab and ls[i - 1].text.startswith("Nsok-") else lab] = c
    nat = rows.pop("Total")
    if len(rows) != 19 or "" in rows:
        raise ValueError(f"Tabla 7: {list(rows)}")
    add_up("Tabla 7", [c[3] for c in rows.values()], nat[3], _KNOWN)
    for n, c in rows.items():
        add_up(f"Tabla 7 {n}", c[:3], c[3], _KNOWN)
        for sex, v in (("male", c[0]), ("female", c[1]), ("total", c[3])):
            r.add(BIRTHS, 2024, v, sex=sex, flag=f"{NOSEX}; {_GQ}" if c[2] else _GQ, **r.place(n, "District"))
    return r


def _gq_causes(s, path):
    q = Table(s, "Tabla 14", OCC, data_owner="nso", population="Deaths in health facilities")
    got = {}
    for l in between(lines(path, 39), r"^Causa de mortalidad") + lines(path, 40):
        if len(l.cells) == 3:
            got[l.label or "Trastornos mentales y del comportamiento debidos al uso de sustancias psicoactivas"] = l.cells
        elif re.search(r"\D \d+ \d+ \d+ (2024|vitales)$", l.text):
            got[re.sub(r" \d.*", "", l.text)] = [int(x) for x in l.text.split()[-4:-1]]
    nat = got.pop("Total")
    for j in range(3):
        add_up(f"Tabla 14 {j}", [c[j] for c in got.values()], nat[j], _KNOWN)
    for cause, c in got.items():
        q.add(CAUSE, 2024, c[2], category=cause, flag="cause as printed, spelling included")
    return q


equatorial_guinea_2023 = _guinea_ecuatorial(2023, 11, 19, 21, 23)
equatorial_guinea_2024 = _guinea_ecuatorial(2024, 16, 26, 29, 31)

# ----------------------------------------------------------------------------------------------- Ghana
# Tables 1 and 3 are pictures in the PDF, read by eye; Table 3 is checked against the text tables 4 and 9
_GH = {2010: 479717, 2011: 493872, 2012: 475731, 2013: 463409, 2014: 476447, 2015: 491268, 2016: 532440, 2017: 551933, 2018: 610657,
       2019: 707064, 2020: 601111, 2021: 629537}
_GH3 = {"Ghana": (730537, 677140, 343913, 333227, 92.7), "Western": (46405, 44759, 22217, 22542, 96.5), "Central": (65897, 50410, 25687, 24723, 76.5),
        "Greater Accra": (105502, 104610, 52576, 52034, 99.2), "Eastern": (65173, 47051, 24050, 23001, 72.2), "Volta": (37371, 29436, 14695, 14741, 78.8),
        "Ashanti": (126913, 137887, 69403, 68484, 108.6), "Bono": (28073, 23187, 12049, 11138, 82.6), "Northern": (72447, 68329, 34946, 33383, 94.3),
        "Upper East": (32021, 29648, 15269, 14379, 92.6), "Upper West": (23756, 24117, 12422, 11695, 101.5), "North East": (21112, 17647, 9171, 8476, 83.6),
        "Oti": (21359, 18649, 9829, 8820, 87.3), "Bono East": (32663, 28824, 14786, 14038, 88.2), "Ahafo": (13804, 13920, 6967, 6953, 100.8),
        "Western North": (20366, 17468, 8898, 8570, 85.8), "Savannah": (17674, 21198, 10948, 10250, 119.9)}


def _gh_rows(ls, n):
    return {re.sub(r"^GT\.? ", "GREATER ", l.label).title(): l.cells for l in ls if len(l.cells) == n}


def ghana_births_2022(path):
    s = "Ghana Statistical Report on Birth Registration 2022"
    t = Table(s, "Table 1", REG)
    for y, v in _GH.items():
        t.add(BIRTHS, y, v)
    r = Table(s, "Table 3", REG)
    text = _gh_rows(between(lines(path, 44), "^Table 4", "^Table 5"), 2)
    if {n: c[0] for n, c in text.items()} != {n: v[1] for n, v in _GH3.items()}:
        raise ValueError(f"Table 4 does not agree with Table 3: {text}")
    for k in range(4):
        add_up(f"Table 3 column {k}", [v[k] for n, v in _GH3.items() if n != "Ghana"], _GH3["Ghana"][k], _KNOWN)
    for n, (exp, tot, m, f, cov) in _GH3.items():
        add_up(f"Table 3 {n}", [m, f], tot)
        kw = {} if n == "Ghana" else r.place(n, "Region of registration")
        for sex, v in (("male", m), ("female", f), ("total", tot)):
            r.add(BIRTHS, 2022, v, sex=sex, **kw)
        r.add(BIRTH_COV, 2022, cov, base_n=exp, population="Children under one year expected in the year", **_COV, **kw)
    d = Table(s, "Table 9", REG)
    rows = _gh_rows(between(lines(path, 47), "^Table 9"), 3)
    if set(rows) != set(_GH3):
        raise ValueError(f"Table 9: {list(rows)}")
    for n, c in rows.items():
        add_up(f"Table 9 {n}", c[1:], c[0], _KNOWN)
        kw = {} if n == "Ghana" else d.place(n, "Region of registration")
        d.add(BIRTHS, 2022, c[1], category="Registered within 90 days", **kw)
        d.add(BIRTHS, 2022, c[2], category="Registered after 90 days", **kw)
    return _frame(t, r, d)


# -------------------------------------------------------------------------------------------- Tanzania
_TZ = ["Dodoma", "Arusha", "Kilimanjaro", "Tanga", "Morogoro", "Pwani", "Dar es Salaam", "Lindi", "Mtwara", "Ruvuma", "Iringa", "Mbeya", "Singida",
       "Tabora", "Rukwa", "Kigoma", "Shinyanga", "Kagera", "Mwanza", "Mara", "Manyara", "Njombe", "Katavi", "Simiyu", "Geita", "Songwe"]


def tanzania_vsr_2024(path):
    s, yrs = "Tanzania Vital Statistics Report 2024 (RITA)", (2020, 2021, 2022, 2023)
    main = dict(geography="Mainland Tanzania")
    allages = "Births registered in the year, persons of all ages"
    b = Table(s, "Table 4.1", REG, **main)
    ls = lines(path, 43)
    rows = {l.label: l.cells for l in ls if len(l.cells) == 5}
    rows["26"] = next(l.cells[1:] for l in ls if not l.label and len(l.cells) == 6 and l.cells[0] == 26)
    rate = [float(x) for x in re.findall(r"([\d.]+)%", next(l.text for l in ls if l.text.startswith("Completeness rate")))]
    ages = {"0-4": "0-4 years", "5-17": "5-17 years", "18-25": "18-25 years", "26": "26 years and over"}
    for j, y in enumerate(yrs):
        bad = add_up(f"4.1 {y}", [rows[a][j] for a in ages], rows["All ages"][j], _KNOWN)
        b.add(BIRTHS, y, rows["All ages"][j], population=allages, flag=bad)
        for a, n in ages.items():
            b.add(BIRTHS, y, rows[a][j], population=allages, category=f"Registered at age {n}", flag=bad)
        b.add(BIRTH_COV, y, rate[j], time_basis=OCC, **_COV)
    d = Table(s, "Table 5.1", REG, **main)
    ls = lines(path, 61)
    for j, y in enumerate(yrs):
        d.add(DEATHS, y, _row(ls, "^Registered deaths by year", 4)[j])
        d.add(DEATH_COV, y, _row(ls, "^Registration completeness rate", 4)[j], time_basis=OCC, **_COV)
    out = [b, d]
    for topic, cov, page, ref, pop, own, lab in (
            (BIRTHS, BIRTH_COV, 44, "Table 4.2", "Live births registered in the year of birth", 0, "Region of occurrence"),
            (DEATHS, DEATH_COV, 63, "Table 5.2", "Deaths registered in the year of death", 1, "Region of residence")):
        t = Table(s, ref, OCC)
        rows = [l for l in lines(path, page) if len(l.cells) == 12]
        nat = next(l for l in rows if not l.label and l.cells[1 - own] > 300000)
        reg = [l for l in rows if l is not nat]
        if len(reg) != 26 or any(l.label and l.label != n for l, n in zip(reg, _TZ)):
            raise ValueError(f"{ref}: {[l.label for l in reg]}")
        for j, y in enumerate(yrs):
            bad = add_up(f"{ref} {y}", [l.cells[3 * j + own] for l in reg], nat.cells[3 * j + own], _KNOWN)
            t.add(topic, y, nat.cells[3 * j + own], population=pop, flag=bad, **main)
            for n, l in zip(_TZ, reg):
                t.add(topic, y, l.cells[3 * j + own], population=pop, **t.place(n, lab))
                t.add(cov, y, l.cells[3 * j + 2], base_n=l.cells[3 * j + 1 - own], **_COV, **t.place(n, lab))
        out.append(t)
    m = Table(s, "Section 7.1.1", REG, **main)
    # Figure 7.1 (marriages) is a copy of the chart of divorces, so only the three years given in the text are read
    v = _say(path, 81, r"compared to 2021, from ([\d,]+) to ([\d,]+), .*?compared to ([\d,]+) in 2023")
    for y, x in zip((2021, 2022, 2023), v):
        m.add(MARRIAGES, y, x, population="Marriage returns registered")
    _say(path, 82, r"from (447) to (711), a 59.1% increase.*?2020 and 2023 was (537)")
    for y, x in {2020: 466, 2021: 523, 2022: 447, 2023: 711}.items():      # Figure 7.2 is a picture
        m.add(DIVORCES, y, x, table_ref="Figure 7.2", flag="most divorces granted by the courts are not sent to the register")
    return _frame(*out, m)


# -------------------------------------------------------------------------------- Mali, Senegal (censuses)
_CENSUS = dict(data_owner="nso", survey_type="census", frequency="ad_hoc", **_COV)
_DECL = "Deaths in the 12 months before the census, declared to civil registration"


def _res(loc):
    return {} if loc == "all" else dict(locality=loc, breakdown="residence", breakdown_label="Residence", characteristic=loc.title())


def mali_census_2022(path):
    s = "Mali RGPH5 2022"
    t = Table(s, "Tableau 2.2", "survey", population="Resident population", **_CENSUS)
    both = (("birth_registration_rate", 0), ("birth_certificate_rate", 3))
    ls = lines(path, 42)
    i = next(k for k, l in enumerate(ls) if l.text.startswith("Tableau 2.3"))
    for loc, lab in (("all", "Ensemble"), ("urban", "Urbain"), ("rural", "Rural")):
        c = _row(ls[:i], f"^{lab}$", 6)
        for topic, k in both:
            for j, sex in enumerate(_SEX):
                bad = "misprint: above the rate of both sexes together" if (loc, topic, sex) == ("rural", "birth_registration_rate", "female") else ""
                t.add(topic, 2022, c[k + j], sex=sex, flag=bad, **_res(loc))
    rows = {l.label: l.cells for l in ls[i:] + lines(path, 43) if len(l.cells) == 6 and l.label != "Ensemble"}
    if len(rows) != 20:
        raise ValueError(f"Tableau 2.3: {list(rows)}")
    cuts = [(c, dict(table_ref="Tableau 2.3", **t.place(n, "Région"))) for n, c in rows.items()]
    cuts += [(l.cells, dict(table_ref="Tableau 2.4", age_group=_age(l.label))) for l in lines(path, 44)
             if len(l.cells) == 6 and l.label in ("0 an", "1-4 ans", "5-9 ans")]
    for c, kw in cuts:
        for topic, k in both:
            for j, sex in enumerate(_SEX):
                t.add(topic, 2022, c[k + j], sex=sex, **kw)
    d = Table(s, "Tableau 4.1", "survey", population=_DECL, **_CENSUS)
    ls = [l.cells for l in lines(path, 68) if len(l.cells) == 4]
    if len(ls) != 9 or ls[-1][3] != 97005:
        raise ValueError("Tableau 4.1 changed")
    for k, loc in enumerate(("urban", "rural", "all")):
        for j, sex in enumerate(_SEX):
            d.add(DEATH_COV, 2022, ls[3 * k + j][0], sex=sex, base_n=ls[3 * k + j][3], **_res(loc))
    rows = {l.label: l.cells[0] for l in lines(path, 70) if len(l.cells) == 1 and l.label[:1].isalpha() and "INSTAT" not in l.label}
    if rows.pop("Ensemble", None) != 30.5 or len(rows) != 20:
        raise ValueError(f"Graphique 4.1: {list(rows)}")
    for n, v in rows.items():
        d.add(DEATH_COV, 2022, v, table_ref="Graphique 4.1", **d.place(n.replace("District de ", ""), "Région"))
    return _frame(t, d)


def senegal_census_2013(path):
    t = Table("Senegal RGPHAE 2013", "Conclusion", "survey", **_CENSUS)
    births, deaths = _say(path, 13, r"des naissances \((\d+,\d)%\) et des décès \((\d+,\d)%\) au niveau national")
    t.add("birth_registration_rate", 2013, births, population="Resident population", flag="holds a birth certificate or a late-registration judgment")
    t.add(DEATH_COV, 2013, deaths, population=_DECL, flag="Table 2 prints 30.0 percent, with 6.4 percent not answered")
    return t.frame()


# parts that do not add up to the printed total, checked against the page
_KNOWN = {"Table 3 column 0", "Table 4.2 2020", "Table 4.2 2021"}

PARSERS = {"equatorial_guinea_hechos_2023": equatorial_guinea_2023, "equatorial_guinea_hechos_2024": equatorial_guinea_2024,
           "ghana_bdr_births_2022": ghana_births_2022, "tanzania_vsr_2024": tanzania_vsr_2024, "mali_census_2022": mali_census_2022,
           "senegal_census_2013": senegal_census_2013}
_F = {"equatorial": "Equatorial_Guinea", "ghana": "Ghana", "tanzania": "Tanzania", "mali": "Mali", "senegal": "Senegal"}
SOURCE_FILE = {n: f"{_D}{_F[n.split('_')[0]]}/{n}.pdf" for n in PARSERS}

CHECKS = {
    "equatorial_guinea_hechos_2023": [_c(BIRTHS, "2023", 15167), _c(DEATHS, "2023", 2400), _c(MARRIAGES, "2023", 243), _c(DIVORCES, "2023", 46),
                                      _c(DEATHS, "2023", 295, age_group="45-54 years")],
    "equatorial_guinea_hechos_2024": [_c(BIRTHS, "2024", 14405), _c(DEATHS, "2024", 2805), _c(MARRIAGES, "2024", 421), _c(DIVORCES, "2024", 60),
                                      _c(BIRTHS, "2024", 4771, geography="Bata"), _c(CAUSE, "2024", 191, category="VIH")],
    "ghana_bdr_births_2022": [_c(BIRTHS, "2010", 479717), _c(BIRTHS, "2022", 677140), _c(BIRTHS, "2022", 257295, category="Registered within 90 days"),
                              _c(BIRTH_COV, "2022", 92.7), _c(BIRTHS, "2022", 28824, geography="Bono East")],
    "tanzania_vsr_2024": [_c(BIRTHS, "2021", 1991603, population="Births registered in the year, persons of all ages"), _c(DEATHS, "2023", 34224, population="Deaths"), _c(MARRIAGES, "2022", 51011), _c(MARRIAGES, "2020", None),
                          _c(DIVORCES, "2023", 711), _c(BIRTH_COV, "2022", 14.0), _c(DEATH_COV, "2023", 11.4, geography="Dar es Salaam")],
    "mali_census_2022": [_c("birth_registration_rate", "2022", 89.9), _c(DEATH_COV, "2022", 30.5), _c(DEATH_COV, "2022", 68.9, geography="Bamako"),
                         _c("birth_certificate_rate", "2022", 77.5, locality="rural")],
    "senegal_census_2013": [_c("birth_registration_rate", "2013", 79.7), _c(DEATH_COV, "2013", 30.8)],
}
