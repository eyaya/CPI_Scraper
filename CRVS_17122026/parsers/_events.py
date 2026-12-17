"""Marriages, divorces, causes of death and deaths by age in the vital statistics reports whose births and
deaths `vital_reports.py` reads. Each function adds rows to the same source.

CAUSES OF DEATH are the publisher's own list, in its own words. Most reports print only the ten or twenty
leading causes, and only of deaths with a medical certificate, so the causes of a country never add up to
its registered deaths; `population` says which deaths are covered. Cause lists differ between countries
(and, in Kenya, between years) and are not mapped to a common classification.

NOT READ because the report contradicts itself: deaths by age AND SEX in Botswana (Table D3 heads the
columns Male/Female, Table D1 gives the same totals to the other sex) and Lesotho (Table 5.4).
"""
from __future__ import annotations

import re

from ._admin import CAUSE, DEATHS, DIVORCES, INFANT, MARRIAGES, Table, add_up, between, lines

REG, OCC, NS = "registration", "occurrence", "not_stated"
MF, FM = ("male", "female", "total"), ("female", "male", "total")
CERT = "Medically certified deaths"


def _text(path, page):
    import pymupdf
    with pymupdf.open(path) as doc:
        return re.sub(r"[ \xa0]+", " ", doc[page - 1].get_text())


def _row(ls, label, n):
    hit = [l.cells for l in ls if re.search(label, l.label) and len(l.cells) == n]
    if not hit:
        raise ValueError(f"no line {label!r} with {n} figures")
    return hit[0]


def _frame(*tables):
    tables[0].rows = [r for t in tables for r in t.rows]
    return tables[0].frame()


def _by_kind(t, topic, ls, years, kinds, total=r"^Total$", emit_total=True):
    """Events by year and kind; the kinds must add up to the printed total. kinds {category: label}."""
    tot = _row(ls, total, len(years))
    got = {k: _row(ls, p, len(years)) for k, p in kinds.items()}
    for j, y in enumerate(years):
        add_up(f"{t.base['table_ref']} {topic} {y}", [c[j] for c in got.values()], tot[j])
        if emit_total:
            t.add(topic, y, tot[j])
        for k, c in got.items():
            t.add(topic, y, c[j], category=k)


_AGE = {"<1": "Under 1 year", "Under 1": "Under 1 year", "Less than 1 year": "Under 1 year", "Missing": "Not stated",
        "Unknown age": "Not stated", "Not Stated": "Not stated", "0 days": "0 days"}


def _age(label):
    s = re.sub(r"\s*[–-]\s*", "-", label.strip())
    s = _AGE.get(s, s)
    return s if re.search(r"[a-z]{3}", s) else s.replace(" ", "") + " years"


def _ages(t, year, data, cols, total, n):
    """Deaths by age. cols {index: sex}; every column must add up to `total` (cells of the printed total).
    The total itself is not emitted: it is the headline figure."""
    if len(data) != n:
        raise ValueError(f"{t.base['table_ref']}: {len(data)} age groups, expected {n}: {[a for a, _ in data]}")
    for k, sex in cols.items():
        add_up(f"{t.base['table_ref']} {year} {sex}", [c[k] or 0 for _, c in data], total[k])
    sexes = {s: k for k, s in cols.items()}
    for a, c in data:
        flag = ""
        if {"male", "female", "total"} <= set(sexes) and c[sexes["male"]] + c[sexes["female"]] != c[sexes["total"]]:
            flag = "total includes sex unknown"
        for k, sex in cols.items():
            t.add(DEATHS, year, c[k], age_group=_age(a), sex=sex, flag=flag)


def _causes(t, year, pairs, n, sex="total", total=None, **kw):
    if len(pairs) != n or len({c for c, _ in pairs}) != n:
        raise ValueError(f"{t.base['table_ref']}: {len(pairs)} causes, expected {n}: {pairs}")
    if total is not None:
        add_up(f"{t.base['table_ref']} {year}", [v for _, v in pairs], total)
    for c, v in pairs:
        t.add(CAUSE, year, v, category=c, sex=sex, **kw)


