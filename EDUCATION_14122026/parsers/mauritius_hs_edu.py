"""Statistics Mauritius, Education Statistics -- Historical Series (Main
Indicators on Education, HS_Edu_Yr25, May 2026) -> education rows.

Statistics Mauritius (the NSO) publishes this workbook on its Education subject
page; the figures come from its annual census of educational institutions
(GTER: Higher Education Commission). data_owner nso, survey_type admin.

Read (one row per year; Island of Mauritius, Island of Rodrigues and the
Republic of Mauritius, the Republic = "Total country", islands = region cut):
  T 2.1 / 3.1 / 4.1  pre-primary / primary / secondary (general) enrolment
                     (count) and gross enrolment ratio, total / male / female;
  T 2.2 / 4.3        pre-primary / secondary pupil-teacher ratio, by island;
  T 3.3 (a)-(c)      primary pupil-teacher ratio, Republic and each island;
  T 8.1 / 8.2 / 8.3  dropout rate, primary / secondary general / pre-vocational;
  T 10.3             gross tertiary enrolment rate (GTER), Republic;
  T 3.4 / 4.4 / 4.5 / 4.6  % passed: CPE/PSAC, NCE, SC, HSC (school candidates),
                     by island and sex, from 2000.
The school-age population columns (denominators) are not a schema topic.

AS PUBLISHED: the sheet stores ratios at full float precision but DISPLAYS
them with its own number format ("0", "#,##0", "0.0"); every value is rounded
to the decimals its cell format shows ("General" cells are taken as stored). "N.A" (not available) and "-" are
skipped. A "2021/2022" year (one combined school year after COVID) gives
period 2021 with reference_period "2021/2022".
"""
from __future__ import annotations

import re

import pandas as pd
import xlrd

SURVEY = "Mauritius Education Statistics (Statistics Mauritius)"
_ISLANDS = ("Island of Mauritius", "Island of Rodrigues", "Republic of Mauritius")
_SEXES3 = ("total", "male", "female")          # T 2.1 / 3.1 / 4.1 order
_SEXES_MFT = ("male", "female", "total")       # T 8.x / 10.3 order
_YEAR = re.compile(r"^(\d{4})(?:\.0)?(?:/(\d{4}))?$")


def _decimals(book, sh, r, c) -> int:
    fmt = book.format_map[book.xf_list[sh.cell_xf_index(r, c)].format_key].format_str
    first = fmt.split(";")[0]
    if first.strip().lower() in ("general", "@", ""):
        return None            # "General" shows the stored value as is
    m = re.search(r"\.(0+)", first)
    return len(m.group(1)) if m else 0


def _num(book, sh, r, c):
    v = sh.cell_value(r, c)
    if isinstance(v, str):
        v = v.strip().replace(",", "")
        if not re.fullmatch(r"\d+(\.\d+)?", v):
            return None
        v = float(v)
    if v == "":
        return None
    d = _decimals(book, sh, r, c)
    if d is None:
        v = round(float(v), 6)
        return int(v) if v == int(v) else v
    v = round(float(v), d)
    return int(v) if d == 0 else v


def _years(sh):
    for r in range(sh.nrows):
        v = sh.cell_value(r, 0)
        s = str(v).strip()
        if isinstance(v, float):
            s = str(int(v))
        m = _YEAR.match(s)
        if m:
            yield r, m.group(1), s


def _row(topic, level, pop, sex, geo, period, ref, measure, value, unit, table):
    nat = geo == "Republic of Mauritius"
    return {
        "survey": SURVEY, "survey_type": "admin", "data_owner": "nso",
        "topic": topic, "level": level, "category": "Total", "population": pop,
        "sex": sex, "age_group": "Total",
        "breakdown": "total" if nat else "region",
        "breakdown_label": "Total" if nat else "Island",
        "characteristic": "Total" if nat else geo,
        "geography": "Total country" if nat else geo, "locality": "all",
        "period": period, "reference_period": ref, "frequency": "annual",
        "measure": measure, "value": value, "unit": unit,
        "base_n": "", "flag": "", "table_ref": table, "series_code": "",
    }


def _sheet(book, prefix):
    for n in book.sheet_names():
        if n.replace(" ", "") == prefix.replace(" ", ""):
            return book.sheet_by_name(n)
    raise ValueError(f"Mauritius HS: sheet {prefix!r} not found")


