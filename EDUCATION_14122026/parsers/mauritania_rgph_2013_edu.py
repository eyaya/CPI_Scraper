"""Mauritania RGPH 2013, analysis report chapter 8 "Education" (Office National
de la Statistique, now ANSADE) -> education rows. NSO's own file (Wayback `id_`
capture of ansade.mr/images/RGPH2013/Chapitre08_Education_fr.pdf). Text PDF.

The chapter prints the 2013 census and, in its trend tables, the 2000 census
(and 1988, below the collector's 2000 floor: not emitted). Each census is its
own round: "Mauritania RGPH 2013" (period 2013), "Mauritania RGPH 2000" (2000).

Read (Wilaya = region cut; Urbain / Rural / Nomade = residence cut, nomadic
locality "other"):
  8.1   illiteracy rate by wilaya and sex (2013)
  8.2   illiteracy rate by age group and sex (2000, 2013)
  8.6   level of instruction of the population 6+, % by sex (2013)
  8.8   highest diploma, population 10+, counts by sex (2013)
  8.9 / 8.10  gross enrolment ratio, fundamental / secondary, by sex (2000, 2013)
  8.11 / 8.12 the same by residence and sex (2000, 2013)
  8.13  fundamental GER by wilaya and sex (2000, 2013)
  8.15 / 8.16 net enrolment ratio, fundamental / secondary, by residence and sex
  8.17 / 8.18 the same by wilaya and sex
WITHHELD (as-published rule):
  * Tableau 8.14 (secondary GER by wilaya): its 2013 columns repeat Tableau
    8.18's NET ratios cell for cell and contradict Tableau 8.10's national GER
    (30.3 vs 30.9); its 2000 Brakna and Trarza rows are identical.
  * any row whose both-sexes value lies outside its male and female values
    (Tableau 8.13, Hodh El Gharbi 2000: 45.1 / 55 / 59.9);
  * any net ratio above the gross ratio printed for the same cut (Tableau
    8.16, nomadic secondary 2000: NER 4.7 vs GER 0.7 in Tableau 8.12).
Figures printed twice (national rows of 8.9 and 8.13, 8.10 and 8.12, 8.15 and
8.17, 8.16 and 8.18, 8.1 and 8.2) are checked equal and emitted once.
NOT READ: 8.3 (illiteracy by wilaya over censuses; 2013 repeats 8.1), 8.4 / 8.5
(languages; cities), 8.7 (instruction 2000 vs 2013 with cells missing).
"""
from __future__ import annotations

import re

import fitz
import pdfplumber
import pandas as pd

_N = r"\d+(?:,\d+)?"
_SEX = ("male", "female", "total")
_POP = {
    ("ger", "primary"): "Population of official fundamental-education age",
    ("ger", "secondary"): "Population of official secondary-education age",
    ("ner", "primary"): "Population of official fundamental-education age",
    ("ner", "secondary"): "Population of official secondary-education age",
}
_RES = {"Urbain": ("Urbain", "urban"), "Rural": ("Rural", "rural"), "Nomade": ("Nomade", "other")}
_SURV = {"2000": "Mauritania RGPH 2000", "2013": "Mauritania RGPH 2013"}


def _f(s):
    return float(s.replace(",", "."))


def _rec(year, topic, level, pop, sex, value, measure, unit, table, category="Total",
         breakdown="total", char="Total", geo="Total country", locality="all", age="Total"):
    return {
        "survey": _SURV[year], "survey_type": "census", "data_owner": "nso",
        "topic": topic, "level": level, "category": category, "population": pop,
        "sex": sex, "age_group": age, "breakdown": breakdown,
        "breakdown_label": {"total": "Total", "region": "Wilaya", "residence": "Milieu de résidence",
                            "age": "Groupe d'âges"}[breakdown],
        "characteristic": char, "geography": geo, "locality": locality,
        "period": year, "reference_period": year, "frequency": "ad_hoc",
        "measure": measure, "value": value, "unit": unit,
        "base_n": "", "flag": "", "table_ref": f"Tableau {table}", "series_code": "",
    }


