"""Registered events of countries whose registers were missing or thin before December 2026, first part:
Mozambique, Sierra Leone, Cameroon, Angola and Djibouti.

Where two editions print the same year the later one is read, except Mozambique 2024 (see there).
"""
from __future__ import annotations

import re

from ._admin import BIRTH_COV, BIRTHS, DEATH_COV, DEATHS, DIVORCES, MARRIAGES, Table, add_up, between, lines
from .registry_reports import _frame, _row

OCC, REG, NS = "occurrence", "registration", "not_stated"
NOSEX = "total includes events with sex unknown"
_COV = dict(measure="share", unit="percent")
_D = "indicators/crvs/source_data/"
_SEX = ("male", "female", "total")


def _text(path, page):
    import pymupdf
    pymupdf.TOOLS.mupdf_display_errors(False)
    with pymupdf.open(path) as d:
        return " ".join(d[page - 1].get_text().split())


def _say(path, page, pattern):
    """Figures printed in a sentence: the groups of `pattern`, as int or float."""
    m = re.search(pattern, _text(path, page))
    if not m:
        raise ValueError(f"page {page}: sentence not found: {pattern}")
    out = [re.sub(r"[ ,](?=\d{3})", "", x).replace(",", ".") for x in m.groups()]
    return [float(x) if "." in x else int(x) for x in out]


def _age(label):
    a = re.sub(r"\s*(años|ans|an|years)( y más)?$", "", label.strip()).replace("–", "-").replace(" ", "")
    if re.fullmatch(r"<0?1|Menosde1|0", a):
        return "Under 1 year"
    if re.fullmatch(r">?\d+\+?", a):
        return re.sub(r"\D", "", a) + "+ years"
    m = re.fullmatch(r"(\d+)-(\d+)-?", a)
    if not m:
        raise ValueError(f"age group {label!r}")
    return f"{int(m[1])}-{int(m[2])} years"


# ------------------------------------------------------------------------------------------ Mozambique
_MZ = ["Niassa", "Cabo Delgado", "Nampula", "Zambézia", "Tete", "Manica", "Sofala", "Inhambane", "Gaza", "Maputo Província", "Maputo Cidade"]


def _mz_table(path, page, n, kth):
    """National row and the 11 provinces, which are always printed in the same order (two names wrap over lines)."""
    ls = [l for l in lines(path, page) if len(l.cells) == n or l.label.startswith("Tete 202")]
    at = [i for i, l in enumerate(ls) if l.label == "Niassa"][kth]
    prov = ls[at:at + 11]
    # above the provinces in most tables, below them in the births tables of 2019-2021
    nat = next((l for l in (ls[:at][::-1] + ls[at + 11:at + 12]) if re.fullmatch("Total|Total Geral|Moçambique", l.label)), None)
    if nat is None:
        raise ValueError(f"page {page}: no national row")
    out = {}
    for name, l in zip(_MZ, prov):
        if l.label and not (l.label.startswith(name[:4]) or (name.startswith("Maputo") and "Maputo" in l.label)):
            raise ValueError(f"page {page}: {l.label!r} read as {name}")
        # a footnote mark is printed over the completeness of Tete in 2019, which is left out
        out[name] = l.cells if len(l.cells) == n else [int(x) for x in l.text.split()[1:n]] + [None]
    return nat.cells, out


def _mz_rows(t, topic, cov, y, tot, prov, cols, rate, flag, label):
    m, f, a, c = cols
    for s, j in zip(_SEX, (m, f, a)):
        bad = add_up(f"{t.base['survey'][-9:]} {topic} {y} {s}", [r[j] for r in prov.values()], tot[j], _KNOWN) if prov else ""
        own = NOSEX if s == "total" and tot[m] + tot[f] != tot[a] else ""
        t.add(topic, y, tot[j], sex=s, flag="; ".join(x for x in (own, bad, flag) if x))
        for n, r in prov.items():
            own = NOSEX if s == "total" and r[m] + r[f] != r[a] else ""
            t.add(topic, y, r[j], sex=s, flag="; ".join(x for x in (own, flag) if x), **t.place(n, label))
    t.add(cov, y, tot[c] if rate is None else rate, flag=flag, **_COV)
    for n, r in prov.items() if c is not None else ():
        t.add(cov, y, r[c], flag=flag, **_COV, **t.place(n, label))


