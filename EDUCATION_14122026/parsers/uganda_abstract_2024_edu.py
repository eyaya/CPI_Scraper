"""UBOS Statistical Abstract 2024, chapter 13.1 Education -> education rows.

Same PDF the poverty indicator retains (indicators/poverty/source_data/Uganda/
UBOS_Statistical_Abstract_2024.pdf), read in place. UBOS publishes the tables;
their source line is the Ministry of Education and Sports' Annual School
Census (NSO-published: data_owner nso, survey_type admin). School years are
calendar years (period = year).

Read (national, 2013-2017 unless noted):
  13.1  pre-primary GER, NER, pupil-teacher ratio, enrolment total/male/female
  13.2  primary GER and pupil-teacher ratio
  13.3  primary enrolment, Total row (exact counts; 13.2's "('000)" line skipped)
  13.7  P.7 completion rate and transition rate to S.1, boys/girls/total
  13.9  secondary GER, NER, student-teacher ratio
  13.10 secondary enrolment, Total column (exact)
  13.14 S.4 completion rate and transition rate to S.5, boys/girls/total
  13.20 tertiary enrolment (all institutions; universities), males/females/
        total, 2013-2016 (the "Percentage in 2016" column skipped)
  13.21 BTVET enrolment, male/female/total
Added 2026-12-12: pupils per classroom (13.1 -- classrooms in use only, per
its footnote -- 13.2, 13.9), and UNEB pass rates: PLE 2023 (13.6, male /
female / total as printed, total "88") and UCE 2022 and 2023 (13.13).
NOT READ: 13.22 literacy (a compilation of different surveys whose 2024 rows
are mis-set in the PDF -- "2024 74" under MALE contradicts the text's 81%; the
UNHS reports are read directly instead), classroom/stance ratios, sitting
space, teacher qualifications, examination results, orphans.
"""
from __future__ import annotations

import pdfplumber
import pandas as pd

from indicators.education.parsers import _eaf_edu as E

SURVEY = "Uganda Education Statistics (UBOS Statistical Abstract)"
_YRS = (2013, 2014, 2015, 2016, 2017)
POP = {
    "ger_pre": "Pre-primary school-age population (3-5)",
    "ger_pri": "Primary school-age population (6-12)",
    "ger_sec": "Secondary school-age population (13-18)",
    "ptr_pre": "Pupils per teacher, pre-primary",
    "ptr_pri": "Pupils per teacher, primary",
    "ptr_sec": "Students per teacher, secondary",
    "enr_pre": "Pupils enrolled in pre-primary schools",
    "enr_pri": "Pupils enrolled in primary schools",
    "enr_sec": "Students enrolled in secondary schools",
    "cr_p7": "P.7 completion (pupils in P.7 less repeaters per population of official graduation age)",
    "tr_s1": "Transition from P.7 to S.1",
    "cr_s4": "S.4 completion (students in S.4 per population of official completion age, 16)",
    "tr_s5": "Transition from S.4 to S.5",
    "enr_ter": "Students enrolled in all tertiary institutions",
    "enr_uni": "Students enrolled in universities",
    "enr_tvet": "Students enrolled in BTVET institutions",
    "pcr_pre": "Pupils per classroom in use, pre-primary",
    "pcr_pri": "Pupils per classroom, primary",
    "pcr_sec": "Students per classroom, secondary",
    "gir_pri": "Population of official primary school entry age (6)",
    "ple": "Candidates sitting the PLE",
    "uce": "Candidates sitting the UCE",
}
EXAM = {"ple": "Primary Leaving Examination (PLE)", "uce": "Uganda Certificate of Education (UCE)"}
_SEX = {"Male": "male", "Males": "male", "Boys": "male", "Female": "female",
        "Females": "female", "Girls": "female", "Total": "total"}


