"""Guinea-Bissau MICS 2000 report (INE) -> national health rows.

"Multiple Indicator Cluster Survey, Guinea-Bissau, December 2000" (MICS2),
the government of Guinea-Bissau (Secretariat of State of Planning and
Budget, statistics office) with UNICEF. Source: INE's own copy,
stat-guinebissau.com/Menu_principal/Pubicações/MICS/MICS-2000.pdf (31
pages, English, text layer present). The document is the report BODY only -
narrative plus the "Summary of Indicators" (pp. 9-10); the standard tables
it refers to ("Table 16 Standard", ...) are not printed in it, so only the
national figures of the summary are available. Fieldwork 2000 -> period
2000, reference_period "2000", survey_type "mics".

Each row is read from the summary: the indicator's definition line (the
denominator as published) is matched, and the figure printed under it is
taken as printed. Only indicators whose definition matches a health topic
with an unambiguous denominator are emitted.

NOT EMITTED: ANC (the summary does not state which births the denominator
covers), immunisation (the summary gives coverage BY AGE ONE, a different
measure from coverage at any time before the survey), low birth weight (the
summary prints 19.5 while the narrative says 27.5, and both are estimates),
bednets (high-risk areas only), ORT use (not ORS), and everything outside the
health topics (water, sanitation, education, child protection, HIV knowledge).
"""
from __future__ import annotations

import re

from .mics_report import to_frame

SURVEY = "Guinea-Bissau MICS 2000"
REFERENCE_PERIOD = "2000"
PERIOD = "2000"

# (start of the definition line as printed, topic, population, unit, age_group, sex)
ITEMS = [
    ("Annual number of deaths of women from pregnancy related causes", "maternal_mortality_ratio",
     "Live births", "per_100000_live_births", "Total", "total"),
    ("Proportion of under-fives who are too thin for their age", "underweight",
     "Children under age 5", "percent", "0-59 months", "total"),
    ("Proportion of under-fives who are too short for their age", "stunting",
     "Children under age 5", "percent", "0-59 months", "total"),
    ("Proportion of under fives who are too thin for their height", "wasting",
     "Children under age 5", "percent", "0-59 months", "total"),
    ("Proportion of married women aged 15-49 who are using a contraceptive method",
     "contraceptive_prevalence_any", "Currently married women age 15-49", "percent", "15-49", "female"),
    ("Proportion of births attended by skilled health personnel", "skilled_birth_attendance",
     "Births", "percent", "Total", "total"),
    ("Proportion of infants aged less than 4 months who are exclusively breastfed", "exclusive_breastfeeding",
     "Living children age 0-3 months", "percent", "0-3 months", "total"),
    ("Proportion of under-five children who had ARI in the last 2 weeks and were taken to an",
     "ari_care_sought", "Children under age 5 with ARI in the last 2 weeks", "percent", "0-59 months", "total"),
]
_VALUE = re.compile(r"^\s*(\d+(?:\.\d+)?)\s+(?:percent|per\s+100\.000)\b")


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
    recs = []
    for key, topic, pop, unit, age, sex in ITEMS:
        hits = [i for i in range(start, len(lines)) if lines[i].startswith(key)]
        if len(hits) != 1:
            raise ValueError(f"MICS 2000 summary: {key!r} found {len(hits)} times")
        j = hits[0] + 1
        while j < len(lines) and not _VALUE.match(lines[j]):
            if j - hits[0] > 3:
                raise ValueError(f"MICS 2000 summary: no figure under {key!r}")
            j += 1
        recs.append({"topic": topic, "population": pop, "sex": sex, "age_group": age,
                     "breakdown": "total", "breakdown_label": "Total", "breakdown_value": "Total",
                     "geography": "Total country", "value": float(_VALUE.match(lines[j]).group(1)),
                     "unit": unit, "ci_low": None, "ci_high": None, "base_n": None, "flag": "",
                     "table_ref": "Summary of Indicators", "series_code": f"SUM:{topic}"})
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD, survey_type="mics")


PARSERS = {"guinea_bissau_mics_2000": parse}
SOURCE_FILE = ("Guinea_Bissau", "guinea_bissau_mics_2000_final_report.pdf")
CHECKS = {
    ("maternal_mortality_ratio", "Live births"): 349.0,
    ("underweight", "Children under age 5"): 25.0,
    ("stunting", "Children under age 5"): 30.4,
    ("wasting", "Children under age 5"): 10.3,
    ("contraceptive_prevalence_any", "Currently married women age 15-49"): 7.6,
    ("skilled_birth_attendance", "Births"): 62.1,
    ("exclusive_breastfeeding", "Living children age 0-3 months"): 41.5,
    ("ari_care_sought", "Children under age 5 with ARI in the last 2 weeks"): 64.2,
}
