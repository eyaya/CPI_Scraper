"""Kenya: births and deaths registered by county, by place of occurrence, and the registration coverage
rate (Civil Registration Services, printed in KNBS' Statistical Abstracts). 2010-2012 from the 2013
abstract, Tables 7(b) and 7(c); 2013-2017 from the 2018 abstract, Tables 15.3 to 15.6.

NOT READ: the 2013 abstract's Table 7(d) (births by place of occurrence): its 2010 column adds up to
the 2012 national total, so its year headings cannot be trusted."""
import re

from ._admin import BIRTH_COV, BIRTHS, DEATH_COV, DEATHS, Table, add_up, lines

SOURCE_FILE = {
    "kenya_crs_2010_2012": "indicators/gdp/source_data/Kenya/KNBS_Statistical_Abstract_2013.pdf",
    "kenya_crs_2013_2017": "indicators/gdp/source_data/Kenya/KNBS_Statistical_Abstract_2018.pdf"}
CHECKS = {
    "kenya_crs_2010_2012": {(BIRTHS, "2010"): 747576, (DEATHS, "2012"): 173912, (BIRTH_COV, "2011"): 55.1,
                            (DEATH_COV, "2012"): 44.1},
    "kenya_crs_2013_2017": {(BIRTHS, "2013"): 870559, (DEATHS, "2017"): 190877, (BIRTH_COV, "2017"): 60.9,
                            (DEATH_COV, "2013"): 45.7}}
SURVEY = "Kenya Civil Registration Services"
_NAMES = {"Garisa": "Garissa", "Muranga": "Murang'a", "Tranzoia": "Trans Nzoia", "Homabay": "Homa Bay",
          "Nairobi1": "Nairobi", "Elgeiyo Marakwet": "Elgeyo Marakwet", "Lamu county": "Lamu", "NAIROBI": "Nairobi"}


def _counties(path, page, years):
    """[(county or None for the national row, figures)], 47 counties + Kenya."""
    out = []
    for l in lines(path, page):
        name = re.sub(r"[\s.…]+$|(?<=Garissa)2\b.*", "", l.label).strip()
        if len(l.cells) < 2 * len(years) or not re.match(r"[A-Z]", name) or re.search(r"County,|Table|Births", l.text):
            continue
        out.append((None if name == "KENYA" else _NAMES.get(name, name), l.cells[-2 * len(years):]))
    if len(out) != 48 or out[0][0] is not None or len({n for n, _ in out}) != 48:
        raise ValueError(f"p{page}: {len(out)} rows read: {[n for n, _ in out]}")
    return out


def _read(path, years, counts, coverage, place=None):
    rows = []
    t = Table(SURVEY, counts[1], "not_stated")
    data = _counties(path, counts[0], years)
    for k in range(2 * len(years)):
        y, topic = years[k // 2], (BIRTHS, DEATHS)[k % 2]
        flag = add_up(f"{counts[1]} {y} {topic}", [v[k] for n, v in data[1:]], data[0][1][k], _KNOWN)
        for n, v in data:
            t.add(topic, y, v[k], flag=flag, **(t.place(n, "County") if n else {}))
    rows += t.rows
    t = Table(SURVEY, coverage[1], "not_stated", measure="share", unit="percent")
    for n, v in _counties(path, coverage[0], years):
        for k in range(2 * len(years)):
            t.add((BIRTH_COV, DEATH_COV)[k % 2], years[k // 2], v[k], **(t.place(n, "County") if n else {}))
    rows += t.rows
    for page, ref, topic, cats in place or ():
        t = Table(SURVEY, ref, "not_stated")
        for n, v in _counties(path, page, years):
            for k in range(2 * len(years)):
                t.add(topic, years[k // 2], v[k], category=cats[k % 2], **(t.place(n, "County") if n else {}))
        rows += t.rows
    t.rows = rows
    return t.frame()


_KNOWN = set()
_HF, _HOME = "Occurred in a health facility", "Occurred at home"
PARSERS = {
    "kenya_crs_2010_2012": lambda p: _read(p, [2010, 2011, 2012], (39, "Table 7(b)"), (40, "Table 7(c)")),
    "kenya_crs_2013_2017": lambda p: _read(
        p, [2013, 2014, 2015, 2016, 2017], (249, "Table 15.3"), (250, "Table 15.4"),
        [(251, "Table 15.5", BIRTHS, (_HF, _HOME)), (252, "Table 15.6", DEATHS, (_HOME, _HF))]),
}
