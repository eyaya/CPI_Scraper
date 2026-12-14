"""Nigeria NBS Annual Abstract of Statistics 2019, Chapter 9 (Education) ->
education rows (national series only).

NBS publishes the chapter; its source line is the Federal Ministry of
Education's abstract -- NSO-published official statistics, data_owner nso,
survey_type admin (one survey label, "Nigeria Education Statistics (NBS Annual
Abstract)"; period = first year of the academic year).

READ (each table checked against its own components):
  Table 9.6   primary enrolment, public (M / F / MF), private (M / F / MF) and
              public + private (MF), 2013/14-2016/17 -- public + private =
              the sum of the parts every year;
  Table 9.15  national ("Total") gross enrolment rate in primary, M / F / M+F,
              2014/15 -- each rate recomputes from the table's own enrolment
              and population columns; the table's enrolment counts are NOT
              emitted (25.4 million against Table 9.6's 22.3 million for the
              same year);
  Table 9.25  junior secondary enrolment by sex (Total columns), 2013/14-
              2015/16 -- M + F = MF; the 2016/17 row is an exact copy of the
              2013/14 row and is WITHHELD;
  Table 9.41  national student-teacher ratio in public junior secondary
              schools (all teachers / qualified teachers), 2013/14-2016/17 --
              ratios recompute from the printed enrolment and teacher counts;
  Table 9.43  senior secondary enrolment, public / private / total by sex,
              2013/14-2015/16 -- public + private = total.
  Tables 9.142 / 9.143 (added 2026-12-12)  WASSCE May/June 2014-2018 and NECO
              SSCE Jun/July 2014-2017: % of candidates with 5 credits and above
              including English and Mathematics, male / female (exam_pass_rate;
              source lines WAEC / NECO). Every rate is checked against the same
              table's own counts; WASSCE 2014 and 2015 print 15.31 / 14.95 and
              19.01 / 18.5 against 27.8 / 33.3 and 35.0 / 40.5 from their own
              columns and are WITHHELD. Table 9.144 (WASSCE "Nov/Dec" 2017 by
              school category) is WITHHELD: its 704,962 public-school candidates
              contradict Table 9.145's 133,267 Nov/Dec candidates for 2017.
WITHHELD (self-contradictory): Table 9.14 (national GER 68.59 for both sexes
lies outside its own male 71.07 and female 132.06); Table 9.16 (GER / NER do
not recompute from the table's own counts); Table 9.21 (pupil-teacher ratios
do not recompute: 17,774,191 / 506,148 = 35.1, printed 34.78); the by-state
enrolment tables (9.8 repeats Table 9.14's 2013/14 figures under "2014" and
shows implausible jumps, e.g. Adamawa 582,223 -> 67,056 -> 519,904).
"""
from __future__ import annotations

import re

import pdfplumber
import pandas as pd

from indicators.education.parsers import _ng_edu as N

SURVEY = "Nigeria Education Statistics (NBS Annual Abstract)"
_AY = re.compile(r"^(20\d\d)/(20\d\d)$")


def _r(ay, topic, level, pop, sex, measure, value, unit, table):
    return N.rec(SURVEY, "admin", ay[:4], ay, topic, level, pop, sex, "Total", "Total",
                 measure, value, unit, table, freq="annual")


def _year_rows(lines, k):
    return [(l, v) for l, v in N.rows(lines, k) if _AY.match(l)]


