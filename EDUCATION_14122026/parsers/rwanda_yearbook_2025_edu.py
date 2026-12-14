"""Rwanda NISR Statistical Yearbook 2025, chapter 4 Education -> education
rows (the latest edition: all its years are kept). See _rw_syb.

  4.3-4.7, 4.9  enrolment by sex: pre-primary, primary, lower secondary,
                general & professional upper secondary, TVET levels 1-5,
                higher education institutions (2017 .. 2023/24; HEIs
                2016/17 .. 2023/24)
  4.26-4.28     GER / NER primary (ages 6-11), secondary (12-17), higher
                education GER (18-22), by sex, 2021/22 .. 2023/24
  4.29          gender parity indices (NER pre-primary .. upper secondary,
                TVET enrolment, higher-education GER)
  4.30 / 4.31   proportion of a P1 cohort reaching S6 within 12 years / P6
                within 6 years, by sex (period = the cohort's last year)
  4.32-4.36     promotion, repetition, dropout rates: national average,
                primary, secondary, lower and upper secondary, by sex,
                2017/18 .. 2022/23
  4.37-4.42     national examination pass rates by sex: P6, S3, upper
                secondary (all), general upper secondary S6, TTC Y3, TVET L5
                (2017 .. 2024; no exams in 2020)
Checks: male + female = total on every enrolment and exam count; an exam
year whose sexes do not sum to its printed totals, or whose printed rate
differs from its own passed / sat by more than 0.15 points, is WITHHELD
(all three sexes) and named in WITHHELD.
NOT READ: status cuts (public / government-subsidised / private), ECD
counts (Table 4.2 mixes ECD centres with non-formal settings across years),
students per 100,000 inhabitants (not a schema topic), learning areas,
graduates, schools, staff.
"""
from __future__ import annotations

import pandas as pd

from indicators.education.parsers import _rw_syb as Y

POP = {
    "pre": "Pupils enrolled in pre-primary schools",
    "pri": "Pupils enrolled in primary schools",
    "ls": "Students enrolled in lower secondary schools",
    "us": "Students enrolled in general and professional upper secondary schools",
    "tvet": "Trainees enrolled in TVET schools (levels 1-5)",
    "hei": "Students enrolled in higher education institutions",
    "ger_pri611": "Primary school-age population (6-11)",
    "ger_sec1217": "Secondary school-age population (12-17)",
    "ger_hei1822": "Population aged 18-22 (higher education)",
    "surv_p6": "P1 entrants reaching P6 within 6 years",
    "surv_s6": "P1 entrants reaching S6 within 12 years",
    "flow_all": "Pupils and students, national average (primary and secondary)",
    "flow_pri": "Pupils enrolled in primary schools (flow rates)",
    "flow_sec": "Students enrolled in secondary schools (flow rates)",
    "flow_ls": "Students enrolled in lower secondary schools (flow rates)",
    "flow_us": "Students enrolled in upper secondary schools (flow rates)",
}
EXAMS = (  # title regex, exam name as printed, level
    (r"^Table 4\.37: National examination results for Primary \(P6\)", "Primary national examination (P6)", "primary"),
    (r"^Table 4\. ?38: National examination results for lower secondary \(S3\)", "Lower secondary national examination (S3)", "lower_secondary"),
    (r"^Table 4\.39: Upper secondary national examination results", "Upper secondary national examination", "upper_secondary"),
    (r"^Table 4\.40: General upper secondary national examination results \(S6\)", "General upper secondary national examination (S6)", "upper_secondary"),
    (r"^Table 4\.41: National examination results in TTCs \(Y3\)", "TTC national examination (Y3)", "post_secondary"),
    (r"^Table 4\.42: National examination results in TVET\(L5\)", "TVET national examination (L5)", "tvet"),
)
_SEXES = ("total", "male", "female")


