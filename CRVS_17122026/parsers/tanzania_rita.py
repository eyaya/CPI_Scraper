"""Mainland Tanzania: births and deaths registered by region, within and after the legal period
(births 90 days, deaths 30 days), 2024 and 2025, from the CRVS system (Statistical Abstract 2025,
Tables 3.6 and 3.7). The abstract does not say whether 2025 is a complete year."""
from ._admin import BIRTHS, DEATHS, Table, add_up, lines

SOURCE_FILE = "indicators/trade/source_data/Tanzania/en-1790933026-Statistical Abstract 2025.pdf"
CHECKS = {(BIRTHS, "2024"): 264571, (BIRTHS, "2025"): 236199, (DEATHS, "2024"): 14744, (DEATHS, "2025"): 13986}
# the national row and the regions split the same total differently in 2024 (by 29 births, 605 deaths)
_KNOWN = {"Table 3.6 2024 0", "Table 3.6 2024 2", "Table 3.7 2024 0", "Table 3.7 2024 2"}


def parse(path):
    rows = []
    for page, ref, topic, days in ((45, "Table 3.6", BIRTHS, 90), (46, "Table 3.7", DEATHS, 30)):
        t = Table("Tanzania CRVS system (RITA)", ref, "registration")
        data = []
        for l in lines(path, page):
            if len(l.cells) != 10:
                continue
            name = l.label or ("Mainland Tanzania" if not data else "Dar es Salaam")
            name = {"Mainland": "Mainland Tanzania", "Dar es": "Dar es Salaam"}.get(name, name)
            data.append((name, l.cells))
        if len(data) != 27 or len({n for n, _ in data}) != 27:
            raise ValueError(f"p{page}: {[n for n, _ in data]}")
        for j, y in ((0, 2024), (5, 2025)):
            for k in (0, 2, 4):
                flag = add_up(f"{ref} {y} {k}", [c[j + k] for _, c in data[1:]], data[0][1][j + k], _KNOWN)
                for n, c in data:
                    where = t.area(n) if n == "Mainland Tanzania" else t.place(n)
                    row = add_up(f"{ref} {y} {n}", [c[j], c[j + 2]], c[j + 4], _KNOWN)
                    cat = {0: f"Registered within {days} days", 2: f"Registered after {days} days", 4: "Total"}[k]
                    t.add(topic, y, c[j + k], category=cat, flag=row or (flag if n == "Mainland Tanzania" else ""),
                          **where)
                    if k < 4:
                        t.add(topic, y, c[j + k + 1], category=cat, measure="share", unit="percent", **where)
        rows += t.rows
    t.rows = rows
    return t.frame()


PARSERS = {"tanzania_rita": parse}
