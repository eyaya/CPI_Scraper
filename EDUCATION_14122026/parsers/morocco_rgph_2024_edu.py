"""Morocco RGPH 2024 national report "Caractéristiques démographiques et
socio-économiques de la population" (Haut-Commissariat au Plan, 2026) ->
education rows. NSO's own file (hcp.ma/file/249781).

The report prints most education tables for BOTH censuses, RGPH 2014 and RGPH
2024, side by side. Each column is emitted under its own census round
("Morocco RGPH 2014" / "Morocco RGPH 2024", period 2014 / 2024); the 2014
figures are HCP's own, as republished here (table_ref says so).

Read (chapter III "Caractéristiques de l'éducation"; national, Urbain / Rural =
residence cut):
  Tableau 17  taux de préscolarisation, children 4-5 (2024 only)
  Tableau 18  taux de scolarisation, children 6-11
  Tableau 19  taux de scolarisation, children 12-14
  Tableau 20  espérance de vie scolaire (years)
  Tableau 21  population 25+ by niveau d'études (%), Urbain / Rural / Total
  Tableau 22  durée moyenne de scolarisation, population 25+ (years; 2014
              EXCLUDES pre-school -- footnote 3 -- so the 2014 population label
              says so and the two years are different series)
  Tableau 23  taux d'analphabétisme, population 10+, by sex and residence
  Tableau 24  taux d'analphabétisme by broad age group and sex (the Ensemble
              row repeats Tableau 23's national row and is asserted, not
              emitted twice)
  Tableau 27 / 28  population 10+ / 25+ by highest diploma in GENERAL
              education (%), by sex, for Maroc total / urbain / rural
  Tableau 29 / 30  population 10+ / 25+ by highest diploma in VOCATIONAL
              training (%), same layout (sub-totals and their components are
              all printed categories; level tvet)
The "Effectif (en milliers)" rows are not emitted (thousands, not persons).
Tableau 28's single closing "Total 100,0" row is not attributable to a block
and is skipped. Decimal commas are read as points.
NOT IN THIS ROUND: Tableaux 25/26 (languages -- not a schema topic); annex
tables 01S-05S (counts; a later round).
"""
from __future__ import annotations

import re

import fitz
import pdfplumber
import pandas as pd

_NUM = r"-?\d+(?:,\d+)?"
_RES = {"Urbain": ("residence", "Urbain", "urban"), "Rural": ("residence", "Rural", "rural"),
        "Total": ("total", "Total", "all"), "Maroc total": ("total", "Total", "all"),
        "Maroc": ("total", "Total", "all"), "Maroc urbain": ("residence", "Urbain", "urban"),
        "Maroc rural": ("residence", "Rural", "rural")}
_SEX3 = ("male", "female", "total")


def _rec(year, topic, level, cat, pop, sex, age, res, measure, value, unit, table):
    br, ch, loc = _RES[res]
    return {
        "survey": f"Morocco RGPH {year}", "survey_type": "census", "data_owner": "nso",
        "topic": topic, "level": level, "category": cat, "population": pop,
        "sex": sex, "age_group": age, "breakdown": br,
        "breakdown_label": "Total" if br == "total" else "Milieu de résidence",
        "characteristic": ch, "geography": "Total country", "locality": loc,
        "period": str(year), "reference_period": str(year), "frequency": "ad_hoc",
        "measure": measure, "value": value, "unit": unit, "base_n": "", "flag": "",
        "table_ref": f"Tableau {table} (RGPH 2024 national report)", "series_code": "",
    }


def _f(s):
    return float(s.replace(",", "."))


def _table_lines(pages_text, n):
    """Lines of Tableau n from its title to its 'Source' line."""
    for text in pages_text:
        lines = [l.strip() for l in text.splitlines()]
        for i, l in enumerate(lines):
            if re.match(rf"Tableau {n}\s*:", l):
                out = []
                for m in lines[i + 1:]:
                    if m.startswith("Source"):
                        return out
                    out.append(m)
    raise ValueError(f"Morocco RGPH: Tableau {n} not found")


def _rows(lines, k):
    """(label, [k floats]) rows; a label wrapped around its numbers is rejoined."""
    out, pend = [], None
    pat = re.compile(rf"^(.*?)\s*((?:{_NUM}\s+){{{k - 1}}}{_NUM})$")
    for idx, l in enumerate(lines):
        m = pat.match(l)
        if not m:
            pend = l
            continue
        lab, nums = m.group(1).strip(), [_f(x) for x in m.group(2).split()]
        if not lab:      # numbers-only line: label printed above + below
            nxt = lines[idx + 1] if idx + 1 < len(lines) else ""
            lab = f"{pend} {nxt}".strip()
        out.append((lab, nums))
    return out


