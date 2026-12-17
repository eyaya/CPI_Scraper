"""Djibouti-ville: births and deaths registered by sex, 2012-2021, and by month (INSTAD/DISED yearbooks,
Tableaux 2.2.1 and 2.2.2). The city only. Each year is taken from the latest yearbook that prints it."""
import re

from ._admin import BIRTHS, DEATHS, Table, add_up, lines, number

SOURCE_FILE = {"djibouti_etat_civil_2017": "indicators/trade/source_data/Djibouti/Annuaire_Statistique_2017.pdf",
               "djibouti_etat_civil_2018": "indicators/public_debt/source_data/Djibouti/Annuaire_Statistique_2018.pdf",
               "djibouti_etat_civil_2025": "indicators/gdp/source_data/Djibouti/Annuaire Statistique 2025.pdf"}
CHECKS = {"djibouti_etat_civil_2017": {(BIRTHS, "2012"): 11415, (DEATHS, "2012"): 977},
          "djibouti_etat_civil_2018": {(BIRTHS, "2013"): 11416, (DEATHS, "2014"): 1071},
          "djibouti_etat_civil_2025": {(BIRTHS, "2016"): 12994, (BIRTHS, "2021"): 14370, (DEATHS, "2021"): 1594}}
_MOIS = ("Janvier", "Février", "Mars", "Avril", "Mai", "Juin", "Juillet", "Août", "Septembre", "Octobre", "Novembre",
         "Décembre")
# the deaths printed by sex for 2019-2021 fall 1 to 6 short of the printed total
_KNOWN = {"Tableau 2.2.2 2019", "Tableau 2.2.2 2020", "Tableau 2.2.2 2021",
          *(f"Tableau 2.2.2 2021 {m}" for m in ("Avril", "Juin", "Juillet", "Octobre"))}


def _read(path, pages, keep_b, keep_d, month_year, vertical=False):
    rows = []
    for page, topic, ref, keep in ((pages[0], BIRTHS, "Tableau 2.2.1", keep_b), (pages[1], DEATHS, "Tableau 2.2.2", keep_d)):
        t = Table("Djibouti civil registration", ref, "registration")
        city = t.area("Djibouti-ville")
        text = "\n".join(re.sub(r"(?<=\d) (?=\d{3}(?:\s|$))", " ", l.text) for l in lines(path, page, vertical=vertical))
        years = {int(y): [number(x) for x in v.split()] for y, v in
                 re.findall(r"(?:^|\s)(20[12]\d) ((?:\d+ ){2}\d+)(?=\s|$)", text, re.M)}
        months = {m: [number(x) for x in v.split()] for m, v in
                  re.findall(rf"({'|'.join(_MOIS)}) ((?:\d+ ){{2}}\d+)(?=\s|$)", text)}
        if set(keep) - set(years) or len(months) != 12:
            raise ValueError(f"{ref}: years {sorted(years)}, {len(months)} months")
        for y in keep:
            flag = add_up(f"{ref} {y}", years[y][:2], years[y][2], _KNOWN)
            for sex, v in zip(("male", "female", "total"), years[y]):
                t.add(topic, y, v, sex=sex, flag=flag, **city)
        for k in range(3):
            add_up(f"{ref} months {month_year} {k}", [months[m][k] for m in _MOIS], years[month_year][k], _KNOWN)
        for m in _MOIS:
            flag = add_up(f"{ref} {month_year} {m}", months[m][:2], months[m][2], _KNOWN)
            for sex, v in zip(("male", "female", "total"), months[m]):
                t.add(topic, month_year, v, sex=sex, flag=flag, **{**city, "breakdown": "month",
                      "breakdown_label": "Month", "characteristic": m})
        rows += t.rows
    t.rows = rows
    return t.frame()


PARSERS = {
    "djibouti_etat_civil_2017": lambda p: _read(p, (37, 38), (2012,), (2012,), 2016, vertical=True),
    "djibouti_etat_civil_2018": lambda p: _read(p, (35, 36), (2013, 2014, 2015), (2013, 2014), 2017),
    "djibouti_etat_civil_2025": lambda p: _read(p, (30, 31), range(2016, 2022), range(2015, 2022), 2021),
}