def _mz(survey, events, ages):
    """events: (topic, year, page, table, cells per row, which "Niassa" on the page, or None for the national row only,
    columns of male, female, total, completeness, (page, column, occurrence) of a completeness printed elsewhere, flag).
    ages: (year, page, table, columns of male, female, total, flag)."""
    def parse(path):
        out = []
        for topic, y, page, ref, n, kth, cols, cov, flag in events:
            t = Table(survey, ref, OCC, data_owner="nso")
            rate = [l.cells for l in lines(path, cov[0]) if l.label == "Completude (%)" and len(l.cells) == 6][cov[2]][cov[1]] if cov else None
            if kth is None:
                tot, prov = _row(lines(path, page), "^Óbitos registados", n), {}
            else:
                tot, prov = _mz_table(path, page, n, kth)
            _mz_rows(t, topic, BIRTH_COV if topic == BIRTHS else DEATH_COV, y, tot, prov, cols, rate, flag,
                     "Province" if topic == BIRTHS else "Province of usual residence")
            out.append(t)
        for y, page, ref, cols, note in ages:
            t = Table(survey, ref, OCC, data_owner="nso")
            rows, tot = {}, None
            for l in lines(path, page):
                lab, c = l.label, l.cells
                if not lab and len(c) == 7 and c[0] == 80:
                    lab, c = "80+", c[1:]
                if len(c) != 6:
                    continue
                if re.match("Total", lab):
                    tot = c
                elif re.match(r"<|\d", lab):
                    rows[_age(lab)] = c
                elif lab == "Idade não declarada":
                    rows["Not stated"] = c
            if len(rows) not in (18, 19) or tot is None:
                raise ValueError(f"{ref}: {list(rows)}")
            for s, j in zip(_SEX, cols):
                bad = add_up(f"{survey[-9:]} ages {y} {s}", [c[j] for c in rows.values()], tot[j], _KNOWN)
                for a, c in rows.items():
                    own = NOSEX if s == "total" and c[cols[0]] + c[cols[1]] != c[j] else ""
                    t.add(DEATHS, y, c[j], sex=s, age_group=a, flag="; ".join(x for x in (own, bad, note) if x))
            out.append(t)
        return _frame(*out)
    return parse


# 2024 is read from the 2023-2024 edition: it counts the paper and electronic registers together, as 2019-2023 do
_E24 = "the 2024-2025 edition, from the electronic register alone, prints {}"
_E25 = "counts the electronic register (e-SIRCEV) only, so it is not comparable with 2019-2024"
_NOAGE = "leaves out the deaths with no age declared"
mozambique_2020 = _mz("Mozambique Estatísticas Vitais 2019-2020",
    [(BIRTHS, 2019, 29, "Quadro 4.7", 9, 0, (0, 1, 2, 8), None, ""), (DEATHS, 2019, 38, "Quadro 5.2", 5, 0, (0, 1, 2, 4), None, ""),
     (DEATHS, 2020, 38, "Quadro 5.3", 5, 1, (0, 1, 2, 4), None, "")],
    [(2019, 40, "Quadro 5.4", (0, 2, 4), "")])
mozambique_2021 = _mz("Mozambique Estatísticas Vitais 2020-2021",
    [(BIRTHS, 2020, 25, "Quadro 4.7", 14, 0, (0, 2, 4, 12), None, ""), (BIRTHS, 2021, 25, "Quadro 4.7", 14, 0, (1, 3, 5, 13), None, ""),
     (DEATHS, 2021, 34, "Quadro 5.2", 5, 0, (0, 1, 2, 4), None, "")],
    [(2020, 36, "Quadro 5.4", (0, 2, 4), ""), (2021, 36, "Quadro 5.4", (1, 3, 5), _NOAGE)])