def _expect(sh, r, c, text):
    got = str(sh.cell_value(r, c))
    if text.lower() not in got.lower():
        raise ValueError(f"{sh.name}: expected {text!r} at ({r},{c}), got {got!r}")


def _header_row(sh, text="Island of Mauritius"):
    for r in range(min(sh.nrows, 10)):
        if any(str(sh.cell_value(r, c)).strip().lower() == text.lower()
               for c in range(1, sh.ncols)):
            return r
    raise ValueError(f"{sh.name}: header {text!r} not found")


def parse(local_path: str) -> pd.DataFrame:
    book = xlrd.open_workbook(local_path, formatting_info=True)
    rows = []

    # --- enrolment + GER (T 2.1 / 3.1 / 4.1): 9 columns per island
    for tab, level, lvl_name, ages in (("T 2.1", "pre_primary", "pre-primary", "4-5"),
                                       ("T 3.1", "primary", "primary", "6-11"),
                                       ("T 4.1", "secondary", "secondary (general)", "12-19")):
        sh = _sheet(book, tab)
        h = _header_row(sh)
        for k, isl in enumerate(_ISLANDS):
            c0 = 1 + 9 * k
            _expect(sh, h, c0, isl)
            _expect(sh, h + 1, c0, "Enrolment")
            _expect(sh, h + 1, c0 + 6, "Gross Enrolment Ratio")
            for r, per, ref in _years(sh):
                for j, sex in enumerate(_SEXES3):
                    n = _num(book, sh, r, c0 + j)
                    if n is not None:
                        rows.append(_row("enrolment", level, f"Pupils enrolled in {lvl_name} schools",
                                         sex, isl, per, ref, "count", n, "persons", f"Table {tab[2:]}"))
                    g = _num(book, sh, r, c0 + 6 + j)
                    if g is not None:
                        rows.append(_row("gross_enrolment_ratio", level,
                                         f"Enrolment per 100 population aged {ages}",
                                         sex, isl, per, ref, "rate", g, "percent", f"Table {tab[2:]}"))

    # --- pupil-teacher ratios
    for tab, level, lvl_name, width, off in (("T 2.2", "pre_primary", "pre-primary", 9, 8),
                                             ("T 4.3", "secondary", "secondary", 7, 6)):
        sh = _sheet(book, tab)
        h = _header_row(sh)
        for k, isl in enumerate(_ISLANDS):
            c0 = 1 + width * k
            _expect(sh, h, c0, isl)
            _expect(sh, h + 1, c0 + off, "Pupil")
            for r, per, ref in _years(sh):
                v = _num(book, sh, r, c0 + off)
                if v is not None:
                    rows.append(_row("pupil_teacher_ratio", level,
                                     f"Pupils per teacher, {lvl_name} schools", "total", isl,
                                     per, ref, "ratio", v, "ratio", f"Table {tab[2:]}"))
    # T 3.3 stacks three sub-tables: (a) Republic, (b) Island of Mauritius,
    # (c) Island of Rodrigues, each titled in column A.
    sh = _sheet(book, "T 3.3")
    titles = {}
    for r in range(sh.nrows):
        t = str(sh.cell_value(r, 0))
        m = re.match(r"Table 3\.3 \(([abc])\)", t)
        if m:
            isl = next(i for i in _ISLANDS if i in t)
            titles[r] = (isl, m.group(1))
            _expect(sh, r + 2, 12, "Pupil/ Teacher Ratio")
    if len(titles) != 3:
        raise ValueError(f"T 3.3: expected 3 sub-tables, found {len(titles)}")
    for r, per, ref in _years(sh):
        start = max(k for k in titles if k < r)
        isl, sub = titles[start]
        v = _num(book, sh, r, 12)
        if v is not None:
            rows.append(_row("pupil_teacher_ratio", "primary", "Pupils per teacher, primary schools",
                             "total", isl, per, ref, "ratio", v, "ratio", f"Table 3.3 ({sub})"))

    # --- dropout (T 8.1-8.3): M / F / T per island
    for tab, level, pop in (("T 8.1", "primary", "Pupils in primary schools"),
                            ("T 8.2", "secondary", "Pupils in secondary schools (general)"),
                            ("T 8.3", "secondary", "Pupils in secondary schools (pre-vocational)")):
        sh = _sheet(book, tab)
        h = _header_row(sh)
        for k, isl in enumerate(_ISLANDS):
            c0 = 1 + 3 * k
            _expect(sh, h, c0, isl)
            for j, sex in enumerate(_SEXES_MFT):
                _expect(sh, h + 1, c0 + j, sex)
            for r, per, ref in _years(sh):
                for j, sex in enumerate(_SEXES_MFT):
                    v = _num(book, sh, r, c0 + j)
                    if v is not None:
                        rows.append(_row("dropout_rate", level, pop, sex, isl, per, ref,
                                         "rate", v, "percent", f"Table {tab[2:]}"))

    # --- examination pass rates (T 3.4 / 4.4 / 4.5 / 4.6): "% passed" columns,
    # 9 columns per island (examined, passed, % passed; each Total / Male /
    # Female). Only the printed percentage is emitted; years from 2000 (the
    # 2000 floor of the 2026-12-12 exam harvest).
    for tab, level, exam in (
            ("T 3.4", "primary", "CPE / PSAC (passed / meeting PSAC requirement)"),
            ("T4.4", "lower_secondary", "National Certificate of Education (NCE)"),
            ("T 4.5", "upper_secondary", "Cambridge School Certificate (SC)"),
            ("T 4.6", "upper_secondary", "Cambridge Higher School Certificate (HSC)")):
        sh = _sheet(book, tab)
        h = _header_row(sh)
        for k, isl in enumerate(_ISLANDS):
            c0 = 1 + 9 * k
            _expect(sh, h, c0, isl)
            _expect(sh, h + 1, c0 + 6, "% passed")
            for r, per, ref in _years(sh):
                if int(per) < 2000:
                    continue
                for j, sex in enumerate(_SEXES3):
                    v = _num(book, sh, r, c0 + 6 + j)
                    if v is not None:
                        row = _row("exam_pass_rate", level, f"Candidates sitting the {exam} (school candidates)",
                                   sex, isl, per, ref, "rate", v, "percent", f"Table {tab[1:].strip()}")
                        row["category"] = exam
                        rows.append(row)

    # --- GTER (T 10.3): Republic, M / F / T
    sh = _sheet(book, "T 10.3")
    for j, sex in enumerate(_SEXES_MFT):
        _expect(sh, 4, 1 + j, sex)
    for r, per, ref in _years(sh):
        for j, sex in enumerate(_SEXES_MFT):
            v = _num(book, sh, r, 1 + j)
            if v is not None:
                rows.append(_row("gross_enrolment_ratio", "tertiary",
                                 "Tertiary enrolment per 100 population aged 20-24",
                                 sex, "Republic of Mauritius", per, ref, "rate", v, "percent",
                                 "Table 10.3"))
    if not rows:
        raise ValueError("Mauritius HS: no rows read")
    return pd.DataFrame(rows)


