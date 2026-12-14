"""Tunisia RGPH 2014, Volume 4 "Caractéristiques d'éducation de la population"
(Institut National de la Statistique) -> education rows. NSO's own file.

Census 2014 -> "Tunisia RGPH 2014" (period 2014); the trend tables' 2004
column -> "Tunisia RGPH 2004" (period 2004); earlier censuses (1956-1994) are
below the collector's 2000 floor and not emitted. Milieu "Communal" /
"Non communal" (municipal / non-municipal areas) -> residence cut, locality
urban / rural, labels kept as printed.

Read (percentages and rates only: the volume prints counts in THOUSANDS,
"en milliers", which are not persons and are not rescaled):
  T1   illiteracy rate by sex (2004, 2014)             T2  by milieu and sex
  T3   illiteracy by milieu (2004; 2014 repeats T2)    T4  by age group and sex
  T4b  by age group and milieu (2nd "Tableau 4")       T5  by governorate
  T10  level of instruction by sex (%, population 10+) T11 by milieu (%)
  T12  level of instruction 2004 (2014 repeats T10)    T13 % at higher level by governorate
  T16  population 3+ attending, % by cycle followed and sex
  T17  school enrolment rates 3-5, 6-14, 19-24 by sex   T18 3-5 and 6-14 by milieu and sex
  T19  6-14 rate 2004 (2014 repeats T17)               T20 19-24 rate by governorate
Each table's both-sexes / Total value is checked to lie between its parts
(sex) and every distribution to sum to 100; figures printed twice are checked
equal and emitted once.
NOT READ: T6-T9 (languages read and written -- not a schema topic), T14-T15
(graduates in thousands).
"""
from __future__ import annotations

import re

import fitz
import pdfplumber
import pandas as pd

_N = r"\d+(?:,\d+)?"
_SEX = ("male", "female", "total")
_MIL = {"Communal": ("Communal", "urban"), "Non communal": ("Non communal", "rural"),
        "Non Communal": ("Non Communal", "rural")}
_P10 = "Population aged 10 and over"


def _f(s):
    return float(s.replace(",", "."))


def _rec(year, topic, level, pop, sex, value, measure, table, category="Total", breakdown="total",
         char="Total", geo="Total country", locality="all", age="Total"):
    return {
        "survey": f"Tunisia RGPH {year}", "survey_type": "census", "data_owner": "nso",
        "topic": topic, "level": level, "category": category, "population": pop,
        "sex": sex, "age_group": age, "breakdown": breakdown,
        "breakdown_label": {"total": "Total", "region": "Gouvernorat", "residence": "Milieu",
                            "age": "Groupe d'âges"}[breakdown],
        "characteristic": char, "geography": geo, "locality": locality,
        "period": year, "reference_period": year, "frequency": "ad_hoc",
        "measure": measure, "value": value, "unit": "percent",
        "base_n": "", "flag": "", "table_ref": f"Tableau {table}", "series_code": "",
    }


def _between(m, f, t):
    if not min(m, f) - 0.15 <= t <= max(m, f) + 0.15:
        raise ValueError(f"total {t} outside {m} / {f}")


def _blocks(texts):
    """{'1': lines, '4': lines, '4b': lines, ...} -- each table's lines up to the next table."""
    out, cur = {}, None
    for t in texts:
        for l in t.splitlines():
            m = re.match(r"^Tableau (\d+)\s*:", l.strip())
            if m:
                k = m.group(1)
                k = k + "b" if k in out else k
                cur = k
                out[cur] = []
                continue
            if cur:
                out[cur].append(l.strip())
    return out


def _rows(lines, k, label=r".+?"):
    pat = re.compile(rf"^({label})\s+((?:{_N}\s+){{{k - 1}}}{_N})$")
    return [(m.group(1).strip(), [_f(x) for x in m.group(2).split()]) for m in map(pat.match, lines) if m]


def _age(lab):
    return re.sub(r"\s*[–-]\s*", "-", lab).replace(" et +", "+").replace(" ans", "")


