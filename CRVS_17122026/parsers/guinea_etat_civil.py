"""Guinea: birth records (actes de naissance) issued and death records registered, by administrative
region, 2015-2021 (INS, Annuaire statistique 2021, Tableaux 3.24 and 3.26; Direction nationale de
l'état civil). The death records are those "enregistrés et centralisés": a few thousand a year."""
from ._admin import BIRTHS, DEATHS, Table, add_up, between, lines

SOURCE_FILE = "indicators/education/source_data/Guinea/guinea_ins_annuaire_statistique_2021.pdf"
CHECKS = {(BIRTHS, "2015"): 102843, (BIRTHS, "2021"): 193952, (DEATHS, "2015"): 807, (DEATHS, "2021"): 2522}
_KNOWN = set()


def parse(path):
    ls = lines(path, 34)
    rows = []
    for title, ref, topic, pop in ((r"Tableau 3\. 24", "Tableau 3.24", BIRTHS, "Birth records (actes de naissance) issued"),
                                   (r"Tableau 3\. 26", "Tableau 3.26", DEATHS, "Death records (actes de décès) registered and centralised")):
        t = Table("Guinea civil registration", ref, "registration", population=pop)
        body = [l for l in between(ls, title, r"^Source") if len(l.cells) == 7]
        years, data = body[0].cells, [(l.label, l.cells) for l in body[1:]]
        if years != list(range(2015, 2022)) or len(data) != 9 or data[-1][0] != "Guinée":
            raise ValueError(f"{ref}: {years} {[n for n, _ in data]}")
        for j, y in enumerate(years):
            flag = add_up(f"{ref} {y}", [c[j] for _, c in data[:-1]], data[-1][1][j], _KNOWN)
            for n, c in data:
                t.add(topic, y, c[j], flag=flag if n == "Guinée" else "", **({} if n == "Guinée" else t.place(n.replace("’", "'"))))
        rows += t.rows
    t.rows = rows
    return t.frame()


PARSERS = {"guinea_etat_civil": parse}
