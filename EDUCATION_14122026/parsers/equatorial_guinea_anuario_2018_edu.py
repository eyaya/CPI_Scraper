"""Equatorial Guinea INEGE, Anuario Estadístico de Guinea Ecuatorial 2018,
chapter 5 "Educación e investigación" -> education rows.

INEGE (the NSO) publishes the tables; their source line is PRODEGE (the
education programme's school census) and, for the university, UNGE. NSO-
published official statistics: data_owner nso, survey_type admin, one survey
label "Equatorial Guinea Education Statistics (INEGE Anuario)". period = first
year of the school year ("2015-2016" -> 2015).

Read (enrolment counts by sex, national + region (Continental / Insular) +
province; region and province rows are both breakdown `region`, the heading in
breakdown_label):
  Tabla 47  educación infantil y preescolar (EIP), 2015-16 and 2016-17
  Tabla 62  educación primaria (EP), 2015-16 and 2016-17
  Tabla 79  enseñanza secundaria, 2014-15 to 2016-17
  Tabla 84  secondary pupil-teacher ratio (RAD), national / region / province,
            2014-15 to 2016-17 (the teacher counts are not a schema topic)
  Tabla 94  UNGE students by sex, 2017-18 (Total row; no both-sexes figure
            printed, none derived)
Checks: male + female = total on every row; regions and provinces sum to the
national total. WITHHELD: Tabla 62 prints Bioko Sur 2015-2016 as
"3.503 3.033 6.536" -- the Centro Sur row repeated (the Insular total, 37.434,
leaves 1.475 for Bioko Sur) -- so that row is not emitted. Tabla 79 2016-2017: the provinces sum to
46.780 against a national (and regional) total of 46.702 -- the province rows
of that year are withheld (national and regions kept).
NOT IN THIS ROUND: schools, classrooms, pupil/class ratios, the 2017
public / private / urban / rural RAD tables 72 / 87 (no national total row).
"""
from __future__ import annotations

import re

import pdfplumber
import pandas as pd

SURVEY = "Equatorial Guinea Education Statistics (INEGE Anuario)"
_REGIONS = ("Continental", "Insular")
_PROVS = ("Annobón", "Bioko Norte", "Bioko-Sur", "Bioko Sur", "Centro Sur", "Kie-Ntem", "Litoral",
          "Wele-Nzas")
_N = r"\d{1,3}(?:\.\d{3})*"


def _i(s):
    return int(s.replace(".", ""))


def _f(s):
    return float(s.replace(",", "."))


def _rec(level, pop, sex, geo, ay, measure, value, unit, table, label=None):
    nat = geo == "Total country"
    geo = "Bioko Sur" if geo == "Bioko-Sur" else geo
    return {
        "survey": SURVEY, "survey_type": "admin", "data_owner": "nso",
        "topic": "enrolment" if measure == "count" else "pupil_teacher_ratio",
        "level": level, "category": "Total", "population": pop, "sex": sex, "age_group": "Total",
        "breakdown": "total" if nat else "region",
        "breakdown_label": "Total" if nat else (label or ("Región" if geo in _REGIONS else "Provincia")),
        "characteristic": "Total" if nat else geo, "geography": geo, "locality": "all",
        "period": ay[:4], "reference_period": ay, "frequency": "annual",
        "measure": measure, "value": value, "unit": unit, "base_n": "", "flag": "",
        "table_ref": table, "series_code": "",
    }


def _page(texts, title):
    for t in texts:
        if title in t:
            return t
    raise ValueError(f"EG anuario 2018: {title!r} not found")


def _block(text, title):
    lines = [l.strip() for l in text.splitlines()]
    i = next(k for k, l in enumerate(lines) if l.startswith(title))
    out = []
    for l in lines[i + 1:]:
        if l.startswith("Fuente") or l.startswith("Tabla "):
            break
        out.append(l)
    return out


def _check(rows_by_geo, key, label):
    nat = rows_by_geo["Total country"][key]
    reg = sum(rows_by_geo[g][key] for g in _REGIONS)
    provs = [g for g in rows_by_geo if g not in _REGIONS and g != "Total country"]
    prv = sum(rows_by_geo[g][key] for g in provs)
    if reg != nat or prv != nat:
        raise ValueError(f"{label} {key}: regions {reg} / provinces {prv} != national {nat}")


