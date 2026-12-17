"""Egypt: births and deaths, from CAPMAS's Egypt in Figures (editions the poverty indicator retains).

Two tables per edition: the national series since the 1990s, published in THOUSANDS, and the latest
(provisional) year by governorate, published as exact numbers. The text layer prints each row as
natural increase, deaths, births; births - deaths = natural increase proves the columns.
"""
import re
from functools import partial

from ._admin import BIRTHS, DEATHS, Table, add_up

# edition: (page of the national series, page by governorate, first year, governorate year)
EDITIONS = {2019: (42, 43, 1994, 2018), 2020: (41, 42, 1995, 2019), 2024: (42, 43, 1998, 2023)}
_N = r"(\d{1,3}(?: ?\d{3})*)"
_R = r"(\d+(?:\.\d)?)"


def _int(t):
    return int(t.replace(" ", ""))


def parse(path, edition):
    import pymupdf
    series, gov, first, last = EDITIONS[edition]
    with pymupdf.open(path) as doc:
        a, b = (re.sub(r"[ \xa0]+", " ", doc[p - 1].get_text()) for p in (series, gov))
    survey = f"Egypt in Figures {edition}"
    t = Table(survey, "Vital statistics, births and deaths by governorate", "not_stated", data_owner="nso",
              flag="provisional")
    rows = [(m[1].strip(), *(_int(x) for x in m.groups()[1:]))
            for m in re.finditer(rf"\n([A-Z][A-Za-z \-]+?) ?\n ?{_N} ?\n ?{_N} ?\n ?{_N}(?=[^\d\n ])", b)]
    if len(rows) != 28 or rows[-1][0] != "Total" or f"{last}*" not in re.sub(r"\s", "", b):
        raise ValueError(f"{survey}: {len(rows)} governorate rows: {[r[0] for r in rows]}")
    for name, inc, deaths, births in rows:
        add_up(f"{survey} {name}", [inc, deaths], births)
    for k, topic in ((2, DEATHS), (3, BIRTHS)):
        add_up(f"{survey} governorates {topic}", [r[k] for r in rows[:-1]], rows[-1][k])
        for r in rows:
            t.add(topic, last, r[k], **({} if r[0] == "Total" else t.place(_NAMES.get(r[0], r[0]), "Governorate")))
    n = Table(survey, "Vital statistics, numbers and rates of births and deaths", "not_stated", data_owner="nso",
              flag="published in thousands")
    rows = re.findall(rf"\n{_R} ?\n{_N} ?\n{_R} ?\n{_N} ?\n{_R} ?\n{_N} ?\n\*?((?:19|20)\d\d)(?=\D)", a)
    years = [int(r[-1]) for r in rows]
    if years != list(range(first, last + 1)):
        raise ValueError(f"{survey}: years {years}")
    for r in rows:
        inc, deaths, births, y = _int(r[1]), _int(r[3]), _int(r[5]), int(r[6])
        if abs(births - deaths - inc) > 1:
            raise ValueError(f"{survey} {y}: {births} - {deaths} is not {inc}")
        if y != last:                              # the last year is in the other table, exact
            n.add(DEATHS, y, deaths * 1000)
            n.add(BIRTHS, y, births * 1000)
    n.rows += t.rows
    return n.frame()


_NAMES = {"ElWadi ElGidid": "El Wadi El Gidid", "Kafr-ElSheikh": "Kafr El Sheikh"}
PARSERS = {f"egypt_in_figures_{e}_vital": partial(parse, edition=e) for e in EDITIONS}
SOURCE_FILE = {f"egypt_in_figures_{e}_vital": f"indicators/poverty/source_data/Egypt/capmas_egypt_in_figures_{e}.pdf"
               for e in EDITIONS}
CHECKS = {
    "egypt_in_figures_2019_vital": [(dict(topic=BIRTHS, period="2018"), 2382257), (dict(topic=DEATHS, period="2018"), 559760), (dict(topic=BIRTHS, period="1994"), 1611000)],
    "egypt_in_figures_2020_vital": [(dict(topic=BIRTHS, period="2019"), 2311753), (dict(topic=DEATHS, period="2019"), 570260)],
    "egypt_in_figures_2024_vital": [(dict(topic=BIRTHS, period="2023"), 2044891), (dict(topic=DEATHS, period="2021"), 742000), (dict(topic=DEATHS, period="2023"), 584417)],
}
