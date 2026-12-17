"""Algeria: live births, deaths and still births recorded by the civil registry, 1963-2019 (ONS, Rétrospective
Statistique 1962-2020, chapter I, Tableau 1). Raw registered figures ("données brutes enregistrées
à l'état civil"); ONS prints its corrected births and deaths separately, rounded, in Tableau 2."""
from ._admin import BIRTHS, DEATHS, STILL, Table, lines

SOURCE_FILE = "indicators/population/source_data/Algeria/CH1_Demographie1962_2020Fr.pdf"
CHECKS = {(BIRTHS, "1963"): 503200, (BIRTHS, "2019"): 1034054, (DEATHS, "2019"): 181302, (BIRTHS, "2000"): 588628}


def parse(path):
    t = Table("Algeria civil registration", "Tableau 1", "registration", data_owner="nso")
    rows = [l.cells for l in lines(path, 2) if not l.label and len(l.cells) >= 5 and 1962 < l.cells[0] < 2021]
    if [r[0] for r in rows] != list(range(1963, 2020)):
        raise ValueError(f"years read: {[r[0] for r in rows]}")
    for r in rows:
        flag = "estimate" if r[0] == 1963 else ""
        t.add(BIRTHS, r[0], r[1], flag=flag)
        t.add(DEATHS, r[0], r[2], flag=flag)
        # 1992 is printed "18 258" with a footnote 1 (corrected figure) set against it
        t.add(STILL, r[0], 18258 if r[0] == 1992 else r[3], flag="corrected figure" if r[0] == 1992 else flag)
    return t.frame()


PARSERS = {"algeria_etat_civil": parse}
