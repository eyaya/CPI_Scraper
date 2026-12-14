"""Gabon RGPL 2013 (Recensement Général de la Population et des Logements),
"Résultats globaux" (DGS / Commission Nationale du Recensement, December
2015), chapter 4 "Scolarisation, instruction, formation professionnelle et
alphabétisation" -> education rows. Census 2013 -> period 2013 (school year
2013-2014 for attendance). NSO's own file via its Wayback `id_` capture
(instatgabon.org/uploads/folder_1/...; the live host serves an HTML page).

Read:
  Tableau 47  population aged 6-16 (compulsory-school age) by school status --
              attending (a), left school (b), never attended (c), total (e) --
              and the attendance rate (f), by residence and sex. Thousands are
              space-grouped: a row is read as the unique grouping with
              b + c = d, a + d = e and f = 100 a / e (to the printed decimal);
              the subtotal d is not emitted (categories a, b, c sum to e).
  Tableau 48  by province: attendance rate (both sexes) and the share of
              6-16-year-olds who left school, by sex. WITHHELD: its boys / girls
              attendance columns -- identical to each other in every province
              and nationally 92,5 / 92,5 against Tableau 47's 92,7 / 93,1. The
              national both-sexes figures repeat Tableau 47 (asserted) and are
              not emitted twice.
  Tableau 50  gross enrolment rate by cycle (pre-primary, primary, secondary
              1st / 2nd cycle, secondary), urban / rural / Gabon x sex.
  Tableaux 53 / 54 / 55  net enrolment rate, primary (6-10), secondary 1st
              cycle (11-14), 2nd cycle (15-17), by province: total, urban,
              rural, boys, girls.
  Tableau 60  literacy rate of the 20-24-year-olds by residence and sex (the
              counts rows are not emitted).
Checks: totals lie between their sex and residence components (0.15).
"""
from __future__ import annotations

import re

import pdfplumber
import pandas as pd

SURVEY = "Gabon RGPL 2013"
_N = r"\d+,\d"
_PROV = ("Estuaire", "Haut-Ogooué", "Moyen-Ogooué", "Ngounié", "Nyanga", "Ogooué-Ivindo", "Ogooué-Lolo",
         "Ogooué-Maritime", "Woleu-Ntem")
_LOC = {"Urbain": "urban", "Rural": "rural", "Gabon": "all"}


def _f(s):
    return float(s.replace(",", "."))


def _between(v, a, b):
    return min(a, b) - 0.15 <= v <= max(a, b) + 0.15


def _rec(topic, level, cat, pop, sex, age, geo, loc, measure, value, unit, table):
    nat = geo == "Gabon"
    if nat:
        br, bl, ch = ("total", "Total", "Total") if loc == "all" else (
            "residence", "Milieu de résidence", {"urban": "Urbain", "rural": "Rural"}[loc])
    else:
        br, bl, ch = "region", "Province", geo
    return {
        "survey": SURVEY, "survey_type": "census", "data_owner": "nso",
        "topic": topic, "level": level, "category": cat, "population": pop, "sex": sex, "age_group": age,
        "breakdown": br, "breakdown_label": bl, "characteristic": ch,
        "geography": "Total country" if nat else geo, "locality": loc, "period": "2013",
        "reference_period": "2013", "frequency": "ad_hoc", "measure": measure, "value": value, "unit": unit,
        "base_n": "", "flag": "", "table_ref": table, "series_code": "",
    }


def _after(texts, title):
    for t in texts:
        if title in t:
            return t.split(title, 1)[1]
    raise ValueError(f"Gabon RGPL 2013: {title!r} not found")


def _groupings(tokens, n):
    if n == 0:
        if not tokens:
            yield []
        return
    if tokens:
        for rest in _groupings(tokens[1:], n - 1):
            yield [int(tokens[0])] + rest
    k = 1
    while k < len(tokens) and re.fullmatch(r"\d{3}", tokens[k]) and len(tokens[0]) <= 3:
        for rest in _groupings(tokens[k + 1:], n - 1):
            yield [int("".join(tokens[:k + 1]))] + rest
        k += 1


