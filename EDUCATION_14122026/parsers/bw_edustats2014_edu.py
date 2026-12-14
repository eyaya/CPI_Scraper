"""Statistics Botswana, Education Statistics Report 2014 -> education rows
(trend tables). The report is Statistics Botswana's own (source line
"Statistics Botswana & Department of Basic Education"): data_owner nso,
survey_type admin.

The PDF is printed as two-page spreads; each spread is cropped into its left
and right halves before reading, so tables do not interleave with the facing
page's text.

Read:
  Table 3.12  primary GER and NER, both sexes, for the 6-12 and 7-13 age
              bases, 2003-2014. Footnote: 2009-2011 were calculated from
              first-term data (flag set on those years).
  Table 3.16  primary school enrolment by sex 2007-2014 (count) and the
              primary drop-out rate by sex 2008-2014.
  Table 4.14  secondary school GER and NER, both sexes, age 13-17, and total
              secondary enrolment, 2002-2014 ("-" = not available, skipped).
  Table 3.10  new entrants to standard 1 (-> new_entrants_first_grade) and
              the apparent intake rate on the projected 6-year-old and
              7-year-old populations (-> gross_intake_ratio_first_grade),
              2005-2008 and 2012-2014 (2009/2011 printed "-"); the projected
              population rows are denominators and are not read.
  Table 2.15  pre-primary student-classroom ratio by school ownership, 2014
              (-> pupils_per_classroom, breakdown school_ownership; no national
              ratio is printed and none is derived).
NOT READ: PSLE / JCE / BGCSE results -- printed only as charts. The text's
"grade C or better" PSLE shares (67.9 in 2013, 69.3 in 2014) do not equal the
sum of the charted grade A-C shares (67.62, 69.14) and are withheld.
WITHHELD: Tables 4.12/4.13/4.15/4.16 (secondary GER/NER by sex) -- they print
different female total enrolments for the same year (2005: 89,906 in 4.12,
82,906 in 4.15), so the sex-specific ratios contradict each other.
Checks: boys + girls = total enrolment in Table 3.16 (every year).
"""
from __future__ import annotations

import re

import pdfplumber
import pandas as pd

SURVEY = "Botswana Education Statistics (Statistics Botswana)"
_N = r"\d[\d,]*(?:\.\d+)?|-"


_TITLES = ("Table 3.12: Primary School GER and NER", "Table 3.16: Primary School Drop Out Rate",
           "Table 4.14: Secondary School Gross and Net Enrolment", "Table 3.10: New Enrolment at Standard 1",
           "Table 2.15: Student Classroom Ratio")


def _pages(local_path):
    """Indices of spreads holding a wanted table (not the contents pages)."""
    import fitz
    fitz.TOOLS.mupdf_display_errors(False)
    want = []
    for i, p in enumerate(fitz.open(local_path)):
        t = p.get_text()
        if "....." not in t and any(k in t for k in _TITLES):
            want.append(i)
    return want


def _halves(pdf, idx):
    for pg in (pdf.pages[i] for i in idx):
        w = pg.width
        for x0, x1 in ((0, w / 2), (w / 2, w)):
            yield pg.crop((x0, 0, x1, pg.height)).extract_text() or ""


def _table(texts, title, ncols):
    for t in texts:
        if title in t and "....." not in t:
            lines = t[t.index(title):].splitlines()
            rows = []
            for l in lines[1:]:
                m = re.match(rf"^(\d{{4}})((?:\s+(?:{_N})){{{ncols}}})\s*$", l.strip())
                if m:
                    rows.append((m.group(1), m.group(2).split()))
                elif rows:
                    break
            if rows:
                return rows
    raise ValueError(f"Botswana 2014: {title} not found")


def _f(s):
    if s == "-":
        return None
    s = s.replace(",", "")
    return float(s) if "." in s else int(s)


def _rec(topic, level, pop, sex, year, measure, value, table, flag=""):
    return {
        "survey": SURVEY, "survey_type": "admin", "data_owner": "nso",
        "topic": topic, "level": level, "category": "Total", "population": pop, "sex": sex,
        "age_group": "Total", "breakdown": "total", "breakdown_label": "Total",
        "characteristic": "Total", "geography": "Total country", "locality": "all",
        "period": year, "reference_period": year, "frequency": "annual", "measure": measure,
        "value": value, "unit": {"count": "persons"}.get(measure, "percent"),
        "base_n": "", "flag": flag, "table_ref": f"Education Statistics 2014, {table}",
        "series_code": "",
    }


