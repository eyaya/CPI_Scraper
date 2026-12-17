"""Congo: births and deaths that occurred in the year and were declared to the civil registry, by sex
(INS yearbooks). 2006-2012 for the six urban communes (2010 and 2012 yearbooks), 2011-2014 for the
departments and the country (2014 yearbook). Deaths under age 1 are printed for the communes."""
import re

from ._admin import BIRTHS, DEATHS, INFANT, Table, add_up, between, lines

_P = "indicators/population/source_data/Congo/INS_Congo_Annuaire_"
SOURCE_FILE = {"congo_etat_civil_2010": _P + "2010.pdf", "congo_etat_civil_2012": _P + "2012.pdf",
               "congo_etat_civil_2014": _P + "2014.pdf"}
CHECKS = {"congo_etat_civil_2010": {(BIRTHS, "2006"): 59893, (DEATHS, "2007"): 14042},
          "congo_etat_civil_2012": {(BIRTHS, "2010"): 73612, (BIRTHS, "2012"): 82594, (DEATHS, "2012"): 14619},
          "congo_etat_civil_2014": {(BIRTHS, "2011"): 98246, (BIRTHS, "2014"): 111360, (DEATHS, "2014"): 13413}}
COMMUNES = ("Brazzaville", "Pointe-Noire", "Dolisie", "Nkayi", "Mossendjo", "Ouesso")
DEPARTMENTS = ("Kouilou", "Niari", "Lékoumou", "Bouenza", "Pool", "Plateaux", "Cuvette", "Cuvette Ouest", "Sangha",
               "Likouala", "Brazzaville", "Pointe-Noire")
ALL = "Six urban communes"
SURVEY = "Congo civil registration"
BASIS = "occurrence"
# as printed: both yearbooks print these female totals, and 2011 prints 322 for Brazzaville's 3,220
_KNOWN = {"Tableau 2.2.81 2008 female 0", "Tableau 2.2.81 2010 female 0", "Tableau 2.2.81 2010 female 1",
          "Tableau 2.2.76 2011 female"}


def _communes(path, births, deaths, years, keep):
    t = Table(SURVEY, births[1], BASIS)
    place = lambda n: t.area(n) if n == ALL else t.place(n, "Commune")
    names = (*COMMUNES, ALL)
    ls = between(lines(path, births[0]), re.escape(births[1]).replace(r"\ ", r"\s+"), r"^Source")
    got = {k: [l.cells for l in ls if len(l.cells) == 5 and re.search(p, l.label)] for k, p in
           (("male", r"^M$"), ("female", r"(?:^|\s)F$"), ("total", r"^Ens"))}
    if any(len(v) != 7 for v in got.values()):
        raise ValueError(f"{births[1]}: {[len(v) for v in got.values()]} rows")
    for j, y in enumerate(years):
        if y not in keep:
            continue
        for s in got:
            add_up(f"{births[1]} {y} {s}", [c[j] or 0 for c in got[s][:6]], got[s][6][j], _KNOWN)
        for i, n in enumerate(names):
            flag = add_up(f"{births[1]} {y} {n}", [got["male"][i][j], got["female"][i][j]], got["total"][i][j], _KNOWN)
            for s in got:
                t.add(BIRTHS, y, got[s][i][j], sex=s, flag=flag, **place(n))
    d = Table(SURVEY, deaths[1], BASIS)
    ls = [l.cells for l in between(lines(path, deaths[0]), re.escape(deaths[1]).replace(r"\ ", r"\s+"), r"^Sources?\s*:") if len(l.cells) == 10]
    if len(ls) != 14:
        raise ValueError(f"{deaths[1]}: {len(ls)} rows")
    for j, y in enumerate(years):
        if y not in keep:
            continue
        for k, topic in ((0, DEATHS), (1, INFANT)):
            c = 2 * j + k
            for off, sex in ((0, "total"), (1, "female")):
                col = [r[c] for r in ls[off::2]]
                flag = add_up(f"{deaths[1]} {y} {sex} {k}", [v or 0 for v in col[:6]], col[6], _KNOWN)
                for n, v in zip(names, col):
                    if not (sex == "female" and v is None):
                        d.add(topic, y, v, sex=sex, flag=flag if n == ALL else "", **place(n))
    t.rows += d.rows
    return t.frame()


def _departments(path):
    rows = []
    for page, ref, topic in ((90, "Tableau 2.2.56", BIRTHS), (109, "Tableau 2.2.76", DEATHS)):
        t = Table(SURVEY, ref, BASIS)
        ls = lines(path, page)
        ens = [l.cells for l in ls if l.label.startswith("Ens") and len(l.cells) == 4]
        fem = [l.cells for l in ls if l.label.endswith("dont F") and len(l.cells) == 4]
        order = [l.label for l in ls if not l.cells and l.label in (*DEPARTMENTS, "Total")]
        if order != [*DEPARTMENTS, "Total"] or len(ens) != 13 or len(fem) != 13:
            raise ValueError(f"{ref}: {order}, {len(ens)}, {len(fem)}")
        for j, y in enumerate((2011, 2012, 2013, 2014)):
            for sex, cells in (("total", ens), ("female", fem)):
                flag = add_up(f"{ref} {y} {sex}", [c[j] or 0 for c in cells[:12]], cells[12][j], _KNOWN)
                for n, c in zip((*DEPARTMENTS, None), cells):
                    t.add(topic, y, c[j], sex=sex, flag="" if n else flag, **(t.place(n, "Department") if n else {}))
        rows += t.rows
    t.rows = rows
    return t.frame()


PARSERS = {
    "congo_etat_civil_2010": lambda p: _communes(p, (60, "Tableau 2.2.32"), (66, "Tableau 2.2.41"),
                                                 range(2006, 2011), (2006, 2007)),
    "congo_etat_civil_2012": lambda p: _communes(p, (82, "Tableau 2.2.60"), (97, "Tableau 2.2.81"),
                                                 range(2008, 2013), range(2008, 2013)),
    "congo_etat_civil_2014": _departments,
}
