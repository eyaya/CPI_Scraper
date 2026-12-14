"""Nigeria National Literacy Survey 2010 (NBS with the National Commission for
Mass Literacy, Adult and Non-Formal Education) -> education rows.
NBS-implemented survey: survey_type household_survey, data_owner nso.

Read:
  Table 3.2  children 6-14 who never attended school: estimated number and
             percentage, by sex, Overall / Urban / Rural (school_attendance,
             category "Never attended");
  Table 3.3  drop-out among children 6-14: the drop-out RATE (the magnitude, a
             count of drop-outs, is not a schema quantity), by sex,
             Overall / Urban / Rural;
  Tables 3.4-3.7  youth (15-24) and adult (15+) literacy rate in English and in
             any language, by sex (3.4 / 3.6) and by residence (3.5 / 3.7);
  Tables 3.8-3.9  youth / adult literacy rate by state (both sexes).
The narrative text quotes urban / rural adult rates (69.4 / 38.5 English,
73.6 / 49.5 any language) that disagree with Table 3.7 itself; the TABLES are
read (they agree with each other and with the overall rate), the text is not.
Checks: the Overall rows of 3.4 and 3.5 (and 3.6 / 3.7, 3.8 / 3.9) agree.
"""
from __future__ import annotations

import pdfplumber
import pandas as pd

from indicators.education.parsers import _ng_edu as N

SURVEY = "Nigeria National Literacy Survey 2010"
_LIT = {"YOUTH": ("Population aged 15-24", "15-24"), "ADULT": ("Population aged 15 and over", "15+")}
_LANG = {"ENGLISH": "literate in English", "ANY LANGUAGE": "literate in any language"}


def _r(*a, **k):
    return N.rec(SURVEY, "household_survey", "2010", "2010", *a, **k)


def parse(local_path: str) -> pd.DataFrame:
    with pdfplumber.open(local_path) as pdf:
        texts = [p.extract_text() or "" for p in pdf.pages[14:25]]
    out = []
    # 3.2 never attended; 3.3 drop-out
    for tab, rx, topic, cat, pop in (
            ("Table 3.2", r"^Table 3\.2:", "school_attendance", "Never attended",
             "Children aged 6-14"),
            ("Table 3.3", r"^Table 3\.3:", "dropout_rate", "Total",
             "Children aged 6-14 attending school")):
        rws = N.rows(N.table_lines(texts, rx, r"^(Table \d|3\.\d|Magnitude of Drop out:|National Literacy)"), 6)
        if [l for l, _ in rws] != ["Overall", "Urban", "Rural"]:
            raise ValueError(f"{tab}: rows {rws}")
        for lab, v in rws:
            for k, sex in enumerate(("male", "female", "total")):
                if topic == "school_attendance":   # the magnitude of drop-out is not emitted
                    out.append(_r(topic, "all", pop, sex, "6-14", lab, "count", int(v[k]), "persons",
                                  tab, category=cat))
                out.append(_r(topic, "all", pop, sex, "6-14", lab, "share" if topic != "dropout_rate"
                              else "rate", v[3 + k], "percent", tab, category=cat))
    # 3.4-3.7 by sex and by residence
    for who, t_sex, t_res in (("YOUTH", "3.4", "3.5"), ("ADULT", "3.6", "3.7")):
        pop0, age = _LIT[who]
        by_sex = dict(N.rows(N.table_lines(texts, rf"^Table {t_sex}:"), 3))
        by_res = dict(N.rows(N.table_lines(texts, rf"^Table {t_res}:"), 3))
        for lang, tag in _LANG.items():
            if by_sex[lang][2] != by_res[lang][2]:
                raise ValueError(f"{who} {lang}: overall {by_sex[lang][2]} != {by_res[lang][2]}")
            pop = f"{pop0}, {tag}"
            for k, sex in enumerate(("male", "female", "total")):
                out.append(_r("literacy_rate", "all", pop, sex, age, "Overall", "rate",
                              by_sex[lang][k], "percent", f"Table {t_sex}"))
            for k, lab in enumerate(("Urban", "Rural")):
                out.append(_r("literacy_rate", "all", pop, "total", age, lab, "rate",
                              by_res[lang][k], "percent", f"Table {t_res}"))
        # 3.8 / 3.9 by state
        t_st = "3.8" if who == "YOUTH" else "3.9"
        st = N.rows(N.table_lines(texts, rf"^Table {t_st}:"), 2)
        states = [(l, v) for l, v in st if l in N.STATES]
        overall = [v for l, v in st if l == "Overall"]
        if len(states) != 37 or overall != [[by_sex["ENGLISH"][2], by_sex["ANY LANGUAGE"][2]]]:
            raise ValueError(f"Table {t_st}: {len(states)} states, overall {overall}")
        for lab, v in states:
            for k, lang in enumerate(("ENGLISH", "ANY LANGUAGE")):
                out.append(_r("literacy_rate", "all", f"{pop0}, {_LANG[lang]}", "total", age, lab,
                              "rate", v[k], "percent", f"Table {t_st}"))
    return pd.DataFrame(out)


PARSERS = {"nigeria_nls_2010_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Nigeria/nigeria_national_literacy_survey_2010.pdf"
CHECKS = {
    ("literacy_rate", "all", "Population aged 15 and over, literate in any language", "total", "Total"): 71.6,
    ("literacy_rate", "all", "Population aged 15-24, literate in English", "female", "Total"): 71.4,
    ("dropout_rate", "all", "Children aged 6-14 attending school", "total", "Total"): 3.2,
    ("literacy_rate", "all", "Population aged 15-24, literate in any language", "male", "Total"): 89.4,
}