def parse(local_path: str) -> pd.DataFrame:
    with pdfplumber.open(local_path) as pdf:
        texts = [pdf.pages[i].extract_text() or "" for i in range(88, 112)]
    rows = []
    # --- Tableau 47
    body = _after(texts, "Tableau 47 :")
    loc, nat_rate, n = None, {}, 0
    pop = "Children aged 6-16 (compulsory school age)"
    for l in body.splitlines():
        l = l.strip()
        if l in _LOC:
            loc = _LOC[l]
            continue
        m = re.match(rf"^(Garçons|Filles|Ensemble) ([\d ]+) ({_N})$", l)
        if not m or loc is None:
            continue
        sex = {"Garçons": "male", "Filles": "female", "Ensemble": "total"}[m.group(1)]
        f = _f(m.group(3))
        ok = {tuple(g) for g in _groupings(m.group(2).split(), 5)
              if g[1] + g[2] == g[3] and g[0] + g[3] == g[4] and abs(100 * g[0] / g[4] - f) < 0.051}
        if len(ok) != 1:
            raise ValueError(f"Tableau 47 {loc} {sex}: {len(ok)} readings")
        a, b, c, d, e = ok.pop()
        for cat, v in (("Fréquente l'école (scolarisée)", a), ("Déscolarisée", b), ("Jamais scolarisée", c),
                       ("Total", e)):
            rows.append(_rec("school_attendance", "all", cat, pop, sex, "6-16", "Gabon", loc, "count", v,
                             "persons", "Tableau 47"))
        rows.append(_rec("age_specific_enrolment_rate", "all", "Total", pop, sex, "6-16", "Gabon", loc, "rate",
                         f, "percent", "Tableau 47"))
        if loc == "all":
            nat_rate[sex] = f
        n += 1
        if loc == "all" and sex == "total":
            break
    if n != 9:
        raise ValueError(f"Tableau 47: {n} rows")
    # --- Tableau 48 (provinces; both-sexes attendance + left-school shares by sex)
    body = _after(texts, "Tableau 48 :")
    seen = 0
    for l in body.splitlines():
        m = re.match(rf"^(.+?) ((?:{_N} ){{5}}{_N})$", l.strip())
        if not m:
            continue
        geo = m.group(1)
        c = [_f(x) for x in m.group(2).split()]
        if geo == "Gabon":
            if abs(c[2] - nat_rate["total"]) > 0.05:
                raise ValueError("Tableau 48 national rate != Tableau 47")
            for s, sex in enumerate(("male", "female", "total")):
                rows.append(_rec("school_attendance", "all", "Déscolarisée", pop, sex, "6-16", "Gabon", "all",
                                 "share", c[3 + s], "percent", "Tableau 48"))
            break
        if geo not in _PROV:
            continue
        seen += 1
        rows.append(_rec("age_specific_enrolment_rate", "all", "Total", pop, "total", "6-16", geo, "all",
                         "rate", c[2], "percent", "Tableau 48"))
        for s, sex in enumerate(("male", "female", "total")):
            rows.append(_rec("school_attendance", "all", "Déscolarisée", pop, sex, "6-16", geo, "all",
                             "share", c[3 + s], "percent", "Tableau 48"))
    if seen != 9:
        raise ValueError(f"Tableau 48: {seen} provinces")
    # --- Tableau 50 GER by cycle
    body = _after(texts, "Tableau 50 :")
    lines = [l.strip() for l in body.splitlines()]
    # five rows in print order; a wrapped label sits on the lines around its
    # figures ("Secondaire 1er" / figures / "cycle") -- the order is asserted
    # against the label text near each row
    order = [("Pré-primaire", "pre_primary", "pre-primary"), ("Primaire", "primary", "primary"),
             ("Secondaire 1er", "lower_secondary", "secondary 1st cycle"),
             ("2nd cycle", "upper_secondary", "secondary 2nd cycle"),
             ("1er et 2nd", "secondary", "secondary (1st and 2nd cycle)")]
    found = []
    for k, l in enumerate(lines):
        m = re.match(rf"^(.*?) ?((?:{_N} ){{8}}{_N})$", l)
        if m:
            ctx = " ".join([lines[k - 1] if k else "", m.group(1), lines[k + 1] if k + 1 < len(lines) else ""])
            found.append((ctx, [_f(x) for x in m.group(2).split()]))
        if len(found) == 5:
            break
    if len(found) != 5:
        raise ValueError(f"Tableau 50: {len(found)} rows")
    got, cycles = {}, {}
    for (hint, level, name), (ctx, c) in zip(order, found):
        if hint not in ctx:
            raise ValueError(f"Tableau 50: expected {hint!r} near {ctx!r}")
        got[hint] = c
        cycles[hint] = (level, name)
    for key, c in got.items():
        level, name = cycles[key]
        for j, loc in enumerate(("urban", "rural", "all")):
            if not _between(c[3 * j + 2], c[3 * j], c[3 * j + 1]):
                raise ValueError(f"Tableau 50 {key} {loc}: total outside boys/girls")
            for s, sex in enumerate(("male", "female", "total")):
                rows.append(_rec("gross_enrolment_ratio", level, "Total",
                                 f"Population of official {name} school age", sex, "Total", "Gabon", loc,
                                 "rate", c[3 * j + s], "percent", "Tableau 50"))
    # --- Tableaux 53-55 NER by province
    for tab, level, age, pop in (("Tableau 53 :", "primary", "6-10", "Children aged 6-10 (official primary age)"),
                                 ("Tableau 54 :", "lower_secondary", "11-14",
                                  "Children aged 11-14 (official secondary 1st-cycle age)"),
                                 ("Tableau 55 :", "upper_secondary", "15-17",
                                  "Children aged 15-17 (official secondary 2nd-cycle age)")):
        body = _after(texts, tab)
        cnt = 0
        for l in body.splitlines():
            m = re.match(rf"^(.+?) ((?:{_N} ){{4}}{_N})$", l.strip())
            if not m or m.group(1) not in _PROV + ("Gabon",):
                continue
            geo = m.group(1)
            t, u, r, mm, ff = (_f(x) for x in m.group(2).split())
            if not (_between(t, u, r) and _between(t, mm, ff)):
                raise ValueError(f"{tab} {geo}: total outside its components")
            cnt += 1
            if geo == "Gabon":
                for loc, sex, v in (("all", "total", t), ("urban", "total", u), ("rural", "total", r),
                                    ("all", "male", mm), ("all", "female", ff)):
                    rows.append(_rec("net_enrolment_ratio", level, "Total", pop, sex, age, "Gabon", loc, "rate", v,
                                     "percent", tab.rstrip(" :")))
                break
            for loc, sex, v in (("all", "total", t), ("urban", "total", u), ("rural", "total", r),
                                ("all", "male", mm), ("all", "female", ff)):
                rows.append(_rec("net_enrolment_ratio", level, "Total", pop, sex, age, geo, loc, "rate", v,
                                 "percent", tab.rstrip(" :")))
        if cnt != 10:
            raise ValueError(f"{tab}: {cnt} rows")
    # --- Tableau 60 literacy 20-24
    body = _after(texts, "Tableau 60 :")
    m = re.search(rf"^((?:{_N} ){{8}}{_N})$", body, re.M)
    if not m:
        raise ValueError("Tableau 60: rate row not found")
    c = [_f(x) for x in m.group(1).split()]
    for j, loc in enumerate(("urban", "rural", "all")):
        for s, sex in enumerate(("male", "female", "total")):
            rows.append(_rec("literacy_rate", "all", "Total", "Population aged 20-24", sex, "20-24", "Gabon", loc,
                             "rate", c[3 * j + s], "percent", "Tableau 60"))
    return pd.DataFrame(rows)


PARSERS = {"gabon_rgpl_2013_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Gabon/gabon_rgpl_2013_resultats_globaux.pdf"
CHECKS = {
    ("age_specific_enrolment_rate", "all", "Children aged 6-16 (compulsory school age)", "total", "Total"): 92.9,
    ("school_attendance", "all", "Children aged 6-16 (compulsory school age)", "total", "Total"): 411219,
    ("gross_enrolment_ratio", "primary", "Population of official primary school age", "total", "Total"): 144.7,
    ("net_enrolment_ratio", "lower_secondary", "Children aged 11-14 (official secondary 1st-cycle age)",
     "total", "Total"): 41.3,
    ("literacy_rate", "all", "Population aged 20-24", "total", "Total"): 84.7,
}