def exam_rows(tx, title, name, level, table, keep=lambda y: True, withheld=None):
    t = Y.tbl(tx, title)
    yrs = Y.years(t)
    n = len(yrs)
    sat = Y.sexrows(t, r"^Sat for exams", n)
    pas = Y.sexrows(t, r"^Passed the exams?", n, sat[3])
    rate = Y.sexrows(t, r"^National exams pass rate", n, pas[3])
    out = []
    for j, y in enumerate(yrs):
        if not keep(y):
            continue
        ok = sat[1][j] + sat[2][j] == sat[0][j] and pas[1][j] + pas[2][j] == pas[0][j]
        ok = ok and all(abs(pas[k][j] / sat[k][j] * 100 - rate[k][j]) <= 0.15 for k in range(3))
        if not ok:
            if withheld is not None:
                withheld.append(f"{name} {y}")
            continue
        for k, sex in enumerate(_SEXES):
            out.append(Y.rec("exam_pass_rate", level, f"Candidates sitting the {name}", sex, y, rate[k][j],
                             "rate", "percent", table, category=name))
    return out


WITHHELD: list = []


def parse(local_path: str) -> pd.DataFrame:
    tx = Y.texts(local_path, 38, 60)
    rows = []
    # enrolment by sex
    for tab, title, total_re, key, level in (
            ("Table 4.3", r"^Table 4\.3: Number of preprimary pupil", r"^Total pupils", "pre", "pre_primary"),
            ("Table 4.4", r"^Table 4\.4: Primary school pupils by school status", r"^Total primary pupils", "pri", "primary"),
            ("Table 4.5", r"^Table 4\.5: Number of lower secondary students", r"^Total Lower", "ls", "lower_secondary"),
            ("Table 4.6", r"^Table 4\.6: Number of general and professional upper secondary", r"^Total Students", "us", "upper_secondary"),
            ("Table 4.7", r"^Table 4\.7: Total TVET trainees", r"^Total trainees", "tvet", "tvet"),
            ("Table 4.9", r"^Table 4\.9: Higher education Institution students", r"^Total number of students", "hei", "tertiary")):
        t = Y.tbl(tx, title)
        yrs = Y.years(t)
        tot, m, f, _ = Y.sexrows(t, total_re, len(yrs))
        for j, y in enumerate(yrs):
            if m[j] + f[j] != tot[j]:
                raise ValueError(f"{tab} {y}: male + female != total")
            for sex, v in (("total", tot[j]), ("male", m[j]), ("female", f[j])):
                rows.append(Y.rec("enrolment", level, POP[key], sex, y, v, "count", "persons", tab))
    # GER / NER
    for tab, title, key, level, specs in (
            ("Table 4.26", r"^Table 4\.26: Primary Gross and Net enrollment rate", "ger_pri611", "primary",
             (("gross_enrolment_ratio", r"^Gross Enrollment Rate", "GER Male", "GER Female"),
              ("net_enrolment_ratio", r"^Net Enrollment Rate", "NER Male", "NER Female"))),
            ("Table 4.27", r"^Table 4\.27: Secondary Gross and Net enrollment rate", "ger_sec1217", "secondary",
             (("gross_enrolment_ratio", r"^Gross Enrollment Rate", "GER Male", "GER Female"),
              ("net_enrolment_ratio", r"^Net Enrollment Rate", "NER Male", "NER Female"))),
            ("Table 4.28", r"^Table 4\.28: Higher education GER", "ger_hei1822", "tertiary",
             (("gross_enrolment_ratio", r"^Gross enrollment rate in HEIs", "Male", "Female"),))):
        t = Y.tbl(tx, title)
        yrs = Y.years(t)
        for topic, tot_re, mlab, flab in specs:
            i = Y.E.index(t, tot_re)
            tot = Y.E.split(t[i])[1]
            m, f = Y.E.row(t, mlab, i + 1), Y.E.row(t, flab, i + 1)
            for vals, sex in ((tot, "total"), (m, "male"), (f, "female")):
                if len(vals) != len(yrs):
                    raise ValueError(f"{tab} {topic} {sex}: {vals}")
                for y, v in zip(yrs, vals):
                    rows.append(Y.rec(topic, level, POP[key], sex, y, v, "rate", "percent", tab))
    # gender parity indices
    t = Y.tbl(tx, r"^Table 4\.29: Gender parity index in enrollment")
    yrs = Y.years(t)
    for lab, level in (("GPI in NER at Pre-primary", "pre_primary"), ("GPI in NER at Primary", "primary"),
                       ("GPI in NER at Lower Secondary", "lower_secondary"),
                       ("GPI in NER at Upper Secondary", "upper_secondary"),
                       ("GPI in TVET enrollment", "tvet"), ("GPI in GER at Higher Education", "tertiary")):
        v = Y.E.row(t, lab)
        if len(v) != len(yrs):
            raise ValueError(f"4.29 {lab}: {v}")
        for y, x in zip(yrs, v):
            rows.append(Y.rec("gender_parity_index", level, lab, "total", y, x, "index", "index", "Table 4.29"))
    # cohort survival
    ends = ("2017", "2018", "2019", "2020/21", "2021/22", "2022/23", "2023/24")
    for tab, title, key, level in (("Table 4.30", r"^Table 4\.30: Proportion of P1 students who reach S6", "surv_s6", "secondary"),
                                   ("Table 4.31", r"^Table 4\.31: Proportion of P1 students who reach P6", "surv_p6", "primary")):
        t = Y.tbl(tx, title)
        tot, m, f, _ = Y.sexrows(t, r"^Proportion", len(ends))
        for vals, sex in ((tot, "total"), (m, "male"), (f, "female")):
            for y, v in zip(ends, vals):
                rows.append(Y.rec("survival_rate", level, POP[key], sex, y, v, "rate", "percent", tab))
    # promotion / repetition / dropout
    for tab, title, key, level in (
            ("Table 4.32", r"^Table 4\.32: National average for Promotion", "flow_all", "all"),
            ("Table 4.33", r"^Table 4\.33: Promotion, repetition, and dropout rate in primary", "flow_pri", "primary"),
            ("Table 4.34", r"^Table 4\.34: Promotion, repetition, and dropout rate in secondary", "flow_sec", "secondary"),
            ("Table 4.35", r"^Table 4\.35: Promotion, repetition, and dropout rate in lower", "flow_ls", "lower_secondary"),
            ("Table 4.36", r"^Table 4\.36: Promotion, repetition, and dropout rate in upper", "flow_us", "upper_secondary")):
        t = Y.tbl(tx, title)
        yrs = Y.years(t)
        for topic, lab in (("promotion_rate", r"^Promotion rate"), ("repetition_rate", r"^Repetition Rate"),
                           ("dropout_rate", r"^Dropout Rate")):
            tot, m, f, _ = Y.sexrows(t, lab, len(yrs))
            for vals, sex in ((tot, "total"), (m, "male"), (f, "female")):
                for y, v in zip(yrs, vals):
                    rows.append(Y.rec(topic, level, POP[key], sex, y, v, "rate", "percent", tab))
    # national examinations
    WITHHELD.clear()
    for title, name, level in EXAMS:
        rows += exam_rows(tx, title, name, level, "Table " + title.split("Table ")[1][:5].replace(" ", ""),
                          withheld=WITHHELD)
    return pd.DataFrame(rows)


PARSERS = {"rwanda_yearbook_2025_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Rwanda/rwanda_statistical_yearbook_2025.pdf"
CHECKS = {
    ("enrolment", "primary", POP["pri"], "total", "Total", "2023"): 3006709,
    ("enrolment", "pre_primary", POP["pre"], "female", "Total", "2017"): 111973,
    ("enrolment", "tertiary", POP["hei"], "total", "Total", "2016"): 91193,
    ("net_enrolment_ratio", "primary", POP["ger_pri611"], "total", "Total", "2023"): 95.0,
    ("gross_enrolment_ratio", "secondary", POP["ger_sec1217"], "female", "Total", "2022"): 48.1,
    ("dropout_rate", "primary", POP["flow_pri"], "total", "Total", "2019"): 9.5,
    ("survival_rate", "primary", POP["surv_p6"], "total", "Total", "2023"): 42.7,
    ("exam_pass_rate", "primary", "Candidates sitting the Primary national examination (P6)", "total",
     "Primary national examination (P6)", "2024"): 96.8,
    ("gender_parity_index", "tvet", "GPI in TVET enrollment", "total", "Total", "2019"): 0.79,
}
