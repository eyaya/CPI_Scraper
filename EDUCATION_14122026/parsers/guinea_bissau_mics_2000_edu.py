"""Guinea-Bissau MICS2 2000 report (INE) -> education rows (national summary only).

Same retained PDF as the health round (indicators/health/source_data/
Guinea_Bissau/guinea_bissau_mics_2000_final_report.pdf, INE's own copy on
stat-guinebissau.com), read in place through `discover: shared_copy`.
Fieldwork 2000 -> period 2000. English report.

As in the health round (indicators/health/parsers/guinea_bissau_mics_2000.py),
the PDF holds only the narrative and the "Summary of Indicators" (pp. 9-10):
the standard tables are not printed, so only NATIONAL figures exist. Each row is
read from the summary: the indicator's label line as printed, then the first
"<figure> percent" on the next four lines (definition, figure).

Emitted (national, both sexes):
  % of first-grade entrants who eventually reach grade four / grade five
      -> survival_rate (two populations)
  net primary school attendance rate -> net_attendance_ratio (primary)
  literacy rate, population 15+ ("able to read a letter or newspaper")
  preschool attendance, children 36-59 months -> early_learning_participation

NOT EMITTED: "Brut primary school attendance rate" 72.0 -- its printed
definition is a verbatim copy of the NET rate's ("proportion of children of
primary school age attending primary school"), so the published row
contradicts itself. Sex/region breakdowns appear only in the narrative
(e.g. NAR 44.4 boys / 37.7 girls) and are not tabulated, so they are not read.
"""
from __future__ import annotations

import re

import pandas as pd

SURVEY = "Guinea-Bissau MICS 2000"
PERIOD = "2000"
REFERENCE_PERIOD = "2000"

# (indicator label, printed on its own line, topic, level, population, age_group)
ITEMS = [
    ("Children reaching grade four",
     "survival_rate", "primary", "Children who entered the first grade of primary school (reaching grade 4)",
     "Total"),
    ("Children reaching grade five",
     "survival_rate", "primary", "Children who entered the first grade of primary school (reaching grade 5)",
     "Total"),
    ("Net primary school attendance rate", "net_attendance_ratio", "primary",
     "Children of primary school age", "Total"),
    ("Literacy rate", "literacy_rate", "all",
     "Population age 15 and over", "15+"),
    ("Preschool development", "early_learning_participation", "pre_primary",
     "Children age 36-59 months", "36-59 months"),
]
_VALUE = re.compile(r"(?<![\d.])(\d+(?:\.\d+)?)\s+percent\b")


def _lines(path: str) -> list[str]:
    import pymupdf
    with pymupdf.open(path) as doc:
        out = []
        for p in doc:
            out += [l.strip() for l in p.get_text().splitlines() if l.strip()]
    return out


def parse(local_path: str):
    lines = _lines(local_path)
    start = next(i for i, l in enumerate(lines) if l.startswith("Summary of Indicators")
                 and not l.endswith(tuple("0123456789.")))
    rows = []
    for key, topic, level, pop, age in ITEMS:
        hits = [i for i in range(start, len(lines)) if lines[i] == key]
        if len(hits) != 1:
            raise ValueError(f"MICS 2000 summary: {key!r} found {len(hits)} times")
        m = _VALUE.search(" ".join(lines[hits[0] + 1:hits[0] + 5]))
        if not m:
            raise ValueError(f"MICS 2000 summary: no figure under {key!r}")
        rows.append({
            "survey": SURVEY, "survey_type": "mics", "data_owner": "nso",
            "topic": topic, "level": level, "category": "Total", "population": pop,
            "sex": "total", "age_group": age, "breakdown": "total", "breakdown_label": "Total",
            "characteristic": "Total", "geography": "Total country", "locality": "all",
            "period": PERIOD, "reference_period": REFERENCE_PERIOD, "frequency": "ad_hoc",
            "measure": "rate", "value": float(m.group(1)), "unit": "percent",
            "base_n": "", "flag": "", "table_ref": "Summary of Indicators",
            "series_code": f"SUM:{topic}:{pop[-9:]}",
        })
    return pd.DataFrame(rows)


PARSERS = {"guinea_bissau_mics_2000_edu": parse}
SOURCE_FILE = ("indicators/health/source_data/Guinea_Bissau/"
               "guinea_bissau_mics_2000_final_report.pdf")
CHECKS = {
    ("survival_rate", "primary",
     "Children who entered the first grade of primary school (reaching grade 4)"): 51.3,
    ("survival_rate", "primary",
     "Children who entered the first grade of primary school (reaching grade 5)"): 43.2,
    ("net_attendance_ratio", "primary", "Children of primary school age"): 41.1,
    ("literacy_rate", "all", "Population age 15 and over"): 36.6,
    ("early_learning_participation", "pre_primary", "Children age 36-59 months"): 6.5,
}