PARSERS = {"mauritius_hs_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Mauritius/mauritius_hs_edu_yr25.xls"
CHECKS = {
    ("dropout_rate", "primary", "Pupils in primary schools", "total", "Total", "2024"): 3.4,
    ("dropout_rate", "secondary", "Pupils in secondary schools (general)", "total", "Total", "2024"): 9.5,
    ("gross_enrolment_ratio", "tertiary", "Tertiary enrolment per 100 population aged 20-24",
     "total", "Total", "2024"): 54.7,
    ("pupil_teacher_ratio", "pre_primary", "Pupils per teacher, pre-primary schools",
     "total", "Total", "2025"): 14,
    ("pupil_teacher_ratio", "secondary", "Pupils per teacher, secondary schools",
     "total", "Total", "2025"): 10,
    ("enrolment", "primary", "Pupils enrolled in primary schools", "total", "Total", "2025"): 82974,
    ("enrolment", "pre_primary", "Pupils enrolled in pre-primary schools", "total", "Total", "1996"): 34444,
    ("exam_pass_rate", "primary", "Candidates sitting the CPE / PSAC (passed / meeting PSAC requirement) "
     "(school candidates)", "total", "CPE / PSAC (passed / meeting PSAC requirement)", "2025"): 79.5,
    ("exam_pass_rate", "upper_secondary", "Candidates sitting the Cambridge Higher School Certificate (HSC) "
     "(school candidates)", "total", "Cambridge Higher School Certificate (HSC)", "2024"): 78.9,
}