def parse(local_path: str) -> pd.DataFrame:
    with pdfplumber.open(local_path) as pdf:
        texts = [pdf.pages[i].extract_text() or "" for i in range(195, 225)]
    rows = []

    def put(topic, level, pkey, sex, vals, measure, unit, tab, years=_YRS):
        if len([v for v in vals if v is not None]) == 0:
            raise ValueError(f"{tab} {pkey}: no values")
        for y, v in zip(years, vals):
            if v is not None:
                rows.append(E.rec(SURVEY, topic, level, POP[pkey], sex, y, y, measure, v, unit, tab))

    t = E.table(texts, r"^Table 13\.1 Trends of selected Pre-Primary")
    put("gross_enrolment_ratio", "pre_primary", "ger_pre", "total", E.row(t, "Gross Enrolment Rate"), "rate", "percent", "Table 13.1")
    put("net_enrolment_ratio", "pre_primary", "ger_pre", "total", E.row(t, "Net Enrolment Rate"), "rate", "percent", "Table 13.1")
    put("pupil_teacher_ratio", "pre_primary", "ptr_pre", "total", E.row(t, "Pupil Teacher Ratio"), "ratio", "ratio", "Table 13.1")
    put("pupils_per_classroom", "pre_primary", "pcr_pre", "total", E.row(t, r"Pupil Classroom Ratio\*"), "ratio", "ratio", "Table 13.1")
    i = E.index(t, r"^Enrolment ")
    enr = E.row(t, "Enrolment", i, i + 1)
    m, f = E.row(t, "Male", i, i + 3), E.row(t, "Female", i, i + 3)
    if any(a + b != c for a, b, c in zip(m, f, enr)):
        raise ValueError("13.1 male + female != enrolment")
    for sex, v in (("total", enr), ("male", m), ("female", f)):
        put("enrolment", "pre_primary", "enr_pre", sex, v, "count", "persons", "Table 13.1")

    t = E.table(texts, r"^Table 13\.2: Key Primary Education Indicators")
    put("gross_enrolment_ratio", "primary", "ger_pri", "total", E.row(t, "Gross Enrolment Ratio"), "rate", "percent", "Table 13.2")
    put("pupil_teacher_ratio", "primary", "ptr_pri", "total", E.row(t, "Pupil Teacher Ratio"), "ratio", "ratio", "Table 13.2")
    put("pupils_per_classroom", "primary", "pcr_pri", "total", E.row(t, "Pupil Classroom Ratio"), "ratio", "ratio", "Table 13.2")
    t = E.table(texts, r"^Table 13\.3: Primary School Enrolment by class")
    put("enrolment", "primary", "enr_pri", "total", E.row(t, "Total"), "count", "persons", "Table 13.3")

    t = E.table(texts, r"^Table 13\.7: P\.7 completion")
    j = E.index(t, r"^Transition rate to S1")
    for lab in ("Boys", "Girls", "Total"):
        put("completion_rate", "primary", "cr_p7", _SEX[lab], E.row(t, lab, 0, j), "rate", "percent", "Table 13.7")
        put("transition_rate", "primary", "tr_s1", _SEX[lab], E.row(t, lab, j), "rate", "percent", "Table 13.7")

    t = E.table(texts, r"^Table 13\.9: Selected Secondary School Education Indicators")
    put("gross_enrolment_ratio", "secondary", "ger_sec", "total", E.row(t, "Gross Enrolment rate"), "rate", "percent", "Table 13.9")
    put("net_enrolment_ratio", "secondary", "ger_sec", "total", E.row(t, "Net Enrolment Ratio"), "rate", "percent", "Table 13.9")
    put("pupil_teacher_ratio", "secondary", "ptr_sec", "total", E.row(t, "Student Teacher Ratio"), "ratio", "ratio", "Table 13.9")
    put("pupils_per_classroom", "secondary", "pcr_sec", "total", E.row(t, "Student Classroom Ratio"), "ratio", "ratio", "Table 13.9")
    t = E.table(texts, r"^Table 13\.10: Secondary School Enrolment by Class")
    for y in _YRS:
        line = next(l for l in t if l.startswith(f"{y} "))
        _, v = E.split(line)
        if sum(v[1:-1]) != v[-1]:
            raise ValueError(f"13.10 {y}: classes do not sum to total")
        rows.append(E.rec(SURVEY, "enrolment", "secondary", POP["enr_sec"], "total", y, y,
                          "count", v[-1], "persons", "Table 13.10"))

    t = E.table(texts, r"^Table 13\.14: S\.4 completion")
    j = E.index(t, r"^Transition rate to S5")
    for lab in ("Boys", "Girls", "Total"):
        put("completion_rate", "lower_secondary", "cr_s4", _SEX[lab], E.row(t, lab, 0, j), "rate", "percent", "Table 13.14")
        put("transition_rate", "lower_secondary", "tr_s5", _SEX[lab], E.row(t, lab, j), "rate", "percent", "Table 13.14")

    t = E.table(texts, r"^Table 13\.20: Tertiary Enrolment by Sex")
    j = E.index(t, r"^Universities")
    for lab in ("Males", "Females", "Total"):
        put("enrolment", "tertiary", "enr_ter", _SEX[lab], E.row(t, lab, 0, j)[:4], "count", "persons",
            "Table 13.20", years=_YRS[:4])
        put("enrolment", "tertiary", "enr_uni", _SEX[lab], E.row(t, lab, j)[:4], "count", "persons",
            "Table 13.20", years=_YRS[:4])
    t = E.table(texts, r"^Table 13\.21: Number of BTVET")
    j = E.index(t, r"^Enrolment by Sex")
    for lab in ("Male", "Female", "Total"):
        put("enrolment", "tvet", "enr_tvet", _SEX[lab], E.row(t, lab, j), "count", "persons", "Table 13.21")
    # examination pass rates (UNEB, published in the abstract)
    def exam(key, level, year, sexvals, tab):
        for sex, v in sexvals:
            rows.append(E.rec(SURVEY, "exam_pass_rate", level, POP[key], sex, year, year, "rate", v,
                              "percent", tab, category=EXAM[key]))

    t = E.table(texts, r"^Table 13\.6: Primary Leaving Examination indicators")
    lab, v = E.split(next(l for l in t if l.startswith("Pass Rate")))
    vals = [x for x in v if x is not None]
    if len(vals) != 3:
        raise ValueError(f"13.6 pass rate: {v}")
    exam("ple", "primary", 2023, zip(("male", "female", "total"), vals), "Table 13.6")
    t = E.table(texts, r"^Table 13\.13: Uganda Certificate of Education \(UCE\) results")
    _, v = E.split(next(l for l in t if l.startswith("Pass Rate")))
    if len(v) != 6:
        raise ValueError(f"13.13 pass rate: {v}")
    exam("uce", "lower_secondary", 2022, zip(("male", "female", "total"), v[:3]), "Table 13.13")
    exam("uce", "lower_secondary", 2023, zip(("male", "female", "total"), v[3:]), "Table 13.13")
    return pd.DataFrame(rows)


