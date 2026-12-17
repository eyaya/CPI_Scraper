"""Yearbooks of the civil registration offices themselves (and, for divorces, of the courts through them):
births, deaths, marriages and divorces entered in the registers, by first-level area where printed.

- Algeria: ONS, from the returns of every commune's civil registration office; divorces from the Ministry of Justice.
- Benin: INStaD with the identification agency ANIP, annual civil registration yearbook.
- Cote d'Ivoire: yearbook of the Ministry of the Interior (the national totals are in `cote_divoire_etat_civil_2024`).
- Ghana: Births and Deaths Registry, statistical report on death registration.
- Niger: INS study of the registration slips received from the communes, 2007-2011.
"""
from __future__ import annotations

import re

from ._admin import BIRTH_COV, BIRTHS, DEATH_COV, DEATHS, DIVORCES, INFANT, MARRIAGES, STILL, Table, add_up, between, lines

REG, NS = "registration", "not_stated"
MF = ("male", "female", "total")
_COV = dict(measure="share", unit="percent")
_D = "indicators/crvs/source_data/"


def _frame(*tables):
    tables[0].rows = [r for t in tables for r in t.rows]
    return tables[0].frame()


def _row(ls, label, n):
    hit = [l.cells for l in ls if re.search(label, l.label) and len(l.cells) == n]
    if len(hit) != 1:
        raise ValueError(f"{len(hit)} lines {label!r} with {n} figures")
    return hit[0]


# ---------------------------------------------------------------------------------------------- Algeria
def algeria(path):
    s = "Algeria Démographie algérienne 2020-2023"
    m = Table(s, "Tableau 12", REG, data_owner="nso")
    for page, years in ((19, (2023, 2022)), (20, (2021, 2020))):
        rows = [l for l in lines(path, page) if len(l.cells) >= 13]
        tot = [l.cells for l in rows if not l.label]
        mon = [l.cells for l in rows if l.label]
        if len(tot) != 2 or len(mon) != 24:
            raise ValueError(f"Tableau 12 page {page}: {len(tot)} totals, {len(mon)} months")
        for j, (y, c) in enumerate(zip(years, tot)):
            if len(c) == 14 and c[8:10] == [1, 7797]:          # 2023 infant deaths, printed "1 7797"
                c = c[:8] + [17797] + c[10:]
            for k in range(13):                                # the twelve months prove the columns
                add_up(f"Tableau 12 {y} column {k}", [x[k] for x in mon[12 * j:12 * j + 12]], c[k], _KNOWN)
            for i, topic in enumerate((BIRTHS, DEATHS, INFANT, STILL)):
                a, b, t = c[3 * i:3 * i + 3]
                flag = add_up(f"Tableau 12 {topic} {y}", [a, b], t, _KNOWN)
                for sex, v in zip(MF, (a, b, t)):
                    m.add(topic, y, v, sex=sex, flag=flag)
            m.add(MARRIAGES, y, c[12])
    h = Table(s, "Tableau 1", REG, data_owner="nso")
    yrs = list(range(2007, 2024))
    p6, p8 = lines(path, 6), lines(path, 8)
    for ls, label, topic, what in ((p6, r"^Nombre de Naissances \(en milliers\)", BIRTHS, "births"), (p6, r"^Nombre de Décès \(en milliers\)", DEATHS, "deaths"),
                                   (p8, r"^Effectif des mariages \(en milliers\)", MARRIAGES, "")):
        c = _row(ls, label, 17)
        for y, v in zip(yrs, c):
            if y < 2020:                                        # exact figures from 2020: Tableau 12
                h.add(topic, y, v * 1000, flag="printed in thousands" + (
                    f"; {what} corrected by the publisher for under-registration until 2019" if what else ""))
    for y, v in zip(yrs, _row(p6, r"^Nombre de Décès Infantiles$", 17)):
        if y < 2020:
            h.add(INFANT, y, v, flag="corrected by the publisher for under-registration until 2019")
    # the divorce row has glyphs laid over each other in 2014 and 2015; all other years are read from the text
    c = [int(x.replace(" ", "")) for x in re.findall(r"\d\d \d{3}", re.sub(r"\s+", " ", _divorce_text(path)))]
    c = c[:7] + [60844, 59909] + c[-8:]
    if len(c) != 17 or [c[0], c[6], c[9], c[-1]] != [34137, 57461, 62128, 93402]:
        raise ValueError(f"Tableau 1 divorces: {c}")
    rate = _row(p8, r"^Effectif des mariages \(en milliers\)", 17)
    for y, v, mar in zip(yrs, c, rate):
        if not 0.09 < v / (1000 * mar) < 0.35:
            raise ValueError(f"Tableau 1 divorces {y}: {v} against {mar} thousand marriages")
        h.add(DIVORCES, y, v, data_owner="ministry", time_basis=NS, population="Divorces granted by the courts",
              flag="from the Ministry of Justice")
    return _frame(m, h)


