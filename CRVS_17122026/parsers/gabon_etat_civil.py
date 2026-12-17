"""Gabon: births and deaths registered in the communes and departments, by province, 2016-2020
(Annuaire Statistique 2016-2020, Tableau II.4.1). THE PRINTED NATIONAL TOTAL LEAVES OUT WOLEU-NTEM: for
births and deaths, in all five years, it equals the sum of the other eight provinces. It is kept as
printed, with a flag. The table's footnote lists a dozen town halls and
prefectures whose figures are not included. Supplementary judgments and marriages are not read."""
import re

from ._admin import BIRTHS, DEATHS, Table, add_up, lines

SOURCE_FILE = "indicators/population/source_data/Gabon/INSTAT_Annuaire_Gabon_2016-2020.pdf"
CHECKS = {(BIRTHS, "2016"): 42959, (BIRTHS, "2020"): 40399, (DEATHS, "2016"): 6655, (DEATHS, "2020"): 7865}
SHORT = "printed total leaves out the province of Woleu-Ntem"
YEARS = (2016, 2017, 2018, 2019, 2020)


def parse(path):
    got, unit = {}, None
    for page in (33, 34):
        for l in lines(path, page):
            m = re.match(r"Province (?:de l’|de la |du |de )(.+)$", l.text)
            if m or l.text == "Ensemble Gabon":
                unit = m[1] if m else None
                unit = unit.title().replace("Ngounie", "Ngounié") if unit and unit.isupper() else unit
            elif l.label in ("Naissances enregistrées", "Décès enregistrés"):
                got[(unit, BIRTHS if l.label[0] == "N" else DEATHS)] = l.cells
    if len(got) != 20 or any(len(v) != 5 for v in got.values()):
        raise ValueError(f"{len(got)} rows: {list(got)}")
    t = Table("Gabon civil registration", "Tableau II.4.1", "registration", data_owner="nso")
    for (u, topic), v in got.items():
        for j, y in enumerate(YEARS):
            if not u:
                add_up(f"{topic} {y}", [c[j] for (n, k), c in got.items() if n not in (None, "Woleu-Ntem") and k == topic], v[j])
            flag = "" if u else SHORT
            t.add(topic, y, v[j], flag=flag, **(t.place(u, "Province") if u else {}))
    return t.frame()


PARSERS = {"gabon_etat_civil": parse}