# ---------------------------------------------------------------------------------------------------
def botswana(path):
    s, yrs = "Botswana Vital Statistics Report 2024", list(range(2015, 2025))
    m = Table(s, "Table M1", OCC, data_owner="nso")
    ls = lines(path, 64)
    if _row(ls, r"^Year of marriage$", 10) != yrs:
        raise ValueError("Table M1: years")
    _by_kind(m, MARRIAGES, between(ls, r"^Type of marriage"), yrs, {"After banns": "^After Banns", "Special licence": "^Special License"})
    d = Table(s, "Table D3", OCC, data_owner="nso")
    data = []
    for l in lines(path, 74):
        a = l.label or (re.match(r"^(95\+?)", l.text) or [""])[0] and "95+"
        c = l.cells[-3:]
        if len(l.cells) >= 3 and re.match(r"(<1|\d+-\d+|95\+|Not Stated)$", a):
            data.append((a, c))
    # total column only: see the module note on the sexes
    _ages(d, 2024, data, {2: "total"}, [None, None, 14070], 22)
    return _frame(m, d)


def kenya_2023(path):
    s = "Kenya Vital Statistics Report"
    a = Table(s, "Table 5.3", OCC, data_owner="nso")
    data = []
    for l in lines(path, 91):
        m = re.match(r"^(Under 1|\d+-\d+|80\+|Not Stated|Total) (\d+) (\d+) [\d.]+", l.text)
        if m:
            data.append((m[1], [int(m[2]), int(m[3])]))
    total = dict(data)["Total"]
    _ages(a, 2023, [x for x in data if x[0] != "Total"], {0: "female", 1: "male"}, total, 19)
    out = [a]
    for page, ref, sex in ((109, "Table 6.1", "total"), (111, "Table 6.2", "male"), (112, "Table 6.3", "female")):
        t = Table(s, ref, OCC, data_owner="nso", population=CERT, flag="one of the ten leading causes of the year; cause groups change between years")
        for y, pairs in _kenya_causes(path, page).items():
            _causes(t, y, pairs, 10, sex)
        out.append(t)
    return _frame(*out)


def _kenya_causes(path, page):
    """{year: [(cause, deaths)]}: the table is printed sideways, causes in one row of cells, deaths in the next."""
    import pymupdf
    with pymupdf.open(path) as doc:
        rows = doc[page - 1].find_tables().tables[0].extract()
    out = {}
    for k in range(0, 10, 2):
        fig, cau = rows[k], rows[k + 1]
        vals = [int(re.sub(r"\D", "", x)) for x in fig[2:]]
        if vals[-1] == 16190:                       # printed "1619.0"
            vals[-1] = 1619
        if vals != sorted(vals, reverse=True):
            raise ValueError(f"page {page} {fig[0]}: not in rank order {vals}")
        out[int(fig[0])] = [(_KC[re.sub(r"[^a-z]", "", c.lower())], v) for c, v in zip(cau[2:], vals)]
    if sorted(out) != list(range(2019, 2024)):
        raise ValueError(f"page {page}: years {sorted(out)}")
    return out


# the cell text comes out with its line breaks shuffled; keys are its letters
_KC = {
    "pneumonia": "Pneumonia", "cancer": "Cancer", "sepsis": "Sepsis", "hypertension": "Hypertension", "injuries": "Injuries",
    "anaemia": "Anaemia", "tuberculosis": "Tuberculosis", "diabetes": "Diabetes", "diarrhea": "Diarrhoea", "meningitis": "Meningitis",
    "covid": "COVID-19", "hiv": "HIV/AIDS", "hivaids": "HIV/AIDS", "renaldiseases": "Renal diseases", "heartdiseases": "Heart diseases",
    "cardiovasculardiseases": "Cardiovascular diseases", "respiratoryinfections": "Respiratory infections",
    "prematurityandasphyxia": "Prematurity and birth asphyxia", "prematuritybirthasphyxia": "Prematurity and birth asphyxia",
    "prematurityandbirthasphxia": "Prematurity and birth asphyxia", "prematurityandbirthasphyxia": "Prematurity and birth asphyxia",
    "cardiopulmoandcarnarydiorespiratoryarrest": "Cardiopulmonary and cardiorespiratory arrest",
    "cardiorespiratofailurecardiorypulmonaryarrest": "Cardiorespiratory failure/cardiopulmonary arrest",
    "kidneyandurinarytractinfections": "Kidney and urinary tract infections",
    "cardiopulmonaryandrespiratorydiseases": "Cardiopulmonary and respiratory diseases",
    "roadcaccitraffidents": "Road traffic accidents", "roadcaccitrafifdents": "Road traffic accidents",
    "caccitrafifdents": "Traffic accidents", "croadtrafifaccident": "Road traffic accidents", "croadtrafifaccidents": "Road traffic accidents",
}