def _divorce_text(path):
    import pymupdf
    with pymupdf.open(path) as doc:
        t = doc[7].get_text()
    return t[t.index("Effectif des divorces"):t.index("Taux brut de divortialité")]


# ------------------------------------------------------------------------------------------------ Benin
_BJ = {"ALIBORI": "Alibori", "ATACORA": "Atacora", "ATLANTIQUE": "Atlantique", "BORGOU": "Borgou", "COLLINES": "Collines", "COUFFO": "Couffo",
       "DONGA": "Donga", "LITTORAL": "Littoral", "MONO": "Mono", "OUEME": "Ouémé", "OUÉMÉ": "Ouémé", "PLATEAU": "Plateau", "ZOU": "Zou"}


def _benin(year, pages, cols):
    """cols: position of births m/f/t, deaths m/f/t, marriages, birth rate in the annex table."""
    def parse(path):
        t = Table(f"Benin annuaire des statistiques de l'état civil {year}", "Annexe 1", REG, data_owner="nso")
        data = {}
        for p in pages:
            for l in lines(path, p):
                n = "Total country" if l.label.upper() in ("BENIN", "BÉNIN") else _BJ.get(l.label)
                if n and len(l.cells) == cols["n"] and n not in data:
                    data[n] = l.cells
                if not l.label and l.cells[:5] == [None, 0, 0, 0, 0]:       # "-": events without a department (2023)
                    data["Department not stated"] = [0] + l.cells[1:] + [None]
        if len(data) != 13 + bool(cols["nd"]):
            raise ValueError(f"Annexe {year}: {sorted(data)}")
        for k in [*cols[BIRTHS], *cols[DEATHS], cols[MARRIAGES]]:
            add_up(f"Annexe {year} column {k}", [c[k] for n, c in data.items() if n != "Total country"], data["Total country"][k], _KNOWN)
        for n, c in data.items():
            where = {} if n == "Total country" else t.place(n, "Department")
            for topic in (BIRTHS, DEATHS):
                m, f, tot = (c[k] for k in cols[topic])
                if not tot:
                    continue
                flag = "total includes sex unknown" if topic == BIRTHS and cols["nd"] and c[cols["nd"]] else add_up(
                    f"Annexe {year} {topic} {n}", [m, f], tot, _KNOWN)
                for sex, v in zip(MF, (m, f, tot)):
                    t.add(topic, year, v, sex=sex, flag=flag, **where)
            t.add(MARRIAGES, year, c[cols[MARRIAGES]], **where)
            t.add("crude_birth_rate", year, c[-1], flag="publisher's rate: registered births per 1,000 people", **where)
        return t.frame()
    return parse


benin_2022 = _benin(2022, (41, 42, 43, 44), {"n": 10, "nd": None, BIRTHS: (0, 1, 2), DEATHS: (4, 5, 6), MARRIAGES: 7})
benin_2023 = _benin(2023, (45, 46, 47, 48, 49), {"n": 11, "nd": 2, BIRTHS: (0, 1, 3), DEATHS: (5, 6, 7), MARRIAGES: 8})


