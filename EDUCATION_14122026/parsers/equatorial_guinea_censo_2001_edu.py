"""Equatorial Guinea III Censo General de Población y Viviendas 2001, analysis
theme "Alfabetización, escolarización e instrucción" (Dirección General de
Estadística y Cuentas Nacionales -- now INEGE -- July 2002) -> education rows.
Census 2001 -> period 2001. NSO's own file via its Wayback `id_` capture
(inege.gq/publicaciones/tema_V_Alfabetizacion_Escolarizacion_e_Instruccion.pdf).
The cover prints "II Censo"; the text and the census series make it the III
census of 2001.

Read:
  Cuadro 1  tasas de escolarización (share of each age group attending a
            school of any level), ages 5-9 / 10-14 / 15-19 / 20-24 and 5-24,
            both sexes / boys / girls;
  Cuadro 2  population 5+ by literacy (sabe / no sabe leer y escribir), by
            five-year age group and sex -- counts; categories checked to sum to
            the printed total on every row.
WITHHELD: Cuadro 3 (level of instruction by age and sex) prints corrupted
figures ("2599.8", "1881.8", Total "796.72" / "113.23"), so no figure is taken
from it; Cuadro 4 is a percentage comparison with the 1983 / 1994 censuses
(before the 2000 floor; its 2001 column repeats Cuadro 3).
"""
from __future__ import annotations

import re

import pdfplumber
import pandas as pd

SURVEY = "Equatorial Guinea Census 2001"
PERIOD = "2001"
_N = r"\d{1,3}(?:\.\d{3})*"


def _rec(topic, cat, pop, sex, age, measure, value, unit, table):
    tot = age in ("5-24", "5+")
    return {
        "survey": SURVEY, "survey_type": "census", "data_owner": "nso",
        "topic": topic, "level": "all", "category": cat, "population": pop, "sex": sex,
        "age_group": age, "breakdown": "total" if tot else "age",
        "breakdown_label": "Total" if tot else "Edad", "characteristic": "Total" if tot else age,
        "geography": "Total country", "locality": "all", "period": PERIOD,
        "reference_period": PERIOD, "frequency": "ad_hoc", "measure": measure, "value": value,
        "unit": unit, "base_n": "", "flag": "", "table_ref": table, "series_code": "",
    }


def parse(local_path: str) -> pd.DataFrame:
    with pdfplumber.open(local_path) as pdf:
        texts = [p.extract_text() or "" for p in pdf.pages]
    rows = []
    t = next(x for x in texts if "Cuadro nº 1: Tasas de escolarización" in x)
    n = 0
    for l in t.splitlines():
        m = re.match(r"^(5-9|10-14|15-19|20-24|Total) (\d+\.\d) (\d+\.\d) (\d+\.\d) [\d.]+ [\d.]+ [\d.]+$",
                     l.strip())
        if not m:
            continue
        age = "5-24" if m.group(1) == "Total" else m.group(1)
        for k, sex in enumerate(("total", "male", "female")):
            rows.append(_rec("age_specific_enrolment_rate", "Total", "Population aged 5-24 years",
                             sex, age, "rate", float(m.group(2 + k)), "percent", "Cuadro 1"))
        n += 1
    if n != 5:
        raise ValueError(f"Cuadro 1: {n} rows")
    t = next(x for x in texts if "Cuadro nº 2. Distribución de la población" in x)
    n = 0
    for l in t.splitlines():
        m = re.match(rf"^(\d{{1,2}}-\d{{1,2}}|Total)((?: {_N}){{9}})$", l.strip())
        if not m:
            continue
        v = [int(x.replace(".", "")) for x in m.group(2).split()]
        age = "5+" if m.group(1) == "Total" else m.group(1)
        for k, sex in enumerate(("total", "male", "female")):
            tot, lit, ill = v[3 * k:3 * k + 3]
            if lit + ill != tot:
                raise ValueError(f"Cuadro 2 {age} {sex}: {lit}+{ill} != {tot}")
            for cat, val in (("Total", tot), ("Sabe leer y escribir", lit), ("No sabe leer y escribir", ill)):
                rows.append(_rec("literacy_status", cat, "Population aged 5 years and over", sex, age,
                                 "count", val, "persons", "Cuadro 2"))
        n += 1
    if n != 17:
        raise ValueError(f"Cuadro 2: {n} rows")
    return pd.DataFrame(rows)


PARSERS = {"equatorial_guinea_censo_2001_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Equatorial_Guinea/equatorial_guinea_censo_2001_alfabetizacion.pdf"
CHECKS = {
    ("age_specific_enrolment_rate", "all", "Population aged 5-24 years", "total", "Total"): 84.6,
    ("age_specific_enrolment_rate", "all", "Population aged 5-24 years", "female", "Total"): 80.7,
    ("literacy_status", "all", "Population aged 5 years and over", "total", "Sabe leer y escribir"): 720474,
    ("literacy_status", "all", "Population aged 5 years and over", "female", "No sabe leer y escribir"): 61306,
}