def kenya_2024(path):
    t = Table("Kenya Vital Statistics Report", "Section 7.2, chart", NS, data_owner="nso")
    vals = {2020: 10239, 2021: 17046, 2022: 17202, 2023: 20600, 2024: 15045}       # read from the bar labels
    text = _text(path, 23)
    if any(f"{v:,}" not in text for v in vals.values()) or f"{sum(vals.values()):,}" not in _text(path, 22):
        raise ValueError("Section 7.2: bar labels changed, or no longer add up to the 2020-2024 total")
    for y, v in vals.items():
        t.add(MARRIAGES, y, v)
    return t.frame()


def namibia(path):
    s = "Namibia Vital Statistics Report 2018-2021"
    m = Table(s, "Table M01", OCC, data_owner="nso")
    rows = [l.cells for l in lines(path, 101) if not l.label and len(l.cells) == 4 and 1990 <= l.cells[0] <= 2021]
    if [r[0] for r in rows] != list(range(1990, 2022)):
        raise ValueError(f"Table M01: {[r[0] for r in rows]}")
    for y, no, yes, tot in rows:
        add_up(f"Table M01 {y}", [no, yes], tot)
        m.add(MARRIAGES, y, tot)
        m.add(MARRIAGES, y, no, category="No ante-nuptial contract")
        m.add(MARRIAGES, y, yes, category="With ante-nuptial contract")
    i = Table(s, "Table 6.7", OCC, data_owner="nso")
    rows = [l.cells for l in lines(path, 80) if not l.label and len(l.cells) == 6 and 2018 <= l.cells[0] <= 2021]
    if len(rows) != 4:
        raise ValueError(f"Table 6.7: {rows}")
    for y, f, mm, u, tot, _ in rows:
        add_up(f"Table 6.7 {y}", [f, mm, u], tot)
        for sex, v in (("female", f), ("male", mm), ("total", tot)):
            i.add(INFANT, y, v, sex=sex, flag="total includes sex unknown")
    d = Table(s, "Table D01", OCC, data_owner="nso")
    ls = [l for l in lines(path, 106, vertical=True) if len(l.cells) == 16]
    total = _row(ls, r"^Total$", 16)
    data = [(l.label, l.cells) for l in ls if l.label != "Total"]
    for j, y in enumerate(range(2018, 2022)):
        _ages(d, y, [(a, c[4 * j:4 * j + 4]) for a, c in data], {0: "female", 1: "male", 3: "total"}, total[4 * j:4 * j + 4], 23)
    return _frame(m, i, d)


def rwanda_2024(path):
    s = "Rwanda Vital Statistics Report 2024"
    t = Table(s, "Table 17", REG, data_owner="nso")
    rows = [l.cells for l in lines(path, 62) if not l.label and len(l.cells) == 4 and 2019 <= l.cells[0] <= 2024]
    if len(rows) != 6:
        raise ValueError(f"Table 17: {rows}")
    for y, v, _, r in rows:
        t.add(MARRIAGES, y, v)
        t.add("marriage_rate", y, r)
    d = Table(s, "Table 15", NS, data_owner="nso")
    data = {l.label: l.cells for l in lines(path, 51) if len(l.cells) == 6}
    if len(data) != 32:
        raise ValueError(f"Table 15: {len(data)} rows")
    for k in range(3):
        add_up(f"Table 15 {k}", [c[k] for n, c in data.items() if n != "All"], data["All"][k])
    d.add(DEATHS, 2024, data["All"][0], category="Occurred in the community")
    d.add(DEATHS, 2024, data["All"][1], category="Occurred in a health facility")
    for n, c in data.items():
        if n not in ("All", "Not stated"):
            d.add(DEATHS, 2024, c[2], **d.place(n, "District of residence"))
    return _frame(t, d)