# ---------------------------------------------------------------------------------------- Cote d'Ivoire
_CI = {
    "abidjan": "Abidjan", "yamoussoukro": "Yamoussoukro", "agneby tiassa": "Agnéby-Tiassa", "bafing": "Bafing", "bagoue": "Bagoué",
    "belier": "Bélier", "bere": "Béré", "bounkani": "Bounkani", "cavally": "Cavally", "folon": "Folon", "gbeke": "Gbêkê", "gbokle": "Gbôklé",
    "goh": "Gôh", "gontougo": "Gontougo", "grands ponts": "Grands-Ponts", "guemon": "Guémon", "hambol": "Hambol",
    "haut sassandra": "Haut-Sassandra", "iffou": "Iffou", "indenie djuablin": "Indénié-Djuablin", "kabadougou": "Kabadougou",
    "loh djiboua": "Lôh-Djiboua", "marahoue": "Marahoué", "me": "La Mé", "moronou": "Moronou", "nawa": "Nawa", "n zi": "N'Zi", "poro": "Poro",
    "san pedro": "San-Pédro", "sud comoe": "Sud-Comoé", "tchologo": "Tchologo", "tonkpi": "Tonkpi", "worodougou": "Worodougou",
}


def _ci_name(label):
    from core.standardise_base import norm
    n = re.sub(r"[^a-z]+", " ", norm(label)).strip()
    if n.startswith("ensemble"):
        return "Total"
    n = re.sub(r"^(?:district (?:autonome|a) |region |)(?:de l |de la |des |du |de |d |)", "", n)
    return _CI.get(n)


def _ci_rows(path, pages, n):
    """{region: first n figures}, the last columns being signed percentages of change."""
    out = {}
    for p in pages:
        for l in lines(path, p):
            m = re.match(rf"^(.*?[A-Za-zÔÉ'’]) ((?:\d+ ){{{n - 1}}}\d+)(?= |$)", l.text)
            name = _ci_name(m[1]) if m else None
            if name and name not in out:
                out[name] = [int(x) for x in m[2].split()]
    if len(out) != 34:
        raise ValueError(f"page {pages}: {len(out)} areas, missing {sorted(set(_CI.values()) - set(out))}")
    return out


def cote_divoire_annuaire(path):
    s, label = "Côte d'Ivoire annuaire statistique d'état civil 2024", "Region or autonomous district"
    out = []
    for topic, pages, ref in ((BIRTHS, (40, 41), "Tableau 8"), (DEATHS, (73,), "Tableau 29"), (MARRIAGES, (47,), "Tableau 12")):
        t = Table(s, ref, REG, data_owner="ministry")
        data = _ci_rows(path, pages, 5)
        for j, y in enumerate(range(2020, 2025)):
            add_up(f"{ref} {y}", [c[j] for n, c in data.items() if n != "Total"], data["Total"][j], _KNOWN)
            for n, c in data.items():
                if n != "Total":                # national: the analysis report
                    t.add(topic, y, c[j], **t.place(n, label))
        out.append(t)
    for topic, pages, ref in ((BIRTHS, (25,), "Tableau 5A"), (DEATHS, (68, 69, 70, 71, 72), "Tableau 28")):
        t = Table(s, ref, REG, data_owner="ministry")
        data = _ci_rows(path, pages, 3)
        for k in range(3):
            add_up(f"{ref} column {k}", [c[k] for n, c in data.items() if n != "Total"], data["Total"][k], _KNOWN)
        for n, (m, f, tot) in data.items():
            add_up(f"{ref} {n}", [m, f], tot, _KNOWN)
            if n != "Total":
                t.add(topic, 2024, m, sex="male", **t.place(n, label))
                t.add(topic, 2024, f, sex="female", **t.place(n, label))
        out.append(t)
    return _frame(*out)


# ------------------------------------------------------------------------------------------------ Ghana
_GH_OLD = {"Volta": "Volta before Oti was split off in 2019", "Northern": "Northern before Savannah and North East were split off in 2019",
           "Western": "Western before Western North was split off in 2019", "Brong Ahafo": "former region, split in 2019"}


