"""Lesotho Bureau of Statistics (BOS), 2023 Education Statistics Report
(published December 2024) -> education rows. The BOS publishes the report;
its figures come from the Ministry of Education and Training's school census.
NSO-published: data_owner nso, survey_type admin.

Trend tables read (national; school year = calendar year):
  Table 2.0   ECCD gross enrolment rate by sex, 2016-2023 (decimal commas
              from 2020 are read as points);
  Table 2.1   enrolment in ECCD reception classes, 2010-2023;
  Table 3.10  registered primary schools: GER and NER by sex, their GPI, and
              the pupil-teacher ratio, 2011-2023;
  Table 3.8   new entrants to registered primary schools (grade 1) by
              district and sex, 2023 -> new_entrants_first_grade (count);
              the district / sex percent columns are not read;
  Table 3.9   apparent intake rate (-> gross_intake_ratio_first_grade) and
              net intake rate (-> net_intake_rate_first_grade) by sex, with
              their GPIs, 2011-2023 (both on the population aged 6);
  Table 3.16  registered primary school enrolment, 2013-2023;
  Table 3.25  transition rate grade 7 -> grade 8 by sex, 2011-2022;
  Table 4.6   secondary GER and NER by sex, GPI, PTR, 2011-2023;
  Table 4.7   lower / upper secondary NER and GER by sex, 2020-2023 (its
              "overall" rows repeat Table 4.6 and are not read twice);
  Table 4.22  transition rate grade 10 -> grade 11 by sex, 2012-2022.
WITHHELD (self-contradictory): any year whose printed Total lies outside the
male-female range by more than 0.15 (rounding) -- in this edition the 2020
secondary GER (70.6 / 71.9 -> 62.7) -- and the 2023 secondary NER, which
Table 4.6 prints as 41.2 / 59.3 / 50.1 and Table 4.7 as 40.1 / 57.2 / 48.6.
The typo "87.1." (2017 primary NER, male) is read as 87.1.
"""
from __future__ import annotations

import re

import pdfplumber
import pandas as pd

SURVEY = "Lesotho Education Statistics (BOS)"
_SEX = ("male", "female", "total")


def _rec(topic, level, pop, sex, year, measure, value, unit, table):
    return {
        "survey": SURVEY, "survey_type": "admin", "data_owner": "nso",
        "topic": topic, "level": level, "category": "Total", "population": pop, "sex": sex,
        "age_group": "Total", "breakdown": "total", "breakdown_label": "Total",
        "characteristic": "Total", "geography": "Total country", "locality": "all",
        "period": year, "reference_period": year, "frequency": "annual", "measure": measure,
        "value": value, "unit": unit, "base_n": "", "flag": "",
        "table_ref": f"2023 Education Report, {table}", "series_code": "",
    }


def _f(s):
    s = s.strip().rstrip(".").replace(",", ".")
    return float(s) if "." in s else int(s)


def _consistent(m, f, t):
    return min(m, f) - 0.15 <= t <= max(m, f) + 0.15


def _block(texts, title):
    for t in texts:
        for mt in re.finditer(rf"^{re.escape(title)}[^\n]*$", t, re.M):
            if "...." in t[mt.start():mt.end() + 200]:
                continue
            return t[mt.start():]
    raise ValueError(f"Lesotho 2023: {title!r} not found")


def _years(block, ncol):
    rows = []
    for l in block.splitlines()[1:]:
        m = re.match(r"^(20\d\d)\s+(.*)$", l.strip())
        if m:
            cells = m.group(2).split()
            if len(cells) == ncol:
                rows.append((m.group(1), cells))
                continue
        if rows:
            break
    return rows


def _triple(out, withheld, topic, level, pop, year, vals, unit, table):
    m, f, t = vals
    if not _consistent(m, f, t):
        withheld.append((table, topic, year))
        return
    for sex, v in zip(_SEX, vals):
        out.append(_rec(topic, level, pop, sex, year, "rate", v, unit, table))