def rwanda_2025(path):
    import pymupdf
    t = Table("Rwanda Civil Registration and Vital Statistics", "Figure 14", REG, data_owner="nso")
    with pymupdf.open(path) as doc:
        w = [x for x in doc[21].get_text("words") if x[1] < 320 and re.fullmatch(r"20\d\d|\d\d,\d{3}", x[4])]
    w = [x for x in w if x[1] > 80]
    years = [int(x[4]) for x in sorted(w) if "," not in x[4]]
    vals = [int(x[4].replace(",", "")) for x in sorted(w) if "," in x[4]]
    if years != list(range(2019, 2026)) or len(vals) != 7:
        raise ValueError(f"Figure 14: {years} {vals}")
    for y, v in zip(years, vals):
        t.add(MARRIAGES, y, v, flag="the Vital Statistics Report 2024 prints 52,878" if y == 2024 else "")
    return t.frame()


def uganda(path):
    s = "Uganda Vital Statistics Report 2024"
    m = Table(s, "Table 7.1", NS, data_owner="nso")
    _by_kind(m, MARRIAGES, lines(path, 51), list(range(2020, 2025)),
             {k: f"^{k}$" for k in ("Christian", "Civil", "Customary", "Hindu", "Mohammedan")})
    c = Table(s, "Table 6.3", NS, data_owner="nso", population="Medically certified deaths in health facilities",
              flag="one of the twenty leading causes")
    _causes(c, 2024, _ranked(lines(path, 44)), 20)
    return _frame(m, c)


def _ranked(ls, pattern=r"^\d{1,2} (.+)$"):
    """(cause, deaths) of the lines "rank cause deaths percent"."""
    out = []
    for l in ls:
        m = re.match(pattern, l.label)
        if m and len(l.cells) == 2:
            out.append((m[1].strip(), l.cells[0]))
    return out


# headings of the Zimbabwean (Global Burden of Disease) list that contain the causes printed under them
_GBD_HEADS = {
    "Communicable, maternal, perinatal and nutritional conditions", "Infectious and parasitic diseases", "Noncommunicable diseases",
    "Sexually transmitted diseases excluding HIV", "Childhood-cluster diseases", "Tropical-cluster diseases", "Respiratory infections",
    "Maternal conditions", "Conditions arising during the perinatal period", "Nutritional deficiencies", "Malignant neoplasms",
    "Neuro-psychiatric conditions", "Sense organ diseases", "Cardiovascular diseases", "Respiratory diseases", "Digestive diseases",
    "Genito-urinary diseases", "Musculo-skeletal diseases", "Congenital anomalies", "Oral conditions", "Injuries",
    "Unintentional injuries", "Intentional injuries",
}


def zimbabwe(path):
    s = "Zimbabwe Vital Statistics Report 2023-2024"
    e = Table(s, "Table A.7.1 to A.7.4", OCC, data_owner="nso")
    text = _text(path, 57) + _text(path, 61)
    for topic, page, y, n, ref in ((MARRIAGES, 77, 2023, 16, "Table A.7.1"), (MARRIAGES, 78, 2024, 16, "Table A.7.2"),
                                   (DIVORCES, 78, 2023, 8, "Table A.7.3"), (DIVORCES, 79, 2024, 8, "Table A.7.4")):
        c = _row(lines(path, page), r"^Total$", n)
        # the 2024 marriages row does not add up by a few (wives 65 and over); the total is the one in the text
        if f"{c[-1]:,}" not in text:
            raise ValueError(f"{ref}: total {c[-1]} is not the one in chapter 7")
        e.add(topic, y, c[-1], table_ref=ref)
    out = [e]
    for page, y, ref in ((70, 2023, "Table A.5.7"), (71, 2024, "Table A.5.8")):
        a = Table(s, ref, OCC, data_owner="nso")
        rows = re.findall(r"(Under 1|\d+-\d+|75\+)\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)\s+[\d.]+\s+[\d.]+\s+[\d.]+\s", _text(path, page))
        data = [(r[0], [int(x.replace(",", "")) for x in r[1:]]) for r in rows]
        for lab, (m, f, t) in data:
            add_up(f"{ref} {lab}", [m, f], t)
        _ages(a, y, data, dict(enumerate(MF)), [sum(c[k] for _, c in data) for k in range(3)], 17)
        out.append(a)
    g = Table(s, "Table A.6.1", NS, data_owner="nso", population="Deaths with a valid cause of death code")
    seen = {}
    for page in (74, 75, 76):
        for l in lines(path, page):
            if len(l.cells) == 3 and l.label:
                if l.label in seen:
                    raise ValueError(f"Table A.6.1: {l.label} twice")
                seen[l.label] = l.cells
    if len(seen) != 136 or seen["All Causes"] != [39821, 20648, 19173]:
        raise ValueError(f"Table A.6.1: {len(seen)} causes, {seen['All Causes']}")
    top = ["Communicable, maternal, perinatal and nutritional conditions", "Noncommunicable diseases", "Injuries", "Ill-defined diseases"]
    for k in range(3):
        add_up(f"Table A.6.1 {k}", [seen[n][k] for n in top], seen["All Causes"][k], {"Table A.6.1 0", "Table A.6.1 1", "Table A.6.1 2"})
    for n, (tot, m, f) in seen.items():
        if n == "All Causes":
            continue
        flag = add_up(f"Table A.6.1 {n}", [m or 0, f or 0], tot, set())
        if n in _GBD_HEADS:
            flag = "group heading: includes the causes listed under it"
        for sex, v in (("total", tot), ("male", m), ("female", f)):
            g.add(CAUSE, 2024, v, category=n, sex=sex, flag=flag)
    return _frame(*out, g)


