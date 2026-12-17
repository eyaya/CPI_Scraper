"""Nigeria: live births registered by state and sector and deaths registered by sex, 2017-2019 (National
Population Commission, printed in NBS' Demographic Statistics Bulletin 2020, Annex 2 and Table 9)."""
import re

from ._admin import BIRTHS, DEATHS, Table, add_up, lines

SOURCE_FILE = "indicators/population/source_data/Nigeria/NBS_Demographic_Bulletin_2020.pdf"
CHECKS = {(BIRTHS, "2017"): 5053785, (BIRTHS, "2018"): 6581214, (BIRTHS, "2019"): 6834337, (DEATHS, "2017"): 15153,
          (DEATHS, "2019"): 10245}
_KNOWN = set()
YEARS = (2017, 2018, 2019)


def parse(path):
    t = Table("Nigeria National Population Commission registration", "Annex 2", "registration")
    data = [(l.label, l.cells) for l in lines(path, 15) if len(l.cells) == 9]
    if len(data) != 38 or data[-1][0] != "National":
        raise ValueError(f"{len(data)} rows, last {data[-1][0]}")
    for n, c in data:
        twin = n == "Fct" and c == dict(data)["Benue"]
        for j, y in enumerate(YEARS):
            u, r, b = c[3 * j:3 * j + 3]
            flag = add_up(f"{n} {y}", [u, r], b, _KNOWN)
            if twin:
                flag = "figures identical to Benue in the source"
            if n == "National":
                flag = flag or add_up(f"states {y}", [v[3 * j + 2] or 0 for m, v in data[:-1]], b, _KNOWN)
            place = {} if n == "National" else t.place("FCT" if n == "Fct" else n, "State")
            for loc, v in (("urban", u), ("rural", r), ("all", b)):
                t.add(BIRTHS, y, v, locality=loc, flag=flag, **place)
    d = Table(t.base["survey"], "Table 9", "registration")
    ls = lines(path, 12)
    start = next(i for i, l in enumerate(ls) if l.text.startswith("Table 9"))
    nums = [v for l in ls[start + 1:] if not l.label for v in l.cells]
    for j, y in enumerate(YEARS):
        yy, m, f, b = nums[4 * j:4 * j + 4]
        if yy != y:
            raise ValueError(f"Table 9: {nums}")
        flag = add_up(f"deaths {y}", [m, f], b, _KNOWN)
        for sex, v in (("male", m), ("female", f), ("total", b)):
            d.add(DEATHS, y, v, sex=sex, flag=flag)
    t.rows += d.rows
    return t.frame()


PARSERS = {"nigeria_npc": parse}