def parse(local_path: str) -> pd.DataFrame:
    with pdfplumber.open(local_path) as pdf:
        texts = [p.extract_text() or "" for p in pdf.pages[8:60]]
    out, withheld = [], []
    # Table 2.0 ECCD GER
    for y, c in _years(_block(texts, "Table 2.0: ECCD Schools Gross Enrolment Rate"), 3):
        _triple(out, withheld, "gross_enrolment_ratio", "pre_primary", "ECCD official age population",
                y, [_f(x) for x in c], "percent", "Table 2.0")
    # Table 2.1 reception enrolment
    for y, c in _years(_block(texts, "Table 2.1 Number of Reception schools and Enrolment"), 3):
        out.append(_rec("enrolment", "pre_primary", "Children enrolled in ECCD reception classes", "total",
                        y, "count", _f(c[0]), "persons", "Table 2.1"))
    # Table 3.10 primary GER/NER/GPI/PTR
    rows = _years(_block(texts, "Table 3.10: Registered Primary Schools Gross and Net Enrolment"), 9)
    if len(rows) != 13:
        raise ValueError(f"Table 3.10: {len(rows)} years")
    for y, c in rows:
        v = [_f(x) for x in c]
        _triple(out, withheld, "gross_enrolment_ratio", "primary", "Population aged 6-12 years", y,
                [v[0], v[1], v[3]], "percent", "Table 3.10")
        _triple(out, withheld, "net_enrolment_ratio", "primary", "Population aged 6-12 years", y,
                [v[4], v[5], v[7]], "percent", "Table 3.10")
        out.append(_rec("gender_parity_index", "primary", "Gender parity index of the primary GER", "total",
                        y, "index", v[2], "index", "Table 3.10"))
        out.append(_rec("gender_parity_index", "primary", "Gender parity index of the primary NER", "total",
                        y, "index", v[6], "index", "Table 3.10"))
        out.append(_rec("pupil_teacher_ratio", "primary", "Pupils per teacher, registered primary schools",
                        "total", y, "ratio", v[8], "ratio", "Table 3.10"))
    # Table 3.8 new entrants by district and sex, 2023 (Male, Male %, Female, Female %, Total, Total %)
    b = _block(texts, "Table 3.8: New Entrants in Primary Schools by District and Sex")
    dists, grand = [], None
    for l in b.splitlines()[1:]:
        m = re.match(r"^(.+?) (\d+) ([\d.]+) (\d+) ([\d.]+) (\d+) ([\d.]+)$", l.strip())
        if not m:
            if dists:
                break
            continue
        name, ml, fe, tt = m.group(1), int(m.group(2)), int(m.group(4)), int(m.group(6))
        if ml + fe != tt:
            raise ValueError(f"Table 3.8 {name}: M + F != T")
        if name == "Grand Total":
            grand = (ml, fe, tt)
            break
        dists.append((name, ml, fe, tt))
    if grand is None or len(dists) != 10 or [sum(d[k] for d in dists) for k in (1, 2, 3)] != list(grand):
        raise ValueError("Table 3.8: districts do not sum to the Grand Total")
    pne = "New entrants to grade 1, registered primary schools"
    for name, ml, fe, tt in dists + [("Grand Total", *grand)]:
        for sex, v in (("male", ml), ("female", fe), ("total", tt)):
            r = _rec("new_entrants_first_grade", "primary", pne, sex, "2023", "count", v, "persons", "Table 3.8")
            if name != "Grand Total":
                r.update(breakdown="region", breakdown_label="District", characteristic=name, geography=name)
            out.append(r)
    # Table 3.9 AIR / NIR by sex + GPIs, 2011-2023
    rows = _years(_block(texts, "Table 3.9: Registered Primary Schools Apparent and Net Intake Rates"), 8)
    if len(rows) != 13:
        raise ValueError(f"Table 3.9: {len(rows)} years")
    for y, c in rows:
        v = [_f(x) for x in c]
        _triple(out, withheld, "gross_intake_ratio_first_grade", "primary", "Population aged 6 years", y,
                v[0:3], "percent", "Table 3.9")
        _triple(out, withheld, "net_intake_rate_first_grade", "primary", "Population aged 6 years", y,
                v[4:7], "percent", "Table 3.9")
        out.append(_rec("gender_parity_index", "primary", "Gender parity index of the apparent intake rate", "total",
                        y, "index", v[3], "index", "Table 3.9"))
        out.append(_rec("gender_parity_index", "primary", "Gender parity index of the net intake rate", "total",
                        y, "index", v[7], "index", "Table 3.9"))
    # Table 3.16 primary enrolment 2013-2023
    b = _block(texts, "Table 3.16: Registered Primary School Enrolment")
    yrs = re.search(r"^Indicators ((?:20\d\d ?)+)$", b, re.M).group(1).split()
    enr = re.search(r"^Enrolment ((?:\d+ ?)+)$", b, re.M).group(1).split()
    if len(yrs) != len(enr):
        raise ValueError("Table 3.16 columns")
    for y, e in zip(yrs, enr):
        out.append(_rec("enrolment", "primary", "Pupils enrolled in registered primary schools", "total",
                        y, "count", int(e), "persons", "Table 3.16"))
    # Table 3.25 transition 7 -> 8
    for y, c in _years(_block(texts, "Table 3.25: Transition Rates from Grade 7 to Grade 8"), 6):
        v = [_f(x) for x in c]
        if v[0] + v[1] != v[2]:
            raise ValueError(f"Table 3.25 {y}: transitioning M + F != T")
        _triple(out, withheld, "transition_rate", "primary", "Pupils in grade 7 the previous year (to grade 8)",
                y, v[3:6], "percent", "Table 3.25")
    # Table 4.6 secondary GER/NER/GPI/PTR
    rows = _years(_block(texts, "Table 4.6: Secondary School Enrolment Rates"), 9)
    if len(rows) != 13:
        raise ValueError(f"Table 4.6: {len(rows)} years")
    for y, c in rows:
        v = [_f(x) for x in c]
        _triple(out, withheld, "gross_enrolment_ratio", "secondary", "Population of official secondary age", y,
                v[0:3], "percent", "Table 4.6")
        if y == "2023":
            withheld.append(("Table 4.6", "net_enrolment_ratio", y))   # contradicts Table 4.7
        else:
            _triple(out, withheld, "net_enrolment_ratio", "secondary", "Population of official secondary age", y,
                    v[4:7], "percent", "Table 4.6")
        out.append(_rec("gender_parity_index", "secondary", "Gender parity index of the secondary GER", "total",
                        y, "index", v[3], "index", "Table 4.6"))
        out.append(_rec("gender_parity_index", "secondary", "Gender parity index of the secondary NER", "total",
                        y, "index", v[7], "index", "Table 4.6"))
        out.append(_rec("pupil_teacher_ratio", "secondary", "Pupils per teacher, registered secondary schools",
                        "total", y, "ratio", v[8], "ratio", "Table 4.6"))
    # Table 4.7 lower / upper secondary (label line, then a numbers line, then "Secondary")
    b = _block(texts, "Table 4.7 NER and GER for Lower and Upper Secondary")
    yrs = ["2020", "2021", "2022", "2023"]
    lines = b.splitlines()
    for i, l in enumerate(lines):
        m = re.match(r"^(NER|GER) (Lower|Upper)\s*$", l.strip())
        if not m:
            continue
        nums = [_f(x) for x in lines[i + 1].split()]
        if len(nums) != 12:
            raise ValueError(f"Table 4.7 {l}: {nums}")
        topic = "net_enrolment_ratio" if m.group(1) == "NER" else "gross_enrolment_ratio"
        level = "lower_secondary" if m.group(2) == "Lower" else "upper_secondary"
        for k, y in enumerate(yrs):
            _triple(out, withheld, topic, level, f"Population of official {level.replace('_', ' ')} age", y,
                    nums[3 * k:3 * k + 3], "percent", "Table 4.7")
    # Table 4.22 transition 10 -> 11
    for y, c in _years(_block(texts, "Table 4.22: Transition Rates from Grade 10 to Grade 11"), 3):
        _triple(out, withheld, "transition_rate", "upper_secondary",
                "Students in grade 10 the previous year (to grade 11)", y, [_f(x) for x in c], "percent", "Table 4.22")
    df = pd.DataFrame(out)
    df.attrs["withheld"] = withheld
    return df


