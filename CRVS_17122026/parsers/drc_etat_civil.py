"""DR Congo: births and deaths registered by province (INS yearbooks; ministry of the interior).
2010-2014 by sex from the 2015 yearbook (Tableaux 2.8 and 2.11, former provinces); births 2015 and
deaths 2015-2016 from the 2020 yearbook (Tableaux 64, 69 and 70, the 26 provinces).

The series swings by a factor of two between years and whole provinces are blank: it measures what the
ministry received, not the trend in registration. Births 2016 (Tableau 65): national row only, because
its provincial rows repeat 2015 with Lualaba's figures printed against Mai-Ndombe."""
import re

from ._admin import BIRTHS, DEATHS, Table, add_up, between, lines

SOURCE_FILE = {"drc_etat_civil_2010_2014": "indicators/population/source_data/DR_Congo/INS_RDC_Annuaire_statistique_2015.pdf",
               "drc_etat_civil_2015_2016": "indicators/education/source_data/DR_Congo/drc_ins_annuaire_statistique_2020.pdf"}
CHECKS = {"drc_etat_civil_2010_2014": {(BIRTHS, "2010"): 767723, (BIRTHS, "2014"): 1040594, (DEATHS, "2014"): 141916},
          "drc_etat_civil_2015_2016": {(BIRTHS, "2015"): 719335, (BIRTHS, "2016"): 671134}}
OLD = ("Kinshasa", "Bas-Congo", "Bandundu", "Équateur", "Orientale", "Nord-Kivu", "Sud-Kivu", "Maniema", "Katanga",
       "Kasaï Oriental", "Kasaï Occidental")
_NAMES = {"Equateur": "Équateur", "Kasai": "Kasaï", "Kasai Central": "Kasaï-Central", "Kasai Oriental": "Kasaï-Oriental",
          "Nord Kivu": "Nord-Kivu", "Sud Kivu": "Sud-Kivu", "Nord Ubangi": "Nord-Ubangi", "Sud Ubangi": "Sud-Ubangi",
          "Mai Ndombe": "Mai-Ndombe"}
SURVEY = "DR Congo civil registration"
BASIS = "registration"
# misprints: the 2010 national births by sex (the provinces add up to the total), and 2015 rows
_KNOWN = {"Tableau 2.8 2010 None", *(f"Tableau 64 {n}" for n in (
    "RDC", "Haut-Katanga", "Haut-Lomami", "Kwango", "Kwilu", "Mongala", "Tshopo"))}


def _old(path):
    rows = []
    for page, topic, ref in ((138, BIRTHS, "Tableau 2.8"), (141, DEATHS, "Tableau 2.11")):
        t = Table(SURVEY, ref, BASIS, data_owner="ministry")
        data = [(l.label.split()[-1], l.cells[-12:]) for l in lines(path, page, vertical=True) if len(l.cells) >= 12]
        if [s for s, _ in data] != ["M", "F", "Total"] * 5:
            raise ValueError(f"{ref}: {[s for s, _ in data]}")
        for i, y in enumerate(range(2010, 2015)):
            m, f, b = (c for _, c in data[3 * i:3 * i + 3])
            for k, n in enumerate((None, *OLD)):
                flag = add_up(f"{ref} {y} {n}", [m[k], f[k]], b[k], _KNOWN)
                for sex, c in (("male", m), ("female", f), ("total", b)):
                    own = flag or (add_up(f"{ref} {y} provinces {sex}", [v or 0 for v in c[1:]], c[0], _KNOWN) if k == 0 else "")
                    t.add(topic, y, c[k], sex=sex, flag=own, **(t.place(n, "Province (before 2015)") if n else {}))
        rows += t.rows
    t.rows = rows
    return t.frame()


def _name(label):
    n = re.sub(r"^(?:édition|ème)\s+", "", label).strip()
    n = " ".join(w if w in ("de", "du") else w[:1].upper() + w[1:] for w in n.split())
    n = re.sub(r"-([a-z])", lambda m: "-" + m[1].upper(), n)
    return _NAMES.get(n, n)


def _new(path):
    b = Table(SURVEY, "Tableau 64", BASIS, data_owner="ministry")
    ls = lines(path, 97) + lines(path, 98)
    for title, stop, y, ref in ((r"^Tableau 64", r"^Tableau 65", 2015, "Tableau 64"),
                                (r"^Tableau 65", r"^Tableau 66", 2016, "Tableau 65")):
        for l in between(ls, title, stop):
            n = _name(l.label)
            if len(l.cells) != 3 or not n or (y == 2016 and n != "RDC"):
                continue
            flag = add_up(f"{ref} {n}", l.cells[:2], l.cells[2], _KNOWN)
            for sex, v in zip(("male", "female", "total"), l.cells):
                b.add(BIRTHS, y, v, sex=sex, flag=flag, table_ref=ref, **({} if n == "RDC" else b.place(n, "Province")))
    d = Table(SURVEY, "Tableau 69", BASIS, data_owner="ministry")
    ls = lines(path, 107)
    for title, stop, y in ((r"^Tableau 69", r"^Tableau 70", 2015), (r"^Tableau 70", r"^Tableau 71", 2016)):
        for l in between(ls, title, stop):
            if len(l.cells) != 5 or not l.label:
                continue
            n = _name(l.label)
            flag = add_up(f"{title[1:]} {n}", l.cells[:4], l.cells[4], _KNOWN)
            for cat, sex, v in zip(("Men", "Women", "Boys", "Girls", "Total"),
                                   ("male", "female", "male", "female", "total"), l.cells):
                d.add(DEATHS, y, v, category=cat, sex=sex, flag=flag, table_ref=title[1:], **d.place(n, "Province"))
    b.rows += d.rows
    return b.frame()


PARSERS = {"drc_etat_civil_2010_2014": _old, "drc_etat_civil_2015_2016": _new}