def ghana_deaths_2022(path):
    s = "Ghana Statistical Report on Death Registration 2022"
    t = Table(s, "Table 7", REG, data_owner="civil_registration_authority")
    rows = {re.sub(r"^Gt\.? ", "Greater ", l.label): l.cells for l in lines(path, 40) if l.label and len(l.cells) in (3, 10)}
    if len(rows) != 17:
        raise ValueError(f"Table 7: {sorted(rows)}")
    for j, y in enumerate(range(2013, 2023)):
        vals = {n: (c[j] if len(c) == 10 else c[j - 7] if j >= 7 else None) for n, c in rows.items()}
        flag = add_up(f"Table 7 {y}", [v or 0 for n, v in vals.items() if n != "National"], vals["National"], _KNOWN)
        t.add(DEATHS, y, vals["National"], flag=flag)
        for n, v in vals.items():
            if n != "National":
                new = "Bono" if n == "Brong Ahafo" and y >= 2020 else n
                old = _GH_OLD.get(n, "") if y < 2020 else ""
                t.add(DEATHS, y, v, flag=old, **t.place(new, "Region of registration"))
    # Table 1 is a picture in the PDF; 2010-2012 were read from it by eye (2013-2021 are the figures of Table 7)
    for y, v in {2010: 52251, 2011: 58399, 2012: 54551}.items():
        t.add(DEATHS, y, v, table_ref="Table 1")
    x = Table(s, "Table 9", REG, data_owner="civil_registration_authority")
    got = [l.cells for p in (42, 43) for l in lines(path, p) if l.label == "National" and len(l.cells) == 13]
    if len(got) != 3:
        raise ValueError(f"Table 9: {len(got)} national rows")
    for c in got:
        add_up("Table 9 months", c[1:], c[0], _KNOWN)
    both, m, f = (c[0] for c in got)
    add_up("Table 9 sex", [m, f], both, _KNOWN)
    x.add(DEATHS, 2022, m, sex="male")
    x.add(DEATHS, 2022, f, sex="female")
    w = Table(s, "Table 4", REG, data_owner="civil_registration_authority")
    c = _row(lines(path, 38), r"^National$", 6)
    add_up("Table 4", c[:5], c[5], _KNOWN)
    for k, v in zip(("Occurred in a hospital", "Occurred in a clinic", "Occurred in a maternity home", "Occurred at home", "Occurred elsewhere"), c):
        w.add(DEATHS, 2022, v, category=k)
    return _frame(t, x, w)


# ------------------------------------------------------------------------------------------------ Niger
def niger_2011(path):
    s, yrs = "Niger statistiques de l'état civil 2007-2011", list(range(2007, 2012))
    flag0 = "slips received by the statistics office, not all registered events"
    out = []

    def areas(t, page, start, n, pick, total, topic):
        data = {"Tillabéri" if l.label.startswith("Tillab") else l.label: l.cells
                for l in between(lines(path, page), start) if len(l.cells) == n}
        tot = data.pop(total)
        if len(data) != 8:
            raise ValueError(f"{t.base['table_ref']}: {sorted(data)}")
        for j, y in enumerate(yrs):
            k = pick(j)
            bad = add_up(f"{t.base['table_ref']} {y}", [c[k] for c in data.values()], tot[k], _KNOWN)
            t.add(topic, y, tot[k], flag="; ".join(x for x in (flag0, bad) if x))
            for r, c in data.items():
                t.add(topic, y, c[k], flag=flag0, **t.place(r, "Region of registration"))
        return data, tot

    b = Table(s, "Tableau 3.2", REG, data_owner="nso")
    sx = [l for l in lines(path, 32) if len(l.cells) == 15]
    ls = lines(path, 32)
    data = {"Tillabéri" if l.label.startswith("Tillab") else l.label: l.cells for l in ls if len(l.cells) in (11, 12)}
    tot = data.pop("Total")
    if len(data) != 8 or len(sx) != 9:
        raise ValueError(f"Tableau 3.2: {sorted(data)}, {len(sx)} rows by sex")
    for j, y in enumerate(yrs):
        bad = add_up(f"Tableau 3.2 {y}", [c[2 * j] for c in data.values()], tot[2 * j], _KNOWN)
        b.add(BIRTHS, y, tot[2 * j], flag="; ".join(x for x in (flag0, bad) if x))
        for r, c in data.items():
            b.add(BIRTHS, y, c[2 * j], flag=flag0, **b.place(r, "Region of registration"))
        m, f = sx[-1].cells[3 * j:3 * j + 2]
        add_up(f"Tableau 3.3 {y}", [m, f], tot[2 * j], _KNOWN)
        b.add(BIRTHS, y, m, sex="male", flag=flag0)
        b.add(BIRTHS, y, f, sex="female", flag=flag0)
    out.append(b)
    d = Table(s, "Tableau 3.34", REG, data_owner="nso")
    areas(d, 70, r"^Tableau 3\.34", 12, lambda j: 2 * j, "Ensemble", DEATHS)
    out.append(d)
    m = Table(s, "Tableau 3.26", REG, data_owner="nso")
    areas(m, 53, r"^Tableau 3\.26", 12, lambda j: 2 * j, "Total", MARRIAGES)
    out.append(m)
    for page, ref, topic in ((30, "Tableau 3.1", BIRTH_COV), (69, "Tableau 3.33", DEATH_COV)):
        t = Table(s, ref, REG, data_owner="nso")
        data = {"Tillabéri" if l.label.startswith("Tillab") else l.label: l.cells for l in lines(path, page) if len(l.cells) == 15}
        if len(data) != 9:
            raise ValueError(f"{ref}: {sorted(data)}")
        for r, c in data.items():
            for j, y in enumerate(yrs):
                exp, got, rate = c[3 * j:3 * j + 3]
                if abs(100 * got / exp - rate) > 0.11:
                    raise ValueError(f"{ref} {r} {y}: {got}/{exp} is not {rate}")
                t.add(topic, y, rate, flag=flag0, **_COV, **({} if r == "Ensemble" else t.place(r, "Region of residence")))
        out.append(t)
    return _frame(*out)