PARSERS = {"ls_bos_edu2023_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Lesotho/2023_Education_Report.pdf"
CHECKS = {
    ("gross_enrolment_ratio", "primary", "Population aged 6-12 years", "total", "Total", "2011"): 113,
    ("net_enrolment_ratio", "primary", "Population aged 6-12 years", "female", "Total", "2023"): 81.67,
    ("enrolment", "primary", "Pupils enrolled in registered primary schools", "total", "Total", "2023"): 311814,
    ("transition_rate", "primary", "Pupils in grade 7 the previous year (to grade 8)", "total", "Total", "2022"): 81.7,
    ("gross_enrolment_ratio", "secondary", "Population of official secondary age", "total", "Total", "2023"): 57.5,
    ("gross_enrolment_ratio", "pre_primary", "ECCD official age population", "total", "Total", "2020"): 34.4,
    ("net_enrolment_ratio", "lower_secondary", "Population of official lower secondary age", "female", "Total", "2023"): 58.4,
    ("new_entrants_first_grade", "primary", "New entrants to grade 1, registered primary schools", "total", "Total", "2023"): 41880,
    ("gross_intake_ratio_first_grade", "primary", "Population aged 6 years", "total", "Total", "2016"): 131,
    ("net_intake_rate_first_grade", "primary", "Population aged 6 years", "female", "Total", "2023"): 65.6,
}