def parse(local_path: str) -> pd.DataFrame:
    with pdfplumber.open(local_path) as pdf:
        texts = list(_halves(pdf, _pages(local_path)))
    out = []
    for year, v in _table(texts, "Table 3.12: Primary School GER and NER", 4):
        flag = "calculated from first-term data" if year in ("2009", "2010", "2011") else ""
        for k, (topic, ages) in enumerate((("gross_enrolment_ratio", "6-12"), ("net_enrolment_ratio", "6-12"),
                                           ("gross_enrolment_ratio", "7-13"), ("net_enrolment_ratio", "7-13"))):
            if _f(v[k]) is not None:
                out.append(_rec(topic, "primary", f"Population aged {ages} years", "total", year,
                                "rate", _f(v[k]), "Table 3.12", flag))
    # Table 3.16: enrolment boys/girls/total; drop-outs; rates boys/girls/total
    for t in texts:
        if "Table 3.16: Primary School Drop Out Rate by Sex" in t and "....." not in t:
            body = t[t.index("Table 3.16"):].splitlines()
            break
    else:
        raise ValueError("Table 3.16 not found")
    n16 = 0
    for l in body[1:]:
        m = re.match(r"^(\d{4})\s+(.*)$", l.strip())
        if not m:
            if n16:
                break
            continue
        cells = m.group(2).split()
        if len(cells) not in (3, 9):
            break
        year, vals = m.group(1), [_f(c) for c in cells]
        if vals[0] + vals[1] != vals[2]:
            raise ValueError(f"Table 3.16 {year}: boys + girls != total")
        for k, sex in enumerate(("male", "female", "total")):
            out.append(_rec("enrolment", "primary", "Pupils enrolled in primary schools", sex, year,
                            "count", vals[k], "Table 3.16"))
            if len(vals) == 9:
                out.append(_rec("dropout_rate", "primary", "Pupils in primary schools", sex, year,
                                "rate", vals[6 + k], "Table 3.16"))
        n16 += 1
    if n16 < 8:
        raise ValueError(f"Table 3.16: {n16} years read")
    for year, v in _table(texts, "Table 4.14: Secondary School Gross and Net Enrolment Ratios", 5):
        tot, ger, ner = _f(v[2]), _f(v[3]), _f(v[4])
        if tot is not None:
            out.append(_rec("enrolment", "secondary", "Students enrolled in secondary schools", "total",
                            year, "count", tot, "Table 4.14"))
        if ger is not None:
            out.append(_rec("gross_enrolment_ratio", "secondary", "Population aged 13-17 years", "total",
                            year, "rate", ger, "Table 4.14"))
        if ner is not None:
            out.append(_rec("net_enrolment_ratio", "secondary", "Population aged 13-17 years", "total",
                            year, "rate", ner, "Table 4.14"))
    # Table 3.10: new entrants + AIR (6 / 7 year bases)
    t310 = next((t for t in texts if "Table 3.10: New Enrolment at Standard 1" in t), None)
    if t310 is None:
        raise ValueError("Table 3.10 not found")
    lines = [re.sub(r"[ \t]+", " ", l).strip() for l in t310[t310.index("Table 3.10"):].splitlines()]
    yl = next(l for l in lines if l.startswith("Year "))
    years = yl.split()[1:]

    def row(label):
        l = next(x for x in lines if x.startswith(label + " "))
        vals = l[len(label):].split()
        if len(vals) != len(years):
            raise ValueError(f"Table 3.10 {label}: {vals}")
        return vals

    ne = row("STD 1 New Entrants")
    for y, v in zip(years, ne):
        if v != "-" and "/" not in y:
            out.append(_rec("new_entrants_first_grade", "primary", "New entrants to standard 1", "total", y,
                            "count", _f(v), "Table 3.10"))
    for age in ("6", "7"):
        for y, v in zip(years, row(f"AIR {age} Years old")):
            if v != "-" and "/" not in y:
                out.append(_rec("gross_intake_ratio_first_grade", "primary",
                                f"Population aged {age} years (projected)", "total", y, "rate", _f(v), "Table 3.10"))
    # Table 2.15: pre-primary student-classroom ratio by ownership (2014)
    t215 = next((t for t in texts if "Table 2.15: Student Classroom Ratio" in t), None)
    if t215 is None:
        raise ValueError("Table 2.15 not found")
    n215 = 0
    for l in t215[t215.index("Table 2.15"):].splitlines()[1:]:
        m = re.match(r"^([A-Z][A-Za-z ]+?) (\d[\d,]*) (\d[\d,]*) ([\d.]+)$", re.sub(r"[ \t]+", " ", l).strip())
        if not m:
            if n215:
                break
            continue
        r = _rec("pupils_per_classroom", "pre_primary", "Pupils per classroom, pre-primary schools", "total",
                 "2014", "ratio", float(m.group(4)), "Table 2.15")
        r.update(unit="ratio", breakdown="school_ownership", breakdown_label="School ownership",
                 characteristic=m.group(1))
        out.append(r)
        n215 += 1
    if n215 != 8:
        raise ValueError(f"Table 2.15: {n215} rows")
    return pd.DataFrame(out)


PARSERS = {"bw_edustats2014_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Botswana/botswana_education_statistics_2014.pdf"
CHECKS = {
    ("gross_enrolment_ratio", "primary", "Population aged 6-12 years", "total", "Total", "2014"): 111.1,
    ("net_enrolment_ratio", "primary", "Population aged 7-13 years", "total", "Total", "2003"): 98.7,
    ("dropout_rate", "primary", "Pupils in primary schools", "male", "Total", "2008"): 1.4,
    ("enrolment", "primary", "Pupils enrolled in primary schools", "total", "Total", "2014"): 340700,
    ("net_enrolment_ratio", "secondary", "Population aged 13-17 years", "total", "Total", "2002"): 58.8,
    ("enrolment", "secondary", "Students enrolled in secondary schools", "total", "Total", "2011"): 175910,
    ("new_entrants_first_grade", "primary", "New entrants to standard 1", "total", "Total", "2012"): 48569,
    ("gross_intake_ratio_first_grade", "primary", "Population aged 6 years (projected)", "total", "Total", "2005"): 112.3,
    ("gross_intake_ratio_first_grade", "primary", "Population aged 7 years (projected)", "total", "Total", "2014"): 100.4,
}