def parse(local_path: str) -> pd.DataFrame:
    with pdfplumber.open(local_path) as pdf:
        texts = [p.extract_text() or "" for p in pdf.pages[70:125]]
    rows = []
    # --- Tabla 47: EIP, wide layout (two years x M F T)
    lines = _block(_page(texts, "Tabla 47. Estudiantes de la EIP"), "Tabla 47.")
    got = {}
    for l in lines:
        m = re.match(rf"^(.+?) ({_N}) ({_N}) ({_N}) ({_N}) ({_N}) ({_N})$", l)
        if m:
            name = "Total country" if m.group(1) == "Guinea Ecuatorial" else m.group(1)
            got[name] = [_i(m.group(k)) for k in range(2, 8)]
    pop = "Pupils enrolled in educación infantil y preescolar (EIP)"
    for y, ay in enumerate(("2015-2016", "2016-2017")):
        by = {g: {"t": v[3 * y + 2], "m": v[3 * y], "f": v[3 * y + 1]} for g, v in got.items()}
        for g, d in by.items():
            if d["m"] + d["f"] != d["t"]:
                raise ValueError(f"T47 {g} {ay}: M+F != T")
        _check(by, "t", f"T47 {ay}")
        for g, d in by.items():
            for sex, k in (("total", "t"), ("male", "m"), ("female", "f")):
                rows.append(_rec("pre_primary", pop, sex, g, ay, "count", d[k], "persons", "Tabla 47"))
    # --- Tablas 62 / 79: long layout (name year M F T %M %F)
    for tab, title, level, pop, years in (
            ("Tabla 62", "Tabla 62. Estudiantes de la EP", "primary",
             "Pupils enrolled in educación primaria (EP)", ("2015-2016", "2016-2017")),
            ("Tabla 79", "Tabla 79. Estudiantes de enseñanza secundaria", "secondary",
             "Students enrolled in enseñanza secundaria", ("2014-2015", "2015-2016", "2016-2017"))):
        lines = _block(_page(texts, title), title.split(".")[0] + ".")
        got, cur = {}, None
        for l in lines:
            m = re.match(rf"^(.*?)\s*(20\d\d-20\d\d) ({_N}) ({_N}) ({_N}) \d+,\d \d+,\d$", l)
            if not m:
                continue
            if m.group(1):
                cur = m.group(1)
            name = "Total country" if cur in ("Guinea Ecuatorial", "Nacional") else cur
            got.setdefault(name, {})[m.group(2)] = [_i(m.group(k)) for k in (3, 4, 5)]
        for ay in years:
            by = {}
            for g, yrs in got.items():
                mm, ff, tt = yrs[ay]
                if mm + ff != tt:
                    raise ValueError(f"{tab} {g} {ay}: M+F != T")
                by[g] = {"t": tt, "m": mm, "f": ff}
            withheld = set()
            if tab == "Tabla 62" and ay == "2015-2016":
                ins = by["Insular"]["t"] - by["Annobón"]["t"] - by["Bioko Norte"]["t"]
                if by["Bioko Sur"]["t"] == by["Centro Sur"]["t"] != ins:
                    withheld.add("Bioko Sur")     # Centro Sur's row printed twice
                    by = {g: d for g, d in by.items() if g != "Bioko Sur"}
                    prv = sum(d["t"] for g, d in by.items() if g not in _REGIONS and g != "Total country")
                    if prv + ins != by["Total country"]["t"]:
                        raise ValueError("Tabla 62 2015-16: provinces do not reconcile")
                    if sum(by[g]["t"] for g in _REGIONS) != by["Total country"]["t"]:
                        raise ValueError("Tabla 62 2015-16: regions != national")
                else:
                    _check(by, "t", f"{tab} {ay}")
            else:
                try:
                    _check(by, "t", f"{tab} {ay}")
                except ValueError:
                    # regions reconcile with the national total but the
                    # provinces do not: the province rows are withheld
                    if sum(by[g]["t"] for g in _REGIONS) != by["Total country"]["t"]:
                        raise
                    by = {g: d for g, d in by.items() if g in _REGIONS or g == "Total country"}
            for g, d in by.items():
                for sex, k in (("total", "t"), ("male", "m"), ("female", "f")):
                    rows.append(_rec(level, pop, sex, g, ay, "count", d[k], "persons", tab))
    # --- Tabla 84: secondary RAD
    lines = _block(_page(texts, "Tabla 84. Docentes de centros secundarios"), "Tabla 84.")
    cur, n = None, 0
    for l in lines:
        m = re.match(rf"^(.*?)\s*(20\d\d-20\d\d) {_N} {_N} {_N} \d+,\d \d+,\d (\d+,\d)$", l)
        if not m:
            continue
        if m.group(1):
            cur = m.group(1)
        name = "Total country" if cur == "Nacional" else cur
        rows.append(_rec("secondary", "Pupils per teacher, enseñanza secundaria", "total", name,
                         m.group(2), "ratio", _f(m.group(3)), "ratio", "Tabla 84"))
        n += 1
    if n != 30:      # national + 2 regions + 7 provinces, x 3 years
        raise ValueError(f"Tabla 84: {n} rows")
    # --- Tabla 94: UNGE by sex (Total row)
    t = _page(texts, "Tabla 94. Estudiantes matriculados en la UNGE por sexo")
    m = re.search(rf"^Total ({_N}) ({_N})$", t, re.M)
    if not m:
        raise ValueError("Tabla 94: Total row not found")
    for sex, v in (("male", m.group(1)), ("female", m.group(2))):
        rows.append(_rec("tertiary", "Students enrolled at the Universidad Nacional de Guinea Ecuatorial (UNGE)",
                         sex, "Total country", "2017-2018", "count", _i(v), "persons", "Tabla 94"))
    rows += _added_2026_12_12(texts)
    return pd.DataFrame(rows)


