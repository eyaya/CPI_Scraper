"""Chad, Annuaire statistique scolaire 2022-2023 (Ministry of National
Education, MEN) -> education rows.

DOCUMENTED EXCEPTION (user decision 2026-12-10): the yearbook is the
ministry's own (the 2021/2022 edition says "Produit par le MEN"); INSEED
(the NSO) distributes it in its "Annuaire statistique" section and publishes
no education series of its own. data_owner ministry_of_education, survey_type
admin. Read from INSEED's copy via its Wayback `id_` capture.

Read: "Évolution des principaux indicateurs par niveau d'enseignement de
2016/2017 à 2022/2023" (seven school years, national; period = first year):
  préscolaire  TBS (gross enrolment ratio), IPS (its gender parity index)
  primaire     TBS, IPS TBS; TAP (taux d'achèvement du primaire -- the
               admin completion measure, a gross intake ratio to the last
               grade), IPS TAP
  moyen        TBS, IPS TBS; taux d'achèvement, its IPS
  secondaire   TBS, IPS TBS; taux d'achèvement, its IPS
               TBA (taux brut d'admission = gross intake ratio to the first grade
               of the level) and its parity index, for primaire, moyen and
               secondaire.
"""
from __future__ import annotations

import re

import pdfplumber
import pandas as pd

SURVEY = "Chad Education Statistics (MEN Annuaire scolaire)"
_LEVEL = {"Préscolaire": "pre_primary", "Primaire": "primary", "Moyen": "lower_secondary",
          "Secondaire": "upper_secondary"}
_NAME = {"pre_primary": "préscolaire", "primary": "primaire", "lower_secondary": "moyen",
         "upper_secondary": "secondaire"}
_CELL = r"\d+(?:,\d+)?%?"


def _spec(row, level):
    n = _NAME[level]
    if row == "TBS":
        return ("gross_enrolment_ratio", f"Population of official {n} school age", "rate", "percent")
    if row in ("IPS", "IPS TBS"):
        return ("gender_parity_index", f"Ratio of girls' to boys' gross enrolment ratio, {n}",
                "index", "index")
    if row in ("TAP", "Tx Achèv"):
        return ("gross_intake_ratio_last_grade",
                f"Children of the official age for the last grade of {n} (taux d'achèvement)",
                "rate", "percent")
    if row == "TBA":
        return ("gross_intake_ratio_first_grade",
                f"Children of the official entry age for the first grade of {n} (taux brut d'admission)",
                "rate", "percent")
    if row == "IPS TBA":
        return ("gender_parity_index",
                f"Ratio of girls' to boys' gross intake ratio to the first grade (TBA), {n}", "index", "index")
    if row in ("IPS TAP", "IPS Tx Achèv"):
        return ("gender_parity_index",
                f"Ratio of girls' to boys' completion rate (taux d'achèvement), {n}", "index", "index")
    return None


def parse(local_path: str) -> pd.DataFrame:
    with pdfplumber.open(local_path) as pdf:
        t = next(x for x in (pdf.pages[i].extract_text() or "" for i in range(15, 40))
                 if "Évolution des principaux indicateurs par niveau d’enseignement" in x
                 and "Indicateurs 2016/2017" in x)
    lines = [l.strip() for l in t.splitlines()]
    hdr = next(l for l in lines if l.startswith("Niveaux d'enseignement Indicateurs"))
    years = re.findall(r"\d{4}/\d{4}", hdr)
    if len(years) != 7:
        raise ValueError(f"header years {years}")
    rows, level, seen = [], None, set()
    for l in lines:
        if l in _LEVEL:
            level = _LEVEL[l]
            continue
        m = re.match(rf"^(.+?) ((?:{_CELL} ){{6}}{_CELL})$", l)
        if not m or level is None:
            continue
        spec = _spec(m.group(1), level)
        if spec is None:
            continue
        cells = m.group(2).split()
        topic, pop, measure, unit = spec
        if (level, m.group(1)) in seen:
            raise ValueError(f"{level} {m.group(1)} read twice")
        seen.add((level, m.group(1)))
        for ay, c in zip(years, cells):
            rows.append({
                "survey": SURVEY, "survey_type": "admin", "data_owner": "ministry_of_education",
                "topic": topic, "level": level, "category": "Total", "population": pop,
                "sex": "total", "age_group": "Total", "breakdown": "total", "breakdown_label": "Total",
                "characteristic": "Total", "geography": "Total country", "locality": "all",
                "period": ay[:4], "reference_period": ay, "frequency": "annual", "measure": measure,
                "value": float(c.replace("%", "").replace(",", ".")), "unit": unit, "base_n": "",
                "flag": "", "table_ref": "Évolution des principaux indicateurs 2016/2017-2022/2023",
                "series_code": "",
            })
    if len(seen) != 20:
        raise ValueError(f"{len(seen)} indicator rows read: {sorted(seen)}")
    nat_tba = next(r["value"] for r in rows if r["topic"] == "gross_intake_ratio_first_grade"
                   and r["level"] == "primary" and r["period"] == "2022")
    with pdfplumber.open(local_path) as pdf:
        texts = [pdf.pages[i].extract_text() or "" for i in range(90, 150)]
    rows += _by_province(texts, nat_tba)
    return pd.DataFrame(rows)