PARSERS = {"uganda_abstract_2024_edu": parse}
SOURCE_FILE = "indicators/poverty/source_data/Uganda/UBOS_Statistical_Abstract_2024.pdf"
CHECKS = {
    ("gross_enrolment_ratio", "primary", POP["ger_pri"], "total", "Total", "2013"): 113,
    ("net_enrolment_ratio", "pre_primary", POP["ger_pre"], "total", "Total", "2017"): 9.1,
    ("enrolment", "primary", POP["enr_pri"], "total", "Total", "2017"): 8840589,
    ("enrolment", "secondary", POP["enr_sec"], "total", "Total", "2016"): 1457277,
    ("completion_rate", "primary", POP["cr_p7"], "female", "Total", "2015"): 63.3,
    ("transition_rate", "lower_secondary", POP["tr_s5"], "total", "Total", "2017"): 24.8,
    ("enrolment", "tertiary", POP["enr_ter"], "total", "Total", "2016"): 258866,
    ("pupils_per_classroom", "primary", POP["pcr_pri"], "total", "Total", "2015"): 63,
    ("pupils_per_classroom", "secondary", POP["pcr_sec"], "total", "Total", "2017"): 49,
    ("exam_pass_rate", "primary", POP["ple"], "female", EXAM["ple"], "2023"): 88.0,
    ("exam_pass_rate", "lower_secondary", POP["uce"], "total", EXAM["uce"], "2022"): 95.5,
}
