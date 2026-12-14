"""Ethiopia Ministry of Education, Education Statistics Annual Abstract
(ESAA) 2022/23 (2015 E.C.) -> education rows.

DOCUMENTED EXCEPTION to the NSO rule (user decision 2026-12-10): the
Ethiopian Statistics Service publishes no education statistics; the Ministry
of Education's EMIS abstract is the national source. data_owner
ministry_of_education, survey_type admin. Ethiopian Calendar years are
converted with the Gregorian school year the table itself prints
("2006 E.C. (2013/14)" -> period 2013, reference_period "2013/14").

Read (the two trend tables whose text layer is clean):
  Table 3.7  gross enrolment ratio, grades 1-8 (primary + middle), male /
             female / total, 2013/14 - 2022/23
  Table 4.4  pupil-teacher ratio, secondary (grades 9-12), by region and
             national, 2013/14 - 2022/23 (Sidama and SWEP exist only for the
             last 3 / 2 years and are aligned to the right-most columns)
  Table 3.2 / 3.4 (added 2026-12-12) apparent intake rate (gross intake
             ratio) and net intake rate to grade 1, male / female / total,
             2013/14 - 2022/23 (the NIR exceeds 100 in some years, as printed)
NOT READ: the NER trend (Table 3.11) and the secondary GER / NER tables, whose
text layer is scrambled with chart labels (no OCR, no guessing); single-year
regional tables (a later round).
"""
from __future__ import annotations

import re

import pdfplumber
import pandas as pd

from indicators.education.parsers import _eaf_edu as E

SURVEY = "Ethiopia Education Statistics Annual Abstract (MoE)"
POP_GER = "Population of primary and middle school age (grades 1-8)"
POP_PTR = "Students per teacher, secondary (grades 9-12)"
POP_INT = "Population of official primary school entry age (7)"
_YEARS = list(range(2013, 2023))


def _rec(topic, level, pop, sex, y, v, measure, unit, table, geo="Total country"):
    r = E.rec(SURVEY, topic, level, pop, sex, y, f"{y}/{str(y + 1)[2:]}", measure, v, unit, table,
              geo=geo, blabel="Region")
    r["data_owner"] = "ministry_of_education"
    return r


def parse(local_path: str) -> pd.DataFrame:
    with pdfplumber.open(local_path) as pdf:
        tx = [pdf.pages[i].extract_text() or "" for i in range(22, 60)]
    rows = []
    t = E.table(tx, r"^Table 3\.7 Trend in Gross Enrollment Ratio for Grades 1-8", stop=r"^Chart 3\.7")
    got = {}
    for l in t:
        m = re.match(r"^\d{4} E\.C\. \((\d{4})/(\d{2})\)\s+(.*)$", l)
        if m:
            got[int(m.group(1))] = [float(x) for x in m.group(3).split()]
    if sorted(got) != _YEARS or any(len(v) != 3 for v in got.values()):
        raise ValueError(f"Table 3.7 rows {got}")
    for y, (mv, fv, tv) in got.items():
        for sex, v in (("male", mv), ("female", fv), ("total", tv)):
            rows.append(_rec("gross_enrolment_ratio", "basic", POP_GER, sex, y, v, "rate", "percent", "Table 3.7"))
    # intake to grade 1 (added 2026-12-12): Table 3.2 apparent intake rate (=
    # gross intake ratio) and Table 3.4 net intake rate, male / female / total
    for title, stop, topic, tab in (
            (r"^Table 3\.2 Apparent Intake Rate \(AIR\) Trend", r"^Chart 3\.2", "gross_intake_ratio_first_grade", "Table 3.2"),
            (r"^Table 3\.4 Net Intake Rate \(NIR\) Trend", r"^3\.3 |^Table 3\.5", "net_intake_rate_first_grade", "Table 3.4")):
        t = E.table(tx, title, stop=stop)
        got = {}
        for l in t:
            m = re.match(r"^\d{4} E\.C\. \((\d{4})/(\d{2})\)\s+(.*)$", l)
            if m:
                got[int(m.group(1))] = [float(x) for x in m.group(3).split()]
        if sorted(got) != _YEARS or any(len(v) != 3 for v in got.values()):
            raise ValueError(f"{tab} rows {got}")
        for y, (mv, fv, tv) in got.items():
            for sex, v in (("male", mv), ("female", fv), ("total", tv)):
                rows.append(_rec(topic, "primary", POP_INT, sex, y, v, "rate", "percent", tab))
    t = E.table(tx, r"^Table 4\.4 PTR Trends in Secondary Education by Region", stop=r"^Chart 4\.7")
    n = 0
    for l in t:
        lab, v = E.split(l)
        if not lab or not v or lab in ("Region",) or lab.startswith("("):
            continue
        if len(v) > 10:
            raise ValueError(f"4.4 {lab}: {v}")
        years = _YEARS[-len(v):]
        geo = "Total country" if lab == "National" else lab
        for y, x in zip(years, v):
            rows.append(_rec("pupil_teacher_ratio", "secondary", POP_PTR, "total", y, x, "ratio", "ratio",
                             "Table 4.4", geo=geo))
        n += 1
    if n != 13:
        raise ValueError(f"Table 4.4: {n} rows")
    return pd.DataFrame(rows)


PARSERS = {"ethiopia_esaa_2022_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Ethiopia/ethiopia_esaa_2022_23.pdf"
CHECKS = {
    ("gross_enrolment_ratio", "basic", POP_GER, "total", "Total", "2022"): 96.1,
    ("gross_enrolment_ratio", "basic", POP_GER, "female", "Total", "2013"): 92.4,
    ("pupil_teacher_ratio", "secondary", POP_PTR, "total", "Total", "2018"): 24.2,
    ("gross_intake_ratio_first_grade", "primary", POP_INT, "total", "Total", "2015"): 175.8,
    ("net_intake_rate_first_grade", "primary", POP_INT, "female", "Total", "2020"): 69.0,
}