mozambique_2023 = _mz("Mozambique Estatísticas Vitais 2022-2023",
    [(BIRTHS, 2022, 28, "Quadro 4.7", 12, 0, (0, 2, 4, None), (16, 2, 0), ""), (BIRTHS, 2023, 28, "Quadro 4.7", 12, 0, (1, 3, 5, None), (16, 5, 0), ""),
     (DEATHS, 2022, 17, "Quadro 3.4", 6, None, (0, 1, 2, None), (17, 2, 0), ""), (DEATHS, 2023, 37, "Quadro 5.3", 5, 0, (0, 1, 2, 4), None, "")],
    [(2022, 39, "Quadro 5.5", (0, 2, 4), ""), (2023, 39, "Quadro 5.5", (1, 3, 5), "")])
mozambique_2024 = _mz("Mozambique Estatísticas Vitais 2023-2024",
    [(BIRTHS, 2024, 28, "Quadro 4.7", 12, 0, (1, 3, 5, None), (16, 5, 0), _E24.format("107,763 births")),
     (DEATHS, 2024, 38, "Quadro 5.3", 6, 0, (0, 1, 2, None), (16, 5, 1), _E24.format("35,791 deaths"))],
    [(2024, 39, "Quadro 5.5", (1, 3, 5), _E24.format("35,791 deaths"))])
mozambique_2025 = _mz("Mozambique Estatísticas Vitais 2024-2025",
    [(BIRTHS, 2025, 33, "Quadro 3.8", 12, 0, (1, 3, 5, None), (22, 5, 0), _E25), (DEATHS, 2025, 45, "Quadro 4.5", 6, 0, (0, 1, 2, None), (42, 5, 0), _E25)],
    [(2025, 47, "Quadro 4.7", (1, 3, 5), f"{_NOAGE}; {_E25}")])


# ---------------------------------------------------------------------------------------- Sierra Leone
def sierra_leone(path):
    s = "Sierra Leone Vital Statistics Report 2022"
    out = []
    for topic, cov, page, ref in ((BIRTHS, BIRTH_COV, 26, "Table 2"), (DEATHS, DEATH_COV, 27, "Table 4")):
        t = Table(s, ref, OCC)
        rows = {l.cells[0]: l.cells[1:] for l in lines(path, page) if not l.label and len(l.cells) == 10 and l.cells[0] in (2020, 2021, 2022)}
        if len(rows) != 3:
            raise ValueError(f"{ref}: {list(rows)}")
        for y, c in rows.items():
            add_up(f"{ref} {y}", c[:2], c[2], _KNOWN)
            for j, sex in enumerate(_SEX):
                t.add(topic, y, c[j], sex=sex)
                t.add(cov, y, c[6 + j], sex=sex, **_COV)
        out.append(t)
    for topic, page, ref, n in ((BIRTHS, 26, "Table 3", 5), (DEATHS, 39, "Table 16", 4)):
        t = Table(s, ref, OCC)
        rows = {l.label: l.cells for l in lines(path, page) if len(l.cells) == n and l.label[:1].isalpha()}
        nat = rows.pop("Sierra Leone")
        if len(rows) != 16:
            raise ValueError(f"{ref}: {list(rows)}")
        for j, sex in enumerate(_SEX):
            add_up(f"{ref} {sex}", [c[j] for c in rows.values()], nat[j], _KNOWN)
        for d, c in rows.items():
            bad = add_up(f"{ref} {d}", c[:2], c[2], _KNOWN)
            for j, sex in enumerate(_SEX):
                t.add(topic, 2022, c[j], sex=sex, flag=bad, **t.place(d, "District of occurrence"))
            t.add(BIRTH_COV if topic == BIRTHS else DEATH_COV, 2022, c[-1], **_COV, **t.place(d, "District of occurrence"))
        out.append(t)
    t = Table(s, "Table 18", OCC)
    ls = between(lines(path, 41), r"^Table 18")
    tot = _row(ls, "^Grand Total$", 3)
    rows = {_age(l.label): l.cells for l in ls if len(l.cells) == 3 and re.match(r"[<>]?\d", l.label)}
    if len(rows) != 18:
        raise ValueError(f"Table 18: {list(rows)}")
    for j, sex in enumerate(_SEX):
        add_up(f"Table 18 {sex}", [c[j] for c in rows.values()], tot[j], _KNOWN)
        for a, c in rows.items():
            t.add(DEATHS, 2022, c[j], sex=sex, age_group=a)
    out.append(t)
    t = Table(s, "Table 22", NS)
    ls = lines(path, 46)
    rate = [l.cells for l in ls if l.cells == [0.2, 0.22]]
    if len(rate) != 1:
        raise ValueError("Table 22: crude marriage rate")
    for topic, c in ((MARRIAGES, _row(ls, "^Number of registered marriages", 2)), (DIVORCES, _row(ls, "^Number of registered divorces", 2)), ("marriage_rate", rate[0])):
        for y, v in zip((2021, 2022), c):
            t.add(topic, y, v)
    out.append(t)
    t = Table(s, "Table 28", NS)
    ls = between(lines(path, 53), r"^Table 28", r"^Table 29")
    kinds = ("Christian", "Civil", "Customary", "Muslim")
    rows = {l.label: [x or 0 for x in l.cells] for l in ls if l.label and len(l.cells) == 5}
    nat = rows.pop("Sierra Leone")
    head = " ".join(l.text for l in ls)
    if len(rows) != 16 or sorted(kinds, key=head.index) != list(kinds):
        raise ValueError(f"Table 28: {list(rows)} {head[:200]}")
    for j, k in enumerate(kinds):
        add_up(f"Table 28 {k}", [c[j] for c in rows.values()], nat[j], _KNOWN)
        t.add(MARRIAGES, 2022, nat[j], category=k)
    for d, c in rows.items():
        add_up(f"Table 28 {d}", c[:4], c[4], _KNOWN)
        t.add(MARRIAGES, 2022, c[4], **t.place(d, "District"))
    return _frame(*out, t)


