"""Central African Republic: births and deaths declared at the town halls of Bangui and Bimbo-Bégoua,
2014-2018 (ICASEES yearbooks). The three town halls only, never the country. In 2018 the Bangui town
hall reports no deaths (printed 0): the death row is then Bimbo-Bégoua alone, and is flagged."""
from ._admin import BIRTHS, DEATHS, Table, add_up, between, lines

_E = "indicators/education/source_data/Central_African_Republic/central_african_republic_annuaire_statistique_"
SOURCE_FILE = {"car_etat_civil_2014": _E + "2016.pdf", "car_etat_civil_2015_2017": _E + "2017.pdf",
               "car_etat_civil_2018": _E + "2018_2021.pdf"}
CHECKS = {"car_etat_civil_2014": {(BIRTHS, "2014"): 6778, (DEATHS, "2014"): 1398},
          "car_etat_civil_2015_2017": {(BIRTHS, "2015"): 12706, (BIRTHS, "2017"): 13711, (DEATHS, "2017"): 1715},
          "car_etat_civil_2018": {(BIRTHS, "2018"): 10354, (DEATHS, "2018"): 342}}
ALL = "Bangui, Bimbo and Bégoua"
_KNOWN = set()


def _read(path, page, ref, years, keep):
    t = Table("Central African Republic civil registration", ref, "registration")
    ls = between(lines(path, page), rf"^Tableau {ref.split()[1]}", r"^Source")
    for head, topic in (("Naissances déclarées", BIRTHS), ("Décès enregistrés", DEATHS)):
        i = next(k for k, l in enumerate(ls) if l.label == head)
        rows = {ALL: ls[i].cells, "Bangui": ls[i + 1].cells, "Bimbo-Bégoua": ls[i + 2].cells}
        for j, y in enumerate(years):
            if y not in keep:
                continue
            cells = {n: c[3 * j:3 * j + 3] for n, c in rows.items()}
            missing = [n for n, c in cells.items() if len(c) < 3]
            for n, c in cells.items():
                if n in missing:
                    continue
                flag = add_up(f"{ref} {y} {n} {topic}", c[:2], c[2], _KNOWN)
                if n == ALL:
                    flag = flag or add_up(f"{ref} {y} {topic}", [cells[m][2] for m in cells if m != ALL and m not in missing],
                                          c[2], _KNOWN) or (f"no figure for {missing[0]}" if missing else "")
                for sex, v in zip(("male", "female", "total"), c):
                    t.add(topic, y, v, sex=sex, flag=flag, **(t.area(n) if n == ALL else t.place(n, "Town hall")))
    return t.frame()


PARSERS = {
    "car_etat_civil_2014": lambda p: _read(p, 82, "Tableau 76", (2014, 2015, 2016), (2014,)),
    "car_etat_civil_2015_2017": lambda p: _read(p, 79, "Tableau 79", (2015, 2016, 2017), (2015, 2016, 2017)),
    "car_etat_civil_2018": lambda p: _read(p, 124, "Tableau 123", (2018,), (2018,)),
}
