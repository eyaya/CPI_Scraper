"""UBOS Statistical Abstract 2013, section 2.2 Education -> education rows.

Same PDF the poverty indicator retains (indicators/poverty/source_data/Uganda/
UBOS_Statistical_Abstract_2013.pdf), read in place. Admin tables cite the
Ministry of Education and Sports (school census); published by UBOS
(data_owner nso, survey_type admin, survey label shared with the 2024
abstract so the years join).

Read:
  2.2.1  primary pupil-teacher ratio, GER, NER, 2007-2010 (the 2011/2012
         columns are blank -- "being verified with MoES"; "('000)" enrolment
         lines skipped); added 2026-12-12: pupils per classroom, gross intake
         ratio and net intake ratio to P.1, 2007-2010
  2.2.6  secondary enrolment (exact), student-teacher ratio, GER, NER,
         2007-2010
  2.2 A  primary enrolment by sex (Total Male / Female / Grand Total),
         2008-2010
  2.2 D  secondary enrolment by sex, 2008-2010 (its Grand Total equals 2.2.6's
         enrolment and is asserted, not emitted twice)
  2.2.8  literacy rate of the population aged 10+, by sex, national /
         residence / region, from three UNHS rounds (2002/03, 2005/06,
         2009/10) -- each its own household-survey round.
"""
from __future__ import annotations

import pdfplumber
import pandas as pd

from indicators.education.parsers import _eaf_edu as E
from indicators.education.parsers.uganda_abstract_2024_edu import POP, SURVEY

_Y4 = (2007, 2008, 2009, 2010)
_Y3 = (2008, 2009, 2010)
_LIT_POP = "Population aged 10 years and above"
_UNHS = (("Uganda UNHS 2002/03", "2002", "2002/03"), ("Uganda UNHS 2005/06", "2005", "2005/06"),
         ("Uganda UNHS 2009/10", "2009", "2009/10"))
_RES = ("Urban", "Rural")
_REG = ("Central Excluding Kampala", "Eastern", "Northern", "Western", "Kampala City")