# -------------------------------------------------------------------------------------------- Cameroon
def cameroon(path):
    s = "Cameroon BUNEC annuaire statistique de l'état civil 2018"
    names = ["Adamaoua", "Centre", "Est", "Extrême-Nord", "Littoral", "Nord", "Nord-Ouest", "Ouest", "Sud", "Sud-Ouest"]
    out = []
    for topic, page, ref, kinds in ((BIRTHS, 41, "Section 4.1", None), (DEATHS, 43, "Section 4.2", None),
                                    (MARRIAGES, 45, "Section 4.3", ("Monogamous", "Polygamous", "Total"))):
        t = Table(s, ref, REG)
        ls = lines(path, page)
        tot = _row(ls, "^TOTAL$", 3)
        rows = {re.sub(r"^\d+ ", "", l.label): l.cells for l in ls if re.match(r"\d+ \D", l.label) and len(l.cells) == 3}
        if [n.lower() for n in rows] != [n.lower() for n in names]:
            raise ValueError(f"{ref}: {list(rows)}")
        note = {BIRTHS: "the text prints 461,601"}.get(topic, "")
        for j in range(3):
            bad = add_up(f"{ref} {j}", [c[j] for c in rows.values()], tot[j], _KNOWN)
            kw = dict(category=kinds[j]) if kinds else dict(sex=_SEX[j])
            t.add(topic, 2018, tot[j], flag="; ".join(x for x in (bad, note if j == 2 else "") if x), **kw)
            for n, c in zip(names, rows.values()):
                t.add(topic, 2018, c[j], flag=add_up(f"{ref} {n}", c[:2], c[2], _KNOWN), **kw, **t.place(n, "Region of registration"))
        out.append(t)
    return _frame(*out)