def malawi(path):
    s = "Malawi Vital Statistics Report 2017-2022"
    out = []
    for page, head, stop, ref, sex, total in (
            (67, r"^Table 6\.2 Leading", None, "Table 6.2", "total", None), (70, r"^Table 6\.2: Ten", None, "Table 6.2 (males)", "male", 2421),
            (71, r"^Table 6\.3: Ten", r"^6\.5\.1", "Table 6.3", "female", 2143)):
        t = Table(s, ref, OCC, data_owner="nso", population=CERT, flag="one of the ten leading causes")
        pairs = []
        for l in between(lines(path, page), head, stop):
            if len(l.cells) == 2 and l.label != "Total" and re.match(r"^\d{1,2} ", l.label):
                n = re.sub(r"^\d{1,2} ", "", l.label)
                n = re.sub(r"^(?:[A-Z]\d\d(?:[-.][A-Z]?\d+)*(?:, ?| |$))+", "", n).strip()
                pairs.append((_MW.get(n, n[:1] + n[1:].lower() if n.upper() != n else n), l.cells[0]))
        _causes(t, 2022, pairs, 10, sex, total)
        out.append(t)
    # Table 6.2 prints a total of 4,539 for causes that sum to 4,507; each cause equals men + women of the next two tables
    return _frame(*out)


_MW = {"": "Prematurity and low birth weight", "Diarrhoea Diseases": "Diarrhoeal diseases"}    # "" wraps over two lines


def lesotho(path):
    t = Table("Lesotho Vital Statistics Report 2022", "Table 6.1", OCC, data_owner="nso")
    flat = re.sub(r"\s+", " ", _text(path, 44))
    for topic, rate, name in ((MARRIAGES, "marriage_rate", "marriage"), (DIVORCES, "divorce_rate", "divorce")):
        n = re.search(rf"Number of registered {name}s ((?:[\d,]+ ){{5}})", flat)[1].split()
        r = re.search(rf"Crude {name} rate \(per 1,000 population\) ((?:[\d.]+ ){{5}})", flat)[1].split()
        for y, a, b in zip(range(2018, 2023), n, r):
            t.add(topic, y, int(a.replace(",", "")))
            t.add(rate, y, float(b))
    return t.frame()