def parse(local_path: str) -> pd.DataFrame:
    with pdfplumber.open(local_path) as pdf:
        texts = [pdf.pages[i].extract_text() or "" for i in list(range(34, 41)) + list(range(135, 151))]
    rows = []

    def put(topic, level, pkey, sex, vals, years, measure, unit, tab):
        got = [v for v in vals[:len(years)]]
        if len(got) != len(years) or any(v is None for v in got):
            raise ValueError(f"{tab} {pkey} {sex}: {vals}")
        for y, v in zip(years, got):
            rows.append(E.rec(SURVEY, topic, level, POP[pkey], sex, y, y, measure, v, unit, tab))

    t = E.table(texts, r"^Table 2\.2\.1: Trend of Key Primary Education Indicators")
    put("pupil_teacher_ratio", "primary", "ptr_pri", "total", E.row(t, "Pupil Teacher Ratio"), _Y4, "ratio", "ratio", "Table 2.2.1")
    put("gross_enrolment_ratio", "primary", "ger_pri", "total", E.row(t, "Gross Enrolment Ratio"), _Y4, "rate", "percent", "Table 2.2.1")
    put("net_enrolment_ratio", "primary", "ger_pri", "total", E.row(t, "Net Enrolment Ratio"), _Y4, "rate", "percent", "Table 2.2.1")
    put("pupils_per_classroom", "primary", "pcr_pri", "total", E.row(t, "Pupil Classroom Ratio"), _Y4, "ratio", "ratio", "Table 2.2.1")
    put("gross_intake_ratio_first_grade", "primary", "gir_pri", "total", E.row(t, "Gross Intake Ratio"), _Y4, "rate", "percent", "Table 2.2.1")
    put("net_intake_rate_first_grade", "primary", "gir_pri", "total", E.row(t, "Net Intake Ratio"), _Y4, "rate", "percent", "Table 2.2.1")

    t = E.table(texts, r"^Table 2\.2\.6: Trend of Key Secondary")
    sec = E.row(t, "Enrolment")
    put("enrolment", "secondary", "enr_sec", "total", sec, _Y4, "count", "persons", "Table 2.2.6")
    put("pupil_teacher_ratio", "secondary", "ptr_sec", "total", E.row(t, "Student teacher ratio"), _Y4, "ratio", "ratio", "Table 2.2.6")
    put("gross_enrolment_ratio", "secondary", "ger_sec", "total", E.row(t, "Gross Enrolment rate"), _Y4, "rate", "percent", "Table 2.2.6")
    put("net_enrolment_ratio", "secondary", "ger_sec", "total", E.row(t, "Net Enrolment rate"), _Y4, "rate", "percent", "Table 2.2.6")

    # appendix: primary and secondary enrolment by sex
    t = E.table(texts, r"^Table 2\.2 A: Primary School Enrolment by Class and Sex")
    i = E.index(t, r"^Total Male")
    m, f, g = E.row(t, "Total Male", i), E.row(t, "Female", i + 1), E.row(t, "Grand Total", i)
    if any(a + b != c for a, b, c in zip(m, f, g)):
        raise ValueError("2.2 A male + female != grand total")
    for sex, v in (("total", g), ("male", m), ("female", f)):
        put("enrolment", "primary", "enr_pri", sex, v, _Y3, "count", "persons", "Table 2.2 A")
    t = E.table(texts, r"^Table 2\.2 D: Secondary School Enrolment by Class")
    i = E.index(t, r"^Total Male")
    m, f, g = E.row(t, "Total Male", i), E.row(t, "Female", i + 1), E.row(t, "Grand", i)
    if any(a + b != c for a, b, c in zip(m, f, g)) or list(g) != list(sec[1:4]):
        raise ValueError("2.2 D totals disagree with sexes or with Table 2.2.6")
    for sex, v in (("male", m), ("female", f)):
        put("enrolment", "secondary", "enr_sec", sex, v, _Y3, "count", "persons", "Table 2.2 D")

    # literacy, three UNHS rounds
    t = E.table(texts, r"^Table 2\.2\.8 Literacy Rates for Population Aged 10")
    for lab in ("Uganda",) + _RES + _REG:
        v = E.row(t, lab)
        if len(v) != 9:
            raise ValueError(f"2.2.8 {lab}: {v}")
        for r, (survey, per, ref) in enumerate(_UNHS):
            for s, sex in enumerate(("male", "female", "total")):
                kw = {}
                if lab in _RES:
                    kw = dict(breakdown="residence", blabel="Residence", char=lab,
                              locality=lab.lower())
                elif lab in _REG:
                    kw = dict(geo=lab, blabel="Region")
                rows.append(E.rec(survey, "literacy_rate", "all", _LIT_POP, sex, per, ref, "rate",
                                  v[3 * r + s], "percent", "Statistical Abstract 2013, Table 2.2.8",
                                  survey_type="household_survey", age="10+", frequency="ad_hoc", **kw))
    return pd.DataFrame(rows)


PARSERS = {"uganda_abstract_2013_edu": parse}
SOURCE_FILE = "indicators/poverty/source_data/Uganda/UBOS_Statistical_Abstract_2013.pdf"
CHECKS = {
    ("gross_enrolment_ratio", "primary", POP["ger_pri"], "total", "Total", "2009"): 133,
    ("pupil_teacher_ratio", "primary", POP["ptr_pri"], "total", "Total", "2007"): 57,
    ("enrolment", "secondary", POP["enr_sec"], "total", "Total", "2010"): 1225692,
    ("net_enrolment_ratio", "secondary", POP["ger_sec"], "total", "Total", "2008"): 23.5,
    ("enrolment", "primary", POP["enr_pri"], "female", "Total", "2010"): 4195400,
    ("literacy_rate", "all", _LIT_POP, "female", "Total", "2002"): 63,
    ("literacy_rate", "all", _LIT_POP, "total", "Total", "2009"): 73,
    ("gross_intake_ratio_first_grade", "primary", POP["gir_pri"], "total", "Total", "2009"): 168,
    ("net_intake_rate_first_grade", "primary", POP["gir_pri"], "total", "Total", "2010"): 70,
    ("pupils_per_classroom", "primary", POP["pcr_pri"], "total", "Total", "2007"): 72,
}