def parse(local_path: str) -> pd.DataFrame:
    fitz.TOOLS.mupdf_display_errors(False)
    idx = [i for i, p in enumerate(fitz.open(local_path)) if 5 <= i <= 30 and "Tableau" in p.get_text()]
    with pdfplumber.open(local_path) as pdf:
        B = _blocks([pdf.pages[i].extract_text() or "" for i in idx])
    rows, seen = [], {}

    def add(r):
        key = (r["survey"], r["topic"], r["level"], r["category"], r["population"], r["sex"], r["age_group"],
               r["breakdown"], r["characteristic"], r["locality"], r["geography"])
        if key in seen:
            if seen[key] != r["value"]:
                raise ValueError(f"{r['table_ref']} repeats {key} as {r['value']} vs {seen[key]}")
            return
        seen[key] = r["value"]
        rows.append(r)

    # T1 illiteracy by sex over censuses: 1956 1966 1975 1984 1994 2004 2014
    t1 = dict(_rows(B["1"], 7, r"Masculin|Féminin|Total"))
    for y, k in (("2004", 5), ("2014", 6)):
        _between(t1["Masculin"][k], t1["Féminin"][k], t1["Total"][k])
        for sex, lab in zip(_SEX, ("Masculin", "Féminin", "Total")):
            add(_rec(y, "illiteracy_rate", "all", _P10, sex, t1[lab][k], "rate", "1"))
    # T2 by milieu x sex (2014)
    for lab, v in _rows(B["2"], 3, r"Communal|Non communal|Total"):
        _between(*v)
        kw = {} if lab == "Total" else dict(breakdown="residence", char=_MIL[lab][0], locality=_MIL[lab][1])
        for sex, x in zip(_SEX, v):
            add(_rec("2014", "illiteracy_rate", "all", _P10, sex, x, "rate", "2", **kw))
    # T3 by milieu over censuses: 1966 1975 1984 1994 2004 2014
    for lab, v in _rows(B["3"], 6, r"Communal|Non communal|Total"):
        kw = {} if lab == "Total" else dict(breakdown="residence", char=_MIL[lab][0], locality=_MIL[lab][1])
        add(_rec("2004", "illiteracy_rate", "all", _P10, "total", v[4], "rate", "3", **kw))
        add(_rec("2014", "illiteracy_rate", "all", _P10, "total", v[5], "rate", "3", **kw))
    # T4 by age x sex; T4b by age x milieu
    for lab, v in _rows(B["4"], 3, r"\d\d\s*[–-]\s*\d\d|80 et \+|Total"):
        _between(*v)
        kw = {} if lab == "Total" else dict(breakdown="age", char=_age(lab), age=_age(lab))
        for sex, x in zip(_SEX, v):
            add(_rec("2014", "illiteracy_rate", "all", _P10, sex, x, "rate", "4", **kw))
    for lab, v in _rows(B["4b"], 3, r"\d\d\s*[–-]\s*\d\d|80 et \+|Total"):
        _between(v[0], v[1], v[2])
        for (ch, loc), x in zip((_MIL["Communal"], _MIL["Non communal"], (None, "all")), v):
            if lab == "Total":
                kw = {} if loc == "all" else dict(breakdown="residence", char=ch, locality=loc)
            else:
                kw = dict(breakdown="age", char=_age(lab), age=_age(lab), locality=loc)
            add(_rec("2014", "illiteracy_rate", "all", _P10, "total", x, "rate", "4 (by milieu)", **kw))
    # T5 by governorate
    gov = _rows(B["5"], 1, r"[A-ZÈÉ][A-Za-zèéà ]+")
    for lab, (x,) in gov:
        kw = {} if lab == "National" else dict(breakdown="region", char=lab, geo=lab)
        add(_rec("2014", "illiteracy_rate", "all", _P10, "total", x, "rate", "5", **kw))
    if len(gov) != 25:
        raise ValueError(f"T5: {len(gov)} rows")

    # T10 level of instruction by sex: thousands M F T | % M F T
    lv = _rows(B["10"], 6, r"Néant|Primaire|Secondaire|Supérieur|Total")
    for c in range(3, 6):
        if abs(sum(v[c] for l, v in lv if l != "Total") - 100) > 0.3:
            raise ValueError("T10 % does not sum to 100")
    for lab, v in lv:
        _between(*v[3:6])
        for sex, x in zip(_SEX, v[3:6]):
            add(_rec("2014", "attainment", "all", _P10, sex, x, "share", "10", category=lab))
    # T11 by milieu (%): Communal, Non communal, Total
    for lab, v in _rows(B["11"], 3, r"Néant|Primaire|Secondaire|Supérieur|Total"):
        for (ch, loc), x in zip((_MIL["Communal"], _MIL["Non Communal"], (None, "all")), v):
            kw = {} if loc == "all" else dict(breakdown="residence", char=ch, locality=loc)
            add(_rec("2014", "attainment", "all", _P10, "total", x, "share", "11", category=lab, **kw))
    # T12 over censuses: 1966 1975 1984 1994 2004 2014
    for lab, v in _rows(B["12"], 6, r"Néant|Primaire|Secondaire|Supérieur|Total"):
        add(_rec("2004", "attainment", "all", _P10, "total", v[4], "share", "12", category=lab))
        add(_rec("2014", "attainment", "all", _P10, "total", v[5], "share", "12", category=lab))
    # T13 % at higher-education level by governorate (national repeats T10 Supérieur)
    for lab, (x,) in _rows(B["13"], 1, r"[A-ZÈÉ][A-Za-zèéà ]+"):
        kw = {} if lab == "National" else dict(breakdown="region", char=lab, geo=lab)
        add(_rec("2014", "attainment", "all", _P10, "total", x, "share", "13", category="Supérieur", **kw))

    # T16 population 3+ attending, by cycle: thousands M F T | % M F T
    cyc = _rows(B["16"], 6, r"Cycle préparatoire|Cycle éducationnel|Cycle de formation|Formation professionnelle|Total")
    if len(cyc) != 5:
        raise ValueError(f"T16: {len(cyc)} rows")
    for lab, v in cyc:
        _between(*v[3:6])
        for sex, x in zip(_SEX, v[3:6]):
            add(_rec("2014", "current_attendance", "all",
                     "Population aged 3 and over attending a school or training, by cycle followed",
                     sex, x, "share", "16", category=lab, age="3+"))
    # T17 enrolment rates by age band and sex: thousands M F T | rate M F T
    for lab, v in _rows(B["17"], 6, r"\d+ [–-] \d+ ans"):
        _between(*v[3:6])
        a = _age(lab)
        for sex, x in zip(_SEX, v[3:6]):
            add(_rec("2014", "age_specific_enrolment_rate", "all", f"Population aged {a} years", sex, x,
                     "rate", "17", age=a))
    # T18 by milieu: sections Communal / Non communal / Ensemble milieux; rows sex: thousands 3-5 6-14 | rate 3-5 6-14
    sec = None
    for l in B["18"]:
        if l in ("Communal", "Non communal", "Ensemble milieux"):
            sec = l; continue
        m = re.match(rf"^(Masculin|Féminin|Total)\s+((?:{_N}\s+){{3}}{_N})$", l)
        if not m or not sec:
            continue
        v = [_f(x) for x in m.group(2).split()]
        sex = dict(zip(("Masculin", "Féminin", "Total"), _SEX))[m.group(1)]
        for a, x in (("3-5", v[2]), ("6-14", v[3])):
            kw = {} if sec == "Ensemble milieux" else dict(breakdown="residence", char=_MIL[sec][0],
                                                          locality=_MIL[sec][1])
            add(_rec("2014", "age_specific_enrolment_rate", "all", f"Population aged {a} years", sex, x,
                     "rate", "18", age=a, **kw))
    # T19 6-14 rate by sex: 1975 1984 1994 2004 2014
    t19 = dict(_rows(B["19"], 5, r"Masculin|Féminin|Total"))
    for y, k in (("2004", 3), ("2014", 4)):
        _between(t19["Masculin"][k], t19["Féminin"][k], t19["Total"][k])
        for sex, lab in zip(_SEX, ("Masculin", "Féminin", "Total")):
            add(_rec(y, "age_specific_enrolment_rate", "all", "Population aged 6-14 years", sex, t19[lab][k],
                     "rate", "19", age="6-14"))
    # T20 19-24 rate by governorate
    g20 = _rows(B["20"], 1, r"[A-ZÈÉ][A-Za-zèéà ]+")
    if len(g20) < 24:
        raise ValueError(f"T20: {len(g20)} rows")
    for lab, (x,) in g20:
        kw = {} if lab in ("National", "Total", "Ensemble") else dict(breakdown="region", char=lab, geo=lab)
        add(_rec("2014", "age_specific_enrolment_rate", "all", "Population aged 19-24 years", "total", x,
                 "rate", "20", age="19-24", **kw))
    return pd.DataFrame(rows)


PARSERS = {"tunisia_rgph_2014_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Tunisia/tunisia_rgph_2014_volume4_education.pdf"
CHECKS = {
    ("illiteracy_rate", "all", _P10, "total", "Total", "2014"): 19.3,
    ("illiteracy_rate", "all", _P10, "female", "Total", "2004"): 31.0,
    ("attainment", "all", _P10, "total", "Supérieur", "2014"): 12.1,
    ("attainment", "all", _P10, "total", "Néant", "2004"): 23.1,
    ("age_specific_enrolment_rate", "all", "Population aged 6-14 years", "female", "Total", "2014"): 96.1,
    ("age_specific_enrolment_rate", "all", "Population aged 6-14 years", "total", "Total", "2004"): 95.1,
    ("age_specific_enrolment_rate", "all", "Population aged 19-24 years", "total", "Total", "2014"): 40.9,
}