def _sex_ok(m, f, t):
    return min(m, f) - 0.15 <= t <= max(m, f) + 0.15


def _block(texts, tid):
    for t in texts:
        lines = t.splitlines()
        for i, l in enumerate(lines):
            if re.match(rf"^Tableau {re.escape(tid)}\s*[.:][.:\s]*", l.strip()):
                out = []
                for x in lines[i + 1:]:
                    if x.strip().startswith("Source"):
                        return out
                    out.append(x.strip())
                return out
    raise ValueError(f"Tableau {tid} not found")


def _rows(lines, k):
    pat = re.compile(rf"^(.+?)\s+((?:{_N}\s+){{{k - 1}}}{_N})$")
    out = []
    for l in lines:
        m = pat.match(l)
        if m and not re.fullmatch(r"[\d\s,]+", m.group(1)):
            out.append((m.group(1).strip(), [_f(x) for x in m.group(2).split()]))
    return out


def parse(local_path: str) -> pd.DataFrame:
    fitz.TOOLS.mupdf_display_errors(False)
    idx = [i for i, p in enumerate(fitz.open(local_path)) if i >= 10 and "Tableau 8." in p.get_text()]
    with pdfplumber.open(local_path) as pdf:
        texts = [pdf.pages[i].extract_text() or "" for i in idx]
    rows, withheld = [], []

    def wilaya(name):
        name = re.sub(r"^\d+\s+", "", name)          # "11 Tirs Zemmour": a stray footnote number
        return name

    # 8.1 illiteracy by wilaya and sex, 2013
    for lab, v in _rows(_block(texts, "8.1"), 3):
        if not _sex_ok(*v):
            withheld.append(("8.1", lab)); continue
        nat = lab == "Ensemble"
        for sex, x in zip(_SEX, v):
            kw = {} if nat else dict(breakdown="region", char=wilaya(lab), geo=wilaya(lab))
            rows.append(_rec("2013", "illiteracy_rate", "all", "Population aged 10 and over", sex, x,
                             "rate", "percent", "8.1", **kw))

    # 8.2 illiteracy by age and sex: 1988 | 2000 | 2013, M F Ens each
    for lab, v in _rows(_block(texts, "8.2"), 9):
        for y, off in (("2000", 3), ("2013", 6)):
            m, f, t = v[off:off + 3]
            if not _sex_ok(m, f, t):
                withheld.append(("8.2", lab, y)); continue
            age = re.sub(r"\s*ans$", "", lab).replace(" et +", "+").replace(" ", "")
            nat = lab == "Ensemble"
            for sex, x in zip(_SEX, (m, f, t)):
                kw = {} if nat else dict(breakdown="age", char=lab, age=age)
                rows.append(_rec(y, "illiteracy_rate", "all", "Population aged 10 and over", sex, x,
                                 "rate", "percent", "8.2", **kw))

    # 8.6 level of instruction, population 6+, % (M F Ens), 2013
    got = _rows(_block(texts, "8.6"), 3)
    if got[-1][0] != "Total":
        raise ValueError("8.6: no Total row")
    for c in range(3):
        if abs(sum(v[c] for _, v in got[:-1]) - 100) > 0.6:
            raise ValueError(f"8.6 column {c} does not sum to 100")
    for lab, v in got:
        for sex, x in zip(_SEX, v):
            rows.append(_rec("2013", "attainment", "all", "Population aged 6 and over", sex, x,
                             "share", "percent", "8.6", category=lab))

    # 8.8 highest diploma, population 10+, counts (M F Total), 2013
    pat = re.compile(r"^(.+?)\s+(\d[\d.]*)\s+(\d[\d.]*)\s+(\d[\d.]*)$")
    dip = []
    for l in _block(texts, "8.8"):
        m = pat.match(l)
        if m and not l.startswith(("Sexe", "Masculin")):
            dip.append((m.group(1), [int(x.replace(".", "")) for x in m.groups()[1:]]))
    if dip[-1][0] != "Total":
        raise ValueError("8.8: no Total row")
    for lab, (m, f, t) in dip:
        if abs(m + f - t) > 2:
            raise ValueError(f"8.8 {lab}: {m}+{f} != {t}")
    for c in range(3):
        s = sum(v[c] for _, v in dip[:-1])
        if abs(s - dip[-1][1][c]) > 20:
            raise ValueError(f"8.8 column {c}: categories {s} != Total {dip[-1][1][c]}")
    for lab, v in dip:
        for sex, x in zip(_SEX, v):
            rows.append(_rec("2013", "attainment", "all", "Population aged 10 and over, highest diploma",
                             sex, x, "count", "persons", "8.8", category=lab))

    # 8.9 / 8.10 national GER by sex: (1988,) 2000, 2013
    gers = {}
    for tid, level, years in (("8.9", "primary", ("1988", "2000", "2013")), ("8.10", "secondary", ("2000", "2013"))):
        got = dict(_rows(_block(texts, tid), len(years)))
        for y in ("2000", "2013"):
            k = years.index(y)
            m, f, t = got["Masculin"][k], got["Féminin"][k], got["Ensemble"][k]
            if not _sex_ok(m, f, t):
                withheld.append((tid, y)); continue
            for sex, x in zip(_SEX, (m, f, t)):
                gers[(level, y, "all", sex)] = x
                rows.append(_rec(y, "gross_enrolment_ratio", level, _POP[("ger", level)], sex, x,
                                 "rate", "percent", tid))

    # 8.11 (fundamental; 1988 | 2000 | 2013 x Urbain Rural Nomade) / 8.12 (secondary; 2000 | 2013 x U R N Ens)
    for tid, level, years, width in (("8.11", "primary", ("1988", "2000", "2013"), 3),
                                     ("8.12", "secondary", ("2000", "2013"), 4)):
        got = dict(_rows(_block(texts, tid), len(years) * width))
        for k, y in enumerate(years):
            if y == "1988":
                continue
            for r, res in enumerate(("Urbain", "Rural", "Nomade") + (("Ensemble",) if width == 4 else ())):
                vals = [got[s][k * width + r] for s in ("Masculin", "Féminin", "Ensemble")]
                if not _sex_ok(*vals):
                    withheld.append((tid, y, res)); continue
                if res == "Ensemble":       # equals Tableau 8.10: checked, not emitted twice
                    for sex, x in zip(_SEX, vals):
                        if gers.get((level, y, "all", sex)) != x:
                            raise ValueError(f"{tid} {y} Ensemble {sex} {x} != 8.10")
                    continue
                ch, loc = _RES[res]
                for sex, x in zip(_SEX, vals):
                    gers[(level, y, loc, sex)] = x
                    rows.append(_rec(y, "gross_enrolment_ratio", level, _POP[("ger", level)], sex, x,
                                     "rate", "percent", tid, breakdown="residence", char=ch, locality=loc))

    # 8.13 fundamental GER by wilaya: 2000 M F T | 2013 M F T
    region_ger = {}
    for lab, v in _rows(_block(texts, "8.13"), 6):
        for y, off in (("2000", 0), ("2013", 3)):
            vals = v[off:off + 3]
            if not _sex_ok(*vals):
                withheld.append(("8.13", lab, y)); continue
            if lab == "Ensemble":
                for sex, x in zip(_SEX, vals):
                    if gers.get(("primary", y, "all", sex)) != x:
                        raise ValueError(f"8.13 Ensemble {y} {sex} {x} != 8.9")
                continue
            for sex, x in zip(_SEX, vals):
                region_ger[(wilaya(lab), y, sex)] = x
                rows.append(_rec(y, "gross_enrolment_ratio", "primary", _POP[("ger", "primary")], sex, x,
                                 "rate", "percent", "8.13", breakdown="region", char=wilaya(lab), geo=wilaya(lab)))

    # 8.15 fundamental NER: (1988,) 2000, 2013 x Urbain Rural Nomade Total; 8.16 secondary: 2000, 2013 x U R N Ens
    ners = {}
    for tid, level, years in (("8.15", "primary", ("1988", "2000", "2013")), ("8.16", "secondary", ("2000", "2013"))):
        got = dict(_rows(_block(texts, tid), len(years) * 4))
        for k, y in enumerate(years):
            if y == "1988":
                continue
            for r, res in enumerate(("Urbain", "Rural", "Nomade", "Total")):
                vals = [got[s][k * 4 + r] for s in ("Masculin", "Féminin", "Ensemble")]
                loc = "all" if res == "Total" else _RES[res][1]
                if not _sex_ok(*vals):
                    withheld.append((tid, y, res)); continue
                if any(gers.get((level, y, loc, s)) is not None and x > gers[(level, y, loc, s)] + 0.05
                       for s, x in zip(_SEX, vals)):
                    withheld.append((tid, y, res, "NER > GER")); continue
                for sex, x in zip(_SEX, vals):
                    ners[(level, y, loc, sex)] = x
                    kw = {} if res == "Total" else dict(breakdown="residence", char=_RES[res][0], locality=loc)
                    rows.append(_rec(y, "net_enrolment_ratio", level, _POP[("ner", level)], sex, x,
                                     "rate", "percent", tid, **kw))

    # 8.17 / 8.18 NER by wilaya: 2000 M F T | 2013 M F T
    for tid, level in (("8.17", "primary"), ("8.18", "secondary")):
        for lab, v in _rows(_block(texts, tid), 6):
            for y, off in (("2000", 0), ("2013", 3)):
                vals = v[off:off + 3]
                if not _sex_ok(*vals):
                    withheld.append((tid, lab, y)); continue
                if lab in ("Total", "Ensemble"):
                    for sex, x in zip(_SEX, vals):
                        if ners.get((level, y, "all", sex)) != x:
                            raise ValueError(f"{tid} Total {y} {sex} {x} != national")
                    continue
                w = wilaya(lab)
                if level == "primary" and any(region_ger.get((w, y, s)) is not None and x > region_ger[(w, y, s)] + 0.05
                                              for s, x in zip(_SEX, vals)):
                    withheld.append((tid, lab, y, "NER > GER")); continue
                for sex, x in zip(_SEX, vals):
                    rows.append(_rec(y, "net_enrolment_ratio", level, _POP[("ner", level)], sex, x,
                                     "rate", "percent", tid, breakdown="region", char=w, geo=w))
    df = pd.DataFrame(rows)
    # 8.1's national row repeats 8.2's 2013 Ensemble row: keep one after checking
    key = ["survey", "topic", "level", "category", "population", "sex", "age_group", "breakdown",
           "characteristic", "geography", "locality", "period"]
    for _, g in df[df.duplicated(key, keep=False)].groupby(key):
        if g["value"].nunique() != 1:
            raise ValueError(f"conflicting repeats {g[['table_ref', 'value']].values.tolist()}")
    df = df.drop_duplicates(key, keep="first").reset_index(drop=True)
    parse.withheld = withheld
    return df


PARSERS = {"mauritania_rgph_2013_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Mauritania/mauritania_rgph_2013_ch08_education.pdf"
CHECKS = {
    ("illiteracy_rate", "all", "Population aged 10 and over", "total", "Total", "2013"): 36.3,
    ("illiteracy_rate", "all", "Population aged 10 and over", "female", "Total", "2000"): 54.2,
    ("gross_enrolment_ratio", "primary", _POP[("ger", "primary")], "total", "Total", "2013"): 72.4,
    ("gross_enrolment_ratio", "secondary", _POP[("ger", "secondary")], "male", "Total", "2000"): 27.3,
    ("net_enrolment_ratio", "primary", _POP[("ner", "primary")], "total", "Total", "2013"): 47.2,
    ("net_enrolment_ratio", "secondary", _POP[("ner", "secondary")], "total", "Total", "2013"): 30.3,
    ("attainment", "all", "Population aged 10 and over, highest diploma", "total", "Total", "2013"): 2402574,
    ("attainment", "all", "Population aged 6 and over", "female", "Aucun", "2013"): 35.0,
}