# ---------------------------------------------------------------------------------------------- Angola
def angola(path):
    """Births entered in the register at any age: the campaigns of 2017-2019 registered adults as well."""
    s = "Angola Anuário de Estatísticas Sociais 2017-2022"
    pop = "Births registered in the year, persons of all ages"
    t = Table(s, "Quadro 2.8", REG, data_owner="nso", population=pop)
    ls = lines(path, 30)
    cut = next(i for i, l in enumerate(ls) if l.text.startswith("Quadro 2.8") and "etário" in l.text)
    nat = next(re.fullmatch(r"Angola (\d{7}) 100 (\d{4} \d{3}) 100 (\d{4} \d{3}) 100", l.text) for l in ls[:cut] if l.text.startswith("Angola"))
    nat = [int(x.replace(" ", "")) for x in nat.groups()]
    rows = {l.label: l.cells for l in ls[:cut] if len(l.cells) == 6 and l.label != "Angola"}
    if len(rows) != 18:
        raise ValueError(f"Quadro 2.8: {list(rows)}")
    for j, y in enumerate((2017, 2018, 2019)):
        t.add(BIRTHS, y, nat[j], flag=add_up(f"2.8 {y}", [c[2 * j] for c in rows.values()], nat[j], _KNOWN))
        for n, c in rows.items():
            t.add(BIRTHS, y, c[2 * j], **t.place(n, "Province"))
    g = Table(s, "Quadro 2.9", REG, data_owner="nso", population=pop)
    for y, part, k in ((2018, ls[cut:], 1), (2019, lines(path, 31), 2)):
        rows = {l.label: l.cells for l in part if len(l.cells) == 6}
        nt = rows.pop("Angola")
        if len(rows) != 18:
            raise ValueError(f"Quadro 2.9 {y}: {list(rows)}")
        add_up(f"2.9 {y}", nt[::2], nat[k], _KNOWN)
        for j, a in enumerate(("0-5 years", "6-13 years", "14 years and over")):
            g.add(BIRTHS, y, nt[2 * j], category=f"Registered at age {a}", flag=add_up(f"2.9 {y} {a}", [c[2 * j] for c in rows.values()], nt[2 * j], _KNOWN))
            for n, c in rows.items():
                g.add(BIRTHS, y, c[2 * j], category=f"Registered at age {a}", **g.place(n, "Province"))
    return _frame(t, g)


# -------------------------------------------------------------------------------------------- Djibouti
def djibouti_2012(path):
    """Djibouti district only. The 2011 row of the births table repeats the deaths of 2011, so it is left out."""
    s = "Djibouti Annuaire statistique 2012"
    t = Table(s, "Tableau 2.2.1", REG, data_owner="nso", geography="Djibouti-ville")
    got = {}
    for l in lines(path, 37):
        m = re.match(r"(20\d\d) (\d+) (\d+) (\d+) [^\W\d]", l.text)
        if m:
            got.setdefault(int(m[1]), []).append([int(m[k]) for k in (2, 3, 4)])
    if sorted(got) != list(range(2000, 2012)) or any(len(v) != 2 for v in got.values()) or got[2011][0] != got[2011][1]:
        raise ValueError(f"Tableau 2.2.1: {got}")
    for k, topic in enumerate((BIRTHS, DEATHS)):
        for y, v in got.items():
            if topic == BIRTHS and y == 2011:
                continue
            bad = add_up(f"2.2.1 {topic} {y}", v[k][:2], v[k][2], _KNOWN)
            for sex, x in zip(_SEX, v[k]):
                t.add(topic, y, x, sex=sex, flag=bad)
    m = Table(s, "Tableau 2.2.2", REG, data_owner="nso", geography="Djibouti-ville")
    rows = {l.cells[0]: l.cells[1:] for l in lines(path, 38) if not l.label and len(l.cells) == 13}
    if sorted(rows) != list(range(2004, 2010)):
        raise ValueError(f"Tableau 2.2.2: {list(rows)}")
    for y, c in rows.items():
        for topic, v, parts in ((MARRIAGES, c[10], c[0:10:2]), (DIVORCES, c[11], c[1:10:2])):
            gap = "no figure printed for the fourth arrondissement" if None in parts else ""
            m.add(topic, y, v, flag=gap or add_up(f"2.2.2 {topic} {y}", parts, v, _KNOWN))
    return _frame(t, m)


# parts that do not add up to the printed total, checked against the page
_KNOWN = {f"2019-2020 {DEATHS} {y} {s}" for y in (2019, 2020) for s in _SEX} | {
    "2022-2023 ages 2022 total",                                             # 14 deaths of unknown sex have no age
    "Table 3 female", "Table 3 Western Area Rural",                           # one birth
    f"2.2.1 {DEATHS} 2008", f"2.2.1 {DEATHS} 2009", f"2.2.1 {DEATHS} 2010"}