def eswatini(path):
    s = "Eswatini Vital Statistics Report 2022"
    f = Table(s, "Figure 6.1", OCC)
    text = _text(path, 37)
    for y, v in {2019: (2805, 2656, 5461), 2020: (2826, 2803, 5629), 2021: (3903, 3675, 7578), 2022: (2819, 2836, 5655)}.items():
        if any(str(x) not in text for x in v):      # bar labels, printed upright and read from the chart
            raise ValueError(f"Figure 6.1 {y}: labels changed")
        add_up(f"Figure 6.1 {y}", v[:2], v[2])
        for sex, x in zip(FM, v):
            f.add(DEATHS, y, x, sex=sex)
    a = Table(s, "Table 6.1", OCC)
    flat = re.sub(r"\s+", " ", _text(path, 37) + " " + _text(path, 38))
    flat = flat.replace("–", "-")
    data = [("0-27 days" if n.startswith("0") else "28 days-11 months" if n.startswith("28") else n, [int(v)])
            for n, v in re.findall(r"(0-27 Days|28 Days - 11 months|80\+|\b\d{1,2}-\d{1,2}) (\d+) \d+%", flat)]
    _ages(a, 2022, data, {0: "total"}, [5655], 19)
    c = Table(s, "Figure 7.2", OCC, flag="one of the ten leading causes")
    for page, ref, sex, vals in ((44, "Figure 7.2", "total", _SZ_T), (44, "Figure 7.3", "male", _SZ_M), (45, "Figure 7.4", "female", _SZ_F)):
        text = _text(path, page)
        if any(not re.search(rf"\b{v}\b", text) for v in vals.values()):
            raise ValueError(f"{ref}: labels changed")
        _causes(c, 2022, list(vals.items()), 10, sex, table_ref=ref)
    return _frame(f, a, c)


_SZ_T = {"Cardiovascular diseases": 695, "Injuries": 472, "Respiratory disease": 402, "Cancer": 190, "Sepsis/infection": 189,
         "Kidney disease": 113, "Diabetes mellitus": 96, "Cerebrovascular diseases": 88, "HIV related death": 75, "Liver diseases": 52}
_SZ_M = {"Injuries": 357, "Cardiovascular diseases": 300, "Respiratory disease": 223, "Sepsis/infection": 76, "Cancer": 74,
         "Pending post-mortem report": 60, "Kidney disease": 48, "Diabetes mellitus": 43, "Cerebrovascular diseases": 40, "Liver diseases": 38}
_SZ_F = {"Cardiovascular diseases": 395, "Respiratory disease": 179, "Cancer": 116, "Injuries": 115, "Sepsis/infection": 113,
         "Kidney disease": 65, "Diabetes mellitus": 53, "Cerebrovascular diseases": 48, "HIV related death": 44, "Hypovolemic shock": 23}


def zambia(path):
    t = Table("Zambia Vital Statistics Report 2017", "Table 5.1", NS, data_owner="nso", population="Certified deaths")
    ls = [l for l in lines(path, 27) if len(l.cells) == 5]
    total = _row(ls, r"^Total$", 5)
    _ages(t, 2017, [(l.label, l.cells) for l in ls if l.label != "Total"], {0: "male", 1: "female", 3: "total"}, total, 20)
    for k, sex in ((0, "male"), (1, "female"), (3, "total")):
        t.add(DEATHS, 2017, total[k], sex=sex, flag="total includes sex unknown")
    return t.frame()


def cote_divoire(path):
    t = Table("Côte d'Ivoire rapport d'analyse de l'annuaire d'état civil 2024", "Tableau 7", REG, data_owner="ministry")
    rows = [l.cells for l in lines(path, 27) if not l.label and len(l.cells) == 6 and 2020 <= l.cells[0] <= 2024]
    if len(rows) != 5:
        raise ValueError(f"Tableau 7: {rows}")
    for y, _, m, d, rate, _ in rows:
        t.add(MARRIAGES, y, m)
        odd = abs(1000 * d / m - rate) > 0.06
        t.add(DIVORCES, y, d, population="Divorces granted by the courts",
              flag=f"the yearbook prints 2,299, which is what the printed rate ({rate}) gives" if odd else "")
    return t.frame()


def tunisia(path):
    t = Table("Tunisia Annuaire statistique 2019-2023", "Tableau 1.1", NS, data_owner="nso")
    text = _text(path, 19)
    m = re.search(r"عدد الزيجات((?:[\d ]+\n?){5})\s*Mariages", text)
    d = re.search(r"عدد الطالق((?:[\d ]+\n?){5})\s*Divorce", text)
    for topic, hit in ((MARRIAGES, m), (DIVORCES, d)):
        v = [int(x.replace(" ", "")) for x in re.findall(r"\d{1,3} ?\d{3}", hit[1])]
        if len(v) != 5:
            raise ValueError(f"Tableau 1.1 {topic}: {hit[1]!r}")
        for y, x in zip(range(2019, 2024), v):
            kw = dict(population="Divorces granted by the courts", reference_period=f"judicial year {y}",
                      flag="judicial year, from the Ministry of Justice") if topic == DIVORCES else {}
            t.add(topic, y, x, **kw)
    return t.frame()