def _added_2026_12_12(texts):
    """Tabla 77 secondary pupils per classroom (RAC, last column) 2014-15 to
    2016-17 by nation / region / province; Tabla 68 new entrants to the first
    primary grade aged 7, by sex, 2015-16 and 2016-17 (M + F = T and the
    region / province sums checked); Tabla 61 primary pupils per classroom
    ("Ratio Alumno-Aula de Clase", 2017 = school year 2016-2017): the table
    prints no all-schools national figure, only public / private and urban /
    rural columns -- the national row is emitted under those cuts.
    WITHHELD: the EIP tables 49 and 57 (both "Ratio Alumno-Clase" for
    2016-2017 by the same cuts, with different values -- e.g. national public
    20,6 vs 14,4); Tabla 78 (secondary pupils per class, no national total, and
    its "clase" cannot be told apart from Tabla 77's classroom ratio)."""
    rows = []
    # Tabla 77
    lines = _block(_page(texts, "Tabla 77. Aulas de clase en centros del nivel secundario"), "Tabla 77.")
    cur, n = None, 0
    for l in lines:
        m = re.match(r"^(.*?)\s*(20\d\d-20\d\d) .+ (\d+,\d)$", l)
        if not m:
            continue
        if m.group(1):
            cur = m.group(1)
        geo = "Total country" if cur == "Nacional" else cur
        r = _rec("secondary", "Secondary pupils per classroom", "total", geo, m.group(2), "ratio",
                 _f(m.group(3)), "ratio", "Tabla 77")
        r["topic"] = "pupils_per_classroom"
        rows.append(r)
        n += 1
    if n != 30:
        raise ValueError(f"Tabla 77: {n} rows")
    # Tabla 68
    lines = _block(_page(texts, "Tabla 68. Nuevos ingresos en Primer Grado"), "Tabla 68.")
    got, cur = {}, None
    for l in lines:
        m = re.match(rf"^(.*?)\s*(20\d\d-20\d\d) ({_N}) ({_N}) ({_N}) \d+,\d \d+,\d$", l)
        if not m:
            continue
        if m.group(1):
            cur = m.group(1)
        geo = "Total country" if cur == "Guinea Ecuatorial" else cur
        got.setdefault(m.group(2), {})[geo] = [_i(m.group(k)) for k in (3, 4, 5)]
    for ay, by in got.items():
        for g, (mm, ff, tt) in by.items():
            if mm + ff != tt:
                raise ValueError(f"Tabla 68 {g} {ay}: M+F != T")
        _check({g: {"t": v[2]} for g, v in by.items()}, "t", f"Tabla 68 {ay}")
        for g, (mm, ff, tt) in by.items():
            for sex, v in (("male", mm), ("female", ff), ("total", tt)):
                r = _rec("primary", "New entrants to the first grade of primary aged 7", sex, g, ay,
                         "count", v, "persons", "Tabla 68")
                r["topic"], r["age_group"] = "new_entrants_first_grade", "7"
                rows.append(r)
    # Tabla 61: national row, by school type and residence
    t = _page(texts, "Tabla 61. Ratio Alumno-Aula de Clase")
    m = re.search(r"^Guinea Ecuatorial (\d+,\d) (\d+,\d) (\d+,\d) (\d+,\d)$", t, re.M)
    if not m:
        raise ValueError("Tabla 61: national row not found")
    for (br, bl, ch, loc), v in zip((("school_type", "Carácter", "Público", "all"),
                                     ("school_type", "Carácter", "Privado", "all"),
                                     ("residence", "Zona", "Urbana", "urban"),
                                     ("residence", "Zona", "Rural", "rural")), m.groups()):
        r = _rec("primary", "Primary pupils per classroom", "total", "Total country", "2016-2017", "ratio",
                 _f(v), "ratio", "Tabla 61")
        r.update(topic="pupils_per_classroom", breakdown=br, breakdown_label=bl, characteristic=ch,
                 locality=loc)
        rows.append(r)
    return rows


PARSERS = {"equatorial_guinea_anuario_2018_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Equatorial_Guinea/equatorial_guinea_anuario_estadistico_2018.pdf"
CHECKS = {
    ("pupils_per_classroom", "secondary", "Secondary pupils per classroom", "total", "Total", "2016"): 33.7,
    ("new_entrants_first_grade", "primary", "New entrants to the first grade of primary aged 7",
     "female", "Total", "2015"): 2812,
    ("enrolment", "pre_primary", "Pupils enrolled in educación infantil y preescolar (EIP)",
     "total", "Total", "2015"): 51824,
    ("enrolment", "primary", "Pupils enrolled in educación primaria (EP)", "female", "Total", "2016"): 54357,
    ("enrolment", "secondary", "Students enrolled in enseñanza secundaria", "total", "Total", "2014"): 34968,
    ("pupil_teacher_ratio", "secondary", "Pupils per teacher, enseñanza secundaria", "total", "Total", "2016"): 14.5,
    ("enrolment", "tertiary", "Students enrolled at the Universidad Nacional de Guinea Ecuatorial (UNGE)",
     "male", "Total", "2017"): 4949,
}