def parse(local_path: str) -> pd.DataFrame:
    with pdfplumber.open(local_path) as pdf:
        texts = [pdf.pages[i].extract_text() or "" for i in range(220, 270)]
    out = []
    # 9.6 primary enrolment
    rows = _year_rows(N.table_lines(texts, r"^TABLE 9\.6:", r"^(Source|TABLE)"), 7)
    if len(rows) != 4:
        raise ValueError(f"9.6: {rows}")
    for ay, (pm, pf, pt, vm, vf, vt, tot) in rows:
        if pm + pf != pt or vm + vf != vt or pt + vt != tot:
            raise ValueError(f"9.6 {ay}: parts do not add up")
        for pop, vals in (("Pupils enrolled in public primary schools", (pm, pf, pt)),
                          ("Pupils enrolled in private primary schools", (vm, vf, vt))):
            for sex, v in zip(("male", "female", "total"), vals):
                out.append(_r(ay, "enrolment", "primary", pop, sex, "count", int(v), "persons", "Table 9.6"))
        out.append(_r(ay, "enrolment", "primary", "Pupils enrolled in public and private primary schools",
                      "total", "count", int(tot), "persons", "Table 9.6"))
    # 9.15 national GER 2014/15
    tot = [v for l, v in N.rows(N.table_lines(texts, r"^TABLE 9\.15:", r"^(Source|TABLE)"), 11) if l == "Total"]
    if len(tot) != 1:
        raise ValueError("9.15 Total row")
    m, f, t, pm_, pf_, pt_, gm, gf, gt, _gpi, _pf = tot[0]
    for got, num, den in ((gm, m, pm_), (gf, f, pf_), (gt, t, pt_)):
        if abs(100 * num / den - got) > 0.05:
            raise ValueError(f"9.15 GER {got} does not recompute")
    for sex, v in (("male", gm), ("female", gf), ("total", gt)):
        out.append(_r("2014/2015", "gross_enrolment_ratio", "primary", "Population aged 6-11",
                      sex, "rate", v, "percent", "Table 9.15"))
    # 9.25 JSS enrolment (Total columns)
    rows = _year_rows(N.table_lines(texts, r"^TABLE 9\.25:", r"^(Source|TABLE)"), 9)
    seen = {}
    for ay, v in rows:
        key = tuple(v)
        if key in seen:
            continue          # 2016/17 repeats 2013/14 exactly -> withheld
        seen[key] = ay
        jm, jf, jt = v[6], v[7], v[8]
        if jm + jf != jt:
            raise ValueError(f"9.25 {ay}")
        for sex, x in (("male", jm), ("female", jf), ("total", jt)):
            out.append(_r(ay, "enrolment", "lower_secondary", "Students enrolled in junior secondary schools",
                          sex, "count", int(x), "persons", "Table 9.25"))
    if len(seen) != 3:
        raise ValueError(f"9.25: {len(seen)} distinct years")
    # 9.41 JSS student-teacher ratio (national)
    tot = [v for l, v in N.rows(N.table_lines(texts, r"^TABLE 9\.41:", r"^(Source|TABLE)"), 20) if l == "Total"]
    if len(tot) != 1:
        raise ValueError("9.41 Total row")
    for j, ay in enumerate(("2013/2014", "2014/2015", "2015/2016", "2016/2017")):
        enr, allt, r_all, qual, r_q = tot[0][5 * j:5 * j + 5]
        for got, den in ((r_all, allt), (r_q, qual)):
            if abs(enr / den - got) > 0.6:
                raise ValueError(f"9.41 {ay}: {got} vs {enr / den:.1f}")
        out.append(_r(ay, "pupil_teacher_ratio", "lower_secondary",
                      "Students per teacher, public junior secondary schools", "total", "ratio", r_all,
                      "ratio", "Table 9.41"))
        out.append(_r(ay, "pupil_trained_teacher_ratio", "lower_secondary",
                      "Students per qualified teacher, public junior secondary schools", "total", "ratio",
                      r_q, "ratio", "Table 9.41"))
    # 9.43 SSS enrolment
    rows = _year_rows(N.table_lines(texts, r"^TABLE 9\.43:", r"^(Source|TABLE)"), 7)
    if len(rows) != 3:
        raise ValueError(f"9.43: {rows}")
    for ay, (pm, pf, vm, vf, tm, tf, tt) in rows:
        if pm + vm != tm or pf + vf != tf or tm + tf != tt:
            raise ValueError(f"9.43 {ay}")
        for pop, vals in (("Students enrolled in public senior secondary schools", (pm, pf, pm + pf)),
                          ("Students enrolled in private senior secondary schools", (vm, vf, None)),
                          ("Students enrolled in senior secondary schools", (tm, tf, tt))):
            for sex, x in zip(("male", "female", "total"), vals):
                if x is None or (pop.startswith("Students enrolled in public") and sex == "total"):
                    continue   # public / private M+F not printed -- not derived
                out.append(_r(ay, "enrolment", "upper_secondary", pop, sex, "count", int(x), "persons",
                              "Table 9.43"))
    # 9.142 WASSCE May/June / 9.143 NECO SSCE Jun/July: % with 5 credits and
    # above incl. English and Mathematics, by sex (no both-sexes rate printed).
    exam_texts = [pdf_page for pdf_page in _exam_texts(local_path)]
    for tab, exam, label_rx in (
            ("9.142", "WASSCE (May/June)", r"^May/June (20\d\d)$"),
            ("9.143", "NECO SSCE (Jun/July)", r"^Jun/July (20\d\d)$")):
        got = [(l, v) for l, v in N.rows(N.table_lines(exam_texts, rf"^TABLE {re.escape(tab)}:", r"^(Source|TABLE)"), 10)
               if re.match(label_rx, l)]
        if not got:
            raise ValueError(f"{tab}: no rows")
        for lab, v in got:
            yr = re.match(label_rx, lab).group(1)
            sat_m, sat_f, pm, pf = v[0], v[1], v[8], v[9]
            for sex, num, den, pct in (("male", v[6], sat_m, pm), ("female", v[7], sat_f, pf)):
                if abs(100 * num / den - pct) > 0.06:
                    continue    # the printed % does not recompute from its own counts -> withheld
                out.append(N.rec(SURVEY, "admin", yr, lab, "exam_pass_rate", "upper_secondary",
                                 f"Candidates sitting the {exam}", sex, "Total", "Total", "rate", pct,
                                 "percent", f"Table {tab}",
                                 category=f"{exam}: 5 credits and above including English and Mathematics",
                                 freq="annual"))
    return pd.DataFrame(out)


def _exam_texts(local_path):
    with pdfplumber.open(local_path) as pdf:
        return [pdf.pages[i].extract_text() or "" for i in range(395, 402)]


PARSERS = {"nigeria_abstract_2019_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Nigeria/nigeria_annual_abstract_2019.pdf"
CHECKS = {
    ("enrolment", "primary", "Pupils enrolled in public and private primary schools", "total", "Total", "2013"): 25801197,
    ("enrolment", "lower_secondary", "Students enrolled in junior secondary schools", "female", "Total", "2015"): 2745441,
    ("enrolment", "upper_secondary", "Students enrolled in senior secondary schools", "total", "Total", "2014"): 4935739,
    ("gross_enrolment_ratio", "primary", "Population aged 6-11", "total", "Total", "2014"): 87.72,
    ("pupil_teacher_ratio", "lower_secondary", "Students per teacher, public junior secondary schools",
     "total", "Total", "2013"): 28.6,
    ("exam_pass_rate", "upper_secondary", "Candidates sitting the WASSCE (May/June)", "female",
     "WASSCE (May/June): 5 credits and above including English and Mathematics", "2017"): 59.47,
    ("exam_pass_rate", "upper_secondary", "Candidates sitting the NECO SSCE (Jun/July)", "male",
     "NECO SSCE (Jun/July): 5 credits and above including English and Mathematics", "2014"): 43.73,
}
