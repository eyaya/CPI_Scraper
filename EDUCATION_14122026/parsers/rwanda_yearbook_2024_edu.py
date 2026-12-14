"""Rwanda NISR Statistical Yearbook 2024, chapter 4 Education -> education
rows -- ONLY what the 2025 edition does not print (see _rw_syb):
  4.26 / 4.27 / 4.28  GER / NER under the OLD official age ranges -- primary
        7-12 and secondary 13-18 (2017 .. 2022/23), higher-education GER
        19-23 (2016/17 .. 2022/23), by sex. The same tables' new-range
        columns (6-11 / 12-17 / 18-22, 2021/22 - 2022/23) are re-printed by
        the 2025 edition and are taken from there; here they are only checked
        to equal it.
  4.32-4.36  promotion / repetition / dropout rates for 2016/17 only (later
        years are re-printed -- and partly revised -- by the 2025 edition)
  4.37  P6 national examination pass rate, 2017 only
The S3 / upper-secondary / S6 exam results for 2017 are printed by the 2025
edition too, where they are withheld (sexes do not sum to the totals); they
are not taken from this edition instead.
"""
from __future__ import annotations

import pandas as pd

from indicators.education.parsers import _rw_syb as Y
from indicators.education.parsers.rwanda_yearbook_2025_edu import POP as POP25, exam_rows

POP = dict(POP25)
POP.update({
    "ger_pri712": "Primary school-age population (7-12)",
    "ger_sec1318": "Secondary school-age population (13-18)",
    "ger_hei1923": "Population aged 19-23 (higher education)",
})
# new-range values the 2025 edition prints for 2021/22 and 2022/23 (checked)
_NEW25 = {("Table 4.26", "gross_enrolment_ratio", "total"): [141.5, 141.2],
          ("Table 4.27", "net_enrolment_ratio", "total"): [25.4, 26.4],
          ("Table 4.28", "gross_enrolment_ratio", "total"): [7.1, 8.6]}


def parse(local_path: str) -> pd.DataFrame:
    tx = Y.texts(local_path, 27, 48)
    rows = []
    for tab, title, key, level, specs in (
            ("Table 4.26", r"^Table 4\.26: Primary Gross and Net enrollment rate", "ger_pri712", "primary",
             (("gross_enrolment_ratio", r"^Gross Enrolment Rate", "GER Male", "GER Female"),
              ("net_enrolment_ratio", r"^Net Enrolment Rate", "NER Male", "NER Female"))),
            ("Table 4.27", r"^Table 4\.27: Secondary Gross and Net enrollment rate", "ger_sec1318", "secondary",
             (("gross_enrolment_ratio", r"^Gross Enrolment Rate", "GER Male", "GER Female"),
              ("net_enrolment_ratio", r"^Net Enrolment Rate", "NER Male", "NER Female"))),
            ("Table 4.28", r"^Table 4\.28: Higher education GER", "ger_hei1923", "tertiary",
             (("gross_enrolment_ratio", r"^Gross enrollment rate in HEIs", "Male", "Female"),))):
        t = Y.tbl(tx, title)
        yrs = Y.years(t)
        if len(yrs) != 8:
            raise ValueError(f"{tab}: header {yrs}")
        old = yrs[:6]
        for topic, tot_re, mlab, flab in specs:
            i = Y.E.index(t, tot_re)
            tot = Y.E.split(t[i])[1]
            m, f = Y.E.row(t, mlab, i + 1), Y.E.row(t, flab, i + 1)
            for vals, sex in ((tot, "total"), (m, "male"), (f, "female")):
                if len(vals) != 8:
                    raise ValueError(f"{tab} {topic} {sex}: {vals}")
                chk = _NEW25.get((tab, topic, sex))
                if chk and vals[6:] != chk:
                    raise ValueError(f"{tab} {topic}: new-range columns {vals[6:]} != 2025 edition {chk}")
                for y, v in zip(old, vals[:6]):
                    rows.append(Y.rec(topic, level, POP[key], sex, y, v, "rate", "percent", tab))
    for tab, title, key, level in (
            ("Table 4.32", r"^Table 4\.32: National average for Promotion", "flow_all", "all"),
            ("Table 4.33", r"^Table 4\.33: Promotion, repetition, and dropout rate in primary", "flow_pri", "primary"),
            ("Table 4.34", r"^Table 4\.34: Promotion, repetition, and dropout rate in secondary", "flow_sec", "secondary"),
            ("Table 4.35", r"^Table 4\.35: Promotion, repetition, and dropout rate in lower", "flow_ls", "lower_secondary"),
            ("Table 4.36", r"^Table 4\.36: Promotion, repetition, and dropout rate in upper", "flow_us", "upper_secondary")):
        t = Y.tbl(tx, title)
        yrs = Y.years(t)
        if yrs[0] != "2016/17":
            raise ValueError(f"{tab}: first year {yrs[0]}")
        for topic, lab in (("promotion_rate", r"^Promotion rate"), ("repetition_rate", r"^Repetition Rate"),
                           ("dropout_rate", r"^Dropout Rate")):
            tot, m, f, _ = Y.sexrows(t, lab, len(yrs))
            for vals, sex in ((tot, "total"), (m, "male"), (f, "female")):
                rows.append(Y.rec(topic, level, POP[key], sex, "2016/17", vals[0], "rate", "percent", tab))
    withheld = []
    rows += exam_rows(tx, r"^Table 4\.37: National examination results for Primary \(P6\)",
                      "Primary national examination (P6)", "primary", "Table 4.37",
                      keep=lambda y: y == "2017", withheld=withheld)
    if withheld:
        raise ValueError(f"P6 2017 inconsistent: {withheld}")
    return pd.DataFrame(rows)


PARSERS = {"rwanda_yearbook_2024_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Rwanda/rwanda_statistical_yearbook_2024.pdf"
CHECKS = {
    ("gross_enrolment_ratio", "primary", POP["ger_pri712"], "total", "Total", "2017"): 139.1,
    ("net_enrolment_ratio", "secondary", POP["ger_sec1318"], "female", "Total", "2022"): 43.0,
    ("gross_enrolment_ratio", "tertiary", POP["ger_hei1923"], "total", "Total", "2016"): 8.1,
    ("repetition_rate", "primary", POP["flow_pri"], "total", "Total", "2016"): 16.4,
    ("exam_pass_rate", "primary", "Candidates sitting the Primary national examination (P6)", "total",
     "Primary national examination (P6)", "2017"): 86.3,
}