_KNOWN = {"Tableau 12 registered_still_births 2023"}

PARSERS = {"algeria_demographie_2023": algeria, "benin_etat_civil_2022": benin_2022, "benin_etat_civil_2023": benin_2023,
           "cote_divoire_annuaire_2024": cote_divoire_annuaire, "ghana_bdr_deaths_2022": ghana_deaths_2022, "niger_etat_civil_2011": niger_2011}
_F = {"algeria_demographie_2023": "Algeria", "benin_etat_civil_2022": "Benin", "benin_etat_civil_2023": "Benin",
      "cote_divoire_annuaire_2024": "Cote_dIvoire", "ghana_bdr_deaths_2022": "Ghana", "niger_etat_civil_2011": "Niger"}
SOURCE_FILE = {n: f"{_D}{c}/{n}.pdf" for n, c in _F.items()}


def _c(topic, period, value, **kw):
    return dict(topic=topic, period=period, locality="all", **kw), value


def _r(name):
    return dict(breakdown="region", geography=name)


CHECKS = {
    "algeria_demographie_2023": [_c(BIRTHS, "2023", 895140), _c(DEATHS, "2021", 258491), _c(MARRIAGES, "2020", 284566), _c(MARRIAGES, "2013", 388000),
                                 _c(DIVORCES, "2023", 93402), _c(DIVORCES, "2014", 60844), _c(INFANT, "2023", 17797), _c(STILL, "2022", 11335)],
    "benin_etat_civil_2022": [_c(BIRTHS, "2022", 483179), _c(DEATHS, "2022", 11393), _c(MARRIAGES, "2022", 4120), _c(BIRTHS, "2022", 45910, **_r("Zou"))],
    "benin_etat_civil_2023": [_c(BIRTHS, "2023", 479784), _c(DEATHS, "2023", 8673), _c(MARRIAGES, "2023", 3430), _c(MARRIAGES, "2023", 963, **_r("Littoral"))],
    "cote_divoire_annuaire_2024": [_c(MARRIAGES, "2024", 17191, **_r("Abidjan")), _c(DEATHS, "2020", 206, **_r("Worodougou")),
                                   _c(BIRTHS, "2024", 79856, sex="female", **_r("Abidjan"))],
    "ghana_bdr_deaths_2022": [_c(DEATHS, "2022", 50992), _c(DEATHS, "2010", 52251), _c(DEATHS, "2022", 23085, sex="female"),
                              _c(DEATHS, "2021", 17894, **_r("Greater Accra"))],
    "niger_etat_civil_2011": [_c(BIRTHS, "2011", 198499), _c(BIRTH_COV, "2011", 28.4), _c(DEATHS, "2008", 6709), _c(DEATH_COV, "2011", 3.5),
                              _c(MARRIAGES, "2011", 6454), _c(MARRIAGES, "2011", 2040, **_r("Niamey"))],
}