PARSERS = {"mozambique_vitais_2019_2020": mozambique_2020, "mozambique_vitais_2020_2021": mozambique_2021, "mozambique_vitais_2022_2023": mozambique_2023,
           "mozambique_vitais_2023_2024": mozambique_2024, "mozambique_vitais_2024_2025": mozambique_2025, "sierra_leone_vsr_2022": sierra_leone,
           "cameroon_bunec_2018": cameroon, "angola_anuario_social_2022": angola, "djibouti_annuaire_2012": djibouti_2012}
_F = {"mozambique": "Mozambique", "sierra": "Sierra_Leone", "cameroon": "Cameroon", "angola": "Angola", "djibouti": "Djibouti"}
SOURCE_FILE = {n: f"{_D}{_F[n.split('_')[0]]}/{n}.pdf" for n in PARSERS}


def _c(topic, period, value, **kw):
    if "geography" in kw:
        kw = {"breakdown": "region", "characteristic": kw["geography"], **kw}
    elif "locality" in kw:
        kw = {"breakdown": "residence", "characteristic": kw["locality"].title(), **kw}
    return dict(topic=topic, period=period, **{"locality": "all", **kw}), value


CHECKS = {
    "mozambique_vitais_2019_2020": [_c(BIRTHS, "2019", 117960), _c(DEATHS, "2020", 25742), _c(BIRTH_COV, "2019", 10.7), _c(DEATHS, "2019", 315, geography="Tete"),
                                    _c(DEATHS, "2019", 2416, age_group="80+ years"), _c(BIRTHS, "2020", None)],
    "mozambique_vitais_2020_2021": [_c(BIRTHS, "2021", 110645), _c(BIRTHS, "2020", 80248), _c(DEATHS, "2021", 41892), _c(DEATH_COV, "2021", 79.3, geography="Maputo Cidade")],
    "mozambique_vitais_2022_2023": [_c(BIRTHS, "2022", 126208), _c(BIRTHS, "2023", 167081), _c(DEATHS, "2022", 37276), _c(DEATH_COV, "2022", 10.1),
                                    _c(BIRTHS, "2023", 18248, geography="Maputo Cidade"), _c(DEATHS, "2023", 3788, age_group="Not stated")],
    "mozambique_vitais_2023_2024": [_c(BIRTHS, "2024", 172818), _c(DEATHS, "2024", 38918), _c(BIRTH_COV, "2024", 14.3), _c(DEATH_COV, "2024", 10.4)],
    "mozambique_vitais_2024_2025": [_c(BIRTHS, "2025", 108272), _c(DEATHS, "2025", 38032), _c(BIRTH_COV, "2025", 8.8), _c(DEATH_COV, "2025", 10.0),
                                    _c(BIRTHS, "2025", 12998, geography="Cabo Delgado")],
    "sierra_leone_vsr_2022": [_c(BIRTHS, "2022", 225501), _c(DEATHS, "2020", 20499), _c(BIRTH_COV, "2021", 53.3), _c(MARRIAGES, "2022", 938),
                              _c(DIVORCES, "2021", 15), _c(MARRIAGES, "2022", 258, category="Customary"), _c(DEATHS, "2022", 1569, age_group="80+ years")],
    "cameroon_bunec_2018": [_c(BIRTHS, "2018", 461182), _c(DEATHS, "2018", 7297, sex="female"), _c(MARRIAGES, "2018", 33034),
                            _c(MARRIAGES, "2018", 8814, category="Polygamous"), _c(BIRTHS, "2018", 101229, geography="Extrême-Nord")],
    "angola_anuario_social_2022": [_c(BIRTHS, "2017", 1330659), _c(BIRTHS, "2018", 1512959), _c(BIRTHS, "2019", 440953, category="Registered at age 0-5 years"),
                                   _c(BIRTHS, "2018", 656509, geography="Luanda")],
    "djibouti_annuaire_2012": [_c(BIRTHS, "2010", 10538), _c(BIRTHS, "2011", None), _c(DEATHS, "2011", 1011), _c(MARRIAGES, "2009", 3289), _c(DIVORCES, "2004", 446)],
}
