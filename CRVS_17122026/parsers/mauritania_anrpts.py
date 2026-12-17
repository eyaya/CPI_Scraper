"""Mauritania: death records registered by wilaya, 2020-2024, and registered deaths of young children
(ANSADE, Annuaire Sociodémographique 2024, Tableaux 7.1 and 7.6; population registry ANRPTS).
The yearbook's enrolment tables (citizens entered in the registry, any age) are not birth registrations
and are not read."""
import re

from ._admin import DEATHS, Table, add_up, lines

SOURCE_FILE = "indicators/mpi/source_data/Mauritania/ANSADE_Annuaire_Sociodemographique_2024.pdf"
CHECKS = {(DEATHS, "2020"): 4306, (DEATHS, "2024"): 5538}
_KNOWN = set()
YEARS = (2020, 2021, 2022, 2023, 2024)


def _rows(path, page, title):
    ls = lines(path, page)
    i = next(k for k, l in enumerate(ls) if title in l.text)
    out = []
    for l in ls[i + 1:]:
        m = re.match(r"^(\D*?|\d-\d (?:an|ans)) ((?:\d+ ){4}\d+)(?= \D)", l.text)
        if m and not l.text.startswith("20"):
            out.append((m[1].strip(), [int(x) for x in m[2].split()]))
    return out


def parse(path):
    t = Table("Mauritania civil registration (ANRPTS)", "Tableau 7.1", "registration")
    data = _rows(path, 20, "Tableau 7.1")
    if len(data) != 17 or data[-1][0] != "Total Mauritanie":
        raise ValueError(f"Tableau 7.1: {[n for n, _ in data]}")
    for j, y in enumerate(YEARS):
        flag = add_up(f"7.1 {y}", [c[j] for _, c in data[:-1]], data[-1][1][j], _KNOWN)
        for n, c in data:
            n = {"lnchiri": "Inchiri", "Centres Etranger": "Centres abroad"}.get(n, n)
            t.add(DEATHS, y, c[j], flag=flag if n.startswith("Total") else "",
                  **({} if n.startswith("Total") else t.place(n, "Wilaya")))
    a = Table(t.base["survey"], "Tableau 7.6", "occurrence", breakdown="age", breakdown_label="Age")
    ages = [r for r in _rows(path, 17, "Tableau 7.6") if re.match(r"\d-\d", r[0])]
    if [n for n, _ in ages] != ["0-1 an", "1-5 ans"]:
        raise ValueError(f"Tableau 7.6: {ages}")
    for n, c in ages:
        for j, y in enumerate(YEARS):
            a.add(DEATHS, y, c[j], age_group=n, characteristic=n)
    t.rows += a.rows
    return t.frame()


PARSERS = {"mauritania_anrpts": parse}
