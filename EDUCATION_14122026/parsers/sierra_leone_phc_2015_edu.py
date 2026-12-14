"""Sierra Leone 2015 Population and Housing Census, Thematic Report on
Education and Literacy (Statistics Sierra Leone) -> education rows.
Census 2015 -> period 2015, survey_type census, NSO's own file.

Read (national, by sex, place of residence and region; one figure per line):
  Table 3.6   pre-primary NER and GPI;
  Tables 3.10 / 3.12  primary GER / NER and GPI;
  Tables 3.17 / 3.19  junior secondary (JSS) GER / NER and GPI;
  Tables 3.21 / 3.23  senior secondary (SSS) GER / NER and GPI;
  Table 4.2   percentage literate by sex, residence and region (the
              percentages; the literate head-counts are not a schema quantity).
Each by-sex / residence / region block is one column of the printed table:
Male / Female carry the sex, Rural / Urban the residence, the four regions a
region cut, Total the national figure; GPI goes to gender_parity_index.
WITHHELD: the enrolment COUNTS -- Table 3.8 (1,223,307 primary pupils, P1
162,706) and Table 3.9 (1,305,349, P1 244,748) contradict each other.
NOT READ: the district tables (3.5, 3.7, 3.11 ...), Table 3.4 (pre-primary
GER by single age), attainment (chapter 5).
"""
from __future__ import annotations

import re

import pdfplumber
import pandas as pd

SURVEY = "Sierra Leone PHC 2015"
# Narrative columns are interleaved with the table on the same text line
# ("... at the official age. The Northern Male 63.6"), so a label + figure is
# looked for ANYWHERE on the line, the figure followed by a space or line end.
_LAB = re.compile(r"(?:^|\s)(Male|Female|GPI|Rural|Urban|Eastern|Northern|Southern|Western|Total)"
                  r"\s+(\d+(?:\.\d+)?)(?=\s|$)")
_TABLES = (
    ("3.6", "net_enrolment_ratio", "pre_primary", "pre-primary"),
    ("3.10", "gross_enrolment_ratio", "primary", "primary"),
    ("3.12", "net_enrolment_ratio", "primary", "primary"),
    ("3.17", "gross_enrolment_ratio", "lower_secondary", "junior secondary"),
    ("3.19", "net_enrolment_ratio", "lower_secondary", "junior secondary"),
    ("3.21", "gross_enrolment_ratio", "upper_secondary", "senior secondary"),
    ("3.23", "net_enrolment_ratio", "upper_secondary", "senior secondary"),
)
_REG = ("Eastern", "Northern", "Southern", "Western")


def _rec(topic, level, pop, sex, label, measure, value, unit, table):
    if label in ("Rural", "Urban"):
        br, bl, ch, loc, geo = "residence", "Place of residence", label, label.lower(), "Total country"
    elif label in _REG:
        br, bl, ch, loc, geo = "region", "Region", f"{label} Region", "all", f"{label} Region"
    else:
        br, bl, ch, loc, geo = "total", "Total", "Total", "all", "Total country"
    return {
        "survey": SURVEY, "survey_type": "census", "data_owner": "nso",
        "topic": topic, "level": level, "category": "Total", "population": pop,
        "sex": sex, "age_group": "Total", "breakdown": br, "breakdown_label": bl,
        "characteristic": ch, "geography": geo, "locality": loc,
        "period": "2015", "reference_period": "2015", "frequency": "ad_hoc",
        "measure": measure, "value": value, "unit": unit,
        "base_n": "", "flag": "", "table_ref": f"Table {table}", "series_code": "",
    }


def _start(lines, n):
    for i, l in enumerate(lines):
        # titles can sit mid-line after a section heading ("3.6.1 Junior
        # secondary school Table 3.17 JSS GER ..."); the contents page (" | 30")
        # and narrative ("Table 3.4 shows ...") are skipped.
        if re.search(rf"Table {re.escape(n)} [A-Z]", l) and "|" not in l and "shows" not in l:
            return i
    raise ValueError(f"Table {n} not found")


def parse(local_path: str) -> pd.DataFrame:
    with pdfplumber.open(local_path) as pdf:
        lines = [l.strip() for p in pdf.pages for l in (p.extract_text() or "").splitlines()]
    out = []
    for n, topic, level, lvl in _TABLES:
        i = _start(lines, n)
        got = {}
        for l in lines[i + 1:i + 60]:
            m = _LAB.search(l)
            if m and m.group(1) not in got:
                got[m.group(1)] = float(m.group(2))
                if m.group(1) == "Total":
                    break
        need = {"Male", "Female", "GPI", "Rural", "Urban", "Total", *_REG}
        if need - set(got):
            raise ValueError(f"Table {n}: missing {sorted(need - set(got))}")
        if not min(got["Male"], got["Female"]) - 0.05 <= got["Total"] <= max(got["Male"], got["Female"]) + 0.05:
            raise ValueError(f"Table {n}: Total {got['Total']} outside Male / Female")
        pop = f"Population of official {lvl} school age"
        for lab in ("Male", "Female"):
            out.append(_rec(topic, level, pop, lab.lower(), "Total", "rate", got[lab], "percent", n))
        for lab in ("Rural", "Urban", *_REG, "Total"):
            out.append(_rec(topic, level, pop, "total", lab, "rate", got[lab], "percent", n))
        out.append(_rec("gender_parity_index", level, f"Ratio of female to male {topic.replace('_', ' ')}, {lvl}",
                        "total", "Total", "index", got["GPI"], "index", n))
    # Table 4.2 literacy
    i = _start(lines, "4.2")
    rx = re.compile(r"^(Rural|Urban|Eastern|Northern|Southern|Western|Total)\s+((?:[\d,]+\s+\d+\.\d\s*){3})$")
    seen = set()
    for l in lines[i + 1:i + 30]:
        m = rx.match(l)
        if not m or m.group(1) in seen:
            continue
        seen.add(m.group(1))
        v = m.group(2).split()
        for sex, pct in (("male", v[1]), ("female", v[3]), ("total", v[5])):
            out.append(_rec("literacy_rate", "all", "Population aged 10 years and above", sex, m.group(1),
                            "rate", float(pct), "percent", "4.2"))
        if m.group(1) == "Total":
            break
    if seen != {"Rural", "Urban", "Total", *_REG}:
        raise ValueError(f"Table 4.2 rows {sorted(seen)}")
    return pd.DataFrame(out)


PARSERS = {"sierra_leone_phc_2015_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Sierra_Leone/sierra_leone_phc_2015_education_literacy.pdf"
CHECKS = {
    ("gross_enrolment_ratio", "primary", "Population of official primary school age", "total", "Total"): 105.5,
    ("net_enrolment_ratio", "pre_primary", "Population of official pre-primary school age", "female", "Total"): 21.6,
    ("literacy_rate", "all", "Population aged 10 years and above", "total", "Total"): 51.4,
}