def parse(local_path: str) -> pd.DataFrame:
    fitz.TOOLS.mupdf_display_errors(False)
    doc = fitz.open(local_path)
    want = [i for i, p in enumerate(doc)
            if "CARACTERISTIQUES DE L" in p.get_text() and re.search(r"Tableau (1[7-9]|2\d|30)\s*:", p.get_text())]
    with pdfplumber.open(local_path) as pdf:
        texts = [pdf.pages[i].extract_text() or "" for i in want]
    rows = []

    def sexyear(n, topic, level, pops, age, measure, unit, years=(2014, 2024)):
        k = 3 * len(years)
        got = _rows(_table_lines(texts, n), k)
        labs = [l for l, _ in got]
        if labs != ["Urbain", "Rural", "Total"]:
            raise ValueError(f"Tableau {n}: rows {labs}")
        for res, v in got:
            for y, year in enumerate(years):
                for s, sex in enumerate(_SEX3):
                    rows.append(_rec(year, topic, level, "Total", pops[year], sex, age, res,
                                     measure, v[3 * y + s], unit, n))
        return got

    sexyear(17, "early_learning_participation", "pre_primary", {2024: "Children aged 4-5 years"},
            "4-5", "rate", "percent", years=(2024,))
    sexyear(18, "age_specific_enrolment_rate", "all",
            {2014: "Children aged 6-11 years", 2024: "Children aged 6-11 years"}, "6-11", "rate", "percent")
    sexyear(19, "age_specific_enrolment_rate", "all",
            {2014: "Children aged 12-14 years", 2024: "Children aged 12-14 years"}, "12-14", "rate", "percent")
    sexyear(20, "school_life_expectancy", "all",
            {y: "Expected years of schooling at school entry age" for y in (2014, 2024)},
            "Total", "mean", "years")
    sexyear(22, "mean_years_schooling", "all",
            {2014: "Population aged 25 and over (2014: excluding pre-school)",
             2024: "Population aged 25 and over"}, "25+", "mean", "years")
    t23 = sexyear(23, "illiteracy_rate", "all",
                  {y: "Population aged 10 and over" for y in (2014, 2024)}, "10+", "rate", "percent")

    # Tableau 24: by broad age group
    nat = dict(t23)["Total"]
    for lab, v in _rows(_table_lines(texts, 24), 6):
        if lab == "Ensemble":
            if v != nat:
                raise ValueError(f"Tableau 24 Ensemble {v} != Tableau 23 Total {nat}")
            continue
        age = re.sub(r"\s*ans$", "", lab).replace(" et plus", "+").replace(" ", "")
        for y, year in enumerate((2014, 2024)):
            for s, sex in enumerate(_SEX3):
                r = _rec(year, "illiteracy_rate", "all", "Total", "Population aged 10 and over",
                         sex, age, "Total", "rate", v[3 * y + s], "percent", 24)
                r.update(breakdown="age", breakdown_label="Grand groupe d'âges", characteristic=lab)
                rows.append(r)

    # Tableau 21: niveau d'études (%) by residence, both sexes
    got = _rows(_table_lines(texts, 21), 6)
    for cat, v in got:
        for y, year in enumerate((2014, 2024)):
            for c, res in enumerate(("Urbain", "Rural", "Total")):
                rows.append(_rec(year, "attainment", "all", cat, "Population aged 25 and over",
                                 "total", "25+", res, "share", v[3 * y + c], "percent", 21))
    if got[-1][0] != "Total" or any(abs(sum(v[c] for _, v in got[:-1]) - 100) > 0.3 for c in range(6)):
        raise ValueError("Tableau 21: categories do not sum to 100")

    # Tableaux 27-30: sections by residence, M / F / T x 2014 / 2024
    for n, level, pop, age in (
            (27, "all", "Population aged 10 and over, highest diploma in general education", "10+"),
            (28, "all", "Population aged 25 and over, highest diploma in general education", "25+"),
            (29, "tvet", "Population aged 10 and over, highest diploma in vocational training", "10+"),
            (30, "tvet", "Population aged 25 and over, highest diploma in vocational training", "25+")):
        lines = _table_lines(texts, n)
        heads = ("Maroc total", "Maroc urbain", "Maroc rural", "Maroc", "Urbain", "Rural")
        cuts = [i for i, l in enumerate(lines) if l in heads]
        if len(cuts) != 3:
            raise ValueError(f"Tableau {n}: {len(cuts)} sections")
        sec_rows = []
        for j, i in enumerate(cuts):
            block = lines[i + 1:cuts[j + 1] if j + 1 < len(cuts) else len(lines)]
            for cat, v in _rows(block, 6):
                if cat.startswith("Effectif") or (n == 28 and cat == "Total"):
                    continue     # thousands; T28's one closing Total row
                sec_rows.append((lines[i], cat, v))
        for sec, cat, v in sec_rows:
            for y, year in enumerate((2014, 2024)):
                for s, sex in enumerate(_SEX3):
                    rows.append(_rec(year, "attainment", level, cat, pop, sex, age, sec,
                                     "share", v[3 * y + s], "percent", n))
    return pd.DataFrame(rows)


PARSERS = {"morocco_rgph_2024_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Morocco/morocco_rgph_2024_rapport_national.pdf"
CHECKS = {
    ("illiteracy_rate", "all", "Population aged 10 and over", "total", "Total", "2024"): 24.8,
    ("illiteracy_rate", "all", "Population aged 10 and over", "total", "Total", "2014"): 32.2,
    ("age_specific_enrolment_rate", "all", "Children aged 12-14 years", "female", "Total", "2014"): 79.4,
    ("early_learning_participation", "pre_primary", "Children aged 4-5 years", "total", "Total", "2024"): 62.7,
    ("mean_years_schooling", "all", "Population aged 25 and over", "total", "Total", "2024"): 6.3,
    ("school_life_expectancy", "all", "Expected years of schooling at school entry age",
     "total", "Total", "2024"): 14.3,
    ("attainment", "all", "Population aged 25 and over", "total", "Aucun niveau", "2024"): 38.6,
    ("attainment", "all", "Population aged 10 and over, highest diploma in general education",
     "female", "Sans diplôme", "2024"): 51.4,
    ("attainment", "tvet", "Population aged 25 and over, highest diploma in vocational training",
     "total", "Formation professionnelle de niveau intermédiaire et supérieur", "2024"): 5.5,
}