_PROV = re.compile(r"^([A-ZÀ-Ÿ][A-ZÀ-Ÿ' ]+?|Total général) ((?:\d+(?:,\d+)? ?)+)$")


def _prov_rec(topic, level, pop, sex, geo, measure, value, unit, table):
    nat = geo == "Total général"
    return {
        "survey": SURVEY, "survey_type": "admin", "data_owner": "ministry_of_education",
        "topic": topic, "level": level, "category": "Total", "population": pop, "sex": sex,
        "age_group": "Total", "breakdown": "total" if nat else "region",
        "breakdown_label": "Total" if nat else "Province",
        "characteristic": "Total" if nat else geo.title(), "geography": "Total country" if nat else geo.title(),
        "locality": "all", "period": "2022", "reference_period": "2022/2023", "frequency": "annual",
        "measure": measure, "value": value, "unit": unit, "base_n": "", "flag": "",
        "table_ref": table, "series_code": "",
    }


def _table_rows(texts, title, ncells):
    t = next(x for x in texts if title in x)
    body = t.split(title, 1)[1]
    out = []
    for l in body.splitlines():
        m = _PROV.match(l.strip())
        if m:
            cells = [float(c.replace(",", ".")) for c in m.group(2).split()]
            if len(cells) == ncells:
                out.append((m.group(1), cells))
            if m.group(1) == "Total général":
                break
    if len(out) != 24 or out[-1][0] != "Total général":
        raise ValueError(f"{title}: {len(out)} rows")
    return out


def _by_province(texts, nat_tba):
    """2022/2023 tables by province (23 provinces + "Total général"):
      Tableau 86  primary TBA by sex -- G / F / T (the TBS / TAP columns are
                  read elsewhere from the national series). The national total
                  equals the evolution table's figure (asserted) and is not
                  emitted twice; national boys / girls are emitted.
      Tableau 87  primary pupils per classroom ("élèves/salle") and per
                  permanent classroom ("élèves/salle en dur"), as printed.
      Tableau 74  moyen: pupils per division (class) by grade, 6ème-3ème."""
    rows = []
    tba_pop = "Children of the official entry age for the first grade of primaire (taux brut d'admission)"
    for geo, c in _table_rows(texts, "Tableau 86 : Les principaux indicateurs scolaires", 10):
        if geo == "Total général" and abs(c[2] - nat_tba) > 0.05:
            raise ValueError(f"Tableau 86 national TBA {c[2]} != evolution table {nat_tba}")
        for sex, v in (("male", c[0]), ("female", c[1]), ("total", c[2])):
            if geo == "Total général" and sex == "total":
                continue
            rows.append(_prov_rec("gross_intake_ratio_first_grade", "primary", tba_pop, sex, geo, "rate",
                                  v, "percent", "Tableau 86"))
    for geo, c in _table_rows(texts, "Tableau 87 : Le ratio élèves/maitre", 9):
        rows.append(_prov_rec("pupils_per_classroom", "primary", "Primary pupils per classroom (élèves/salle)",
                              "total", geo, "ratio", c[2], "ratio", "Tableau 87"))
        rows.append(_prov_rec("pupils_per_classroom", "primary",
                              "Primary pupils per permanent classroom (élèves/salle en dur)",
                              "total", geo, "ratio", c[3], "ratio", "Tableau 87"))
    for geo, c in _table_rows(texts, "Tableau 74: Ratio élèves/division selon la province", 4):
        for grade, v in zip(("6ème", "5ème", "4ème", "3ème"), c):
            rows.append(_prov_rec("pupils_per_class", "lower_secondary",
                                  f"Pupils per division (class), moyen, {grade}", "total", geo, "ratio",
                                  v, "ratio", "Tableau 74"))
    return rows


PARSERS = {"chad_men_annuaire_scolaire_2023_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Chad/chad_annuaire_statistique_scolaire_2022_2023.pdf"
CHECKS = {
    ("pupils_per_classroom", "primary", "Primary pupils per classroom (élèves/salle)", "total", "Total", "2022"): 57.0,
    ("pupils_per_class", "lower_secondary", "Pupils per division (class), moyen, 6ème", "total", "Total", "2022"): 62.0,
    ("gross_intake_ratio_first_grade", "primary",
     "Children of the official entry age for the first grade of primaire (taux brut d'admission)",
     "female", "Total", "2022"): 104.4,
    ("gross_intake_ratio_first_grade", "primary",
     "Children of the official entry age for the first grade of primaire (taux brut d'admission)",
     "total", "Total", "2017"): 115.2,
    ("gross_enrolment_ratio", "primary", "Population of official primaire school age", "total", "Total", "2016"): 81.7,
    ("gross_enrolment_ratio", "upper_secondary", "Population of official secondaire school age",
     "total", "Total", "2022"): 22.23,
    ("gross_intake_ratio_last_grade", "primary",
     "Children of the official age for the last grade of primaire (taux d'achèvement)", "total", "Total", "2020"): 47.75,
}