EVENTS = {
    "botswana_vsr_2024": botswana, "kenya_vsr_2023": kenya_2023, "kenya_vsr_2024": kenya_2024, "namibia_vsr_2021": namibia,
    "rwanda_vsr_2024": rwanda_2024, "rwanda_crvs_2025": rwanda_2025, "uganda_vsr_2024": uganda, "zimbabwe_vsr_2024": zimbabwe,
    "malawi_vsr_2022": malawi, "lesotho_vsr_2022": lesotho, "eswatini_vsr_2022": eswatini, "zambia_vsr_2017": zambia,
    "cote_divoire_etat_civil_2024": cote_divoire, "tunisia_annuaire_2023": tunisia,
}


def _c(topic, period, value, **kw):
    return dict(topic=topic, period=period, locality="all", **kw), value


CHECKS = {
    "botswana_vsr_2024": [_c(MARRIAGES, "2024", 4517), _c(MARRIAGES, "2021", 7610, category="After banns"),
                          _c(DEATHS, "2024", 1020, age_group="Under 1 year"), _c(DEATHS, "2024", 703, age_group="95+ years")],
    "kenya_vsr_2023": [_c(DEATHS, "2023", 19550, age_group="80+ years", sex="female"), _c(CAUSE, "2023", 9966, category="Pneumonia"),
                       _c(CAUSE, "2021", 5987, category="COVID-19"), _c(CAUSE, "2019", 1619, category="Anaemia", sex="male"),
                       _c(CAUSE, "2023", 1118, category="HIV/AIDS", sex="female")],
    "kenya_vsr_2024": [_c(MARRIAGES, "2020", 10239), _c(MARRIAGES, "2024", 15045)],
    "namibia_vsr_2021": [_c(MARRIAGES, "1990", 3845), _c(MARRIAGES, "2021", 5381), _c(INFANT, "2021", 3762),
                         _c(DEATHS, "2021", 1960, age_group="85+ years", sex="female")],
    "rwanda_vsr_2024": [_c(MARRIAGES, "2023", 57880), _c("marriage_rate", "2024", 3.8)],
    "rwanda_crvs_2025": [_c(MARRIAGES, "2025", 50256), _c(MARRIAGES, "2019", 48526)],
    "uganda_vsr_2024": [_c(MARRIAGES, "2024", 5503), _c(MARRIAGES, "2020", 10902, category="Christian"), _c(CAUSE, "2024", 65, category="Malaria")],
    "zimbabwe_vsr_2024": [_c(MARRIAGES, "2023", 21684), _c(DIVORCES, "2024", 2852), _c(CAUSE, "2024", 1220, category="HIV"),
                          _c(CAUSE, "2024", 603, category="Prostate cancer", sex="male"), _c(DEATHS, "2024", 13635, age_group="75+ years")],
    "malawi_vsr_2022": [_c(CAUSE, "2022", 914, category="Malaria"), _c(CAUSE, "2022", 366, category="Prematurity and low birth weight")],
    "lesotho_vsr_2022": [_c(MARRIAGES, "2022", 1425), _c(DIVORCES, "2022", 238), _c("divorce_rate", "2022", 0.11)],
    "eswatini_vsr_2022": [_c(DEATHS, "2021", 7578), _c(DEATHS, "2022", 996, age_group="80+ years"), _c(CAUSE, "2022", 472, category="Injuries")],
    "zambia_vsr_2017": [_c(DEATHS, "2017", 39150, population="Certified deaths"), _c(DEATHS, "2017", 1395, age_group="85+ years")],
    "cote_divoire_etat_civil_2024": [_c(MARRIAGES, "2024", 30912), _c(DIVORCES, "2023", 3197)],
    "tunisia_annuaire_2023": [_c(MARRIAGES, "2019", 83105), _c(DIVORCES, "2023", 16012)],
}
